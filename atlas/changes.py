"""Open pull requests of the owner's public projects, as a reader outside Atlas last saw them.

Atlas asks GitHub nothing itself and never decides, merges or comments. The owner lists the projects. Titles, branches
and account names may come from strangers, so they are kept as short plain text and only the owner's sign-in gets them:
no agent does. What is not known for sure reads as unknown, never as passed and never as "nothing open".
"""
import hashlib, json
from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field, model_validator
import core, screen
from settings import setting
from core import Request, Rev, Strict, acting, authenticate, fail, mutate, store, stringify

router = APIRouter(prefix="/v1/changes")
MAX_PROJECTS = 3         # what a reader without a key can ask about within GitHub's hourly limit
MAX_AGE = 30*60          # seconds before a reading says nothing about now
PASS_AGE = 2*3600        # and before a pass does. A reader without a key asks about those less often, as they rarely change
SLACK = 60
SAMPLE = "sample/"
BAD,STOPPED = "failed","stopped"
STATES = ("passed",BAD,STOPPED,"running","missing","skipped","unknown")
# Why the last try gave no list. The page has the words for them.
TROUBLE = ("unreachable","limit","budget","broken","not-public")
# What a change needs, in the order the page shows it.
NEEDS = ("failed","ready","waiting","draft")

# GitHub's own rules for the two halves of a project's name. A name of only dots would be a step in an address.
Repo = Annotated[str,Field(min_length=3,max_length=140,pattern=r'^[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}/(?:[A-Za-z0-9_-]|\.[A-Za-z0-9._-]*[A-Za-z0-9_-])[A-Za-z0-9._-]{0,99}$')]
Count = Annotated[int,Field(ge=1,le=10**9)]
Commit = Annotated[str,Field(pattern=r'^(?:[0-9a-f]{40}|[0-9a-f]{64})$')]
Foreign = Annotated[str,Field(max_length=1000)]      # cleaned by shown() before it is kept
TaskId = Annotated[str,Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.][A-Za-z0-9_.-]*$')]

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS change_projects(repo TEXT PRIMARY KEY COLLATE NOCASE, revision INTEGER NOT NULL,
        simulated INTEGER NOT NULL, added REAL NOT NULL)""")
    # at and reading are the last list that arrived. tried and trouble are the last attempt, which may have brought none.
    # old is set in a restored copy, whose readings say nothing about now however fresh their time is.
    c.execute("""CREATE TABLE IF NOT EXISTS change_latest(repo TEXT PRIMARY KEY COLLATE NOCASE, actor TEXT NOT NULL, request_id TEXT NOT NULL,
        payload TEXT NOT NULL, tried REAL NOT NULL, trouble TEXT, at REAL, reading TEXT, old INTEGER NOT NULL DEFAULT 0)""")
    # What the newest definite answer said, and when. A try that failed for another reason leaves it. A table of its own, because an older Atlas
    # writes whole rows of change_latest and would fail on one more column.
    c.execute("CREATE TABLE IF NOT EXISTS change_public(repo TEXT PRIMARY KEY COLLATE NOCASE, public INTEGER NOT NULL, at REAL NOT NULL)")

class Project(Request):
    repo:Repo
class Remove(Rev):
    repo:Repo
class Check(Strict):
    name:Foreign
    state:Literal[STATES]
class Change(Strict):
    number:Count
    title:Foreign
    branch:Foreign
    author:Foreign
    draft:bool
    created_at:core.When
    commit:Commit
    task:TaskId|None=None                                   # what its description says it belongs to. Only a claim
    checks:list[Check]|None=Field(default=None,max_length=50)      # the required ones. None when they could not be read
    checked_at:core.When|None=None
    left_out:bool=False                                     # the reader's hourly limit left no room to ask about it
    @model_validator(mode="after")
    def whole(self):
        if (self.checks is None)!=(self.checked_at is None): raise ValueError("Checks and their time go together")
        return self
class Report(Request):
    repo:Repo
    private:bool                                            # whether GitHub called any of it private. A reader without a key gets no private project at all
    simulated:bool=True
    observed_at:core.When
    trouble:Literal[TROUBLE]|None=None
    changes:list[Change]|None=Field(default=None,max_length=100)
    more:bool=False                                         # there are more open than the reader could list
    @model_validator(mode="after")
    def one_of(self):
        if (self.changes is None)==(self.trouble is None): raise ValueError("Send either the changes or why there are none")
        if self.changes and len({x.number for x in self.changes})<len(self.changes): raise ValueError("A change is listed twice")
        return self

def iso(t): return None if t is None else datetime.fromtimestamp(t,timezone.utc).isoformat()
def shown(text,most,empty):
    """A stranger's words as one short line. Something that looks like a credential is not repeated."""
    text = screen.tidy(text)
    if screen.hidden(text): return "(left out: it looks like it holds a password or key)"
    return (text if len(text)<=most else text[:most-1].rstrip()+"…") or empty
