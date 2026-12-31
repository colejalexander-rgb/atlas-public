"""Loopback-only sandbox. No device commands. The only external calls are the owner's chat (chat.py), Burble's weather (burble_weather.py), the owner's bank records (bank.py), job boards (job_sources.py) and Apple, for alerts on the owner's phone (push.py), each off until switched on."""
import asyncio, importlib, os, sqlite3
from pathlib import Path
from contextlib import contextmanager
from settings import database, setting
import sections
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse

from pydantic import BaseModel, Field
from typing import Literal
from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
from collections import deque
from threading import Lock
import base64, hashlib, re
from time import monotonic

# To add a module, name it here and nowhere else in this file. Its tables(c) then runs on every database, old or new,
# and its router is served. test_modules.py fails if one is forgotten. Keep the order: a later module may add columns
# to an earlier one's table. If the module makes a table, also say in recovery.py what a restored copy does with it.
MODULES = ("worker_api","pool","workflow","modes","presence","schedules","monitor","controls","limits","results","reviews","pauses","costs","fuel","alerts","power","metrics","appviews",
<<<<<<< HEAD
           "usage","radio","compare","projects","resolver","features","feature_steps","walkthrough","voice","services","changes","crew","crewmap","checks","versions","opinions","passkeys","gig","chat","job_search","job_day","job_fetch","ledger","ledger_edit","bank","burble","resale","push","follow")
=======
           "usage","radio","compare","projects","resolver","features","feature_steps","walkthrough","voice","services","changes","crew","crewmap","checks","versions","opinions","passkeys","gig","chat","job_search","job_day","job_fetch","ledger","ledger_edit","bank","burble","resale","income","push")
>>>>>>> origin/main

_init_lock = Lock()

class Line:
    """A lock that is handed over in the order it was asked for. A plain Lock lets a newcomer in first."""
    def __init__(self): self.guard,self.waiting = Lock(),deque()       # the first one in the line holds the turn
    def acquire(self,timeout):
        mine = Lock(); mine.acquire()
        with self.guard: self.waiting.append(mine); first = len(self.waiting)==1
        if first or mine.acquire(timeout=timeout): return True
        with self.guard:
            if mine.acquire(blocking=False): return True                # its turn came just as the time ran out
            self.waiting.remove(mine); return False
    def release(self):
        with self.guard:
            self.waiting.popleft()
            if self.waiting: self.waiting[0].release()

_turn = Line()      # held by the one write under way
_initialized = None

def initialize(c, path):
    # Tests and offline tools can switch databases without a server restart.
    global _initialized
    stat = os.stat(path)
    key = (path, stat.st_dev, stat.st_ino)
    with _init_lock:
        if key == _initialized and stat.st_size:
            return
        from core import schema
        with c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE IF NOT EXISTS job(id INTEGER PRIMARY KEY, revision INTEGER, step INTEGER)")
            c.execute("INSERT OR IGNORE INTO job VALUES(1,1,0)")
            c.execute("CREATE TABLE IF NOT EXISTS reminders(request_id TEXT PRIMARY KEY)")
            c.execute("CREATE TABLE IF NOT EXISTS events(key TEXT PRIMARY KEY, rev INTEGER, action TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP)")
            schema(c)
            for module in modules:
                if hasattr(module,"tables"): module.tables(c)
        _initialized = key

# Seconds to wait for the database lock. A page read should fail fast. A write is worth queuing for.
READ_WAIT = 0.25
WRITE_WAIT = 5

@contextmanager
def db(write=True,wait=None):
    path,limit=database(),wait if wait is not None else WRITE_WAIT if write else READ_WAIT
    started=monotonic()
    # SQLite only looks again now and then, so in a burst one write could be passed over until its time was up.
    # Here the writes of this process wait for each other instead, and SQLite's wait is for other programs.
    if write and not _turn.acquire(timeout=limit):
        late=sqlite3.OperationalError("database is locked"); late.sqlite_errorcode=sqlite3.SQLITE_BUSY; raise late
    try:
        c=sqlite3.connect(path,timeout=max(0,limit-(monotonic()-started)))
        try:
            initialize(c,path)
            with c:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield c
        finally:
            c.close()
    finally:
        if write: _turn.release()

@asynccontextmanager
async def lifespan(app):
    import alerts, bank, chat, denials, job_fetch, push, upkeep
    with db(False):
        pass
    chat.sweep()
    checks,banking = asyncio.create_task(alerts.forever()),asyncio.create_task(bank.forever())
    hunting,upkeeping = asyncio.create_task(job_fetch.forever()),asyncio.create_task(upkeep.forever())
    ringing = asyncio.create_task(push.forever())
    yield
    checks.cancel(); banking.cancel(); hunting.cancel(); upkeeping.cancel(); ringing.cancel()
    denials.flush()

