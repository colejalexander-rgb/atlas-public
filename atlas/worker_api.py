"""Durable leases for simulated workers, one per task and per worker, each fenced by worker and lease ID."""
import logging, uuid
from typing import ClassVar, Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import Field
import briefs, core, controls, crew, fuel, isolated, limits, modes, pauses, pool, results, screen, versions, workflow
from core import (Strict, Request, Rev, store, acting, authenticate, mutate, fail, match, task, note, over_reading)
worker_router=APIRouter(prefix="/workers")
# Questions asked every few seconds all day leave no line in the log while the answer is good: each line makes the disk write (STICK-01). A refusal stays.
ASKED = {("GET","/v1/health"),("GET","/v1/overview"),("GET","/v1/workers/status"),("POST","/v1/workers/heartbeat"),("GET","/v1/advisors/next"),("GET","/v1/owners/next"),("GET","/v1/job-search/drafts/next"),("POST","/v1/live/network")}
logging.getLogger("uvicorn.access").addFilter(lambda r:not (isinstance(r.args,tuple) and len(r.args)==5 and r.args[4]==200 and r.args[1:3] in ASKED))
PROVIDERS=pauses.Name.__args__
def now():
    return core.now()
def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS worker_leases(
      id TEXT PRIMARY KEY, task TEXT NOT NULL, actor TEXT NOT NULL, adapter TEXT NOT NULL,
      leased_revision INTEGER NOT NULL, expires REAL NOT NULL, status TEXT NOT NULL,
      attempt INTEGER NOT NULL, started REAL NOT NULL)""")
    upgrade(c)
    c.execute("CREATE INDEX IF NOT EXISTS leases_of_task ON worker_leases(task,attempt)")      # asked for every job shown
def upgrade(c):
    """Before POOL-01 one index allowed a single lease in all. It goes only once every active lease is known to be sound.
    The caller's transaction covers this, so a refusal leaves the database as the older version wrote it."""
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='only_one_worker'").fetchone():
        for id,job,number,revision in c.execute("SELECT id,task,attempt,leased_revision FROM worker_leases WHERE status='active'").fetchall():
            if not c.execute("""SELECT 1 FROM tasks t JOIN attempts a ON a.task=t.id WHERE t.id=? AND t.status='running' AND t.revision=?
                AND a.number=? AND a.outcome='running'""",(job,revision,number)).fetchone():
                raise RuntimeError(f"Lease {id} does not match a running attempt of {job}. Nothing was changed. Restore a backup or end it with the older version")
        c.execute("DROP INDEX only_one_worker")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_lease_per_task ON worker_leases(task) WHERE status='active'")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_lease_per_worker ON worker_leases(actor) WHERE status='active'")
def active(c,**where):
    """Every active lease, or those of one task, worker or ID, oldest first."""
    return c.execute(f"SELECT id,task,actor,adapter,leased_revision,expires,status,attempt,started FROM worker_leases WHERE status='active'{''.join(f' AND {k}=?' for k in where)} ORDER BY started,rowid",(*where.values(),)).fetchall()
def public(row):
    return dict(zip(("lease_id","task","actor","adapter","revision","expires_epoch","status","attempt","started_epoch"),row))
def finish_attempt(c,row,outcome,evidence,duration,released=None):
    modes.ended(c,row,outcome,released)
    if outcome=="yielded": outcome="paused"      # as for a used-up allowance: it goes on later and counts as no try
    # The attempt number is reserved at claim, so an expired lease is accounted for exactly once.
    status={"passed":"review","paused":"ready"}.get(outcome,"failed")
    c.execute("UPDATE attempts SET outcome=?, evidence=?, duration_ms=?, command=? WHERE task=? AND number=? AND outcome='running'",(outcome,evidence,duration,"adapter "+row[3],row[1],row[7]))
    c.execute("UPDATE tasks SET revision=revision+1,status=? WHERE id=? AND revision=? AND status='running'",(status,row[1],row[4]))
    c.execute("UPDATE worker_leases SET status=? WHERE id=?",("finished" if outcome in ("passed","failed","paused") else "expired",row[0]))
