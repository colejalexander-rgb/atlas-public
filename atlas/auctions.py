"""Reads the government's public surplus auctions and makes a shortlist by plain rules (INCOME-05).

Off until the owner types a key for the service. The key lives in auctions.json beside the database, as the bank access
does, so no backup, log or answer carries it. One fixed address is asked for every open auction in the country, so what
is sent does not say which states the owner chose. Nothing here bids, buys or contacts anyone. A listing was written by
a stranger: its text is kept as text. The service gives no final price, only the last bid seen while a lot was open.
"""
import asyncio, json, logging, os, re, secrets, sys, threading
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, Header
from pydantic import Field, StringConstraints
import core, outside
from core import Request, Rev, Strict, authenticate, fail, mutate, note, store
from resale import Day
from settings import database

router = APIRouter(prefix="/v1/auctions")
ADDRESS = "https://api.gsa.gov/assets/gsaauctions/v2/auctions"
SITES = ("gsaauctions.gov","gsa.gov")      # a link may lead to these and nowhere else
EVERY,PAUSE,DAY,A_DAY = 6*3600,900,86400,8      # seconds between reads by itself and by hand, and the most in a day
SLOWER = 3600                    # seconds without asking, at least, after the service says to slow down
MOST = 25<<20                    # bytes in one answer
LONGEST = 90                     # seconds a read may take in all
LOOK = 60                        # seconds between two looks at the clock
MOST_LOTS,KEPT = 5000,365*DAY    # lots held, and how long one is held after it was last seen
SHOWN = 50                       # of each list
TRANSPORT = None                 # tests put a pretend service here
STATUS = {"A":"open","P":"preview","":"scheduled"}
BAD = (ValueError,TypeError,LookupError,AttributeError,ArithmeticError,RecursionError)      # what a lot of another shape raises
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)

_lock,_io = threading.RLock(),threading.Lock()      # _lock is held while a read stores and while the key changes
_running,_thread = False,None

class Trouble(Exception):
    """The service gave no usable answer. The words are shown to the owner. wait: the seconds to leave it alone."""
    def __init__(self,text,wait=0): super().__init__(text); self.wait = wait

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS income_lot_rules(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, states TEXT NOT NULL, most_dollars INTEGER, skip TEXT NOT NULL)")
    c.execute("INSERT OR IGNORE INTO income_lot_rules VALUES(1,1,'[]',NULL,'[]')")      # no state is assumed
    c.execute("CREATE TABLE IF NOT EXISTS income_lot_reads(one INTEGER PRIMARY KEY CHECK(one=1), data TEXT NOT NULL)")
    # Money is in cents. ends is a day: the service gives no hour.
    c.execute("""CREATE TABLE IF NOT EXISTS income_lots(id TEXT PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, state TEXT NOT NULL, status TEXT NOT NULL,
        starts TEXT, ends TEXT, bid INTEGER, bidders INTEGER, reserve INTEGER, step INTEGER, url TEXT, first_seen REAL NOT NULL, last_seen REAL NOT NULL, listed INTEGER NOT NULL DEFAULT 1, aside INTEGER NOT NULL DEFAULT 0)""")

# ─── The key ─────────────────────────────────────────────────────────────────
def file(): return Path(database()).with_name("auctions.json")
def key():
    """The key, or None. A damaged file means that the owner types it again."""
    with _io:
        try: held = json.loads(file().read_text("utf-8"))["key"]
        except (OSError,ValueError,LookupError,TypeError): return None
    return held if isinstance(held,str) and held else None
def save(given):
    with _io:
        new = file().with_name(f"auctions.{secrets.token_hex(8)}.new")
        try:
            with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
                json.dump(dict(key=given),f); f.flush(); os.fsync(f.fileno())
            os.replace(new,file())
        finally: new.unlink(missing_ok=True)
def remove():
    with _io: file().unlink(missing_ok=True)