app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

HERE = Path(__file__).parent
# The offer calculator is GigCheck's own code, the finance figures are finance/figures.js and finance/plan.js, the drop zone scores are burble/weather.js and what Today says is today.js, how a feature hangs together is chain.js and the balance day by day is history.js, placed inside the one script the page may run.
PAGE = (HERE/"index.html").read_text(encoding="utf-8").replace("/*GIGCHECK*/",(HERE.parent/"gigcheck/core.js").read_text(encoding="utf-8"),1).replace("/*FIGURES*/",(HERE.parent/"finance/figures.js").read_text(encoding="utf-8"),1).replace("/*PLAN*/",(HERE.parent/"finance/plan.js").read_text(encoding="utf-8"),1).replace("/*BURBLE*/",(HERE.parent/"burble/weather.js").read_text(encoding="utf-8"),1).replace("/*TODAY*/",(HERE/"today.js").read_text(encoding="utf-8"),1).replace("/*CHAIN*/",(HERE/"chain.js").read_text(encoding="utf-8"),1).replace("/*HISTORY*/",(HERE/"history.js").read_text(encoding="utf-8"),1)
# Name the page's one script by its hash. Anything injected into the page cannot run.
SCRIPT = base64.b64encode(hashlib.sha256(re.search(r"<script>([\s\S]*?)</script>",PAGE)[1].encode()).digest()).decode()
HEADERS = {
    "Cache-Control":"no-store",
    "Content-Security-Policy":f"default-src 'none'; script-src 'sha256-{SCRIPT}'; style-src 'unsafe-inline'; "
                              "connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer"}

# The most a request may send. Only the owner's imports may be long, and their text may need two characters for each of its own.
MOST,MOST_IMPORT = 2<<20,20<<20
IMPORTS = ("/v1/gig/import","/v1/ledger/import","/v1/job-search/import/part")

def owner_only(header,path):
    """None for the owner, otherwise the answer to give. The route asks again once it has the request."""
    from core import authenticate, stamp
    import denials
    try:
        with db(False) as c: authenticate(c,header,"owner")
    except HTTPException as error:
        denials.record(getattr(error,"actor",None) or "unverified",path,error.status_code,stamp())
        return error.status_code,error.detail
    except sqlite3.OperationalError: return 503,"Database busy. Retry shortly."

class TooLong(Exception): pass
class Guard:
    """Turn away a request that would fill the memory, or that another website sends, before its body is read.
    Both checks come before any sign-in, because a browser lets any page send a request here without seeing the answer.
    A long import is the exception: its sign-in is checked first, so that nobody else can send one."""
    def __init__(self,app): self.app = app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http": return await self.app(scope,receive,send)
        async def no(code,why): await JSONResponse({"detail":why},code,headers={**HEADERS,"Connection":"close"})(scope,receive,send)
        given = {k:v for k,v in scope["headers"]}
        # Browsers add this themselves and a page cannot change it. Programs do not send it.
        if scope["method"] not in ("GET","HEAD") and given.get(b"sec-fetch-site",b"same-origin") not in (b"same-origin",b"none"):
            return await no(403,"Another website may not send this")
        most = MOST_IMPORT if scope["path"] in IMPORTS else MOST
        length = given.get(b"content-length",b"0")
        if not length.isdigit() or len(length)>12 or int(length)>most: return await no(413,"That is too long")
        if most>MOST and (int(length)>MOST or b"transfer-encoding" in given or b"content-length" not in given):
            if refused := await asyncio.to_thread(owner_only,given.get(b"authorization",b"").decode("latin-1"),scope["path"]): return await no(*refused)
        seen,answered = 0,False
        async def counted():
            nonlocal seen
            part = await receive()
            seen += len(part.get("body",b""))
            if seen>most: raise TooLong      # it did not say its length, or said a wrong one
            return part
        async def noted(part):
            nonlocal answered
            if seen>most and not answered: answered = True; await no(413,"That is too long")
            elif seen<=most: answered = True; await send(part)
        try: await self.app(scope,counted,noted)
        except TooLong:
            if not answered: await no(413,"That is too long")      # otherwise the framework caught it and noted() has answered

@app.middleware("http")
async def protect(request,call_next):
    response=await private_access(request,call_next)
    response.headers.update(HEADERS)
    if response.status_code<400: follow.heard(request.url.path,request.headers.get("sec-fetch-site")=="same-origin",IMPORTS)
    return response

