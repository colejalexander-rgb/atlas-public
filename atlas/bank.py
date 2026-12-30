"""The owner's accounts and transactions from SimpleFIN Bridge, which only reads. FIN-06.

The access address holds a user and a password. It lives in bank.json beside the database, as the ChatGPT sign-in does,
so no backup, log or answer carries it. Nothing here repeats an exception's own words, which could hold an address.
"""
import asyncio, base64, json, logging, os, re, secrets, sys, threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo
import httpx
from fastapi import APIRouter, Header
from pydantic import Field
import bank_merge, core, ledger
import ledger_shape as shape
from core import Strict, authenticate, fail, note, store
from settings import database

router = APIRouter(prefix="/v1/bank")
HOSTS = ("bridge.simplefin.org","beta-bridge.simplefin.org")
EVERY,PAUSE,DAY,A_DAY = 6*3600,300,86400,20      # seconds between syncs by itself and by hand, and the most in a day
DAYS,FARTHEST = 44,89            # how far back a sync asks: usually, and at most after a long break. SimpleFIN allows 45 and 90 with today
MOST = 25<<20                    # bytes in one answer
LONGEST = 60                     # seconds one call may take in all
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
def times(data):
    """When the syncs of the last day began."""
    given = data.get("times")
    return [t for t in given if isinstance(t,(int,float)) and t>core.now()-DAY] if isinstance(given,list) else []
def wait(data,first=False):
    """The time from which another sync may begin. first leaves out the pause between two."""
    done = times(data)
    return max(done[-1]+PAUSE if done and not first else 0, done[-A_DAY]+DAY if len(done)>=A_DAY else 0)
def status():
    data = load(); on = bool(data.get("access")); at = wait(data)
    return dict(connected=on,since=data.get("since"),last_good=data.get("last_good"),last_try=data.get("last_try"),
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

async def ask(method,url,**more):
    # No proxy from the environment, and no redirect that could carry the password elsewhere.
    async with httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(30,connect=10),transport=TRANSPORT) as http:
        async with http.stream(method,url,**more) as r:
            got = bytearray()
            if r.is_success:
                async for part in r.aiter_bytes():
                    got += part
                    if len(got)>MOST: raise Trouble("SimpleFIN's answer is too large")
            return r.status_code,bytes(got)
def call(method,url,**more):
    """The status and the body. Only for a thread: it waits."""
    try: return asyncio.run(asyncio.wait_for(ask(method,url,**more),LONGEST))
    except TimeoutError: raise Trouble("SimpleFIN took too long to answer") from None
    except (httpx.HTTPError,httpx.InvalidURL,OSError,ValueError): raise Trouble("SimpleFIN could not be reached") from None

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

def since(at):
    """The first day to ask for: far enough back to join on to the newest row, with a week to spare."""
    today = datetime.fromtimestamp(at,timezone.utc).date()
    with store(False,patient=True) as c: newest = c.execute("SELECT max(day) FROM ledger_transactions WHERE source='simplefin'").fetchone()[0]
    try: gap = (today-datetime.fromisoformat(newest).date()).days+7
    except (TypeError,ValueError): gap = FARTHEST
    return (today-timedelta(days=min(FARTHEST,max(DAYS,gap)))).isoformat()

def apply(result,start_day,at,zone,hide):
    """Merge the answer into the records, all of it or nothing. The summary, with its texts cleaned."""
    with store() as c:
        # From nothing, the smallest set of files that ledger_shape takes.
        files = ledger.held(c) or {shape.RECORDS:dict(accounts={},transactions={})}
        new,summary = bank_merge.merge(files,result,start_day,datetime.fromtimestamp(at,timezone.utc),zone)
        rows,kept = shape.lay(new)
        if lost := shape.emptied(files,new)[0]: raise shape.Problem(f"The bank's answer would empty what Atlas holds: {', '.join(lost)}")
        ledger.keep(c,rows,kept)
        if shape.differences(new,ledger.held(c)): raise shape.Problem("Atlas cannot give these records back unchanged")
        c.execute("UPDATE ledger_about SET imported=?,synced=?",(iso(at),iso(at)))
        summary = {**summary,"warnings":[clean(w,hide) for w in summary["warnings"][:10]]}
        note(c,"owner","bank:sync",{k:v for k,v in summary.items() if k!="warnings"})
    return summary

def sync(mine):
    with _lock:
        if mine!=_ends: return
        data = load()
    given,hide,why,summary = data.get("access"),(),None,None
    at = core.now()
    try:
        hide = access(given)[1]
        zone = ZoneInfo(data["zone"])
        start_day = since(at)
        result = fetch(given,start_day)      # the database is not held while SimpleFIN is asked
    except Trouble as e: why = str(e)
    except Exception as e: why = "The sync failed"; print("Bank sync failed:",type(e).__name__,file=sys.stderr)
    with _lock:
        if mine!=_ends: return
        if why is None:
            try: summary = apply(result,start_day,at,zone,hide)
            except shape.Problem as e: why = clean(e,hide)
            except Exception as e: why = "Atlas could not store the bank's answer"; print("Bank sync failed:",type(e).__name__,file=sys.stderr)
        done = dict(last_try=dict(at=iso(at),ok=why is None,why=why and why+". No record was changed"))
        if why is None: done.update(last_good=iso(at),summary=summary)
        save({**load(),**done})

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
            save(dict(access=given,zone=req.zone,since=iso(core.now()),times=times(load())))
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
        save(dict(times=times(load())))      # the day's count stays
    noted("bank:disconnect")
    return status()