# ─── The one request ─────────────────────────────────────────────────────────
async def ask(held):
    # No proxy from the environment, and no redirect that could carry the key elsewhere.
    async with httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(60,connect=10),transport=TRANSPORT) as http:
        async with http.stream("GET",ADDRESS,params=dict(format="JSON"),headers={"X-API-KEY":held,"User-Agent":"auction-reader/1.0","Accept":"application/json","Accept-Encoding":"identity"}) as r:
            got = bytearray()
            if r.status_code==200:
                if r.headers.get("content-encoding","identity")!="identity": raise Trouble("The answer could not be read")      # a small packed answer can unpack to a huge one
                async for part in r.aiter_raw():
                    got += part
                    if len(got)>MOST: raise Trouble("The answer is too large")
            return r.status_code,r.headers.get("retry-after",""),bytes(got)
def named(text):
    """The seconds a Retry-After asks for: a number or a moment. 0 when it cannot be read."""
    if re.fullmatch(r"[0-9]{1,9}",text): return int(text)
    try: return int(parsedate_to_datetime(text).timestamp()-core.now())+1
    except BAD: return 0
def fetch(held):
    """Every lot as the service gives it. Only for a thread: it waits."""
    try: code,later,body = outside.wait(ask(held),LONGEST)
    except TimeoutError: raise Trouble("The service took too long to answer") from None
    except (httpx.HTTPError,httpx.InvalidURL,OSError,ValueError): raise Trouble("The service could not be reached") from None
    if code in (401,403): raise Trouble("The service refused the key. Type it again or ask for a new one")
    if code==429: raise Trouble("The service asked Atlas to slow down",max(SLOWER,min(DAY,named(later))))
    if code!=200: raise Trouble(f"The service did not give the auctions ({code})")
    try: data = json.loads(body)
    except (ValueError,RecursionError): raise Trouble("The answer could not be read") from None
    if isinstance(data,dict): data = lower(data).get("results")
    if not isinstance(data,list): raise Trouble("The answer has no list of auctions")
    if not data: raise Trouble("The answer lists no auctions at all")
    return data

# ─── Reading a lot ───────────────────────────────────────────────────────────
def lower(row): return {k.lower():v for k,v in row.items()}      # the service's own pages do not agree on capitals
def words(value,most):
    if value is None: return ""
    if not isinstance(value,(str,int)) or isinstance(value,bool): raise ValueError
    return " ".join("".join(x if x.isprintable() else " " for x in str(value)).split())[:most]
def plain(value,most):
    """A text without the email addresses and telephone numbers a listing may hold. A name in it cannot be told apart."""
    text = re.sub(r"\S*@\S*","",words(value,1000))
    return " ".join(re.sub(r"(?<![\w-])(?:\+?1[ .-]?)?(?:\([0-9]{3}\) ?|[0-9]{3}[ .-])[0-9]{3}[ .-][0-9]{4}(?![\w-])","",text).split())[:most]
def cents(value):
    """Dollars as cents, or None when none is given."""
    if value is None or value=="": return None
    if isinstance(value,bool) or not isinstance(value,(str,int,float)): raise ValueError
    n = Decimal(str(value).replace(",","").replace("$","").strip())
    if not 0<=n<10**9: raise ValueError      # also refuses NaN
    return int((n*100).to_integral_value())
def day(value):
    """A day the service gave, as 2026-12-30, or None when none is given."""
    text = words(value,40)
    if not text: return None
    if m := re.match(r"([0-9]{4})-([0-9]{2})-([0-9]{2})(?![0-9])",text): return date(*map(int,m.groups())).isoformat()
    if m := re.match(r"([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})(?![0-9])",text): return date(int(m[3]),int(m[1]),int(m[2])).isoformat()
    raise ValueError
def link(value):
    """A link to the auction site, always https, or None."""
    text = words(value,300)
    if not re.fullmatch(r"https?://[\x21-\x5b\x5d-\x7e]+",text): return None
    try: url = urlsplit(text); port = url.port
    except ValueError: return None
    host = url.hostname or ""
    if "@" in url.netloc or port not in (None,80,443) or not any(host==s or host.endswith("."+s) for s in SITES): return None
    return f"https://{host}{url.path}"+(f"?{url.query}" if url.query else "")
