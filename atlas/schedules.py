"""Work that comes back at a fixed interval. After a gap only the latest missed time is made up for, once.

A schedule only adds a job. The job then waits for its mode, slot and owner like any other. Nothing adds the jobs by itself yet:
something has to call /v1/schedules/run, and calling it twice changes nothing.

The clock may have been wrong. A time that is still to come counts for nothing here, whoever stored it.
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Header
from pydantic import Field
import core, screen
from core import Request, Rev, fail, mutate
from modes import Load

router = APIRouter(prefix="/v1/schedules")
OPEN = ("ready","running","failed")      # a job that passed and waits for the owner holds nothing up
SLACK = 300      # seconds. A clock set back by less than this does not make a job twice

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS schedules(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, title TEXT NOT NULL, first REAL NOT NULL, every INTEGER NOT NULL,
        grace INTEGER NOT NULL, load TEXT, maintenance INTEGER NOT NULL, backup INTEGER NOT NULL, enabled INTEGER NOT NULL, handled REAL, since REAL NOT NULL, late REAL, relied REAL)""")      # late: when it became late, or would have, for a time still owed at the last change. relied: the time whose pass that change counted on
    # skipped: the times this job stands in for. After a wrong clock two jobs may be for the same time
    c.execute("CREATE TABLE IF NOT EXISTS schedule_runs(schedule TEXT NOT NULL, due REAL NOT NULL, task TEXT NOT NULL UNIQUE, skipped INTEGER NOT NULL)")

COLS = ("id","revision","title","first","every","grace","load","maintenance","backup","enabled","handled","since","late","relied")
def rows(c): return [dict(zip(COLS,r)) for r in c.execute(f"SELECT {','.join(COLS)} FROM schedules ORDER BY id")]
def latest(s,now):
    """The last time this was due, or None before the first."""
    return s["first"]+(now-s["first"])//s["every"]*s["every"] if now>=s["first"] else None