def kept(repo,x):
    """What is stored of one change. It is the owner's when the account in the project's name opened it, letter for letter."""
    return dict(mine=x.author.lower()==repo.split("/")[0].lower(),number=x.number,title=shown(x.title,160,"(no title)"),branch=shown(x.branch,100,"(no branch)"),author=shown(x.author,60,"(unknown)"),
        draft=x.draft,created=x.created_at.timestamp(),commit=x.commit,task=x.task,left_out=x.left_out,
        checked=x.checked_at and x.checked_at.timestamp(),checks=None if x.checks is None else [dict(name=shown(k.name,80,"(no name)"),state=k.state) for k in x.checks])

def find(c,repo):
    row = c.execute("SELECT repo,revision,simulated,added FROM change_projects WHERE repo=?",(repo,)).fetchone()
    if not row: fail(404,"This project is not listed")
    return dict(repo=row[0],revision=row[1],simulated=bool(row[2]),added=iso(row[3]))
def add(c,repo,simulated):
    if c.execute("SELECT 1 FROM change_projects WHERE repo=?",(repo,)).fetchone(): fail(409,"This project is already listed")
    # The made-up ones are never asked about, so they do not count.
    if not simulated and c.execute("SELECT count(*) FROM change_projects WHERE simulated=0").fetchone()[0]>=MAX_PROJECTS: fail(409,f"At most {MAX_PROJECTS} projects can be listed")
    c.execute("INSERT INTO change_projects VALUES(?,1,?,?)",(repo,simulated,core.now()))

def verdict(checks):
    """The worst of the required checks. Only all of them passed is passed."""
    if checks is None: return "unknown"
    if not checks: return "none"
    found = {x["state"] for x in checks}
    return next((s for s in (BAD,STOPPED,"unknown","running","missing","skipped") if s in found),"passed")
def owned_task(c,id):
    """The task a change names, with the agent that did it or has to, when Atlas knows that task."""
    row = c.execute("SELECT title,status,agent FROM tasks WHERE id=?",(id,)).fetchone()
    if not row: return None
    did = c.execute("SELECT agent FROM attempts WHERE task=? AND agent IS NOT NULL ORDER BY number DESC LIMIT 1",(id,)).fetchone()
    agent = did[0] if did else row[2]
    name = agent and c.execute("SELECT name FROM crew WHERE id=?",(agent,)).fetchone()
    return dict(id=id,title=row[0],status=row[1],agent=agent,agent_name=name[0] if name else agent)
def current(at,now,most=MAX_AGE): return at is not None and -SLACK<=now-at<=most
def show(c,repo,x,fresh,now):
    # Checks can be run again on the same commit, so a pass gets old too, only more slowly.
    last = verdict(x["checks"])
    state = last if fresh and current(x["checked"],now,PASS_AGE if last in ("passed","none") else MAX_AGE) else "unknown"
    need = "draft" if x["draft"] else "failed" if state in (BAD,STOPPED) else "ready" if state=="passed" and x["mine"] else "waiting"
    return dict(repo=repo,number=x["number"],url=f"https://github.com/{repo}/pull/{x['number']}",title=x["title"],branch=x["branch"],author=x["author"],mine=x["mine"],
        draft=x["draft"],created_at=iso(x["created"]),commit=x["commit"],need=need,state=state,last_state=last if x["checks"] is not None else None,
        checks=x["checks"],passed=None if state=="unknown" and last!="unknown" or x["checks"] is None else sum(k["state"]=="passed" for k in x["checks"]),
        required=None if x["checks"] is None else len(x["checks"]),checked_at=iso(x["checked"]),left_out=x["left_out"],
        task=owned_task(c,x["task"]) if x["mine"] and x["task"] else None)