FIELDS = ("id","name","city","state","status","starts","ends","bid","bidders","reserve","step","url")
def mark(row):
    """The ID of a lot: its sale and its number there."""
    row = lower(row); sale,number = words(row["saleno"],40),words(row["lotno"],10)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}",sale) or not re.fullmatch(r"[0-9]{1,6}",number): raise ValueError
    return f"{sale}-{int(number)}"
def lot(row):
    """What Atlas keeps of one lot. The officials' own fields are never read. A lot without the field for its status, end
    or highest bid cannot be read: an empty one is an answer, a missing one means that the form changed."""
    id,row = mark(row),lower(row)
    state,status = words(row["propertystate"],40).upper(),words(row["auctionstatus"],20).upper()
    if not re.fullmatch(r"[A-Z]{2}",state) or status not in STATUS: raise ValueError
    bidders = words(row.get("bidderscount"),10) or "0"
    if not re.fullmatch(r"[0-9]{1,7}",bidders) or not (name := plain(row["itemname"],120)): raise ValueError
    return dict(id=id,name=name,city=plain(row.get("propertycity"),40),state=state,status=STATUS[status],starts=day(row.get("aucstartdt")),
        ends=day(row["aucenddt"]),bid=cents(row["highbidamount"]),bidders=int(bidders),reserve=cents(row.get("reserve")),step=cents(row.get("aucincrement")),url=link(row.get("itemdescurl")))
def read(rows):
    """({id: lot}, the ID of each that could not be read, or None for it). A lot that comes twice is one lot."""
    out,bad = {},[]
    for row in rows:
        try: one = lot(row); json.dumps(one,ensure_ascii=False).encode()
        except BAD:
            try: bad.append(mark(row))
            except BAD: bad.append(None)
            continue
        out[one["id"]] = one
    if len(bad)*2>len(rows): raise Trouble("Most of the auctions could not be read. The service may have changed its form")
    return out,bad

# ─── One read ────────────────────────────────────────────────────────────────
def rules(c):
    revision,states,most,skip = c.execute("SELECT revision,states,most_dollars,skip FROM income_lot_rules").fetchone()
    return dict(revision=revision,states=json.loads(states),most_dollars=most,skip=json.loads(skip))
def state(c):
    row = c.execute("SELECT data FROM income_lot_reads").fetchone()
    return json.loads(row[0]) if row else {}
def keep(c,data): c.execute("INSERT OR REPLACE INTO income_lot_reads VALUES(1,?)",(json.dumps(data),))
def times(data): return [t for t in data.get("times",()) if core.now()-DAY<t<=core.now()]
def wait(data):
    """The time from which another read may begin."""
    done = times(data)
    return max(done[-1]+PAUSE if done else 0, done[-A_DAY]+DAY if len(done)>=A_DAY else 0, later if (later := data.get("later",0))<=core.now()+DAY else 0)      # one further off comes from a clock that was wrong
def apply(c,lots,bad,at):
    """Store what one good answer gave. Only lots in the owner's states are kept."""
    mine,added = [l for l in lots.values() if l["state"] in rules(c)["states"]],0
    # A bid that is no longer given leaves the last one seen. What the owner set aside stays aside.
    for l in mine:
        added += not c.execute("SELECT 1 FROM income_lots WHERE id=?",(l["id"],)).fetchone()
        c.execute(f"INSERT INTO income_lots({','.join(FIELDS)},first_seen,last_seen) VALUES({','.join('?'*len(FIELDS))},?,?) ON CONFLICT(id) DO UPDATE SET "
                  +",".join(f"{f}=coalesce(excluded.{f},{f})" if f=="bid" else f"{f}=excluded.{f}" for f in FIELDS[1:])+",last_seen=excluded.last_seen,listed=1",[*[l[f] for f in FIELDS],at,at])
    # A lot of a state read now that this answer leaves out is gone. One that could not be read is not, for a day: then a
    # form Atlas does not know, or a status it does not know, would keep it on the shortlist for good.
    states,unread = rules(c)["states"],set(bad)
    for id,where,seen in c.execute("SELECT id,state,last_seen FROM income_lots WHERE listed=1").fetchall():
        spared = (None in unread or id in unread) and seen>=at-DAY
        if where in states and id not in lots and not spared: c.execute("UPDATE income_lots SET listed=0 WHERE id=?",(id,))
    c.execute("DELETE FROM income_lots WHERE last_seen<?",(at-KEPT,))
    c.execute("DELETE FROM income_lots WHERE id NOT IN (SELECT id FROM income_lots ORDER BY last_seen DESC,ends,id LIMIT ?)",(MOST_LOTS,))
    by_state = Counter(l["state"] for l in lots.values() if l["status"]=="open")
    return dict(listed=len(lots),kept=len(mine),added=added,unread=len(bad),by_state=dict(sorted(by_state.items())))
