"""What may start while the computer is wanted for something else, and what running heavy work is asked to do.

Atlas asks, and never ends a program for this: a heavy worker that can stop early saves how far it came, frees what it
holds and says so. Until it has, the page says that work is still draining. A worker that cannot is shown as that.
"""
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import controls, core, presence, screen
from core import Request, Rev, Strict, add_columns, fail, mutate

router = APIRouter(prefix="/v1/modes")
Mode = Literal["normal","gaming","idle","maintenance"]
Load = Literal["light","heavy","gpu"]
# How much each adapter uses, decided here and never by the worker. One that is missing here does not start.
LOADS = {"job-followup":"light","job-search":"light","isolated":"heavy","claude":"heavy","codex":"heavy"}
ORDER = ("light","heavy","gpu")
STATE = 16_384      # characters of a saved state

def tables(c):
    add_columns(c,"tasks",load="TEXT",maintenance="INTEGER")
    c.execute("CREATE TABLE IF NOT EXISTS mode(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, mode TEXT NOT NULL, since REAL)")
    c.execute("INSERT OR IGNORE INTO mode VALUES(1,1,'normal',NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS lease_notes(lease TEXT PRIMARY KEY, can_yield INTEGER, asked REAL)"); add_columns(c,"lease_notes",cut="REAL")
    c.execute("CREATE TABLE IF NOT EXISTS checkpoints(task TEXT PRIMARY KEY, number INTEGER NOT NULL, step INTEGER NOT NULL, state TEXT NOT NULL, at REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS releases(lease TEXT PRIMARY KEY, task TEXT NOT NULL, actor TEXT NOT NULL, state TEXT NOT NULL, at REAL NOT NULL)")

def now_on(c): return dict(zip(("revision","mode","since_epoch"),c.execute("SELECT revision,mode,since FROM mode WHERE id=1").fetchone()))
def gaming(c): return now_on(c)["mode"]=="gaming"
def setup(c,actor,id,load,maintenance):
    if maintenance and actor!="owner": fail(403,"Only the owner adds maintenance")
    c.execute("UPDATE tasks SET load=?,maintenance=? WHERE id=?",(load,maintenance or None,id))
def told(c,id): return c.execute("SELECT load,maintenance,agent FROM tasks WHERE id=?",(id,)).fetchone()
def load(c,id,adapter=None):
    """The heavier of what the job says and what its adapter is known to use. None is not known."""
    said,_,agent = told(c,id); known = LOADS.get(adapter) if adapter else "heavy" if agent else said
    return None if known is None else max((known,said or "light"),key=ORDER.index)

def lately(c,since=0):
    """Whether a heavy job, a check or an opinion started in the last minute, and not before since."""
    now = core.now(); span = (max(min(since,now),now-presence.STEP+.001),now)
    return any(load(c,t,a)!="light" for t,a in c.execute("SELECT task,adapter FROM worker_leases WHERE started BETWEEN ? AND ?",span).fetchall()) or bool(c.execute("SELECT 1 FROM task_checks WHERE began BETWEEN ? AND ?",span).fetchone())
def pace(c):
    """In Idle heavy jobs start one after the other, so that the load on the computer grows slowly."""
    now = now_on(c)
    return "Heavy jobs start one a minute in Idle" if now["mode"]=="idle" and lately(c,now["since_epoch"]) else None
def waiting(c,id,weight):
    """Why a job of this weight may not start in the mode that is on, and who can end that. Or None."""
    mode,upkeep = now_on(c)["mode"],told(c,id)[1]
    if mode=="maintenance" and not upkeep: return "Only maintenance starts now","owner"
    if upkeep and mode!="maintenance": return "This is maintenance. It waits until Maintenance is on","owner"
    if weight in ("heavy","gpu"):
        if gaming(c): return "Heavy jobs wait while Gaming is on","owner"
        if (found := presence.holding(c)): return found
        if (why := pace(c)): return why,"time"
    if weight=="gpu":
        if (row := held_memory(c)): return f"The graphics memory of {row[0]['task']} is not confirmed free","owner"
        if any(l["load"]=="gpu" for l in running(c)): return "Another job uses the graphics card","other"
