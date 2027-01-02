"""Atlas on the newest main. UPDATE-01.

install/updater.py runs beside Atlas on the computer, says here how things stand and asks whether it may update. Atlas only
answers "you may" or "please". It names no version that the updater did not name first, and the updater decides from
GitHub's answers alone what it installs. So nobody who gets into Atlas can choose what runs on the computer.
"""
import json
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import controls, core, modes, presence, screen
from core import Request, Rev, Strict, acting, authenticate, fail, mutate, note, store

router = APIRouter(prefix="/v1/updates")
QUIET = 5*60         # seconds without anyone using a page before Atlas counts as unused. A page that only watches does not count
SENDING = 2*60       # an import sends its parts one after the other
ASKED = 3600         # how long a press counts
SILENT = 10*60       # the updater asks every minute
LONG = 45*60         # but says nothing while it makes a backup, builds and tries, which may take this long
Commit = Annotated[str,Field(pattern="^[0-9a-f]{40}$")]
Hold = Literal["data","settings","programs"]
Outcome = Literal["updated","went-back","failed","stuck"]
WORDS = {"went-back":"Atlas could not start its newest version, so it went back to the one before","stuck":"An update of Atlas was cut short and needs a person"}
QUIET_UPDATER = "The updater has gone quiet, so Atlas stays on the version it has"
AGAIN = "The update you asked for is not installed yet. It needs one more yes from you, under Development"
_started = core.now()       # when this Atlas started. A page that was open before it needs time to be heard again
_page = _sent = None        # when a page, and when an import by a program, was last heard

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS updates(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, auto INTEGER NOT NULL,
        asked REAL, pull TEXT, heard REAL, report TEXT)""")
    c.execute("INSERT OR IGNORE INTO updates(id,revision,auto) VALUES(1,1,0)")

# What is answered without a sign-in. Every other route under /v1/ answers well only to one that signed in.
OPEN = ("/v1/health","/v1/passkeys/ready","/v1/passkeys/sign-in/start","/v1/chat/callback")
def heard(path,page,imports):
    """Called for each answered request. Browsers say themselves that a request comes from Atlas's own page. Programs do not."""
    global _page,_sent
    if page and path.startswith("/v1/") and path.rstrip("/") not in OPEN: _page = core.now()
    if path in imports: _sent = core.now()
def lately(at,span): return at is not None and 0<=core.now()-at<span

def working(c):
    """What runs now and would be cut off."""
    import auctions, bank, job_fetch
    out = []
    if c.execute("SELECT 1 FROM worker_leases WHERE status='active' AND expires>?",(core.now(),)).fetchone() or modes.checking(c) or modes.ending(c) or any(c.execute(f"SELECT 1 FROM {t} WHERE state='asking' AND expires>?",(core.now(),)).fetchone() for t in ("advisor_questions","owner_runs","draft_runs")): out.append("agent")
    if c.execute("SELECT 1 FROM chat_messages WHERE state='writing'").fetchone(): out.append("chat")
    if bank.status()["running"]: out.append("bank")
    if job_fetch._running: out.append("jobs")
    if auctions._running: out.append("auctions")
    if lately(_sent,SENDING): out.append("import")
    return out
def wanted(c):
    """Why nobody would welcome an update now, though nothing would be cut off."""
    out = []
    if lately(_page,QUIET): out.append("page")
    elif lately(_started,QUIET): out.append("started")
    if modes.gaming(c) or presence.game(c): out.append("game")
    if controls.stopped(c): out.append("stopped")
    return out

def row(c):
    revision,auto,asked,pull,at,report = c.execute("SELECT revision,auto,asked,pull,heard,report FROM updates WHERE id=1").fetchone()
    pull = json.loads(pull) if pull and lately(asked,ASKED) else None
    return dict(revision=revision,auto=bool(auto),pull=pull and dict(pull,asked=asked),heard=at,report=json.loads(report) if report else None)
def listening(r): return lately(r["heard"],LONG if r["report"] and r["report"]["step"]=="preparing" else SILENT)
def installed(c):
    """The commit the updater says is installed, or None when it does not say. A silent one says nothing about now, and
    after a failed build the files are newer than the Atlas that runs."""
    r = row(c)
    return r["report"]["installed"] if r["report"] and listening(r) and r["report"]["trouble"]!="image" else None
def view(c):
    r = row(c)
    return dict(revision=r["revision"],auto=r["auto"],pull=r["pull"],heard_epoch=r["heard"],listening=listening(r),report=r["report"],
        waits=[*working(c),*wanted(c)])

def alerting(c):
    """For the alert code, like services.alerting. Atlas runs without its updater, but stays on its version, so a silent one is told."""
    now = row(c)
    r = now["report"]
    if not r: return []      # there never was one here
    # Every sign-in of the updater revoked: the owner switched it off.
    signins,working_ones = c.execute("SELECT count(*),sum(revoked=0) FROM identities WHERE name GLOB 'updater-*'").fetchone()
    if signins and not working_ones: return []
    bad = r["last"] and WORDS.get(r["last"]["outcome"])
    found = [("update",bad)] if bad else []
    if r.get("again"): found.append(("yes",AGAIN))
    out = [dict(source="updates",key=k,level="problem",text=t) for k,t in found]
    # A few minutes more, so that a newly issued sign-in has made its first report before anything rings.
    if not listening(now): out.append(dict(source="updates",key="contact",level="unknown",grace=5*60,text=QUIET_UPDATER))
    return [("updates","healthy",out,[])]
