"""Jobs that build on each other: which accepted results an attempt was made from, and what follows when one is opened again.

Workers never talk to each other. Atlas writes down the exact result each attempt starts from, and refuses work made from
an older one. Everything is in the database, so a restart loses none of it.
"""
import hashlib
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import core, screen
from core import Rev, add_columns, fail, match, mutate, stringify, task

router = APIRouter(prefix="/v1/tasks")
MOST = 100      # how many jobs one job may build on, directly or not
TREE = "WITH RECURSIVE later(id) AS (SELECT task FROM task_needs WHERE needs=? UNION SELECT n.task FROM task_needs n JOIN later ON n.needs=later.id) SELECT id FROM later"

def tables(c):
    add_columns(c,"tasks",workflow="TEXT")
    c.execute("""CREATE TABLE IF NOT EXISTS task_inputs(task TEXT NOT NULL, number INTEGER NOT NULL, source TEXT NOT NULL,
        source_number INTEGER NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(task,number,source))""")

def name(c,id): return c.execute("SELECT workflow FROM tasks WHERE id=?",(id,)).fetchone()[0]
def setup(c,id,workflow,needs):
    """A job waits only for jobs of its own workflow, so a workflow never hands its results to another one."""
    for n in set(needs or []):
        if name(c,n)!=workflow: fail(409,f"{n} is not part of "+(f"the workflow {workflow}" if workflow else "this job's work. Name its workflow"))
    if workflow and c.execute("WITH RECURSIVE before(id) AS (SELECT value FROM json_each(?) UNION SELECT n.needs FROM task_needs n JOIN before ON n.task=before.id) SELECT count(*) FROM before",(stringify(list(needs or [])),)).fetchone()[0]>MOST:
        fail(409,f"This would build on more than {MOST} jobs. Merge what is done and start a new workflow")
    c.execute("UPDATE tasks SET workflow=? WHERE id=?",(workflow,id))
def latest(c,id):
    """(attempt, digest) of a task's accepted result, or None. The digest covers all that was stored, so nothing can change unseen."""
    row = c.execute("""SELECT a.number,a.provider,a.evidence,a.commit_id,a.command,r.base,r.commit_id,r.diff,r.log,r.exit_code FROM tasks t JOIN attempts a ON a.task=t.id
        LEFT JOIN results r ON r.task=a.task AND r.number=a.number WHERE t.id=? AND t.status='accepted' AND a.outcome='passed' ORDER BY a.number DESC LIMIT 1""",(id,)).fetchone()
    return row and (row[0],hashlib.sha256(stringify([id,*row]).encode("utf-8","surrogatepass")).hexdigest())
def pin(c,id,number):
    """Write down what a new attempt starts from. limits.may_start has already seen that every need is accepted."""
    for n, in c.execute("SELECT needs FROM task_needs WHERE task=?",(id,)).fetchall():
        found = latest(c,n) or fail(409,f"{n} has no accepted result to build on")
        c.execute("INSERT INTO task_inputs VALUES(?,?,?,?,?)",(id,number,n,*found))
def pinned(c,id,number):
    rows = c.execute("SELECT source,source_number,digest FROM task_inputs WHERE task=? AND number=? ORDER BY source",(id,number)).fetchall()
    return [dict(task=s,attempt=n,digest=d,current=latest(c,s)==(n,d)) for s,n,d in rows]
def behind(c,id,number):
    """All that an attempt builds on: its inputs, and what those were made from, each before what was made from it."""
    if not name(c,id): return pinned(c,id,number)      # without a workflow nothing is handed on
    out,seen = [],set()
    def visit(t,n):
        for i in pinned(c,t,n):
            if i["task"] in seen: continue
            seen.add(i["task"]); visit(i["task"],i["attempt"]); out.append(i)
    visit(id,number); return out
def still(c,id,number):
    """Refuse a result that was made from anything but what is accepted now."""
    old = [i["task"] for i in behind(c,id,number) if not i["current"]]
    if old: fail(409,f"This was made from an older result of {', '.join(old)}")
def details(c,id):
    last = c.execute("SELECT max(number) FROM attempts WHERE task=?",(id,)).fetchone()[0]
    return dict(workflow=name(c,id),inputs=pinned(c,id,last) if last else [])
def given(c,id,number):
    """What a worker gets to build on: only the results its own attempt was pinned to, and what those were made from. Apply them in this order."""
    still(c,id,number); out = []
    for i in behind(c,id,number):
        row = c.execute("SELECT base,commit_id,diff FROM results WHERE task=? AND number=?",(i["task"],i["attempt"])).fetchone()
        out.append(dict(task=i["task"],attempt=i["attempt"],digest=i["digest"],made_from=[p["task"] for p in pinned(c,i["task"],i["attempt"])],base=row and row[0],commit=row and row[1],diff=row and row[2]))
    return dict(task=id,attempt=number,workflow=name(c,id),inputs=out,simulated=True)

def take_back(c,id):
    """Open an accepted job again, and all that was built on it. Returns which."""
    from worker_api import interrupt
    again = [id]
    for t,status in [(t,task(c,t)["status"]) for t, in c.execute(TREE,(id,)).fetchall()]:
        if status=="running": interrupt(c,f"{id} was opened again","paused",task=t)      # not its fault, so it costs no try
        if status in ("running","review","accepted"): again.append(t)
        elif status in ("ready","failed"): c.execute("UPDATE tasks SET revision=revision+1 WHERE id=?",(t,))      # so that work begun by hand on the old result is refused
    c.executemany("UPDATE tasks SET revision=revision+1,status='ready',accepted_at=NULL WHERE id=? AND status IN ('review','accepted')",[(t,) for t in again])
    return again
class Reopen(Rev):
    reason:str|None=Field(default=None,min_length=1,max_length=200)
    added:ClassVar=("reason",)
@router.post("/{id}/reopen")
def reopen(id:str,req:Reopen,authorization:str|None=Header(None)):
    """The owner takes back an acceptance. Whatever was built on it has to be made again. Nothing else is touched."""
    if req.reason and screen.secret(req.reason): fail(422,screen.MESSAGE)
    def op(c,actor):
        if match(c,id,req.revision)["status"]!="accepted": fail(409,"Only an accepted task can be opened again")
        again = take_back(c,id); return dict(task(c,id),again=again,reason=req.reason)
    return mutate(authorization,"owner",f"reopen:{id}",req,op)