def definite(c,repo,public,at):
    """Remember whether GitHub showed a project to everyone. An older answer that comes late changes nothing, and of two at one time the closed one stands."""
    c.execute("""INSERT INTO change_public VALUES(?,?,?) ON CONFLICT(repo) DO UPDATE SET public=excluded.public,at=excluded.at
        WHERE excluded.at>at OR excluded.at=at AND excluded.public=0""",(repo,int(public),at))
def public(c,repo):
    """Whether this project is listed and the newest definite reading of it here said that anyone may read it."""
    return bool(c.execute("SELECT 1 FROM change_projects p JOIN change_public l ON l.repo=p.repo WHERE p.repo=? AND p.simulated=0 AND l.public=1",(repo,)).fetchone())
def real(c):
    """Whether a list from GitHub itself is held, so the page never calls it sample data."""
    return c.execute("SELECT EXISTS(SELECT 1 FROM change_projects p JOIN change_latest l ON l.repo=p.repo WHERE p.simulated=0 AND l.reading IS NOT NULL)").fetchone()[0]==1

@router.get("")
def listing(authorization:str|None=Header(None)):
    """For the owner alone: a sign-in that may read could belong to an agent, and strangers write these titles."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        now,projects,changes = core.now(),[],[]
        for repo, in c.execute("SELECT repo FROM change_projects ORDER BY repo").fetchall():
            p = find(c,repo)
            row = c.execute("SELECT tried,trouble,at,reading,old FROM change_latest WHERE repo=?",(repo,)).fetchone()
            tried,trouble,at,reading,old = row or (None,)*5
            fresh = not old and current(at,now)
            reading = json.loads(reading) if reading else None
            projects.append(dict(p,url=f"https://github.com/{repo}",read_at=iso(at),stale=at is not None and not fresh,
                silent=tried is not None and bool(old or not current(tried,now)),tried_at=iso(tried),trouble=trouble,
                open=len(reading["changes"]) if reading else None,more=bool(reading and reading["more"])))
            if reading: changes += [dict(show(c,repo,x,fresh,now),simulated=p["simulated"],stale=not fresh) for x in reading["changes"]]
        changes.sort(key=lambda x:(NEEDS.index(x["need"]),x["created_at"],x["repo"],x["number"]))
        return dict(projects=projects,changes=changes,max_age_minutes=MAX_AGE//60,max_projects=MAX_PROJECTS)
@router.get("/projects")
def names(authorization:str|None=Header(None)):
    """What a reader has to ask about. It holds the names of public projects and nothing about their changes."""
    with store(False) as c:
        authenticate(c,authorization,"report")
        return dict(projects=[dict(repo=r,simulated=bool(s)) for r,s in c.execute("SELECT repo,simulated FROM change_projects ORDER BY repo")])

@router.post("/projects")
def new(req:Project,authorization:str|None=Header(None)):
    def op(c,actor):
        if req.repo.lower().startswith(SAMPLE): fail(422,"Names that start with sample/ are kept for sample data")
        add(c,req.repo,0)
        return find(c,req.repo)
    return mutate(authorization,"owner","change-project-add",req,op)
@router.post("/projects/remove")
def remove(req:Remove,authorization:str|None=Header(None)):
    """Takes the project off the list and deletes its last reading. The history keeps its name. Nothing changes at GitHub."""
    def op(c,actor):
        p = find(c,req.repo)
        if p["revision"]!=req.revision: fail(409,"Stale revision")
        for table in ("change_latest","change_projects"): c.execute(f"DELETE FROM {table} WHERE repo=?",(req.repo,))
        definite(c,p["repo"],0,core.now())      # listed again, it has to be read again first
        return dict(repo=p["repo"],removed=True)
    return mutate(authorization,"owner","change-project-remove",req,op)

@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    at,now = req.observed_at.timestamp(),core.now()
    if at>now+SLACK: fail(422,"The reading's time is in the future")
    if any(x.checked_at and x.checked_at.timestamp()>now+SLACK for x in req.changes or []): fail(422,"A check's time is in the future")
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        if not req.simulated and setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
        p = find(c,req.repo)
        if req.private:      # kept even though the report is refused, so that nothing of it is sent on (advisors.py)
            definite(c,p["repo"],0,at); c.commit(); fail(403,"Only public projects can be shown")
        if p["simulated"]!=req.simulated: fail(409,"Sample and real readings cannot share a project")
        payload = hashlib.sha256(stringify(req.model_dump(mode="json")).encode("utf-8","surrogatepass")).hexdigest()
        old = c.execute("SELECT actor,request_id,payload,tried,at,reading,old FROM change_latest WHERE repo=?",(p["repo"],)).fetchone()
        if old:
            # The owner may try a project out without keeping its real reader away.
            if old[0] not in (actor,"owner") and not c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=1",(old[0],)).fetchone(): fail(403,"Another reader reports on this project")
            if old[:2]==(actor,req.request_id):
                if old[2]!=payload: fail(409,"Request ID reused with different input")
                return dict(repo=p["repo"],accepted=True)
            if at<=old[3]: fail(409,"A newer reading is already stored")
        # A failed try is remembered beside the last list and never replaces it.
        if req.trouble: last = old[4:] if old else (None,None,0)
        else: last = at,stringify(dict(changes=[kept(p["repo"],x) for x in req.changes],more=req.more)),0
        if not req.simulated and req.trouble in (None,"not-public"): definite(c,p["repo"],req.trouble is None,at)
        c.execute("INSERT OR REPLACE INTO change_latest VALUES(?,?,?,?,?,?,?,?,?)",(p["repo"],actor,req.request_id,payload,at,req.trouble,*last))
        return dict(repo=p["repo"],accepted=True)

def made_up(number,title,branch,hours,states,now,author="sample",draft=False,task=None,left_out=False):
    names = ("build","tests","browser")
    return dict(mine=author=="sample",number=number,title=title,branch=branch,author=author,draft=draft,created=now-hours*3600,commit=hashlib.sha1(str(number).encode()).hexdigest(),task=task,
        left_out=left_out,checked=now if states else None,checks=[dict(name=n,state=s) for n,s in zip(names,states)] if states else None)
# Made up. Each project shows one thing the page must tell apart: read now, nothing open, not reachable, old and never read.
@router.post("/sample")
def sample(req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        now = core.now(); ok = "passed"
        # A task of this copy, so that the way from a change to its agent and back can be tried.
        task = c.execute("SELECT id FROM tasks WHERE agent IS NOT NULL ORDER BY rowid DESC LIMIT 1").fetchone()
        busy = [made_up(21,"Remember the last filter","filter-memory",5,(ok,"failed",ok),now),made_up(20,"Show the week at a glance","week-view",26,(ok,ok,ok),now,task=task and task[0]),
            made_up(22,"Load the list faster","faster-list",1,(ok,"running","running"),now),made_up(19,"Correct a typing mistake","patch-1",50,(ok,ok,ok),now,author="sample-stranger"),
            made_up(18,"Print the monthly report","print-report",72,("skipped",ok,"missing"),now),made_up(17,"Rename the settings","settings-names",80,None,now,left_out=True),
            made_up(23,"Try a new chart","chart-idea",3,(ok,"running",ok),now,draft=True)]
        old = [made_up(7,"Add a dark theme","dark-theme",30,(ok,ok,ok),now-3*3600)]
        for name,at,tried,trouble,changes in (("busy-app",now,now,None,busy),("quiet-app",now,now,None,[]),("unreachable-app",now-3*3600,now,"unreachable",old),("new-app",None,None,None,None)):
            repo = SAMPLE+name; add(c,repo,1)
            if tried: c.execute("INSERT INTO change_latest VALUES(?,?,?,'',?,?,?,?,0)",(repo,actor,req.request_id,tried,trouble,at,stringify(dict(changes=changes,more=False))))
        return dict(added=4)
    return mutate(authorization,"owner","change-sample",req,op)
@router.post("/sample/clear")
def clear(req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        gone = [x for x, in c.execute("SELECT repo FROM change_projects WHERE simulated=1")]
        for repo in gone:
            for table in ("change_latest","change_projects"): c.execute(f"DELETE FROM {table} WHERE repo=?",(repo,))
        return dict(removed=gone)
    return mutate(authorization,"owner","change-sample-clear",req,op)
