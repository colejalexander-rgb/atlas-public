"""The owner's accounts and transactions from SimpleFIN Bridge, which only reads. FIN-06 and FIN-12.

The access address holds a user and a password. It lives in bank.json beside the database, as the ChatGPT sign-in does,
so no backup, log or answer carries it. Nothing here repeats an exception's own words, which could hold an address.
"""
import asyncio, base64, json, logging, os, re, secrets, socket, ssl, sys, threading, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo
import httpx
from fastapi import APIRouter, Header
from pydantic import Field
import bank_merge, bank_reads, core, ledger
import ledger_shape as shape
from core import Strict, authenticate, fail, note, store
from settings import database

router = APIRouter(prefix="/v1/bank")
HOSTS = ("bridge.simplefin.org","beta-bridge.simplefin.org")
EVERY,PAUSE,DAY,A_DAY = 6*3600,300,86400,20      # seconds between syncs by itself and by hand, and the most in a day. One of them may ask twice
AHEAD = 60                       # seconds a time may lie in the future. A later one is from a clock that ran ahead
MOST = 25<<20                    # bytes in one answer
LONGEST,SILENCE = 150,120        # seconds one sync may wait for SimpleFIN in all, and without a word from it
WHILE_CONNECTING = 60,30         # the same while the owner waits for Connect
TRIES = 12                       # how many of the last syncs are kept, with why one failed
LOOK = 60                        # seconds between two looks at the clock
TRANSPORT = None                 # tests put a pretend SimpleFIN here
REFUSED = "SimpleFIN gave no usable access. Turn the token off in SimpleFIN Bridge and make a new one"
# At INFO these write each address, and a claim address is a secret.
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)

# _lock is held while a sync writes and while anyone changes what is connected, so a disconnect comes before a sync's
# write or after it. _io is held for a moment, for the file.
_lock,_io,_one,_connecting = threading.RLock(),threading.Lock(),threading.Lock(),threading.Lock()
_ends = 0             # how often the owner disconnected. A sync begun before the last time stores nothing
_running = None       # the value of _ends when the sync under way began
_thread = None

class Trouble(Exception): pass

def file(): return Path(database()).with_name("bank.json")
def load():
    """What is held. A damaged file means that the owner connects again."""
    with _io:
        try: data = json.loads(file().read_text("utf-8"))
        except (FileNotFoundError,ValueError): return {}
    return data if isinstance(data,dict) else {}
def save(data):
    with _io:
        new = file().with_name(f"bank.{secrets.token_hex(8)}.new")
        try:
            with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
                json.dump(data,f); f.flush(); os.fsync(f.fileno())
            os.replace(new,file())
        finally: new.unlink(missing_ok=True)

def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def lately(t): return isinstance(t,(int,float)) and core.now()-DAY<t<=core.now()+AHEAD
def times(data):
    """When the syncs of the last day began."""
    given = data.get("times")
    return [t for t in given if lately(t)] if isinstance(given,list) else []
def counted(data):
    """What of the day stays when the owner disconnects: how often Atlas asked."""
    return dict(times=times(data),**(dict(wide=data["wide"]) if lately(data.get("wide")) else {}))
def tried(data):
    """The last syncs, the newest first: when, whether it worked, why not, and how many seconds it took."""
    given = data.get("tries")
    return [t for t in given if isinstance(t,dict)][:TRIES] if isinstance(given,list) else []
def wait(data,first=False):
    """The time from which another sync may begin. first leaves out the pause between two."""
    done = times(data)
    return max(done[-1]+PAUSE if done and not first else 0, done[-A_DAY]+DAY if len(done)>=A_DAY else 0)
def status():
    data = load(); on = bool(data.get("access")); at = wait(data)
    return dict(connected=on,since=data.get("since"),last_good=data.get("last_good"),last_try=data.get("last_try"),tries=tried(data),
        running=_running==_ends,sync_from=iso(at) if at>core.now() else None,summary=data.get("summary"))

def address(text):
    """An https address at one of SimpleFIN's two hosts, taken apart. Anything else is None."""
    if not re.fullmatch(r"[\x21-\x5b\x5d-\x7e]{1,2000}",text): return None      # printable, and no backslash
    try: url = urlsplit(text); port = url.port
    except ValueError: return None
    return url if url.scheme=="https" and url.hostname in HOSTS and port in (None,443) else None