def run(held):
    at,why,rest,found = core.now(),None,0,None
    try: found = read(fetch(held))      # the database is not held while the service is asked
    except Trouble as error: why,rest = str(error),error.wait
    except Exception as error: why = "The read failed"; print("Auction read failed:",type(error).__name__,file=sys.stderr)
    with _lock:
        if rest:      # first and in any case: it holds nothing private, and another key must wait too
            with store() as c: keep(c,{**state(c),"later":core.now()+rest})
        if key()!=held: return      # forgotten or changed meanwhile: nothing of it is stored
        done = {}
        if found:
            try:
                with store() as c:
                    done = dict(good=dict(at=at,**apply(c,*found,at)))
                    keep(c,{**state(c),**done}); note(c,"owner","auctions:read",{k:v for k,v in done["good"].items() if k not in ("by_state","at")})
            except Exception as error: why = "Atlas could not store the auctions"; print("Auction read failed:",type(error).__name__,file=sys.stderr)
        with store() as c: keep(c,{**state(c),"last":dict(at=at,ok=why is None,why=why and why+". No record was changed")})
def work(held):
    global _running
    try: run(held)
    except Exception as error: print("Auction read failed:",type(error).__name__,file=sys.stderr)
    finally:
        with _lock: _running = False
def start():
    """Begin a read in a thread of its own, or say why not."""
    global _running,_thread
    with _lock:
        if not (held := key()): fail(409,"Type the key for the auctions first")
        if _running: fail(409,"The auctions are being read already")
        with store() as c:
            data = state(c)
            if wait(data)>core.now(): fail(429,f"Atlas read the auctions a short time ago, {A_DAY} times today, or was asked to wait. Try again later")
            keep(c,{**data,"times":[*times(data),core.now()],"new":False})
        _running = True
        _thread = threading.Thread(target=work,args=(held,),daemon=True)
        try: _thread.start()
        except BaseException: _running,_thread = False,None; raise
def tick():
    """Read if the last try was long enough ago, or as soon as it may with a new key. Without a key, nothing."""
    if _running or not key(): return
    with store(False) as c: data = state(c)
    done = times(data)
    if core.now()>=max(done[-1]+EVERY if done and not data.get("new") else 0,wait(data)): start()
async def forever():
    while True:
        await asyncio.sleep(LOOK)
        try: await asyncio.to_thread(tick)
        except Exception as error: print("Auction timer failed:",type(error).__name__,file=sys.stderr)

# ─── Routes, for the owner only ──────────────────────────────────────────────
def moment(at): return at and datetime.fromtimestamp(at,timezone.utc).isoformat(timespec="seconds")
def status(c):
    data = state(c); at = wait(data); told = lambda part:data.get(part) and dict(data[part],at=moment(data[part]["at"]))
    return dict(on=bool(key()),running=_running,read_from=moment(at) if at>core.now() else None,last=told("last"),good=told("good"))
