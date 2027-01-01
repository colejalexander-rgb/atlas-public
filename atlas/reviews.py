"""An independent review of one attempt, waits between retries, and a stop after repeated failures.

These apply to tasks that ask for review. Who may review comes from the credential, never from text: an identity
with the review scope cannot also hold task or worker, and the owner decides but does not review.
"""
from typing import ClassVar, Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
import briefs, checks, core, isolated, rules, screen, workflow
from core import Hold, Request, Rev, add_columns, fail, match, mutate, stamp, task

router = APIRouter(prefix="/v1/tasks")
WAIT,LONGEST_WAIT,STOP_AFTER = 30,600,3   # seconds, seconds, failures in a row
STOP_REASON = "stopped by the owner"
SPLIT = "An identity that can review cannot also record or run work"

def tables(c):
    add_columns(c,"tasks",needs_review="INTEGER",retry_wait="INTEGER",cleared="INTEGER",ended_reason="TEXT",passes_on="INTEGER")
    c.execute("""CREATE TABLE IF NOT EXISTS task_reviews(task TEXT NOT NULL, number INTEGER NOT NULL, reviewer TEXT NOT NULL, verdict TEXT NOT NULL,
        commit_id TEXT, evidence TEXT NOT NULL, at TEXT NOT NULL, epoch REAL NOT NULL, PRIMARY KEY(task,number))""")
    add_columns(c,"task_reviews",agent="TEXT")
    c.execute("CREATE TABLE IF NOT EXISTS task_returns(task TEXT NOT NULL, number INTEGER NOT NULL, text TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(task,number))")      # the owner's words on a try (LINE-02)

def setup(c,id,needed,wait):
    if wait and not needed: fail(422,"Only a task that asks for review waits between retries")
    if needed: c.execute("UPDATE tasks SET needs_review=1,retry_wait=? WHERE id=?",(wait,id))
def separate(scopes):
    if "review" in scopes and {"task","worker"}&set(scopes): fail(422,SPLIT)

def pass_on(c,id):
    """The owner allowed this one job to count as accepted once its review approves it. Only an approval of a ticket says so (tickets.py), and only for tests that are written before the work (LINE-03)."""
    c.execute("UPDATE tasks SET passes_on=1 WHERE id=?",(id,))
def passed_on(c,id,number):
    """Take that yes. What was typed in by hand has no result, so it still waits for the owner, and so does a change to anything but that one file, whatever the worker said."""
    t = task(c,id)
    kept = c.execute("SELECT diff FROM results WHERE task=? AND number=?",(id,number)).fetchone()
    if not t["passes_on"] or not kept or not (at := isolated.first(t)) or not isolated.alone(kept[0],at): return
    try: core.take(c,id)
    except HTTPException: pass      # then the owner decides, as about any other result
def verdict(c,id,number):
    row = c.execute("SELECT verdict FROM task_reviews WHERE task=? AND number=?",(id,number)).fetchone()
    return row and row[0]

def returned(c,id):
    """Whether the owner sent back the last try that ended."""
    return bool(c.execute("SELECT 1 FROM task_returns WHERE task=:t AND number=(SELECT max(number) FROM attempts WHERE task=:t AND outcome NOT IN ('running','paused'))",dict(t=id)).fetchone())
def details(c,id):
    """What stands between this task and its next step, worked out from the stored attempts and reviews."""
    needed,wait,cleared,ended,status,on = c.execute("SELECT needs_review,retry_wait,cleared,ended_reason,status,passes_on FROM tasks WHERE id=?",(id,)).fetchone()
    out = dict(needs_review=bool(needed),review=None,failures=0,retry_at=None,held=None,ended_reason=ended,sent_back=returned(c,id),passes_on=bool(on))
    if not needed or status=="cancelled": return out
    rows = c.execute("""SELECT a.number,a.outcome,a.recorded_at,CASE WHEN l.id IS NULL THEN 0 ELSE a.duration_ms END,r.verdict,r.epoch,a.evidence FROM attempts a
        LEFT JOIN worker_leases l ON l.task=a.task AND l.attempt=a.number   -- a typed-in attempt is recorded when it ends, and its duration is only a claim
        LEFT JOIN task_reviews r ON r.task=a.task AND r.number=a.number WHERE a.task=? AND a.outcome NOT IN ('running','paused') ORDER BY a.number DESC""",(id,)).fetchall()
    if rows and not out["sent_back"]: out["review"] = rows[0][4] or ("waiting" if rows[0][1]=="passed" else None)
    last = None
    for number,outcome,began,took,said,reviewed,evidence in rows:
        if number<=(cleared or 0) or (outcome=="passed" and said!="changes"): break
        if outcome=="interrupted" and evidence==STOP_REASON: continue      # the owner pressed Stop: not the job's failure, and no end to the failures before it
        last = last or reviewed or (began or 0)+(took or 0)/1000
        out["failures"] += 1
    n = out["failures"]
    if n>=STOP_AFTER: out["held"] = f"{n} failures in a row. The owner must look before it continues"
    elif n and last<=core.now()+60: out["retry_at"] = last+min(LONGEST_WAIT,(wait or WAIT)*2**(n-1))
    return out
