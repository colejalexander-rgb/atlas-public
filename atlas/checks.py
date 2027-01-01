"""An agent's check of a result, announced before it begins, so it is held back and counted like any other job.

Only what a check may use is decided here. Who may review is decided in reviews.py, as before.
"""
from fastapi import APIRouter, Header
from pydantic import Field
from typing import ClassVar, Literal
import core, crew, opinions, pauses, rules, versions
from core import Hold, Rev, fail, match, mutate
from isolated import CUT
from pauses import Name

router = APIRouter(prefix="/v1/tasks")
MOST = 3      # checks of one attempt that may go without a verdict
HELD = "Another checker holds this"
OF = "task=? AND number=? AND opinion IS NULL"      # the checks of one attempt. Those of an opinion are opinion=?

def tables(c): c.execute("""CREATE TABLE IF NOT EXISTS task_checks(seq INTEGER PRIMARY KEY, task TEXT NOT NULL, number INTEGER NOT NULL, agent TEXT NOT NULL,
    provider TEXT NOT NULL, reviewer TEXT NOT NULL, began REAL NOT NULL, expires REAL NOT NULL, ended REAL)"""); core.add_columns(c,"task_checks",version="INTEGER",opinion="INTEGER",hold="TEXT",real="INTEGER"); c.execute("CREATE INDEX IF NOT EXISTS checks_of_task ON task_checks(task,number)")      # opinion: a second one, see opinions.py. hold: which checker, see take. The index: asked for every review shown

def count(c,where,args):
    """Starts that went without a verdict. One that ended in a pause of its provider was not the result's fault."""
    return c.execute(f"""SELECT count(*) FROM task_checks k WHERE {where} AND NOT EXISTS(SELECT 1 FROM pause_log p
        WHERE p.provider=k.provider AND p.began>=k.began AND p.began<=coalesce(k.ended,k.expires))""",args).fetchone()[0]
def runs(c,provider,since):
    """When each check on this provider, each run of a Product Owner and each draft of an application, began and ended. One still running has no end. One that died ended at its limit."""
    return [(began,ended if ended is not None else None if core.now()<expires else expires) for began,ended,expires in c.execute("""SELECT began,ended,expires FROM task_checks WHERE provider=:p AND began>:s
        UNION ALL SELECT began,ended,expires FROM owner_runs WHERE provider=:p AND began>:s
        UNION ALL SELECT began,ended,expires FROM draft_runs WHERE provider=:p AND began>:s""",dict(p=provider,s=since))]
def free(c,where,args,me=None):
    """Refuse while another checker than me holds this: (agent, reviewer, hold). A hold ends with its verdict, its time or its reviewer's access."""
    for *who,expires in c.execute(f"""SELECT agent,reviewer,hold,expires FROM task_checks WHERE {where} AND ended IS NULL AND expires>?
        AND NOT EXISTS(SELECT 1 FROM identities i WHERE i.name=reviewer AND i.revoked=1)""",(*args,core.now())).fetchall():
        if tuple(who)!=me: fail(409,f"{HELD} for up to {int(expires-core.now())+1} more seconds")
def take(c,where,args,me):
    """Hold a check for one checker, inside the caller's transaction. A checker that starts again, or comes after the time ran out, ends the earlier start.
    Loops that share a sign-in differ by their hold. A client that sends none is known by its agent and sign-in only."""
    free(c,where,args,me)
    c.execute(f"UPDATE task_checks SET ended=min(expires,?) WHERE {where} AND ended IS NULL",(core.now(),*args))
def close(c,where,args,me,missing):
    """A verdict ends its check. It is taken even after the limit, since the work is done by then, unless another checker took over."""
    row = c.execute(f"SELECT seq FROM task_checks WHERE {where} AND agent=? AND reviewer=? AND hold IS ? AND ended IS NULL ORDER BY seq DESC LIMIT 1",(*args,*me)).fetchone()
    if not row: free(c,where,args); fail(409,missing)
    c.execute("UPDATE task_checks SET ended=? WHERE seq=?",(core.now(),row[0]))

class Check(Rev):
    number:int=Field(ge=1)
    agent:str=Field(min_length=1,max_length=64)
    provider:Name
    version:int|None=Field(default=None,ge=1)      # of the agent's instructions, or None for the fixed words
    hold:Hold|None=None
    model:str|None=Field(default=None,min_length=1,max_length=80)
    real:Literal[True]|None=None      # the provider's own program does it
    added:ClassVar=("version","hold","model","real")
@router.post("/{id}/check")
def begin(id:str,req:Check,authorization:str|None=Header(None)):
    pauses.really(req,req.provider)
    def op(c,actor):
        if actor=="owner": fail(403,"Use a separate reviewer identity. The owner decides afterwards")
        t = match(c,id,req.revision)
        row = c.execute("SELECT number,recorder,agent FROM attempts WHERE task=? ORDER BY number DESC LIMIT 1",(id,)).fetchone()
        if t["status"]!="review" or t["review"]!="waiting" or row[0]!=req.number: fail(409,"Only the latest passing attempt can be checked, and once")
        if rules.person(row[1])==rules.person(actor) or row[2]==req.agent: fail(403,"The one who did the work cannot check it")
        if c.execute("SELECT 1 FROM results WHERE task=? AND number=? AND instr(diff,?)>0",(id,req.number,CUT)).fetchone(): fail(409,"The change is too long to be read in one piece, so a person must review it")
        take(c,OF,(id,req.number),(req.agent,actor,req.hold)); n = count(c,OF,(id,req.number))
        if n>=MOST: fail(409,f"{n} checks of this result began and none has given a verdict. Another reviewer can read it, or the owner can cancel the task")
        crew.may_run(c,req.agent,req.provider); versions.agree(crew.one(c,req.agent)["version"],req.version); versions.same_model(c,req.agent,req.version,req.model)
        if req.version and not opinions.given(c,req.agent,req.version): fail(409,f"Version {req.version} has not given an opinion yet. Ask for one on a checked result first")
        now = core.now(); c.execute("INSERT INTO task_checks(task,number,agent,provider,reviewer,began,expires,version,hold,real) VALUES(?,?,?,?,?,?,?,?,?,?)",(id,req.number,req.agent,req.provider,actor,now,now+t["max_seconds"],req.version,req.hold,req.real))
        return dict(task=id,number=req.number,agent=req.agent,provider=req.provider,version=req.version,expires_epoch=now+t["max_seconds"],simulated=not req.real)
    return mutate(authorization,"review",f"check:{id}",req,op)
