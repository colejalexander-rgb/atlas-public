"""How a custom agent works, in the owner's words. Every version is kept, tried on a job first, and can be put in use again.

Instructions are only ever part of a prompt. They cannot choose a command, a folder, a test or a provider.
"""
from typing import ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import briefs, core, crew, opinions, providers, screen
from core import Rev, acting, add_columns, authenticate, fail, mutate, store
from services import Id

router = APIRouter(prefix="/v1/crew")
MOST = 100      # versions of one agent
FIELDS = ("number","instructions","effort","note","at_epoch")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS agent_versions(agent TEXT NOT NULL, number INTEGER NOT NULL, instructions TEXT NOT NULL, effort TEXT NOT NULL,
        note TEXT, at_epoch REAL NOT NULL, PRIMARY KEY(agent,number))""")
    # In a table of its own, so that an older Atlas on the same database can still write versions. No row is the provider's own choice.
    c.execute("CREATE TABLE IF NOT EXISTS version_models(agent TEXT NOT NULL, number INTEGER NOT NULL, model TEXT NOT NULL, PRIMARY KEY(agent,number))")
    add_columns(c,"crew",version="INTEGER")          # the one in use
    add_columns(c,"tasks",trial="INTEGER")           # the one this job tries
    add_columns(c,"attempts",version="INTEGER")      # the one an attempt was made with

def known(c,agent,number): return bool(c.execute("SELECT 1 FROM agent_versions WHERE agent=? AND number=?",(agent,number)).fetchone())
def model(c,agent,number): row = c.execute("SELECT model FROM version_models WHERE agent=? AND number=?",(agent,number)).fetchone(); return row and row[0]
def same_model(c,agent,number,brought):
    """A run counts for a version only when its worker starts the program with that version's model."""
    if brought!=(chosen := model(c,agent,number)): fail(409,f"Version {number} works with the model {chosen}, and this worker "+(f"brought {brought}" if brought else "did not bring it. Update the worker") if chosen else "This agent has no model of its own now. Look again")
def tried(c,agent,number):
    """Whether this version was tried at work, at checking or, for a Product Owner, on its area. The first two allow only their own kind, see claimed and checks.begin."""
    return opinions.given(c,agent,number) or worked(c,agent,number) or noted(c,agent,number)
def noted(c,agent,number):
    """Whether a Product Owner wrote a good note with this version (owners.py)."""
    return bool(c.execute("SELECT 1 FROM owner_runs WHERE agent=? AND version=? AND state='done'",(agent,number)).fetchone())
def worked(c,agent,number):
    """Whether an attempt made with this version passed and somebody else approved it."""
    return bool(c.execute("""SELECT 1 FROM attempts a JOIN tasks t ON t.id=a.task JOIN task_reviews r ON r.task=a.task AND r.number=a.number
        WHERE a.agent=? AND a.version=? AND t.trial=a.version AND a.outcome='passed' AND r.verdict='approved'""",(agent,number)).fetchone())
def applies(c,id,agent):
    """The version that an agent's next attempt at a job is made with, or None for the fixed words."""
    trial,own = c.execute("SELECT trial,agent FROM tasks WHERE id=?",(id,)).fetchone()
    if trial and own==agent: return trial
    row = c.execute("SELECT version FROM crew WHERE id=?",(agent,)).fetchone()
    return row and row[0]
def job(c,id):
    trial,agent = c.execute("SELECT trial,agent FROM tasks WHERE id=?",(id,)).fetchone()
    return dict(trial=trial,version=applies(c,id,agent) if agent else None)
def start(c,actor,id,agent,trial):
    """Make a new job a trial."""
    if actor!="owner": fail(403,"Only the owner starts a trial")
    if not agent or not known(c,agent,trial): fail(404,"No such version of this agent")
    c.execute("UPDATE tasks SET trial=? WHERE id=?",(trial,id))
def agree(now,brought):
    if brought!=now: fail(409,f"This agent works by {'version '+str(now) if now else 'the fixed words'} now, not by {'version '+str(brought) if brought else 'the fixed words'}. Look again")