def reclaim(c):
    """End every lease that ran out or whose worker lost access, each for its own reason. Returns the tasks."""
    return [r[1] for r in active(c) if dead(c,r)]
def dead(c,r):
    revoked=c.execute("SELECT revoked FROM identities WHERE name=?",(r[2],)).fetchone()
    if r[5]>now() and not (revoked and revoked[0]): return False
    late=r[5]>=r[8]+task(c,r[1])["max_seconds"]
    reason="identity revoked" if revoked and revoked[0] else "time limit reached" if late else "lease expired"
    end(c,r,reason)
    note(c,"scheduler","reclaim",{"task":r[1],"lease_id":r[0],"reason":reason})
    return True
def interrupt(c,reason,outcome="interrupted",**where):
    """End every running attempt now, or only those of one task, whoever holds them."""
    for r in active(c,**where): end(c,r,reason,outcome)
def end(c,r,reason,outcome="interrupted"):
    modes.cut(c,r); finish_attempt(c,r,outcome,reason,max(0,int((min(now(),r[5])-r[8])*1000)))
class Claim(Rev):
    task_id:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')
    adapter:Literal["job-followup","job-search","isolated","claude","codex"]="job-followup"
    ttl:int=Field(default=30,ge=1,le=120)
    agent:str|None=Field(default=None,min_length=1,max_length=64)   # whose job it is, when one of the crew does it
    version:int|None=Field(default=None,ge=1)                     # which version of that agent does it
    can_yield:bool|None=None                                      # whether it can save its state and stop when asked
    brief:str|None=Field(default=None,pattern=r'^[0-9a-f]{16}$')    # the mark of the project, test and details that it read
    model:str|None=Field(default=None,min_length=1,max_length=80)     # the one it starts the program with, where the version names one
    real:Literal[True]|None=None      # the provider's own program is about to run, not the pretend one
    added:ClassVar=("agent","version","can_yield","brief","model","real")
class Usage(Strict):
    model:str|None=Field(default=None,max_length=100)
    fresh_tokens:int|None=Field(default=None,ge=0)
    cached_tokens:int|None=Field(default=None,ge=0)
    output_tokens:int|None=Field(default=None,ge=0)
    effort:core.Effort|None=None
class Finish(Request):
    lease_id:str=Field(min_length=1,max_length=64)
    outcome:Literal["passed","failed","paused","yielded"]
    evidence:str=Field(min_length=1,max_length=400)
    result:results.Result|None=None
    pause:pauses.Pause|None=None
    usage:Usage|None=None
    released:Literal["yes","no"]|None=None                       # whether what it held, such as graphics memory, is free again
    added:ClassVar=("result","pause","usage","released")
class Heartbeat(Request):
    lease_id:str=Field(min_length=1,max_length=64)
    ttl:int=Field(default=30,ge=1,le=120)
def fenced(c,actor,lease_id):
    row=next(iter(active(c,id=lease_id,actor=actor)),None)
    if not row or row[5]<=now(): fail(409,"Lease absent, expired, or not owned by this worker")
    t=match(c,row[1],row[4])
    if t["status"]!="running": fail(409,"Task not running")
    return row