async def private_access(request,call_next):
    # Read the raw header. The framework quietly replaces a malformed one with the server address.
    raw=request.headers.getlist("host")
    found=re.fullmatch(r"([a-z0-9.-]+)(:[0-9]{1,5})?",raw[0].lower()) if len(raw)==1 else None
    host=found and found[1]
    private=setting("TS_HOST").lower()
    forwarded=request.headers.get("x-forwarded-proto")
    if host in ("localhost","127.0.0.1"):
        allowed=forwarded is None
    else:
        allowed=(re.fullmatch(r"[a-z0-9-]+[.][a-z0-9-]+[.]ts[.]net",private) and host==private
                 and "https" in (request.url.scheme,forwarded))
    if not allowed:
        return JSONResponse({"detail":"Invalid host or transport"},400)
    if (private or not sections.practice()) and request.url.path.rstrip("/") in ("/state","/event"):
        return JSONResponse({"detail":"Practice disabled"},404)
    return await call_next(request)

app.add_middleware(Guard)      # added last, so it is asked first

@app.exception_handler(sqlite3.OperationalError)
def busy(request,exc):
    if getattr(exc,"sqlite_errorcode",0) & 255 in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
        return JSONResponse({"detail":"Database busy. Retry shortly."},503,headers={"Retry-After":"1"})
    raise exc

@app.exception_handler(RequestValidationError)
def invalid(request,exc):
    # Say what is wrong without repeating the input. Echoing it could crash on malformed text.
    clean = lambda v: v if isinstance(v,int) else str(v).encode("ascii","replace").decode()[:80]
    return JSONResponse({"detail":[dict(loc=[clean(p) for p in e["loc"]],msg=e["msg"].encode("ascii","replace").decode()[:300],type=e["type"]) for e in exc.errors()[:20]]},422)

@app.exception_handler(OverflowError)
@app.exception_handler(UnicodeEncodeError)
def unstorable(request,exc):
    # The write has already rolled back.
    return JSONResponse({"detail":"A value is too large, or its text is malformed"},422)

@app.exception_handler(HTTPException)
def denial(request,exc):
    if exc.status_code in (401,403,409):
        # A failed mutation has already rolled back. Never log input or headers.
        import denials
        from core import stamp
        denials.record(getattr(exc,"actor",None) or "unverified",
                       getattr(request.scope.get("route"),"path","unknown"),exc.status_code,stamp())
    return JSONResponse({"detail":exc.detail},exc.status_code,headers=exc.headers)

def snapshot(c):
    rev,step=c.execute("SELECT revision,step FROM job").fetchone()
    return dict(task="JOB-01",revision=rev,step=step,accepted=int(step==3),
                reminders=c.execute("SELECT count(*) FROM reminders").fetchone()[0],
                attempts=["Codex sample failed","Claude sample passed"][:step],
                tokens=None,spend=0,simulated=True)

# Without practice parts the page is served saying so, so that no made-up words show while its script is still loading (PAGE-01).
BARE = PAGE
for old,new in (("<html lang=en>","<html lang=en data-bare>"),("<span class=tag>Sandbox · Sample data</span>","<span class=tag>Live data</span>"),
    (" No real devices are connected, and agents run on a pretend AI.</p>","</p>"),('<label for="token">Sandbox credential<','<label for="token">Credential<')):
    BARE = BARE.replace(old,new,1)

@app.get("/")
def home():
    return HTMLResponse(PAGE if sections.practice() else BARE)

@app.get("/state")
def state():
    with db(False) as c:
        return snapshot(c)

class Request(BaseModel):
    key:str=Field(min_length=1,max_length=80)
    revision:int
    action:Literal["advance","reset"]

@app.post("/event")
def event(req:Request):
    with db() as c:
        old=c.execute("SELECT rev,action FROM events WHERE key=?",(req.key,)).fetchone()
        s=snapshot(c)
        if old:
            if old!=(req.revision,req.action):
                raise HTTPException(409,"Key reused")
            return s
        if s["revision"]!=req.revision:
            raise HTTPException(409,"Stale revision")
        step=s["step"]
        if req.action=="reset":
            step=0
            c.execute("DELETE FROM reminders")
        elif step==3:
            raise HTTPException(409,"Already accepted")
        else:
            step+=1
            if step==2:
                for _ in range(2):
                    c.execute("INSERT OR IGNORE INTO reminders VALUES('follow-up-01')")
                if c.execute("SELECT COUNT(*) FROM reminders").fetchone()[0]!=1:
                    raise HTTPException(409,"Duplicate reminder")
        c.execute("UPDATE job SET step=?,revision=revision+1",(step,))
        c.execute("INSERT INTO events(key,rev,action) VALUES(?,?,?)",(req.key,req.revision,req.action))
        return snapshot(c)

from core import router
app.include_router(router)
modules = [importlib.import_module(name) for name in MODULES]
import follow      # after core, which it needs
for module in modules:
    if hasattr(module,"router"): app.include_router(module.router)   # worker_api's is inside core's
