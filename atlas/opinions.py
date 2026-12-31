"""A second opinion: a version of an agent reads a result that was checked already. That is how a checker's words are tried.

An opinion is kept beside the verdict that stands. It never changes a task, an attempt or a review.
"""
from typing import ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import checks, core, crew, pauses, rules, screen, versions
from core import Hold, Request, Rev, fail, mutate
from isolated import CUT
from pauses import Name
from services import Id

router = APIRouter(prefix="/v1")
MOST = 3      # starts of one opinion that may go without an answer
STUCK = 900   # seconds without a start, after which the owner may ask for another. Perhaps no computer holds that result any more

def tables(c): c.execute("""CREATE TABLE IF NOT EXISTS opinions(seq INTEGER PRIMARY KEY, agent TEXT NOT NULL, version INTEGER NOT NULL, task TEXT NOT NULL,
    number INTEGER NOT NULL, asked REAL NOT NULL, given REAL, reviewer TEXT, verdict TEXT, evidence TEXT)"""); core.add_columns(c,"opinions",dropped="REAL")      # when the owner asked for another in its place

def starts(c,seq): return checks.count(c,"opinion=?",(seq,))
def running(c,seq): return bool(c.execute("SELECT 1 FROM task_checks WHERE opinion=? AND ended IS NULL AND expires>?",(seq,core.now())).fetchone())
def given(c,agent,version): return bool(c.execute("SELECT 1 FROM opinions WHERE agent=? AND version=? AND verdict IS NOT NULL",(agent,version)).fetchone())
def dropped(c,seq): return bool(c.execute("SELECT 1 FROM opinions WHERE seq=? AND dropped IS NOT NULL",(seq,)).fetchone())
def stuck(c,seq):
    """Whether nobody has begun it for a while."""
    last, = c.execute("SELECT max(o.asked,coalesce((SELECT max(coalesce(ended,expires)) FROM task_checks WHERE opinion=o.seq),0)) FROM opinions o WHERE seq=?",(seq,)).fetchone()
    return core.now()-last>=STUCK and not running(c,seq)
def state(c,seq,verdict): return verdict or ("given up" if dropped(c,seq) or starts(c,seq)>=MOST and not running(c,seq) else "waiting")
def of(c,agent,version):
    """What one version said, beside the verdict that stands."""
    return [dict(task=t,title=title,number=n,state=state(c,seq,v),evidence=e,stands=stands,real=real,stuck=not v and state(c,seq,v)=="waiting" and stuck(c,seq)) for seq,t,title,n,v,e,stands,real in c.execute("""SELECT o.seq,o.task,t.title,o.number,o.verdict,o.evidence,r.verdict,
        coalesce((SELECT real FROM task_checks k WHERE k.opinion=o.seq ORDER BY k.seq DESC LIMIT 1),0)
        FROM opinions o JOIN tasks t ON t.id=o.task JOIN task_reviews r ON r.task=o.task AND r.number=o.number WHERE o.agent=? AND o.version=? ORDER BY o.seq""",(agent,version)).fetchall()]
def waiting(c):
    """Opinions the loop may start, the oldest first."""
    return [dict(seq=s,agent=a,version=v,task=t,title=title,number=n,project=(of_ := core.task(c,t))["project"],max_seconds=of_["max_seconds"]) for s,a,v,t,title,n in
        c.execute("SELECT o.seq,o.agent,o.version,o.task,t.title,o.number FROM opinions o JOIN tasks t ON t.id=o.task WHERE o.verdict IS NULL AND o.dropped IS NULL ORDER BY o.seq").fetchall() if starts(c,s)<MOST]
def open_one(c,seq):
    row = c.execute("SELECT agent,version,task,number,verdict FROM opinions WHERE seq=?",(seq,)).fetchone() or fail(404,"No such opinion")
    if row[4]: fail(409,"This opinion was given already")
    return row[:4]