@worker_router.post("/claim")
def claim(req:Claim,authorization:str|None=Header(None)):
    ended=False
    pauses.really(req,req.adapter)
    if req.agent and req.adapter not in PROVIDERS: fail(422,"An agent works through a provider")
    def op(c,actor):
        nonlocal ended
        if actor=="owner": fail(403,"Use a separate scoped worker identity")
        match(c,req.task_id,req.revision)
        ended=reclaim(c)
        pool.may_start(c,actor,req.task_id,modes.load(c,req.task_id,req.adapter)!="light")
        t=task(c,req.task_id)
        if t["status"] not in ("ready","failed"): fail(409,"Task is not ready")
        limits.may_start(c,req.task_id)
        modes.may_start(c,req.task_id,req.adapter)
        briefs.claimed(c,req.task_id,req.brief)
        if t["agent"] and req.agent!=t["agent"]: fail(409,f"This job belongs to the agent {t['agent']}")
        if req.version and not req.agent: fail(422,"A version belongs to an agent")
        if req.agent: crew.may_run(c,req.agent,req.adapter)
        if req.adapter in PROVIDERS:
            pauses.may_run(c,req.adapter); fuel.may_run(c,req.adapter)
        attempt=c.execute("SELECT COUNT(*)+1 FROM attempts WHERE task=?",(req.task_id,)).fetchone()[0]
        created=now()
        row=(uuid.uuid4().hex,req.task_id,actor,req.adapter,t["revision"]+1,created+min(req.ttl,t["max_seconds"]),"active",attempt,created)
        c.execute("INSERT INTO worker_leases VALUES(?,?,?,?,?,?,?,?,?)",row)
        c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence,simulated,recorder,recorded_at,agent) VALUES(?,?,?,'running',?,?,?,?,?)",(req.task_id,attempt,req.adapter if req.adapter in PROVIDERS else "script","Waiting for the result" if req.real else "Awaiting simulated adapter result",not req.real,actor,created,req.agent))
        workflow.pin(c,req.task_id,attempt); modes.claimed(c,row[0],req.can_yield)
        if req.agent: versions.claimed(c,req.task_id,attempt,req.agent,req.version,req.model)
        c.execute("UPDATE tasks SET revision=revision+1,status='running' WHERE id=?",(req.task_id,))
        return public(row)
    try: return mutate(authorization,"worker","claim",req,op)
    except HTTPException:
        # A refusal undoes everything above. Record the dead runs anyway, or their tasks would read running for ever.
        if ended:
            with store() as c: reclaim(c)
        raise
@worker_router.post("/heartbeat")
def heartbeat(req:Heartbeat,authorization:str|None=Header(None)):
    # Nothing is written down but the new end of the lease. A beat every few seconds would fill the history and hide what
    # people did. A repeat of the same request only sets the end again, so it needs no record either.
    with store() as c, acting(authenticate(c,authorization,"worker")) as actor:
        row=fenced(c,actor,req.lease_id)
        # A heartbeat shows the worker is alive. It cannot buy more time than the task allows.
        last=row[8]+task(c,row[1])["max_seconds"]
        expiry=min(now()+req.ttl,last)
        # A beat that brings less than a third of its length is not worth a write to the disk (STICK-01). The last one always is.
        if row[5]<=expiry<row[5]+req.ttl/3 and expiry!=last: expiry=row[5]
        if expiry!=row[5]: c.execute("UPDATE worker_leases SET expires=? WHERE id=?",(expiry,row[0]))
        return dict(public((*row[:5],expiry,*row[6:])),drain=modes.ask(c,row[0],row[1],row[3]))
def covered(req):
    """What a worker hands in, without what looks like a secret. This comes before the request is written down, so it is stored nowhere."""
    new={}
    if req.pause: new["pause"]=pauses.cover(req.pause)
    if req.usage and req.usage.model and screen.hidden(req.usage.model): new["usage"]=req.usage.model_copy(update=dict(model=None))
    if req.result:
        new["result"],leaked=results.cover(req.result)
        if leaked and req.outcome=="passed": new.update(outcome="failed",evidence=screen.LEAKED)
    return req.model_copy(update=new)
