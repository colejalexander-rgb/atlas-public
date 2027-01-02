"""Burble's load boards shown inside Atlas (BURBLE-06). Burble's owner has given permission. Off until the owner switches it on.

Atlas reads the data that Burble's public board page loads for itself and draws the board itself. It is not a documented
interface, so anything unexpected is said on the card and never shown as an empty board. A board is read only when a page
showing it asks, at most once a minute, one request at a time. What was read is held in memory only. Names of people go
after a minute, and nothing of a board is stored or logged.
"""
import base64, json, logging, re, threading
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import httpx
from fastapi import APIRouter, Header
from pydantic import Field
from typing import Annotated
import core, outside
from core import Request, authenticate, fail, mutate, store
from settings import database

router = APIRouter(prefix="/v1/burble/loads")
BOARD,DATA = "https://dzm.burblesoft.com","https://us-displays.burblesoft.com"      # Atlas contacts no other host
CLIENT = "board-reader/1.0"
LARGEST,LONGEST,HOPS = 1<<20,20,5      # bytes of one answer, seconds for one reading, addresses of one page
EVERY,AFTER = 60,(120,300,600)         # seconds between readings of a board, and after one, two, and more failures
NAMES,KEPT = 60,1800                   # seconds that names are held, and that a reading is still shown
TRANSPORT = None                       # tests put a pretend Burble here
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)

_one = threading.Lock()                # one request to Burble at a time
_guard = threading.Lock()              # for what follows
_boards,_refused = {},[False]

class Board:
    def __init__(self): self.cookies,self.config,self.loads,self.at,self.state,self.tried,self.due,self.fails = None,None,None,0,"waiting",0,0,0

class Failed(Exception): state = "failed"
class Refused(Failed): state = "refused"
class NoBoard(Failed): state = "none"
class Unreadable(Failed): state = "unreadable"

# ─── The switch ──────────────────────────────────────────────────────────────
def file(): return Path(database()).with_name("burble-loads.on")      # there means on, so a restored Atlas starts off
def on(): return file().exists()
def forget():
    with _guard: _boards.clear(); _refused[0] = False

# ─── Asking Burble ───────────────────────────────────────────────────────────
def allowed(url):
    """Only the two hosts, by the same scheme. Burble writes the usual port into one of its own redirects."""
    u = urlsplit(url); place = (u.scheme,u.netloc.removesuffix(":443") if u.scheme=="https" else u.netloc)
    return place in (urlsplit(BOARD)[:2],urlsplit(DATA)[:2])
async def send(http,method,url,**more):
    """The bytes of one answer. A redirect is followed only to one of the two hosts."""
    for _ in range(HOPS):
        if not allowed(url): raise Unreadable("it sent Atlas to another address")
        async with http.stream(method,url,**more) as r:
            if r.status_code in (403,429): raise Refused("it refused")
            if r.is_redirect:
                url = urljoin(url,r.headers.get("location",""))
                if r.status_code not in (307,308): method,more = "GET",{}
                continue
            if r.status_code!=200: raise Failed(f"status {r.status_code}")
            if r.headers.get("content-encoding","identity")!="identity": raise Unreadable("its answer is packed")
            got = bytearray()
            async for part in r.aiter_raw():
                got += part
                if len(got)>LARGEST: raise Unreadable("its answer is too large")
            return bytes(got)
    raise Unreadable("it sent Atlas round in circles")

def number(v):
    if isinstance(v,str) and re.fullmatch(r"-?[0-9]{1,12}(\.[0-9]{1,6})?",v.strip()): v = float(v)
    return int(v) if type(v) in (int,float) and -10**12<v<10**12 else None
def text(v,most=60): return " ".join("".join(x if x.isprintable() else " " for x in v).split())[:most] if isinstance(v,str) else ""
def yes(config,key): return str(config.get(key))=="1"

def page_config(page,dz):
    """The board's own settings, from its page. A page that is not a board of this drop zone is no public board."""
    s = page.decode("utf-8","replace")
    if not re.search(rf"\bdz_id\s*:\s*{dz}\b",s): raise NoBoard("no board on the page")
    m = re.search(r'\bconfig\s*:\s*"([A-Za-z0-9+/=]+)"',s)
    try: config = json.loads(base64.b64decode(m[1]))
    except (TypeError,ValueError): raise Unreadable("the board's settings cannot be read")
    if not isinstance(config,dict): raise Unreadable("the board's settings cannot be read")
    return {k:config.get(k) for k in ("jm_max_columns","jm_display_building_time","dzm_jm_condense_teams")}

def people(groups,config):
    """[name, jump] as the board lists them. Where the board shows a team by its name only, so does Atlas."""
    out,teams = [],set()
    for group in groups:
        for p in group:
            name,jump = text(p.get("name"),40),text(p.get("jump"),20)
            team = text(str(p.get("team_name") or p.get("group_number") or ""),40)
            if yes(config,"dzm_jm_condense_teams") and str(p.get("team_id") or "0")!="0" and len(team)>1:
                if team in teams: continue
                teams.add(team); name,jump = team,""
            if name: out.append([name,jump])
    return out[:80]