def claim_address(token):
    token = "".join(token.split()).replace("-","+").replace("_","/")
    try: url = address(base64.b64decode(token+"="*(-len(token)%4),validate=True).decode("ascii"))
    except ValueError: url = None
    if not url or "@" in url.netloc: raise Trouble("That is not a SimpleFIN setup token")
    return f"https://{url.hostname}{url.path}"+(f"?{url.query}" if url.query else "")
def access(text):
    """The address to ask for accounts, and the user and password that go with it."""
    url = address(text)
    if not url or not url.username or not url.password: raise Trouble(REFUSED)
    return f"https://{url.hostname}{url.path.rstrip('/')}/accounts",(unquote(url.username),unquote(url.password))

async def ask(method,url,silence,**more):
    # No proxy from the environment, and no redirect that could carry the password elsewhere.
    async with httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(silence,connect=10),transport=TRANSPORT) as http:
        async with http.stream(method,url,**more) as r:
            got = bytearray()
            if r.is_success:
                async for part in r.aiter_bytes():
                    got += part
                    if len(got)>MOST: raise Trouble("SimpleFIN's answer is too large")
            return r.status_code,bytes(got)
def call(method,url,**more):
    """The status and the body. Only for a thread: it waits."""
    longest,silence = (LONGEST,SILENCE) if method=="GET" else WHILE_CONNECTING
    try: return asyncio.run(asyncio.wait_for(ask(method,url,silence,**more),longest))
    except (httpx.HTTPError,httpx.InvalidURL,OSError,ValueError) as e: raise Trouble(unanswered(e)) from None
def unanswered(e):
    """Which kind of failure it was, for the owner. Only kinds are told apart. The exception's own words could hold the address."""
    kinds,seen = [],e
    while seen and len(kinds)<20: kinds.append(seen); seen = seen.__cause__ or seen.__context__
    def any_of(*wanted): return any(isinstance(k,wanted) for k in kinds)
    if any_of(socket.gaierror): return "SimpleFIN could not be reached: its address was not found, so this computer may be offline"
    if any_of(ssl.SSLError): return "SimpleFIN could not be reached: no secure connection could be made"
    if isinstance(e,(httpx.ConnectError,httpx.ConnectTimeout)): return "SimpleFIN could not be reached: no connection could be made"
    # asyncio's own TimeoutError is an OSError too.
    if isinstance(e,(httpx.TimeoutException,TimeoutError)): return "SimpleFIN took too long to answer"
    if isinstance(e,httpx.DecodingError): return "SimpleFIN's answer could not be read"
    if isinstance(e,httpx.TransportError): return "SimpleFIN broke off the connection before its answer was complete"
    print("Bank sync failed:",type(e).__name__,file=sys.stderr)
    return "Atlas could not ask SimpleFIN"

def claim(token):
    """Exchange a setup token, which works once, for the access address."""
    code,body = call("POST",claim_address(token),content=b"")
    if code==403: raise Trouble("This setup token was already used or refused. Turn it off in SimpleFIN Bridge and make a new one")
    if not 200<=code<300: raise Trouble(f"SimpleFIN refused the setup token ({code})")
    given = body.decode("ascii","replace").strip()
    access(given)
    return given
def fetch(given,start_day):
    url,auth = access(given)
    since = int(datetime.fromisoformat(start_day).replace(tzinfo=timezone.utc).timestamp())
    code,body = call("GET",url,params={"version":"2","pending":"1","start-date":str(since)},auth=auth)
    if code==402: raise Trouble("SimpleFIN Bridge needs an active subscription")
    if code==403: raise Trouble("SimpleFIN access was withdrawn or has ended. Disconnect, then connect with a new setup token")
    if not 200<=code<300: raise Trouble(f"SimpleFIN did not give the accounts ({code})")
    try: result = shape.load(body.decode("utf-8-sig"))
    except (shape.Problem,ValueError): raise Trouble("SimpleFIN's answer could not be read") from None
    if not isinstance(result,dict) or not isinstance(result.get("accounts"),list): raise Trouble("SimpleFIN's answer has no list of accounts")
    return result