@worker_router.post("/finish")
def finish(req:Finish,authorization:str|None=Header(None)):
    def op(c,actor):
        row=fenced(c,actor,req.lease_id)
        if req.outcome=="paused" and row[3] not in PROVIDERS: fail(422,"Only a provider's work can be paused")
        if row[3] in ("isolated",*PROVIDERS) and not req.result and req.outcome=="passed": fail(422,"An isolated pass needs its diff, test and log")
        if req.result: results.check(req.outcome,req.result,bool(isolated.first(task(c,row[1]))))
        if req.outcome=="yielded" and not modes.asked(c,row[0]): fail(409,"Nobody asked this worker to stop")
        if req.outcome=="passed": workflow.still(c,row[1],row[7])
        finish_attempt(c,row,req.outcome,over_reading(row[1],req.usage.fresh_tokens if req.usage else None,req.evidence),max(0,int((now()-row[8])*1000)),req.released)
        if req.pause: pauses.pause(c,row[3],req.pause)
        if req.usage: c.execute("UPDATE attempts SET model=?,fresh_tokens=?,cached_tokens=?,output_tokens=?,effort=? WHERE task=? AND number=?",(*req.usage.model_dump().values(),row[1],row[7]))
        if req.result: results.save(c,row[1],row[7],req.result)
        return task(c,row[1])
    if (req.outcome=="paused")!=bool(req.pause): fail(422,"A pause needs its reason, and only a pause has one")
    if req.pause and screen.hidden(req.evidence): req=req.model_copy(update=dict(evidence=pauses.LEFT_OUT))
    if screen.hidden(req.evidence): fail(422,screen.MESSAGE)
    req=covered(req)
    return mutate(authorization,"worker","finish",req,op)
class Checkpoint(Request):
    lease_id:str=Field(min_length=1,max_length=64)
    step:int=Field(ge=1,le=10**9)
    state:str=Field(max_length=modes.STATE)
    digested:ClassVar=("state",)      # only the last one is kept, in checkpoints
@worker_router.post("/checkpoint")
def checkpoint(req:Checkpoint,authorization:str|None=Header(None)):
    """Keep how far a job came. The next worker on it goes on from there, so what a step did is done once."""
    if screen.hidden(req.state): fail(422,screen.MESSAGE)
    def op(c,actor):
        row=fenced(c,actor,req.lease_id)
        modes.save(c,row[1],row[7],req.step,req.state)
        return {"task":row[1],"attempt":row[7],"step":req.step}
    return mutate(authorization,"worker","checkpoint",req,op)
class Released(Request):
    lease_id:str=Field(min_length=1,max_length=64)
@worker_router.post("/released")
def released(req:Released,authorization:str|None=Header(None)):
    return mutate(authorization,"worker","released",req,lambda c,actor:modes.free(c,req.lease_id,actor))
@worker_router.get("/leases/{lease_id}/inputs")
def inputs(lease_id:str,authorization:str|None=Header(None)):
    """The accepted results that this worker's own attempt builds on. No other result can be read this way."""
    with store(False) as c, core.acting(authenticate(c,authorization,"worker")) as actor:
        row=fenced(c,actor,lease_id)
        return dict(workflow.given(c,row[1],row[7]),checkpoint=modes.saved(c,row[1],row[7]))
@worker_router.post("/sweep")
def sweep(req:Request,authorization:str|None=Header(None)):
    return mutate(authorization,"owner","sweep",req,lambda c,actor:{"reclaimed":bool(ended:=reclaim(c)),"tasks":ended})
@worker_router.get("/status")
def status(authorization:str|None=Header(None)):
    with store(False) as c:
        actor=authenticate(c,authorization,"worker")
        rows=active(c)
        ran_out={l["task"]:l["expired"] for l in pool.view(c)["leases"]}
        shown=[dict(public(r),expired=ran_out[r[1]]) for r in rows if actor in ("owner",r[2])]
        out={"active":bool(rows),"lease":None,"leases":shown,"running":len(rows),"slots":pool.settings(c)["slots"],"simulated":True}
        # The older single fields stay for clients that read them. With several leases to choose from they name none.
        if rows: out["expired"]=all(ran_out.values())
        if len(shown)==1: out["lease"],out["expired"]={k:v for k,v in shown[0].items() if k!="expired"},shown[0]["expired"]
        return out