def read_loads(answer,config):
    """The loads of one answer, in the board's order. NoBoard when Burble says no, Unreadable when it has another shape."""
    try: d = json.loads(answer)
    except (ValueError,RecursionError): raise Unreadable("the answer is not data")
    if isinstance(d,dict) and d.get("success") is False: raise NoBoard("Burble gave no board")
    try:
        if d["success"] is not True or not isinstance(d["loads"],list): raise Unreadable("no list of loads")
        out = []
        for load in d["loads"][:30]:
            if not load: continue
            if not load.get("id"): continue      # an empty column
            name,status = text(load["name"]),text(load["status"],30)
            if not name or not status: raise Unreadable("a load without a name or a status")
            minutes = number(load.get("time_left"))
            if not load.get("expected_take_off") or status in ("Departed","Back at Gate") or status=="Building" and str(config.get("jm_display_building_time"))=="0": minutes = None
            full,taken,held = number(load.get("max_slots")),number((load.get("slots") or {}).get("public_slots")),number(load.get("reserve_slots"))
            out.append(dict(name=name,status=status,minutes=minutes,open=None if None in (full,taken,held) else full-taken-held,people=people(load.get("groups") or [],config)))
    except (LookupError,TypeError,AttributeError): raise Unreadable("a load in another shape")
    return out

async def ask(dz,b):
    """One reading: the loads, with a session made first when there is none or Burble has forgotten it."""
    async with httpx.AsyncClient(headers={"User-Agent":CLIENT,"Accept-Encoding":"identity"},trust_env=False,follow_redirects=False,timeout=LONGEST,transport=TRANSPORT) as http:
        for again in (False,True):
            made = b.cookies is None
            if made:
                b.config = page_config(await send(http,"GET",f"{BOARD}/jmp?dz_id={dz}"),dz); b.cookies = httpx.Cookies(http.cookies)
            else: http.cookies = b.cookies
            columns = number(b.config.get("jm_max_columns")) or 6
            form = dict(action="getLoads",dz_id=str(dz),columns=str(min(max(columns,1),20)),aircraft="0",display_tandem="1",display_student="1",display_sport="1")
            try:
                loads = read_loads(await send(http,"POST",f"{DATA}/ajax_dzm2_frontend_jumpermanifestpublic",data=form),b.config)
                b.cookies = httpx.Cookies(http.cookies)
                return loads
            except NoBoard:
                b.cookies = None
                if made or again: raise
                http.cookies = httpx.Cookies()

# ─── What is held ────────────────────────────────────────────────────────────
def unname(b,at):
    with _guard:
        if b.at==at and b.loads:
            for load in b.loads: load["people"] = []

def read(dz):
    """The card of one board, read now when it is due and Burble has not refused."""
    with _guard: b = _boards.setdefault(dz,Board())
    if not _refused[0] and core.now()>=b.due and _one.acquire(timeout=LONGEST+5):
        try:
            now = core.now()
            if not _refused[0] and now>=b.due: fetch(dz,b,now)      # another page may have read it while this one waited
        finally: _one.release()
    return card(b)
def fetch(dz,b,now):
    b.tried,b.due = now,now+EVERY
    try: loads = outside.wait(ask(dz,b),LONGEST)
    except (TimeoutError,httpx.HTTPError,OSError,Failed) as error:
        b.state = getattr(error,"state","failed"); b.fails += 1; b.due = now+AFTER[min(b.fails,len(AFTER))-1]
        if b.state=="refused": _refused[0] = True
        if b.state!="failed": b.cookies = None
        if b.state in ("none","unreadable"): b.loads = None
    else:
        with _guard: b.loads,b.at,b.state,b.fails = loads,now,"ok",0
        timer = threading.Timer(NAMES,unname,(b,now)); timer.daemon = True; timer.start()

def card(b):
    """state, age of the reading in seconds, its loads while it is worth showing, and the seconds until Atlas may read again."""
    now = core.now()
    if b.loads is not None and now-b.at>=NAMES: unname(b,b.at)
    if b.loads is not None and now-b.at>=KEPT: b.loads = None
    with _guard:
        loads = None if b.loads is None else [dict(load,people=list(load["people"])) for load in b.loads]
    return dict(state="refused" if _refused[0] else b.state,age=None if loads is None else max(0,int(now-b.at)),loads=loads,wait=max(0,int(b.due-now+.999)))

# ─── Routes ──────────────────────────────────────────────────────────────────
class Switch(Request): on:bool
class Wanted(Request): dz:Annotated[int,Field(strict=True,ge=1,le=2**53-1)]

@router.post("/switch")
def switch(req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        if req.on: file().touch()
        else: file().unlink(missing_ok=True); forget()
        return dict(on=req.on)
    return mutate(authorization,"owner","burble:loads",req,op)
@router.post("/again")
def resume(req:Request,authorization:str|None=Header(None)):
    """The owner's press after a refusal. The minute between readings still holds."""
    with store(False) as c: authenticate(c,authorization,"owner")
    with _guard:
        _refused[0] = False
        for b in _boards.values():
            b.due,b.fails = b.tried+EVERY,0
            if b.state=="refused": b.state = "waiting"
    return dict(on=on())
# The number is sent in the body, so that it stands in no log of addresses.
@router.post("")
def board(req:Wanted,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        kept = [b["dzId"] for b in json.loads(c.execute("SELECT data FROM burble_settings").fetchone()[0])["boards"]]
    if not on(): fail(409,"Boards inside Atlas are switched off")
    if req.dz not in kept: fail(404,"That drop zone is not one of your boards")
    return read(req.dz)      # the database is free while Burble answers