def view(c,today):
    """The shortlist, and what is over with its last bid seen. Every count is of all lots, also of those not shown."""
    r = rules(c)
    names = (*FIELDS,"first_seen","last_seen","listed","aside")
    held = [dict(zip(names,row)) for row in c.execute(f"SELECT {','.join(names)} FROM income_lots ORDER BY ends IS NULL,ends,bid,id")]
    skip = [re.compile(rf"(?<!\w){re.escape(w)}(?!\w)",re.I) for w in r["skip"]]
    short,over,aside,left = [],[],[],Counter()
    for l in held:
        if l["state"] not in r["states"]: continue
        l.update(aside=bool(l["aside"]),first_seen=moment(l["first_seen"]),last_seen=moment(l["last_seen"]),listed=bool(l["listed"]))
        if l["ends"] and l["ends"]<today or not l["listed"]: over.append(l)      # past its day, or no longer in the list
        elif l["aside"]: aside.append(l)
        elif l["status"]!="open": left["not_open_yet"] += 1
        elif r["most_dollars"] is not None and (l["bid"] or 0)>r["most_dollars"]*100: left["bid_too_high"] += 1
        elif any(w.search(l["name"]) for w in skip): left["skipped_words"] += 1
        else: short.append(l)
    over.sort(key=lambda l:(l["last_seen"],l["id"]),reverse=True)
    return dict(today=today,rules=r,**status(c),shortlist=short[:SHOWN],over=over[:SHOWN],aside=aside[:SHOWN],
        counts=dict(shortlist=len(short),over=len(over),aside=len(aside),**{k:left[k] for k in ("not_open_yet","bid_too_high","skipped_words")}))
def owner(authorization):
    with store(False) as c: authenticate(c,authorization,"owner")

@router.get("")
def show(today:Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c,today)

class Nothing(Strict):
    request_id:str|None=Field(default=None,max_length=96)      # a page may send one with every change. Nothing here needs it
class Key(Nothing): key:str=Field(min_length=1,max_length=200)
@router.post("/key")
def connect(req:Key,authorization:str|None=Header(None)):
    """Keep the key and read for the first time. The key goes into no log: this is not one of the recorded requests."""
    owner(authorization)
    if not re.fullmatch(r"[A-Za-z0-9]{20,100}",given := req.key.strip()): fail(422,"That does not look like a key from api.data.gov")
    with _lock:
        if key(): fail(409,"There is a key already. Forget it first")
        try:
            with store() as c:      # both or neither
                keep(c,{**state(c),"new":True,"last":None}); note(c,"owner","auctions:key",{}); free = wait(state(c))<=core.now()
                save(given)
        except OSError: remove(); fail(503,"Atlas cannot store the key on this computer")
        except BaseException: remove(); raise
        if free and not _running: start()
    with store(False) as c: return status(c)
@router.post("/forget")
def forget(req:Nothing,authorization:str|None=Header(None)):
    """Forget the key. The lots and rules stay."""
    owner(authorization)
    with _lock:
        remove()
        with store() as c: note(c,"owner","auctions:forget",{}); return status(c)
@router.post("/read")
def press(req:Nothing,authorization:str|None=Header(None)):
    owner(authorization); start()
    with store(False) as c: return {**status(c),"running":True}

Word = Annotated[str,StringConstraints(strip_whitespace=True,min_length=2,max_length=40)]
class Rules(Rev):
    states:Annotated[list[Annotated[str,Field(pattern=r"^[A-Z]{2}$")]],Field(max_length=10)]
    most_dollars:int|None=Field(default=None,strict=True,ge=0,le=1_000_000)
    skip:Annotated[list[Word],Field(max_length=40)]=[]
@router.post("/rules")
def change(req:Rules,authorization:str|None=Header(None)):
    def op(c,actor):
        if rules(c)["revision"]!=req.revision: fail(409,"The rules changed somewhere else. Refresh first")
        c.execute("UPDATE income_lot_rules SET revision=revision+1,states=?,most_dollars=?,skip=?",(json.dumps(sorted(set(req.states))),req.most_dollars,json.dumps(list(dict.fromkeys(req.skip)))))
        return rules(c)
    return mutate(authorization,"owner","auctions:rules",req,op)
class Aside(Request):
    id:Annotated[str,Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
    aside:Annotated[bool,Field(strict=True)]
@router.post("/aside")
def put_aside(req:Aside,authorization:str|None=Header(None)):
    """Take a lot off the shortlist, or put it back."""
    def op(c,actor):
        if not c.execute("UPDATE income_lots SET aside=? WHERE id=?",(req.aside,req.id)).rowcount: fail(404,"No such lot")
        return dict(id=req.id,aside=req.aside)
    return mutate(authorization,"owner","auctions:aside",req,op)