def waits(c,id,weight): return (waiting(c,id,weight) or (None,))[0]
def may_start(c,id,adapter):
    weight = load(c,id,adapter)
    if weight is None: fail(409,"This kind of work is not classified yet, so it is held")
    if weight!="light" and controls.heavy(c)["paused"]: fail(409,"Heavy jobs are paused by the owner")
    if (why := waits(c,id,weight)): fail(409,why)
def details(c,id):
    said,upkeep,_ = told(c,id); status, = c.execute("SELECT status FROM tasks WHERE id=?",(id,)).fetchone()
    why,who = (waiting(c,id,load(c,id)) if status in ("ready","failed") else None) or (None,None)
    return dict(load=said,maintenance=bool(upkeep),waits=why,waits_who=who)

def running(c):
    import pool
    return pool.view(c)["leases"]
def claimed(c,lease,can_yield):
    import pool
    c.execute("INSERT INTO lease_notes(lease,can_yield) VALUES(?,?)",(lease,can_yield)); id, = c.execute("SELECT task FROM worker_leases WHERE id=?",(lease,)).fetchone()
    leases = running(c); presence.claimed(c,any(l["heavy"] and l["task"]==id for l in leases),sum(l["heavy"] for l in leases),pool.settings(c)["heavy"])
def ask(c,lease,id,adapter):
    """Whether this worker should come to a stop. Once asked, it may stop even if the mode changes back meanwhile."""
    if not (gaming(c) or presence.game(c)) or load(c,id,adapter)=="light": return False
    c.execute("INSERT INTO lease_notes(lease,asked) VALUES(?,?) ON CONFLICT(lease) DO UPDATE SET asked=excluded.asked WHERE asked IS NULL",(lease,core.now()))
    return True
def asked(c,lease): return bool(c.execute("SELECT 1 FROM lease_notes WHERE lease=? AND asked IS NOT NULL",(lease,)).fetchone())

def cut(c,row):
    """Atlas ended this lease, not its worker. The program may run on until the worker hears of it, at the latest when its lease would have ended."""
    if row[5]>core.now(): c.execute("INSERT INTO lease_notes(lease,cut) VALUES(?,?) ON CONFLICT(lease) DO UPDATE SET cut=excluded.cut",(row[0],row[5]))
def ending(c):
    """Heavy jobs that Atlas ended but whose programs may still run."""
    rows = c.execute("SELECT l.task,l.actor,l.adapter,n.cut FROM lease_notes n JOIN worker_leases l ON l.id=n.lease WHERE n.cut>? ORDER BY n.cut",(core.now(),)).fetchall()
    return [dict(task=t,worker=w,until_epoch=at) for t,w,a,at in rows if load(c,t,a)!="light"]
def checking(c):
    """Checks and opinions that run now. They use a provider like any heavy job, but hold no lease."""
    return [dict(task=t,agent=a) for t,a in c.execute("SELECT task,agent FROM task_checks WHERE ended IS NULL AND expires>? ORDER BY began",(core.now(),))]

def forget(c,id): c.execute("DELETE FROM checkpoints WHERE task=?",(id,))
def save(c,id,number,step,state):
    if (last := saved(c,id,number)) and step<=last["step"]: fail(409,f"Step {last['step']} is already saved")
    c.execute("INSERT OR REPLACE INTO checkpoints VALUES(?,?,?,?,?)",(id,number,step,state,core.now()))