def claimed(c,id,number,agent,brought,brought_model=None):
    """Keep the version with an attempt. The worker must bring the one that applies now."""
    now = applies(c,id,agent); agree(now,brought); same_model(c,agent,now,brought_model)
    if now and not worked(c,agent,now) and c.execute("SELECT trial IS NULL OR agent IS NOT ? FROM tasks WHERE id=?",(agent,id)).fetchone()[0]: fail(409,f"Version {now} was tried at checking only. Give it a trial job first")
    c.execute("UPDATE attempts SET version=? WHERE task=? AND number=?",(now,id,number))

def show(c,agent,row):
    v = dict(zip(FIELDS,row)); n = v["number"]
    trials = [dict(task=t,status=s) for t,s in c.execute("SELECT id,status FROM tasks WHERE agent=? AND trial=? ORDER BY rowid",(agent,n))]
    return dict(v,model=model(c,agent,n),tried=tried(c,agent,n),worked=worked(c,agent,n),in_use=c.execute("SELECT version FROM crew WHERE id=?",(agent,)).fetchone()[0]==n,trials=trials,opinions=opinions.of(c,agent,n))
def rows(c,agent,number=None): return [show(c,agent,r) for r in c.execute(f"SELECT {','.join(FIELDS)} FROM agent_versions WHERE agent=? AND (? IS NULL OR number=?) ORDER BY number DESC",(agent,number,number)).fetchall()]

class Write(Rev):
    instructions:str=Field(min_length=1,max_length=4000)
    effort:Literal["low","medium","high"]="medium"
    note:str|None=Field(default=None,min_length=1,max_length=200)      # what changed, for the owner
    model:str|None=Field(default=None,min_length=1,max_length=80)      # tried together with the words, so that a trial says something about both
    added:ClassVar=("model",)
class Use(Rev):
    version:int|None=Field(default=None,ge=1)      # None is the fixed words

@router.get("/{id}/versions")
def listing(id:Id,authorization:str|None=Header(None)):
    with store(False) as c, acting(authenticate(c,authorization,"read")):
        crew.one(c,id); return dict(agent=id,versions=rows(c,id))
@router.get("/{id}/versions/{number}")
def single(id:Id,number:int,authorization:str|None=Header(None)):
    with store(False) as c, acting(authenticate(c,authorization,"read")):
        crew.one(c,id); return next(iter(rows(c,id,number)),None) or fail(404,"No such version of this agent")
@router.post("/{id}/versions")
def write(id:Id,req:Write,authorization:str|None=Header(None)):
    # What is kept and shown is exactly what an agent gets: lines of visible text.
    text = briefs.lines(req.instructions)
    if screen.secret(req.instructions) or screen.secret(text) or screen.secret(req.note or ""): fail(422,screen.MESSAGE)
    if not text: fail(422,"Say how this agent works")
    def op(c,actor):
        crew.current(c,id,req.revision)
        if req.model and not any(providers.fits(p,req.model) for p in crew.places(crew.one(c,id)) if p in providers.PROVIDERS): fail(422,"That is not a model of this agent's provider. Use a short name such as sonnet, or a full one")
        n, = c.execute("SELECT coalesce(max(number),0)+1 FROM agent_versions WHERE agent=?",(id,)).fetchone()
        if n>MOST: fail(409,f"Atlas keeps at most {MOST} versions of an agent. Add a new agent instead")
        c.execute("INSERT INTO agent_versions VALUES(?,?,?,?,?,?)",(id,n,text,req.effort,screen.tidy(req.note or "") or None,core.now()))
        if req.model: c.execute("INSERT INTO version_models VALUES(?,?,?)",(id,n,req.model))
        c.execute("UPDATE crew SET revision=revision+1 WHERE id=?",(id,))
        return rows(c,id,n)[0]
    return mutate(authorization,"owner",f"crew:write:{id}",req,op)
@router.post("/{id}/use")
def use(id:Id,req:Use,authorization:str|None=Header(None)):
    def op(c,actor):
        crew.current(c,id,req.revision)
        if req.version is not None:
            if not known(c,id,req.version): fail(404,"No such version of this agent")
            if not tried(c,id,req.version): fail(409,f"Try version {req.version} first. It needs "+("a run of this Product Owner that ended well" if crew.is_owner(c,id) else "a trial job that passed and was approved, or an opinion on a checked result"))
        c.execute("UPDATE crew SET revision=revision+1,version=? WHERE id=?",(req.version,id))
        return crew.one(c,id)
    return mutate(authorization,"owner",f"crew:use:{id}",req,op)
