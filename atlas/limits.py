"""What a task waits for, how often and how long it may run, and how it is cancelled."""
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import screen
from core import Rev, add_columns, fail, match, mutate, task

router = APIRouter(prefix="/v1/tasks")
MAX_ATTEMPTS,MAX_SECONDS = 5,600   # used when a task sets none, including tasks from older versions

def tables(c):
    add_columns(c,"tasks",max_attempts="INTEGER",max_seconds="INTEGER")
    c.execute("CREATE TABLE IF NOT EXISTS task_needs(task TEXT NOT NULL, needs TEXT NOT NULL, PRIMARY KEY(task,needs))")

def details(c,id):
    attempts,seconds = c.execute("SELECT max_attempts,max_seconds FROM tasks WHERE id=?",(id,)).fetchone()
    needs = c.execute("SELECT needs,status FROM task_needs JOIN tasks ON tasks.id=needs WHERE task=? ORDER BY needs",(id,)).fetchall()
    return dict(needs=[n for n,_ in needs],blocked_by=[n for n,s in needs if s!="accepted"],
                attempts=c.execute("SELECT count(*) FROM attempts WHERE task=? AND outcome<>'paused'",(id,)).fetchone()[0],
                max_attempts=attempts or MAX_ATTEMPTS,max_seconds=seconds or MAX_SECONDS)
def setup(c,id,needs,attempts,seconds):
    # Every need already exists, so tasks can never wait for each other in a loop.
    for n in set(needs or []): task(c,n)
    c.execute("UPDATE tasks SET max_attempts=?,max_seconds=? WHERE id=?",(attempts,seconds,id))
    c.executemany("INSERT INTO task_needs VALUES(?,?)",[(id,n) for n in set(needs or [])])
def may_start(c,id):
    """Refuse a new attempt that is blocked or over its limit."""
    t = task(c,id)
    if t["blocked_by"]:
        gone = [n for n in t["blocked_by"] if task(c,n)["status"]=="cancelled"]
        fail(409,f"{gone[0]} was cancelled, so this task cannot start" if gone else "Waiting for "+", ".join(t["blocked_by"]))
    if t["attempts"]>=t["max_attempts"]: fail(409,f"This task has used {t['attempts']} of {t['max_attempts']} attempts")
    import reviews
    reviews.may_start(c,id)

class Cancel(Rev):
    reason:str|None=Field(default=None,min_length=1,max_length=200)
    added:ClassVar=("reason",)
class Limit(Rev):
    max_attempts:int|None=Field(default=None,ge=1,le=20)
    max_seconds:int|None=Field(default=None,ge=1,le=3600)
@router.post("/{id}/cancel")
def cancel(id:str,req:Cancel,authorization:str|None=Header(None)):
    if req.reason and screen.secret(req.reason): fail(422,screen.MESSAGE)
    def op(c,actor):
        import modes
        from worker_api import interrupt
        t = match(c,id,req.revision)
        if t["status"] in ("accepted","cancelled"): fail(409,"This task is already "+t["status"])
        interrupt(c,"cancelled",task=id)
        c.execute("UPDATE tasks SET revision=revision+1,status='cancelled',ended_reason=? WHERE id=?",(req.reason,id)); modes.forget(c,id)
        return task(c,id)
    return mutate(authorization,"task",f"cancel:{id}",req,op)
@router.post("/{id}/limits")
def change(id:str,req:Limit,authorization:str|None=Header(None)):
    def op(c,actor):
        if match(c,id,req.revision)["status"]=="running": fail(409,"This task is running. Change its limits afterwards")
        c.execute("UPDATE tasks SET revision=revision+1,max_attempts=coalesce(?,max_attempts),max_seconds=coalesce(?,max_seconds) WHERE id=?",
                  (req.max_attempts,req.max_seconds,id))
        return task(c,id)
    return mutate(authorization,"owner",f"limits:{id}",req,op)
