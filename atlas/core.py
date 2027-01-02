"""Authenticated, entirely simulated task and device APIs."""
import hashlib
import hmac
import json
import secrets
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, HTTPException, Header
from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, ConfigDict
from storage import db, WRITE_WAIT
from settings import setting

router = APIRouter(prefix="/v1")
# A device reading older than this is shown as unknown and cannot authorize a command.
DEVICE_MAX_AGE = 120
def now():
    return time.time()
def stamp():
    return datetime.now(timezone.utc).isoformat()
def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()
def fail(code, msg, actor=None):
    # The actor reaches the audit log only. The client sees the message alone.
    error=HTTPException(code, msg)
    error.actor=actor
    raise error
@contextmanager
def acting(actor):
    """Name the authenticated client on any denial raised inside."""
    try: yield actor
    except HTTPException as error:
        error.actor=actor
        raise
SCOPES=("read","task","memory","home","worker","report","review","deliver")
RESERVED=("owner","unverified","scheduler","recovery","atlas")
def stringify(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'))

def schema(c):
    for sql in [
        "CREATE TABLE IF NOT EXISTS identities(name TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, scope TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)",
        "CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, title TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'ready')",
        "CREATE TABLE IF NOT EXISTS attempts(task TEXT NOT NULL, number INTEGER NOT NULL, provider TEXT NOT NULL, model TEXT, outcome TEXT NOT NULL, evidence TEXT NOT NULL, fresh_tokens INTEGER, cached_tokens INTEGER, output_tokens INTEGER, duration_ms INTEGER, simulated INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(task,number))",
        "CREATE TABLE IF NOT EXISTS request_log(actor TEXT NOT NULL, request_id TEXT NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY(actor,request_id))",
        "CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, result TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS project_memory(project TEXT PRIMARY KEY, revision INTEGER NOT NULL, note TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS project_history(project TEXT NOT NULL, revision INTEGER NOT NULL, note TEXT NOT NULL, PRIMARY KEY(project,revision))",
        "CREATE TABLE IF NOT EXISTS device_state(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL, light INTEGER NOT NULL)",
    ]:
        c.execute(sql)
    add_columns(c,"device_state",observed="REAL")
    add_columns(c,"attempts",commit_id="TEXT",command="TEXT",recorder="TEXT")
    c.execute("INSERT OR IGNORE INTO device_state(id,revision,state,light) VALUES(1,1,'unknown',0)")
def add_columns(c, table, **columns):
    """Upgrade an older database in place. New columns start empty."""
    present={row[1] for row in c.execute(f"PRAGMA table_info({table})")}
    for name,kind in columns.items():
        if name not in present: c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
def device(c):
    """The device as it may be shown or acted on. A missing, old or future reading is unknown."""
    revision,state,light,seen=c.execute("SELECT revision,state,light,observed FROM device_state WHERE id=1").fetchone()
    fresh=seen is not None and 0<=now()-seen<=DEVICE_MAX_AGE
    return dict(revision=revision,state=state if fresh else "unknown",light=bool(light),simulated=True,
                stale=state!="unknown" and not fresh,max_age_seconds=DEVICE_MAX_AGE,
                observed_at=None if seen is None else datetime.fromtimestamp(seen,timezone.utc).isoformat())
@contextmanager
def store(write=True,patient=False):
    """A read for a page gives up soon. Work that nobody waits for is patient: it waits as long as a write does, because
    giving up would cost it its whole turn."""
    with db(write,WRITE_WAIT if patient else None) as c:
        yield c

def authenticate(c, header, required):
    if not header or not header.startswith("Bearer "):
        fail(401,"Bearer authentication required")
    raw=header[7:]
    owner=setting("OWNER_TOKEN")
    if owner and len(owner)>=32 and hmac.compare_digest(raw.encode(),owner.encode()):
        return "owner"
    if passkeys.device(c,raw): return "owner"
    row=c.execute("SELECT name,scope,revoked FROM identities WHERE token=?",(digest(raw),)).fetchone()
    if not row or row[2]:
        fail(401,"Unknown or revoked identity",row and row[0])
    if required not in row[1].split(","):
        fail(403,"Scope denied",row[0])
    # Status readings still arrive while work is stopped. They cannot start anything.
    if required!="report" and controls.stopped(c): fail(403,controls.STOPPED,row[0])
    return row[0]
def identity(c,actor):
    if actor=="owner": return dict(name=actor,scopes=[*SCOPES,"owner"])
    return dict(name=actor,scopes=c.execute("SELECT scope FROM identities WHERE name=?",(actor,)).fetchone()[0].split(","))

def note(c,actor,action,result):
    c.execute("INSERT INTO audit(at,actor,action,result) VALUES(?,?,?,?)",(stamp(),actor,action,stringify(result)))

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Request(Strict):
    request_id:str=Field(min_length=1,max_length=96,pattern=r'^[A-Za-z0-9_.-]+$')
class Rev(Request):
    revision:int=Field(ge=1)
Named=Annotated[str,Field(pattern=r'^[a-z0-9][a-z0-9-]{0,39}$')]      # a project or a test, see briefs.py
class NewTask(Request):
    id:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.][A-Za-z0-9_.-]*$')      # a dash in front could be read as an option
    title:str=Field(min_length=1,max_length=200)
    needs:list[Annotated[str,Field(min_length=1,max_length=64)]]|None=Field(default=None,max_length=20)
    max_attempts:int|None=Field(default=None,ge=1,le=20)
    max_seconds:int|None=Field(default=None,ge=1,le=3600)
    needs_review:bool|None=None
    retry_wait:int|None=Field(default=None,ge=1,le=600)
    agent:str|None=Field(default=None,min_length=1,max_length=64)   # the one of the crew that must do it
    priority:int|None=Field(default=None,ge=1,le=9)                 # 1 goes first
    trial:int|None=Field(default=None,ge=1)                         # the version of that agent this job tries
    # The file or folder it writes to, so that no two workers write there at once. No part may be . or ..
    output:str|None=Field(default=None,min_length=1,max_length=200,pattern=r'^[A-Za-z0-9_.-]*[A-Za-z0-9_-](/[A-Za-z0-9_.-]*[A-Za-z0-9_-])*$')
    workflow:str|None=Field(default=None,min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')      # the jobs that build on each other
    load:Literal["light","heavy","gpu"]|None=None                   # what it uses, where that is more than its adapter shows
    maintenance:bool|None=None                                      # runs in Maintenance mode only
    project:Named|None=None                                         # what it is for and which test checks it, by names that the worker's computer knows
    test:Named|None=None
    details:str|None=Field(default=None,min_length=1,max_length=8000)   # more than fits in the title
    added:ClassVar=("needs","max_attempts","max_seconds","needs_review","retry_wait","agent","priority","trial","output","workflow","load","maintenance","project","test","details")
    digested:ClassVar=("details",)      # kept once, in briefs.py
def sensible(t):
    if not 2000<=t.year<=2100: raise ValueError("The year must be from 2000 to 2100")
    return t
When=Annotated[AwareDatetime,AfterValidator(sensible)]
Effort=Annotated[str,Field(pattern=r'^[a-z]{1,20}$')]
Hold=Annotated[str,Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')]   # what one checker calls itself, see checks.take
class Attempt(Rev):
    provider:Literal["codex","claude","script"]
    model:str|None=Field(default=None,max_length=100)
    outcome:Literal["failed","passed"]
    evidence:str=Field(min_length=1,max_length=400)
    fresh_tokens:int|None=Field(default=None,ge=0)
    cached_tokens:int|None=Field(default=None,ge=0)
    output_tokens:int|None=Field(default=None,ge=0)
    duration_ms:int|None=Field(default=None,ge=0)
    commit:str|None=Field(default=None,pattern=r'^[0-9a-f]{7,64}$')
    command:str|None=Field(default=None,min_length=1,max_length=400)
    effort:Effort|None=None
    added:ClassVar=("effort",)
class Identity(Request):
    name:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')
    scopes:list[Literal[SCOPES]]=Field(min_length=1,max_length=len(SCOPES))
class Memory(Rev):
    project:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')
    note:str=Field(min_length=1,max_length=8192)
class Device(Rev):
    action:Literal["light-on","light-off","observe-unknown","observe-off","observe-running","observe-asleep","observe-frozen",
        "network-up","network-down","network-unknown","plug-on","plug-off","plug-unknown",
        "start","restart","shutdown","sleep","off-wait-on","emergency-cycle","give-up","cycle"]
    approval:str|None=Field(default=None,max_length=64)
    confirm:Literal["data-loss"]|None=None
    added:ClassVar=("approval","confirm")

def mutate(header,scope,action,req,fn,*,audit_fields=None):
    # Authentication, compare-and-swap and request ledger share one transaction.
    # Replayed request returns original snapshot, never executes twice.
    with store() as c, acting(authenticate(c,header,scope)) as actor:
        given=req.model_dump(mode="json")
        # A field added after a request was stored must not make its replay look different.
        for name in getattr(req,"added",()):
            if given[name] is None: del given[name]
        # A long text that is kept elsewhere is only known here by its digest, which is enough to tell a replay.
        for name in getattr(req,"digested",()):
            if given.get(name) is not None: given[name]="sha256:"+hashlib.sha256(given[name].encode("utf-8","surrogatepass")).hexdigest()
        payload=stringify({"action":action,"input":given})
        prev=c.execute("SELECT payload,result FROM request_log WHERE actor=? AND request_id=?",(actor,req.request_id)).fetchone()
        if prev:
            if prev[0]!=payload: fail(409,"Request ID reused with different input")
            return json.loads(prev[1])
        # Scoped identities were refused above. The owner may still inspect, revoke and resume.
        if scope!="owner" and controls.stopped(c): fail(409,controls.STOPPED)
        result=fn(c,actor)
        c.execute("INSERT INTO request_log VALUES(?,?,?,?)",(actor,req.request_id,payload,stringify(result)))
        note(c,actor,action,result if audit_fields is None else {k:result[k] for k in audit_fields})
        return result
def task(c,id):
    r=c.execute("SELECT title,revision,status FROM tasks WHERE id=?",(id,)).fetchone()
    if not r: fail(404,"Task not found")
    return dict(id=id,title=r[0],revision=r[1],status=r[2],**limits.details(c,id),**reviews.details(c,id),**crew.job(c,id),**versions.job(c,id),**pool.details(c,id),**workflow.details(c,id),**modes.details(c,id),**briefs.job(c,id))
def match(c,id,revision):
    t=task(c,id)
    if t["revision"]!=revision: fail(409,"Stale revision")
    return t
@router.get("/health")
def health():
    import chat
    return {"mode":"simulation","live_providers":chat.shown(),"live_devices":False,"authorized_owner_configured":len(setting("OWNER_TOKEN"))>=32}
@router.post("/identities")
def issue(req:Identity,authorization:str|None=Header(None)):
    # Token deliberately not written in the request ledger, audit, or SQLite as plaintext.
    # Replays cannot retrieve it; revoke and create a new identity if lost.
    reviews.separate(req.scopes); deliveries.separate(req.scopes)
    with store() as c, acting(authenticate(c,authorization,"owner")):
        # Claude and claude_ would read as two people and let one review the other's work.
        taken={rules.person(n) for n in (*RESERVED,*(x[0] for x in c.execute("SELECT name FROM identities")))}
        if rules.person(req.name) in taken or c.execute("SELECT 1 FROM identities WHERE name=?",(req.name,)).fetchone(): fail(409,"Identity exists")
        token=secrets.token_urlsafe(32)
        c.execute("INSERT INTO identities VALUES(?,?,?,0)",(req.name,digest(token),",".join(sorted(set(req.scopes)))))
        note(c,"owner","issue",{"name":req.name,"scopes":req.scopes})
        return {"name":req.name,"token":token,"scopes":req.scopes}
@router.get("/identities")
def identities(authorization:str|None=Header(None)):
    # If an issued token never arrived, the owner can find its name here and revoke it.
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return [dict(name=name,scopes=scope.split(","),revoked=bool(revoked)) for name,scope,revoked in
                c.execute("SELECT name,scope,revoked FROM identities ORDER BY name")]
@router.post("/identities/{name}/revoke")
def revoke(name:str,req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        if not c.execute("UPDATE identities SET revoked=1 WHERE name=?",(name,)).rowcount: fail(404,"Unknown identity")
        return {"name":name,"revoked":True}
    return mutate(authorization,"owner",f"revoke:{name}",req,op)
@router.post("/tasks")
def create(req:NewTask,authorization:str|None=Header(None)):
    import screen
    # An agent reads it, and so does anyone who may read tasks.
    if not (text:=screen.tidy(req.title)): fail(422,"Say what should be done")
    if screen.secret(req.title) or screen.secret(text): fail(422,screen.MESSAGE)
    briefs.check(req)
    if req.maintenance and req.agent: fail(422,"Maintenance is done without an agent")
    return mutate(authorization,"task","create",req,lambda c,actor:add_task(c,actor,req))
def add_task(c,actor,req):
    if c.execute("SELECT 1 FROM tasks WHERE id=?",(req.id,)).fetchone(): fail(409,"Task exists")
    if req.id in (req.needs or []): fail(404,"Task not found")
    c.execute("INSERT INTO tasks(id,title) VALUES(?,?)",(req.id,req.title))
    limits.setup(c,req.id,req.needs,req.max_attempts,req.max_seconds)
    reviews.setup(c,req.id,True if req.trial else req.needs_review,req.retry_wait)      # a trial always needs its check
    crew.assign(c,req.id,req.agent,req.priority)
    pool.setup(c,req.id,req.output); workflow.setup(c,req.id,req.workflow,req.needs); modes.setup(c,actor,req.id,req.load,req.maintenance); briefs.setup(c,req.id,req)
    if req.trial: versions.start(c,actor,req.id,req.agent,req.trial)
    return task(c,req.id)
def traceable(c,id):
    """Whether the latest attempt says who recorded it and what was tested."""
    row=c.execute("SELECT recorder,commit_id,command FROM attempts WHERE task=? ORDER BY number DESC LIMIT 1",(id,)).fetchone()
    return bool(row and row[0] and (row[1] or row[2]))
def over_reading(id,fresh,evidence):
    """The record of a job's attempt. A ticket's job that read more new tokens than its step should need says so (NOTES-01).
    It stays within the 400 characters of evidence, and an agent's question for an advisor stays on a line of its own."""
    most=40_000 if id.endswith("-design") else 60_000
    if not id.startswith("ticket-") or not fresh or fresh<=most: return evidence
    more=f" It read {fresh:,} new tokens, over the {most:,} for this step, so the ticket may be too large."
    what,mark,wish=evidence.partition("\nQuestion for an advisor:")
    return what[:max(0,400-len(more)-len(mark+wish))]+more+mark+wish
@router.post("/tasks/{id}/attempt")
def record(id:str,req:Attempt,authorization:str|None=Header(None)):
    if req.outcome=="passed" and not (req.commit or req.command):
        fail(422,"A passing attempt needs the commit or command that was tested")
    import screen
    if screen.secret(req.evidence+"\n"+(req.command or "")): fail(422,screen.MESSAGE)
    def op(c,actor):
        t=match(c,id,req.revision)
        # An old result that cannot be traced may be tested again instead of blocking the task.
        if t["status"] not in ("ready","failed") and not (t["status"]=="review" and not traceable(c,id)):
            fail(409,"Task is not ready for another attempt")
        limits.may_start(c,id)
        n=c.execute("SELECT COUNT(*) FROM attempts WHERE task=?",(id,)).fetchone()[0]+1
        evidence=over_reading(id,req.fresh_tokens,req.evidence)
        c.execute("INSERT INTO attempts(task,number,provider,model,outcome,evidence,fresh_tokens,cached_tokens,output_tokens,duration_ms,simulated,commit_id,command,recorder,effort,recorded_at) VALUES(?,?,?,?,?,?,?,?,?,?,1,?,?,?,?,?)",
                  (id,n,req.provider,req.model,req.outcome,evidence,req.fresh_tokens,req.cached_tokens,req.output_tokens,req.duration_ms,req.commit,req.command,actor,req.effort,now()))
        workflow.pin(c,id,n); modes.forget(c,id)      # what a worker had saved belongs to the round that ends here
        status="review" if req.outcome=="passed" else "failed"
        c.execute("UPDATE tasks SET revision=revision+1,status=? WHERE id=?",(status,id))
        return task(c,id)
    return mutate(authorization,"task",f"attempt:{id}",req,op)
@router.post("/tasks/{id}/accept")
def accept(id:str,req:Rev,authorization:str|None=Header(None)):
    def op(c,actor):
        if match(c,id,req.revision)["status"]!="review": fail(409,"Passing test required before acceptance")
        return take(c,id)
    return mutate(authorization,"owner",f"accept:{id}",req,op)
def take(c,id):
    """Count a result that waits as accepted, if it may be. Who may say so is for the caller to have settled."""
    if not traceable(c,id): fail(409,"This result has no commit or command. Record a new attempt first")
    reviews.may_accept(c,id); workflow.still(c,id,c.execute("SELECT max(number) FROM attempts WHERE task=?",(id,)).fetchone()[0])
    c.execute("UPDATE tasks SET revision=revision+1,status='accepted',accepted_at=? WHERE id=?",(now(),id))
    return task(c,id)
@router.post("/memory")
def memory(req:Memory,authorization:str|None=Header(None)):
    import screen
    if screen.secret(req.note): fail(422,screen.MESSAGE)
    def op(c,actor):
        row=c.execute("SELECT revision FROM project_memory WHERE project=?",(req.project,)).fetchone()
        revision=row[0] if row else 1
        if revision!=req.revision: fail(409,"Stale project revision")
        c.execute("INSERT OR REPLACE INTO project_memory VALUES(?,?,?)",(req.project,revision+1,req.note))
        c.execute("INSERT INTO project_history VALUES(?,?,?)",(req.project,revision+1,req.note))
        return {"project":req.project,"revision":revision+1}
    return mutate(authorization,"owner","memory",req,op)
def apply_home(c,actor,req):
    """One home action inside the caller's transaction, for the portal and for voice."""
    current=device(c)
    revision,state,light=(current[k] for k in ("revision","state","light"))
    if revision!=req.revision: fail(409,"Stale device state")
    a=req.action
    # Only a Windows reading or a power action moves the Windows reading's age.
    seen=None
    if a.startswith(("observe-","network-","plug-")) or a=="give-up":
        if actor!="owner": fail(403,"Only owner may simulate an observation" if a!="give-up" else "Owner required")
    if a.startswith("observe-"):
        state,seen=a.split("-",1)[1],now()
        power.seen(c,state)
    elif a.startswith(("network-","plug-")): power.observe(c,*a.split("-",1))
    elif a.startswith("light-"): light=int(a=="light-on")
    elif a=="give-up":
        if not power.end(c,"abandoned"): fail(409,"Nothing is in progress")
    elif a=="cycle": fail(403,"Power cycling disabled in simulation")
    else:
        if a in power.OWNER_ONLY and actor!="owner": fail(403,"Owner required")
        if a=="emergency-cycle" and req.confirm!="data-loss": fail(422,"Confirm that unsaved work will be lost")
        if a=="restart" and actor!="owner":
            if not req.approval: fail(403,"Owner required")
            # Spent only if the action below also succeeds: a refusal rolls this back.
            controls.use(c,actor,req.approval,"restart","desktop",req.revision)
        state,seen=power.begin(c,a,actor,state),now()
    # Anything else says nothing new about Windows, so it leaves that reading's age alone.
    if seen is None: c.execute("UPDATE device_state SET revision=revision+1,light=? WHERE id=1",(light,))
    else: c.execute("UPDATE device_state SET revision=revision+1,state=?,observed=? WHERE id=1",(state,seen))
    return {"revision":revision+1,"state":state,"light":bool(light),"simulated":True}
@router.post("/home")
def home(req:Device,authorization:str|None=Header(None)):
    return mutate(authorization,"home","home",req,lambda c,actor:apply_home(c,actor,req))
import alerts, briefs, changes, controls, costs, crew, deliveries, denials, fuel, limits, metrics, modes, monitor, opinions, passkeys, pauses, pool, power, presence, radio, results, usage as usage_log, compare, projects, resolver, reviews, rules, schedules, sections, versions, workflow
from insights import usage, samples

@router.get("/audit")
def audit(kind:Literal["all","events","denied"]="all",actor:str|None=None,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
    denials.flush()
    where={"all":"1","events":"action<>'denied'","denied":"action='denied'"}[kind]
    with store(False) as c:
        rows=c.execute(f"SELECT seq,at,actor,action,result FROM audit WHERE {where} AND (:who IS NULL OR actor=:who) ORDER BY seq DESC LIMIT 100",dict(who=actor)).fetchall()
    result=[]
    for seq,at,who,what,detail in rows:
        # Request results stay out of this view. Only a denial's own fields are shown.
        d=json.loads(detail) if what=="denied" else {}
        result.append(dict(seq=seq,at=at,actor=who,action=what,status=d.get("status",200),route=d.get("route"),
                           count=d.get("count",1),first=d.get("first") or at))
    return result

@router.get("/samples")
def sample_report(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
    return samples()

@router.get("/overview")
def overview(authorization:str|None=Header(None)):
    with store(False) as c:
        actor=authenticate(c,authorization,"read")
        sent=work_list.current(c); work=work_list.jobs(c,sent)      # with the reviews, and without what was closed long ago
        notes=[dict(project=x[0],revision=x[1],note=x[2]) for x in c.execute("SELECT * FROM project_memory")]
        shown_device=device(c)
        shown_device["power"]=power.view(c,shown_device["state"])
        real=not sections.practice()
        status=monitor.view(c,real)
        hosts={s["id"] for s in status["sources"]}
        # Without practice parts a host that only ever sent sample readings is left out of the history too.
        history=[h for h in metrics.view(c) if not (real and h["simulated"] and h["source"] not in hosts)]
        told=sections.notices(c,alerts.view(c)) if real else alerts.view(c)
        return dict(practice=not real,sections=sections.sections(c,actor),apps=sections.apps(c,actor),identity=identity(c,actor),usage_log=usage_log.view(c,work["attempts"]),history=history,radio=radio.view(c),compare=compare.view(c),projects=projects.view(c),dns=resolver.view(c,actor=="owner"),status=status,live=monitor.live(c),real_changes=actor=="owner" and changes.real(c),controls=controls.controls(c),providers=pauses.listing(c),pool=pool.view(c),modes=modes.view(c),schedules=schedules.view(c),presence=presence.view(c),costs=costs.view(c),fuel=fuel.view(c),crew=crew.view(c),opinions=opinions.waiting(c),alerts=told,approvals=controls.listing(c,actor),**work,**work_list.counts(c,sent),usage=usage(c),actual_paid_spend=0,mode="simulation",device=shown_device,memory=notes,audit_count=c.execute("SELECT count(*) FROM audit").fetchone()[0])

# Imported only after the existing router and helpers are defined.
import work_list
from worker_api import worker_router
router.include_router(worker_router)