def after(s,at):
    """The first time after this one."""
    return max(s["first"],s["first"]+((at-s["first"]+.001)//s["every"]+1)*s["every"])
def runs(c,id): return c.execute("SELECT r.due,r.task,t.status,r.skipped FROM schedule_runs r JOIN tasks t ON t.id=r.task WHERE r.schedule=? ORDER BY r.rowid DESC",(id,)).fetchall()

def settled(c,s,now):
    """The schedule without what a wrong clock left behind, with what waits and what is owed.

    Jobs are added in the order of their times. One for a later time than a job added after it came from a clock that was ahead.
    """
    ahead = now+SLACK; low,real,seen,upcoming = ahead,[],runs(c,s["id"]),after(s,ahead)
    for r in seen:
        if r[0]<=low: real.append(r); low = r[0]
    good = next((r[0] for r in real if r[2] in ("review","accepted")),None); due = latest(s,now); since,handled = s["since"],s["handled"]
    marks = [x for x in (handled,real[0][0] if real else None) if x is not None and s["first"]<=x<=ahead]
    handled = max(marks,default=None if handled is None else since-s["every"] if since<=upcoming else None if due is None else due-s["every"])
    if since>upcoming: since = s["first"] if good is None else after(s,good)      # not known, so better late than silent
    back = s["relied"] is not None and (good is None or good<s["relied"])
    if back: since = min(since,s["relied"])      # that pass was taken back, so its time is owed again
    unpaid = good is None or good<since; owed = since if unpaid else after(s,good); late = s["late"] if unpaid else None
    return dict(s,back=back,seen=seen,real=real,good=good,since=since,handled=handled,owed=owed,late=late,by=owed+s["grace"] if late is None else min(late,owed+s["grace"]),
        waiting=due if s["enabled"] and due is not None and (handled is None or due>handled) else None,missed=sum(r[3] for r in real))

def add(c,s,due):
    """One job for this time. The name says which time it is for."""
    name = id = f"{s['id']}.{datetime.fromtimestamp(due,timezone.utc):%Y%m%d-%H%M%S}"; n = 1
    while c.execute("SELECT 1 FROM tasks WHERE id=?",(id,)).fetchone(): n += 1; id = f"{name}.{n}"
    core.add_task(c,"owner",core.NewTask(request_id="schedule",id=id,title=s["title"],load=s["load"],maintenance=bool(s["maintenance"]) or None,priority=1 if s["backup"] else None))
    skipped = max(0,round((due-(s["first"]-s["every"] if s["handled"] is None else s["handled"]))/s["every"])-1)
    c.execute("INSERT INTO schedule_runs VALUES(?,?,?,?)",(s["id"],due,id,skipped))
    c.execute("UPDATE schedules SET handled=?,since=? WHERE id=?",(due,s["since"],s["id"]))
    return id

def view(c):
    out,now = [],core.now()
    for s in (settled(c,s,now) for s in rows(c)):
        last = next((r for r in s["seen"] if r[2] in OPEN),None) or next(iter(s["real"]),None)
        out.append(dict(id=s["id"],revision=s["revision"],title=s["title"],every=s["every"],grace=s["grace"],load=s["load"],maintenance=bool(s["maintenance"]),backup=bool(s["backup"]),enabled=bool(s["enabled"]),first_epoch=s["first"],
            next_epoch=(s["first"] if latest(s,now) is None else latest(s,now)+s["every"]) if s["enabled"] else None,waiting_since_epoch=s["waiting"],missed=s["missed"],
            last=dict(task=last[1],due_epoch=last[0],status=last[2]) if last else None,passed_epoch=s["good"],overdue=bool(s["enabled"]) and now>s["by"],should_have_passed_by_epoch=s["by"],owed_when_off=not s["enabled"] and s["late"] is not None))
    return out

class Schedule(Rev):
    revision:int=Field(ge=0)
    title:str=Field(min_length=1,max_length=200)
    first:core.When
    every:int=Field(ge=300,le=366*86400)      # seconds
    grace:int=Field(default=3600,ge=0,le=31*86400)      # how long after its time it should have passed
    load:Load|None=None
    maintenance:bool=False
    backup:bool=False
    enabled:bool=True
class Run(Request): pass
@router.post("/run")
def run(req:Run,authorization:str|None=Header(None)):
    """Add the jobs that are due, at most one for each schedule. While any job of it is still open, nothing is put on top of it."""
    def op(c,actor):
        added,held = [],[]
        for s in rows(c):
            s = settled(c,s,core.now())
            if s["waiting"] is None: continue
            if (busy := next((r[1] for r in s["seen"] if r[2] in OPEN),None)): held.append(dict(schedule=s["id"],waits_for=busy)); continue
            added.append(add(c,s,s["waiting"]))
        return dict(added=added,held=held)
    return mutate(authorization,"task","schedules",req,op)
@router.post("/{id}")
def save(id:str,req:Schedule,authorization:str|None=Header(None)):
    """Add a schedule with revision 0, or change one. Times that passed before that are not made up for, but what is late stays late."""
    import re
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,39}",id) or id=="run": fail(422,"Use up to 40 letters, digits, dashes or underscores")
    if not (title := screen.tidy(req.title)): fail(422,"Say what should be done")
    if screen.secret(req.title) or screen.secret(title): fail(422,screen.MESSAGE)
    def op(c,actor):
        old = next((s for s in rows(c) if s["id"]==id),None)
        if (old["revision"] if old else 0)!=req.revision: fail(409,"This schedule changed. Refresh first")
        now = core.now(); old = old and settled(c,old,now)
        first = req.first.timestamp(); moved = not old or (old["first"],old["every"])!=(first,req.every) or req.enabled and not old["enabled"]
        past = latest(dict(first=first,every=req.every),now) if moved else old["handled"]
        # A time that was owed already stays owed, however the times change. Otherwise it answers from the next new time on.
        if old and (old["owed"]<=now if old["enabled"] else old["late"] is not None or old["back"]): since,late = old["owed"],old["by"] if now>old["by"] or not (old["enabled"] and req.enabled) else None
        else: since,late = (first if past is None else past+req.every) if moved else old["since"],None
        relied = old and (old["relied"] if old["good"] is None else old["good"])
        c.execute(f"INSERT INTO schedules({','.join(COLS)}) VALUES({','.join('?'*len(COLS))}) ON CONFLICT(id) DO UPDATE SET {','.join(f'{k}=excluded.{k}' for k in COLS[1:])}",(id,req.revision+1,title,first,req.every,req.grace,req.load,req.maintenance,req.backup,req.enabled,past,since,late,relied))
        return next(s for s in view(c) if s["id"]==id)
    return mutate(authorization,"owner",f"schedule:{id}",req,op)