def may_start(c,id):
    d = details(c,id)
    if d["held"]: fail(409,d["held"])
    if d["retry_at"] and core.now()<d["retry_at"]: fail(409,f"Waiting after a failure. Try again in {int(d['retry_at']-core.now())+1} seconds")
def may_accept(c,id):
    if not details(c,id)["needs_review"]: return
    number = c.execute("SELECT max(number) FROM attempts WHERE task=?",(id,)).fetchone()[0]
    if verdict(c,id,number)!="approved": fail(409,"An independent review must approve the latest attempt first")

class Review(Rev):
    number:int=Field(ge=1)
    commit:str|None=Field(default=None,pattern=r'^[0-9a-f]{7,64}$')
    verdict:Literal["approved","changes"]
    evidence:str=Field(min_length=1,max_length=400)
    agent:str|None=Field(default=None,min_length=1,max_length=64)   # which of the crew made it, for the record only
    hold:Hold|None=None                                             # the one its check was announced with
    added:ClassVar=("agent","hold")
@router.post("/{id}/review")
def review(id:str,req:Review,authorization:str|None=Header(None)):
    if screen.secret(req.evidence): fail(422,screen.MESSAGE)
    if req.hold and not req.agent: fail(422,"A hold belongs to an agent's check")
    def op(c,actor):
        if actor=="owner": fail(403,"Use a separate reviewer identity. The owner decides afterwards")
        t = match(c,id,req.revision)
        row = c.execute("SELECT number,outcome,commit_id,recorder FROM attempts WHERE task=? ORDER BY number DESC LIMIT 1",(id,)).fetchone()
        if t["status"]!="review" or not row or row[0]!=req.number: fail(409,"Only the latest passing attempt can be reviewed")
        if row[2]!=req.commit: fail(409,"The review names a different commit than the attempt")
        if rules.person(row[3])==rules.person(actor): fail(403,"The one who did the work cannot review it")
        if verdict(c,id,req.number): fail(409,"This attempt already has a review")
        if req.agent and not c.execute("SELECT 1 FROM crew WHERE id=?",(req.agent,)).fetchone(): fail(404,"No such agent")
        if req.agent: checks.close(c,checks.OF,(id,req.number),(req.agent,actor,req.hold),"An agent announces its check before it begins")
        # A review that names no agent goes first. An agent's check still counts as running, and its verdict is refused above.
        c.execute("INSERT INTO task_reviews(task,number,reviewer,verdict,commit_id,evidence,at,epoch,agent) VALUES(?,?,?,?,?,?,?,?,?)",(id,req.number,actor,req.verdict,req.commit,req.evidence,stamp(),core.now(),req.agent))
        # Asking for changes sends the task back for another attempt. The passed attempt stays as it was.
        c.execute("UPDATE tasks SET revision=revision+1,status=? WHERE id=?",("review" if req.verdict=="approved" else "failed",id))
        if req.verdict=="approved": passed_on(c,id,req.number)
        return task(c,id)
    return mutate(authorization,"review",f"review:{id}",req,op)

class Back(Rev):
    words:str=Field(min_length=1,max_length=1000)
    digested:ClassVar=("words",)      # kept once, beside the try they are about
@router.post("/{id}/send-back")
def send_back(id:str,req:Back,authorization:str|None=Header(None)):
    """The owner says what should be different in a result that waits, reviewed or not. The next try is told it. It is no failure: the owner has just looked, so nothing is held and nobody waits. The attempt limit still holds."""
    text = briefs.lines(req.words)
    if screen.hidden(req.words) or screen.secret(text): fail(422,screen.MESSAGE)
    if not text: fail(422,"Say what should be different")
    def op(c,actor):
        t = match(c,id,req.revision)
        if t["status"]=="accepted" and t["passes_on"]: workflow.take_back(c,id)      # it passed on without the owner, who may still say no. What was built on it goes back too
        elif t["status"]!="review": fail(409,"Only a result that waits for a decision can be sent back")
        c.execute("INSERT INTO task_returns SELECT task,max(number),?,? FROM attempts WHERE task=?",(text,core.now(),id))
        c.execute("UPDATE tasks SET revision=revision+1,status='failed' WHERE id=?",(id,))      # a check still under way names the revision before, so its verdict is refused
        return task(c,id)
    return mutate(authorization,"owner",f"send-back:{id}",req,op)
@router.post("/{id}/continue")
def go_on(id:str,req:Rev,authorization:str|None=Header(None)):
    """The owner looked at a held task and lets it try again. The attempt limit still holds."""
    def op(c,actor):
        if not match(c,id,req.revision)["held"]: fail(409,"This task is not held")
        c.execute("UPDATE tasks SET revision=revision+1,cleared=(SELECT max(number) FROM attempts WHERE task=?) WHERE id=?",(id,id))
        return task(c,id)
    return mutate(authorization,"owner",f"continue:{id}",req,op)
