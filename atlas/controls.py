"""The owner's stop switch, and approvals that work once, for one identity, for a short time."""
import uuid
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, Rev, authenticate, device, fail, mutate, note, stamp, store

router = APIRouter(prefix="/v1")
WAITING = 15*60   # seconds an unanswered request stays open
OPEN_PER_ACTOR = 5
STOPPED = "Work is stopped by the owner"

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS controls(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, stopped INTEGER NOT NULL, at TEXT)")
    c.execute("INSERT OR IGNORE INTO controls VALUES(1,1,0,NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS heavy_jobs(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, paused INTEGER NOT NULL)")
    c.execute("INSERT OR IGNORE INTO heavy_jobs VALUES(1,1,0)")
    c.execute("""CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL,
        target TEXT NOT NULL, revision INTEGER NOT NULL, status TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL)""")

def controls(c):
    revision,stopped,at = c.execute("SELECT revision,stopped,at FROM controls WHERE id=1").fetchone()
    return dict(revision=revision,stopped=bool(stopped),at=at,heavy=heavy(c))
def stopped(c): return controls(c)["stopped"]
def heavy(c):
    """Whether new heavy jobs are held back, so the computer stays free."""
    revision,paused = c.execute("SELECT revision,paused FROM heavy_jobs WHERE id=1").fetchone()
    return dict(revision=revision,paused=bool(paused))
def cancel(c): c.execute("UPDATE approvals SET status='cancelled' WHERE status IN ('waiting','approved')")

@router.post("/controls/stop")
def stop(req:Request,authorization:str|None=Header(None)):
    # No revision needed. Stopping must work from any page, however old, and twice.
    def op(c,actor):
        from worker_api import interrupt,reclaim
        import reviews
        import power
        reclaim(c)      # a run that had already died keeps its own reason, and counts as the failure it was
        interrupt(c,reviews.STOP_REASON)
        power.end(c,"stopped")
        cancel(c)
        c.execute("UPDATE controls SET revision=revision+1,stopped=1,at=? WHERE id=1",(stamp(),))
        return controls(c)
    return mutate(authorization,"owner","stop",req,op)
@router.post("/controls/resume")
def resume(req:Rev,authorization:str|None=Header(None)):
    def op(c,actor):
        if controls(c)["revision"]!=req.revision: fail(409,"The stop switch changed. Refresh first")
        c.execute("UPDATE controls SET revision=revision+1,stopped=0,at=? WHERE id=1",(stamp(),))
        return controls(c)
    return mutate(authorization,"owner","resume",req,op)

class Heavy(Rev):
    paused:bool
@router.post("/controls/heavy")
def hold(req:Heavy,authorization:str|None=Header(None)):
    def op(c,actor):
        if heavy(c)["revision"]!=req.revision: fail(409,"The pause switch changed. Refresh first")
        c.execute("UPDATE heavy_jobs SET revision=revision+1,paused=? WHERE id=1",(req.paused,))
        return heavy(c)
    return mutate(authorization,"owner","heavy",req,op)

class Ask(Rev):
    action:Literal["restart"]
class Approve(Request):
    minutes:int=Field(default=10,ge=1,le=60)
FIELDS = ("id","actor","action","target","revision","status","expires_epoch")
def show(row):
    a = dict(zip(FIELDS,row))
    if a["status"] in ("waiting","approved") and core.now()>a["expires_epoch"]: a["status"] = "expired"
    return a
def find(c,id):
    row = c.execute("SELECT id,actor,action,target,revision,status,expires FROM approvals WHERE id=?",(id,)).fetchone()
    return show(row) if row else None
def listing(c,actor):
    return [show(r) for r in c.execute("""SELECT id,actor,action,target,revision,status,expires FROM approvals
        WHERE :who='owner' OR actor=:who ORDER BY created DESC, rowid DESC LIMIT 20""",dict(who=actor))]
def request(c,actor,action,target,revision):
    if actor=="owner": fail(409,"The owner needs no approval")
    if sum(a["status"] in ("waiting","approved") for a in listing(c,actor))>=OPEN_PER_ACTOR: fail(409,"Too many open requests")
    id = uuid.uuid4().hex
    c.execute("INSERT INTO approvals VALUES(?,?,?,?,?,'waiting',?,?)",(id,actor,action,target,revision,core.now(),core.now()+WAITING))
    return find(c,id)
def use(c,actor,id,action,target,revision):
    """Spend an approval inside the caller's transaction. Every mismatch refuses, and it can be spent once."""
    a = find(c,id)
    if not a or a["actor"]!=actor or (a["action"],a["target"],a["revision"])!=(action,target,revision):
        fail(409,"This approval does not cover this request")
    if a["status"]!="approved":
        fail(409,{"used":"This approval was already used","expired":"This approval has expired","waiting":"The owner has not approved this yet"}.get(a["status"],"This approval was cancelled"))
    c.execute("UPDATE approvals SET status='used' WHERE id=?",(id,))

@router.post("/approvals")
def ask(req:Ask,authorization:str|None=Header(None)):
    def op(c,actor):
        if device(c)["revision"]!=req.revision: fail(409,"Stale device state")
        return request(c,actor,req.action,"desktop",req.revision)
    return mutate(authorization,"home","ask",req,op)
def decide(id,req,authorization,status,seconds):
    def op(c,actor):
        a = find(c,id)
        if not a: fail(404,"Unknown approval")
        if a["status"]!="waiting": fail(409,"This request is already "+a["status"])
        c.execute("UPDATE approvals SET status=?,expires=? WHERE id=?",(status,core.now()+seconds,id))
        return find(c,id)
    return mutate(authorization,"owner",f"{status}:{id}",req,op)
@router.post("/approvals/{id}/approve")
def approve(id:str,req:Approve,authorization:str|None=Header(None)):
    return decide(id,req,authorization,"approved",req.minutes*60)
@router.post("/approvals/{id}/deny")
def deny(id:str,req:Request,authorization:str|None=Header(None)):
    return decide(id,req,authorization,"denied",0)
@router.get("/approvals")
def approvals(authorization:str|None=Header(None)):
    with store(False) as c: return listing(c,authenticate(c,authorization,"read"))