def clean(text,hide=()):
    """A text that may come from the bank, fit to show: no address, no sign-in, one short line."""
    text = str(text)
    for secret in hide: text = text.replace(secret,"(hidden)")
    text = re.sub(r"\S*(?:://|www\.|@)\S*|\b[\w-]+(?:\.[\w-]+)+(?::\d+)?/\S*|\b[\w-]+\.(?:com|org|net|io|us|bank|gov|edu|co)\b","(address)",text)
    return " ".join("".join(x if x.isprintable() else " " for x in text).split())[:200]

def day(at): return datetime.fromtimestamp(at,timezone.utc).date()
def about(c): return c.execute("SELECT synced,reads FROM ledger_about").fetchone()
def since(at):
    """The first day to ask for. All that can be had, if there is nothing yet that it has to join on to."""
    with store(False,patient=True) as c: held = about(c)[0] or c.execute("SELECT 1 FROM ledger_transactions WHERE source IN ('simplefin','history-csv') LIMIT 1").fetchone()
    return bank_reads.back(day(at),bank_reads.USUAL if held else bank_reads.FARTHEST)
def held(at):
    with store(False,patient=True) as c: return ledger.held(c),bank_reads.load(about(c)[1],day(at))
def further(result,start_day,at):
    """The day to ask from a second time, for an account that answers again after a break, or None."""
    files,reads = held(at)
    try: answered = bank_reads.full(files,result,start_day,day(at),reads)
    except shape.Problem: return None      # apply() says what is wrong with the answer
    return bank_reads.further(answered,start_day,day(at),reads)
def look_back(given,start_day,at,mine):
    """The second answer and None, or None and why there is none. Nothing at all if the owner disconnected or a day has not passed."""
    try:
        with _lock:
            data = load()
            if mine!=_ends or lately(data.get("wide")): return None,None
            save({**data,"wide":at})      # before asking, so that an answer that breaks something is not asked for again at once
        return fetch(given,start_day),None
    except Trouble as e: return None,str(e)
    except Exception as e: print("Bank sync failed:",type(e).__name__,file=sys.stderr); return None,"Something went wrong"

def apply(result,start_day,at,zone,hide,second=False,short=None):
    """Merge the answer into the records, all of it or nothing. The summary, with its texts cleaned. second is for one
    that brings a notice which the first did not, and short says why Atlas could not ask further back."""
    with store() as c:
        # From nothing, the smallest set of files that ledger_shape takes.
        files = ledger.held(c) or {shape.RECORDS:dict(accounts={},transactions={})}
        new,summary = bank_merge.merge(files,result,start_day,datetime.fromtimestamp(at,timezone.utc),zone)
        rows,kept = shape.lay(new)
        if lost := shape.emptied(files,new)[0]: raise shape.Problem(f"The bank's answer would empty what Atlas holds: {', '.join(lost)}")
        reads = bank_reads.load(about(c)[1],day(at))
        answered = bank_reads.full(files,result,start_day,day(at),reads,not second)
        reads,said,left = bank_reads.settle(files,new,result,answered,start_day,day(at),reads,bank_reads.reach(result,start_day) if second else start_day,
            summary.pop("left",()),summary.pop("double",()))
        if short: said.append(f"Asking the bank further back did not work. {short}")
        ledger.keep(c,rows,kept)
        if shape.differences(new,ledger.held(c)): raise shape.Problem("Atlas cannot give these records back unchanged")
        c.execute("UPDATE ledger_about SET imported=?,synced=?,reads=?",(iso(at),iso(at),json.dumps(reads)))
        summary = {**summary,"left":[dict(say=clean(x["say"],hide),rows=x["rows"]) for x in left],"warnings":[clean(w,hide) for w in [*said,*summary["warnings"][:10]]]}
        note(c,"owner","bank:sync",{k:v for k,v in summary.items() if k not in ("warnings","left")})
    return summary