def saved(c,id,number):
    """How far a job came, for its attempt with this number. Work on other inputs than it has now does not count."""
    import workflow
    row = c.execute("SELECT number,step,state,at FROM checkpoints WHERE task=?",(id,)).fetchone()
    same = lambda n: [(i["task"],i["attempt"],i["digest"]) for i in workflow.behind(c,id,n)]
    return dict(attempt=row[0],step=row[1],state=row[2],at_epoch=row[3]) if row and same(row[0])==same(number) else None
def ended(c,row,outcome,released):
    """Called when any lease ends. What it held counts as free only when its own worker says so."""
    if outcome in ("passed","failed"): forget(c,row[1])
    weight = load(c,row[1],row[3])
    if released!="yes" and (weight=="gpu" or outcome=="yielded"):
        c.execute("INSERT OR REPLACE INTO releases VALUES(?,?,?,?,?)",(row[0],row[1],row[2],released or "unknown",core.now()))
def held_memory(c): return [dict(zip(("lease_id","task","worker","state","at_epoch"),r)) for r in c.execute("SELECT lease,task,actor,state,at FROM releases WHERE state<>'free' ORDER BY at")]
def free(c,lease,actor):
    row = c.execute("SELECT actor,state FROM releases WHERE lease=?",(lease,)).fetchone()
    if not row or (actor!="owner" and row[0]!=actor): fail(404,"Nothing is held under this lease")
    c.execute("UPDATE releases SET state='free',at=? WHERE lease=?",(core.now(),lease))
    return dict(lease_id=lease,state="free")

def view(c):
    """What is held back and why, what is still coming to a stop, and what is not known to be free."""
    mode,on = now_on(c),gaming(c) or presence.game(c); why = {}
    paused = controls.heavy(c)["paused"]
    for id, in c.execute("SELECT id FROM tasks WHERE status IN ('ready','failed') ORDER BY rowid").fetchall():
        weight = load(c,id); reason = waits(c,id,weight) or ("Heavy jobs are paused by the owner" if paused and weight in ("heavy","gpu") else None)
        # Nobody said how heavy it is, so that depends on the worker that takes it.
        if not reason and not weight and (paused or waits(c,id,"heavy")): reason = "Not classified, so only a light worker may start it now"
        if reason: why.setdefault(reason,[]).append(id)
    stopping = []
    for l in running(c) if on else ():
        if l["load"]=="light": continue
        can,at = c.execute("SELECT can_yield,asked FROM worker_leases w LEFT JOIN lease_notes n ON n.lease=w.id WHERE w.task=? AND w.status='active'",(l["task"],)).fetchone()
        last = saved(c,l["task"],l["attempt"]); limit, = c.execute("SELECT max_seconds FROM tasks WHERE id=?",(l["task"],)).fetchone()
        import limits
        stopping.append(dict(task=l["task"],worker=l["worker"],can_yield=None if can is None else bool(can),asked_epoch=at,saved_step=last and last["step"],ends_by_epoch=l["started_epoch"]+(limit or limits.MAX_SECONDS)))
    unfreed = [{k:v for k,v in r.items()} for r in held_memory(c)]
    late,checks = ending(c),checking(c)
    return dict(mode,gaming=on,ending=late,checking=checks,held=[dict(why=w,tasks=t) for w,t in why.items()],draining=stopping,not_free=unfreed,quiet=on and not (stopping or unfreed or late or checks),simulated=True)

class Switch(Rev):
    mode:Mode
@router.post("")
def switch(req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        if now_on(c)["revision"]!=req.revision: fail(409,"The mode changed. Refresh first")
        c.execute("UPDATE mode SET revision=revision+1,mode=?,since=? WHERE id=1",(req.mode,core.now()))
        return now_on(c)
    return mutate(authorization,"owner","mode",req,op)
@router.post("/free/{lease}")
def confirm(lease:str,req:Request,authorization:str|None=Header(None)):
    """The owner looked, and nothing holds the memory any more."""
    return mutate(authorization,"owner",f"free:{lease}",req,lambda c,actor:free(c,lease,actor))