@router.post("/crew/{id}/versions/{number}/opinion")
def ask(id:Id,number:int,req:Rev,authorization:str|None=Header(None)):
    def op(c,actor):
        crew.current(c,id,req.revision)
        if not c.execute("SELECT 1 FROM agent_versions WHERE agent=? AND number=?",(id,number)).fetchone(): fail(404,"No such version of this agent")
        if crew.is_owner(c,id): fail(409,"A Product Owner tries its words on its own area, not on a checked result")
        still = [s for s, in c.execute("SELECT seq FROM opinions WHERE agent=? AND version=? AND verdict IS NULL",(id,number)).fetchall() if state(c,s,None)=="waiting"]
        if not all(stuck(c,s) for s in still): fail(409,"This version has an opinion to give already")
        row = c.execute("""SELECT a.task,a.number FROM task_reviews r JOIN attempts a ON a.task=r.task AND a.number=r.number JOIN results x ON x.task=a.task AND x.number=a.number
            WHERE a.agent IS NOT ? AND instr(x.diff,?)=0 AND NOT EXISTS(SELECT 1 FROM opinions o WHERE o.agent=? AND o.version=? AND o.task=a.task AND o.number=a.number) ORDER BY r.epoch DESC,r.rowid DESC LIMIT 1""",(id,CUT,id,number)).fetchone()
        if not row: fail(409,"There is no checked result left for this version to read. Let another agent finish a job first")
        for s in still: c.execute("UPDATE opinions SET dropped=? WHERE seq=?",(core.now(),s))      # only now that there is another
        c.execute("INSERT INTO opinions(agent,version,task,number,asked) VALUES(?,?,?,?,?)",(id,number,*row,core.now()))
        return dict(agent=id,version=number,task=row[0],number=row[1],state="waiting",simulated=True)
    return mutate(authorization,"owner",f"opinion:{id}:{number}",req,op)

class Begin(Request):
    provider:Name
    hold:Hold|None=None
    model:str|None=Field(default=None,min_length=1,max_length=80)
    real:Literal[True]|None=None
    added:ClassVar=("hold","model","real")
@router.post("/opinions/{seq}/begin")
def begin(seq:int,req:Begin,authorization:str|None=Header(None)):
    pauses.really(req,req.provider)
    def op(c,actor):
        if actor=="owner": fail(403,"Use a separate reviewer identity")
        agent,version,id,number = open_one(c,seq)
        if rules.person(c.execute("SELECT recorder FROM attempts WHERE task=? AND number=?",(id,number)).fetchone()[0])==rules.person(actor): fail(403,"The one who did the work cannot check it")
        if dropped(c,seq): fail(409,"Another opinion was asked for in place of this one")
        checks.take(c,"opinion=?",(seq,),(agent,actor,req.hold))
        if starts(c,seq)>=MOST: fail(409,f"This opinion began {MOST} times without an answer. Ask for another one")
        crew.may_run(c,agent,req.provider); versions.same_model(c,agent,version,req.model)
        now,most = core.now(),core.task(c,id)["max_seconds"]
        c.execute("INSERT INTO task_checks(task,number,agent,provider,reviewer,began,expires,version,opinion,hold,real) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(id,number,agent,req.provider,actor,now,now+most,version,seq,req.hold,req.real))
        return dict(opinion=seq,agent=agent,version=version,provider=req.provider,expires_epoch=now+most,simulated=not req.real)
    return mutate(authorization,"review",f"opinion:begin:{seq}",req,op)

class Say(Request):
    verdict:Literal["approved","changes"]
    evidence:str=Field(min_length=1,max_length=400)
    hold:Hold|None=None
    added:ClassVar=("hold",)
@router.post("/opinions/{seq}/say")
def say(seq:int,req:Say,authorization:str|None=Header(None)):
    if screen.secret(req.evidence): fail(422,screen.MESSAGE)
    def op(c,actor):
        agent = open_one(c,seq)[0]
        checks.close(c,"opinion=?",(seq,),(agent,actor,req.hold),"An opinion is announced before it is given")
        c.execute("UPDATE opinions SET given=?,reviewer=?,verdict=?,evidence=? WHERE seq=?",(core.now(),actor,req.verdict,req.evidence,seq))
        return dict(opinion=seq,verdict=req.verdict,simulated=not c.execute("SELECT max(real) FROM task_checks WHERE opinion=?",(seq,)).fetchone()[0])
    return mutate(authorization,"review",f"opinion:say:{seq}",req,op)