def sync(mine):
    with _lock:
        if mine!=_ends: return
        data = load()
    given,hide,why,summary,wider,short = data.get("access"),(),None,None,None,None
    at,began = core.now(),time.monotonic()
    try:
        hide = access(given)[1]
        zone = ZoneInfo(data["zone"])
        start_day = since(at)
        result = fetch(given,start_day)      # the database is not held while SimpleFIN is asked
        if far := further(result,start_day,at): wider,short = look_back(given,far,at,mine)
    except Trouble as e: why = str(e)
    except Exception as e: why = "The sync failed"; print("Bank sync failed:",type(e).__name__,file=sys.stderr)
    with _lock:
        if mine!=_ends: return
        if why is None:
            try:
                if wider:
                    files,reads = held(at)
                    try:
                        if bank_reads.weaker(files,result,start_day,wider,far,day(at),reads): short = "The second answer lacked something that the first one had"
                        else: summary = apply(wider,far,at,zone,hide,not bank_reads.general(result))
                    except shape.Problem as e: short = clean(e,hide)
                summary = summary or apply(result,start_day,at,zone,hide,short=short)
            except shape.Problem as e: why = clean(e,hide)
            except Exception as e: why = "Atlas could not store the bank's answer"; print("Bank sync failed:",type(e).__name__,file=sys.stderr)
        done = dict(last_try=dict(at=iso(at),ok=why is None,why=why and why+". No record was changed")); data = load()
        if why is None: done.update(last_good=iso(at),summary=summary)
        save({**data,**done,"tries":[dict(at=iso(at),ok=why is None,why=why,took=round(time.monotonic()-began)),*tried(data)][:TRIES]})

def work(mine):
    global _running
    try:
        with _one: sync(mine)      # one at a time, even one that a disconnect has left behind
    finally:
        with _lock:
            if _running==mine: _running = None
def start(first=False):
    """Begin a sync in a thread of its own, or say why not."""
    global _running,_thread
    with _lock:
        data = load()
        if not data.get("access"): fail(409,"Connect the bank first")
        if _running==_ends: fail(409,"A sync is already running")
        if wait(data,first)>core.now(): fail(429,"Atlas asked the bank a short time ago, or 20 times today. Try again later")
        save({**data,"times":[*times(data),core.now()]})
        _running = _ends
        _thread = threading.Thread(target=work,args=(_ends,),daemon=True)
        _thread.start()

def tick():
    """Sync if the last try was long enough ago."""
    with _lock:
        data = load(); done = times(data)
        if data.get("access") and _running!=_ends and core.now()>=max(done[-1]+EVERY if done else 0,wait(data)): start()
async def forever():
    while True:
        await asyncio.sleep(LOOK)
        try: await asyncio.to_thread(tick)
        except Exception as error: print("Bank timer failed:",type(error).__name__,file=sys.stderr)

def owner(authorization):
    with store(False) as c: authenticate(c,authorization,"owner")
def noted(action):
    with store() as c: note(c,"owner",action,{})

class Nothing(Strict):
    request_id:str|None=Field(default=None,max_length=96)      # a page may send one with every change. Nothing here needs it
class Connect(Nothing):
    token:str=Field(min_length=1,max_length=4000)
    zone:str=Field(min_length=1,max_length=64)

@router.get("")
def view(authorization:str|None=Header(None)):
    owner(authorization)
    return status()
@router.post("/connect")
def connect(req:Connect,authorization:str|None=Header(None)):
    owner(authorization)
    # Everything that can refuse comes first, because the token works once.
    try: ZoneInfo(req.zone)
    except Exception: fail(422,"Atlas does not know that time zone")
    if not _connecting.acquire(blocking=False): fail(409,"Atlas is connecting already")
    try:
        with _lock:
            data,mine = load(),_ends
            if data.get("access"): fail(409,"Already connected. Disconnect first")
            if wait(data,True)>core.now(): fail(429,"Atlas asked the bank 20 times today. Try again later")
            try: save(data)
            except OSError: fail(503,"Atlas cannot store the bank access on this computer, so the token was not used")
        try: given = claim(req.token)
        except Trouble as e: fail(422,str(e))
        with _lock:
            if mine!=_ends: fail(409,"You disconnected meanwhile. Nothing was kept")
            save(dict(access=given,zone=req.zone,since=iso(core.now()),**counted(load())))
            start(first=True)
        noted("bank:connect")      # after the access is safe, as the token is used up by now
    finally: _connecting.release()
    return status()
@router.post("/sync")
def press(req:Nothing,authorization:str|None=Header(None)):
    owner(authorization)
    start()
    return {**status(),"running":True}
@router.post("/disconnect")
def disconnect(req:Nothing,authorization:str|None=Header(None)):
    """Forget the access address. The records stay."""
    global _ends
    owner(authorization)
    with _lock:
        _ends += 1
        save(counted(load()))
    noted("bank:disconnect")
    return status()