def over(c,name,key): return {"yes":"The update no longer waits for your yes","contact":"The updater is reporting again"}.get(key,"The problem with the update is settled")
def again(c,before,req,said):
    """When the owner's press was that ended without an update, because the version needs a yes that the press did not give. It
    stays until something else is installed or the updater tried, also when a newer version comes meanwhile."""
    # The press itself and not row(), because a long build can outlast the hour that a press counts.
    asked,pull = c.execute("SELECT asked,pull FROM updates WHERE id=1").fetchone()
    if pull and asked==req.answered and req.checks=="passed" and req.trouble in (None,"github") and not (req.last and req.last.outcome!="failed" and req.last.at.timestamp()>=asked):
        pull = json.loads(pull)
        if set(req.holds)-set(pull["accept"] if pull["commit"]==req.newest else ()):
            c.execute("DELETE FROM alerts WHERE source='updates' AND key='yes'"); return asked      # each such press is told anew
    same = before and all(before[k]==said[k] for k in ("installed","last")) and req.newest!=req.installed
    return before.get("again") if same else None

class Last(Strict):
    outcome:Outcome
    commit:Commit
    why:Literal["backup","build","trial","start","check","cut-short","computer"]|None=None
    at:core.When
    changed:list[Annotated[str,Field(pattern=r"^\w{1,80}$")]]|None=Field(default=None,max_length=50)     # the tables whose data the update changed, or no change
class Report(Strict):
    observed_at:core.When
    installed:Commit
    newest:Commit
    behind:int=Field(ge=0,le=100_000)
    news:list[Annotated[str,Field(max_length=300)]]=Field(max_length=20)
    checks:Literal["passed","running","failed","unknown"]
    holds:list[Hold]=Field(max_length=3)
    step:Literal["idle","preparing","switching"]
    trouble:Literal["github","changed","line","image"]|None=None
    last:Last|None=None
    answered:float|None=None        # the press that is dealt with, by its time
@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    """Every minute, so it is no part of the request ledger. The answer says whether an update may start now."""
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        # Another program's sign-in for readings must not be able to speak for the updater.
        if actor!="owner" and not actor.startswith("updater-"): fail(403,"Only the updater's own sign-in may say this")
        old,at = row(c),req.observed_at.timestamp()
        if at>core.now()+60: fail(422,"This report is from the future. Check the clock")
        said = req.model_dump(mode="json",exclude={"answered"}); said["news"] = [t for t in map(screen.tidy,req.news) if t and not screen.secret(t)]
        if req.last and (not old["report"] or old["report"]["last"]!=said["last"]): note(c,actor,"update:"+req.last.outcome,said["last"])
        said["again"] = again(c,old["report"],req,said)
        c.execute("UPDATE updates SET heard=?,report=? WHERE id=1",(core.now(),json.dumps(said)))
        if req.answered is not None and old["pull"] and old["pull"]["asked"]==req.answered: c.execute("UPDATE updates SET asked=NULL,pull=NULL WHERE id=1"); old["pull"] = None
        busy = working(c)
        return dict(pull=old["pull"],free=not busy,may=old["auto"] and not busy and not wanted(c))

class Switch(Rev):
    auto:bool
class Pull(Request):
    commit:Commit|None=None
    accept:list[Hold]=Field(default=[],max_length=3)
@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); return view(c)
@router.post("/auto")
def switch(req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        if row(c)["revision"]!=req.revision: fail(409,"This setting changed. Refresh first")
        c.execute("UPDATE updates SET revision=revision+1,auto=? WHERE id=1",(req.auto,)); return view(c)
    return mutate(authorization,"owner","updates:auto",req,op)
@router.post("/pull")
def pull(req:Pull,authorization:str|None=Header(None)):
    """The button. Without a commit it takes the newest version that needs no yes. With one, what it accepts counts for that one."""
    def op(c,actor):
        r = row(c)
        if not listening(r): fail(409,"The updater on the computer is not running")
        if req.accept and (not req.commit or req.commit!=r["report"]["newest"]): fail(409,"There is a newer version now. Look again")
        c.execute("UPDATE updates SET asked=?,pull=? WHERE id=1",(core.now(),json.dumps(dict(commit=req.commit,accept=sorted(set(req.accept)))))); return view(c)
    return mutate(authorization,"owner","updates:pull",req,op)
@router.post("/cancel")
def cancel(req:Request,authorization:str|None=Header(None)):
    def op(c,actor): c.execute("UPDATE updates SET asked=NULL,pull=NULL,report=json_remove(report,'$.again') WHERE id=1"); return view(c)
    return mutate(authorization,"owner","updates:cancel",req,op)
