"""Cole's agents: who may work now, on which provider, and why.

The provider is a setting of an agent, not part of it. Naming an agent only adds conditions to a claim: it never
switches a provider on or gets past a pause or the fuel gauge. The choice is made when a job starts.
"""
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field
import core, controls, costs, fuel, modes, pauses, presence
from core import Request, Rev, add_columns, fail, mutate
from pauses import Name
from services import Id, Label, plain

router = APIRouter(prefix="/v1/crew")
MOST = 30
WEEK = fuel.WEEK
Duty = Annotated[str,Field(min_length=1,max_length=400),AfterValidator(plain)]
FIELDS = ("name","duty","part","provider","fallback","share_pct","topic")
# What an agent works on. The owner chooses it, and a name never decides. An app's topic is named as its app. "recipes" is the ID the topic of Food had before its app.
TOPICS = {"development":"Development","finance":"Finance","job-search":"Job Search","recipes":"Food","gigcheck":"GigCheck","burble":"Burble","resale":"Income experiments"}

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS crew(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, name TEXT NOT NULL, duty TEXT NOT NULL, part TEXT NOT NULL,
        provider TEXT NOT NULL, fallback TEXT, share_pct REAL NOT NULL, enabled INTEGER NOT NULL)""")
    add_columns(c,"crew",topic="TEXT")
    add_columns(c,"attempts",agent="TEXT")
    add_columns(c,"tasks",agent="TEXT",priority="INTEGER")
    c.execute("CREATE INDEX IF NOT EXISTS attempts_of_agent ON attempts(agent,provider)")      # asked for every agent shown (SPEED-01)

def job(c,id):
    """Which agent must do a task, if any, and how soon it should go."""
    agent,priority = c.execute("SELECT agent,priority FROM tasks WHERE id=?",(id,)).fetchone()
    return dict(agent=agent,priority=priority or 5)
def is_owner(c,id):
    """A Product Owner (owners.py) looks after an area. It takes no jobs and checks none."""
    return bool(c.execute("SELECT 1 FROM owners WHERE agent=?",(id,)).fetchone())
NO_JOBS = "This agent is a Product Owner. It takes no jobs. Choose another"
def assign(c,id,agent,priority):
    if agent and not c.execute("SELECT 1 FROM crew WHERE id=?",(agent,)).fetchone(): fail(404,"No such agent")
    if agent and is_owner(c,agent): fail(409,NO_JOBS)
    c.execute("UPDATE tasks SET agent=?,priority=? WHERE id=?",(agent,priority,id))

class About(Request):
    name:Label
    duty:Duty
    part:Literal["staff","experiment"]
    provider:Name
    fallback:Name|None=None
    share_pct:float=Field(default=0,ge=0,le=100)   # of the week, for main staff
    topic:Literal[tuple(TOPICS)]|None=None         # none is Unassigned
class New(About):
    id:Id
class Change(Rev,About): pass
class Switch(Rev):
    enabled:bool

def members(c): return [dict(zip(("id","revision",*FIELDS,"version","enabled"),(*row[:-1],bool(row[-1])))) for row in c.execute(f"SELECT id,revision,{','.join(FIELDS)},version,enabled FROM crew ORDER BY rowid")]
def gauges(c): return {g["provider"]:g for g in fuel.view(c)}

def used(c,id,tanks):
    """Percent of a week this agent's jobs are counted as, on every provider together: it has one share."""
    total,week = 0,core.now()-WEEK   # the last seven days, where no reset is known
    for name,g in tanks.items():
        n, = c.execute("""SELECT count(*) FROM worker_leases l JOIN attempts a ON a.task=l.task AND a.number=l.attempt
            WHERE a.agent=? AND l.adapter=? AND l.started>=?""",(id,name,began:=week if g["week_began_epoch"] is None else g["week_began_epoch"])).fetchone()
        read, = c.execute("SELECT count(*) FROM task_checks WHERE agent=? AND provider=? AND began>=?",(id,name,began)).fetchone()
        own, = c.execute("SELECT count(*) FROM owner_runs WHERE agent=? AND provider=? AND began>=?",(id,name,began)).fetchone()
        total += (n+read+own)*g["job_counts_as_pct"]
    return total
def closed(c,name,tanks):
    """Why nobody may use this provider now, or None."""
    p = pauses.one(c,name)
    return "switched off" if not p["enabled"] else f"paused, {p['detail']}" if p["paused"] else None if tanks[name]["may_start"] else tanks[name]["why"]
def places(a): return [n for n in (a["provider"],a["fallback"]) if n]
def sooner(names,tanks):
    """True when only the first of two providers is forecast to run out before its reset."""
    return len(names)==2 and [tanks[n]["enabled"] and tanks[n]["runs_out_at_epoch"] is not None for n in names]==[True,False]
def home(c,a,tanks):
    """Where a member of the main staff would work now, which is where its room is kept."""
    free = [n for n in places(a) if closed(c,n,tanks) is None]
    return a["provider"] if not free else free[1] if sooner(free,tanks) else free[0]
def spare(c,name,crew,tanks):
    """What the gauge allows, less what main staff who are on have left of their shares."""
    return tanks[name]["usable_pct"]-sum(max(0,a["share_pct"]-used(c,a["id"],tanks)) for a in crew if a["enabled"] and a["part"]=="staff" and home(c,a,tanks)==name)
def held(c,a,name,crew,tanks):
    """Why this agent may not use this provider now, or None, and the spare capacity if it depends on that."""
    g,why,staff = tanks[name],closed(c,name,tanks),a["part"]=="staff"
    if why: return why,None
    if not g["enabled"]: return (None if staff else "its fuel gauge is off, so spare capacity is unknown"),None
    left = spare(c,name,crew,tanks)
    job = g["job_counts_as_pct"]
    if staff:
        so_far,gone = used(c,a["id"],tanks),1-(g["resets_at_epoch"]-core.now())/WEEK
        if gone>=0 and so_far<a["share_pct"] and so_far<=a["share_pct"]*gone:
            # A staff member may spend its own remaining reservation plus spare capacity,
            # but only on the provider where that reservation is held. A job is indivisible.
            own = a["share_pct"]-so_far if home(c,a,tanks)==name else 0
            if own and left+own>=job: return None,None
            if left<=job: return "its remaining share and spare capacity cannot cover a job",left
    if left>job: return None,left
    return ("its share so far is used and " if staff and a["share_pct"] else "")+"no capacity is spare",left

def release(c,name,tanks):
    """Who can free a provider that is closed, and when if that is known: the owner, time alone, or a new reading, which only
    the owner can give. A reading counts for an hour and not past its reset, so time alone frees only what opens before."""
    p,g = pauses.one(c,name),tanks[name]
    if not p["enabled"]: return "owner",None
    if p["paused"]: return "owner",p["resets_at_epoch"]
    if g["may_start"]: return "owner",None      # Open, but the shares leave nothing for this agent. A new week alone does not change shares.
    opens,read = g["opens_at_epoch"],costs.latest(c,name,"allowance_left_pct")
    return ("time" if opens and opens<min(read[1]+fuel.MAX_AGE,g["resets_at_epoch"]) else "reading"),opens
def halted(c,a):
    """What keeps an agent from working whatever its allowance is, or None: (why, who can change that, when)."""
    if not a["enabled"]: return f"{a['name']} is switched off","owner",None
    if controls.stopped(c): return controls.STOPPED,"owner",None
    if controls.heavy(c)["paused"]: return "Heavy jobs are paused by the owner","owner",None
    if (mode := modes.now_on(c)["mode"]) in ("gaming","maintenance"): return ("Heavy jobs wait while Gaming is on" if mode=="gaming" else "Only maintenance starts now"),"owner",None
    if (found := presence.holding(c)): return (*found,presence.view(c)["returns_epoch"] if found[1]=="time" else None)
def choose(c,a,crew,tanks):
    """Which provider an agent's next job would use: may_start, runs_on, why. When none, also who can change that and when."""
    def no(why,who="owner",until=None): return dict(may_start=False,runs_on=None,why=why,who=who,until_epoch=until)
    if (found := halted(c,a)): return no(*found)
    if (why := modes.pace(c)): return no(why,"time")
    names = places(a)
    seen = {n:held(c,a,n,crew,tanks) for n in names}
    free = [n for n in names if seen[n][0] is None]
    if not free:
        by = [release(c,n,tanks) for n in names]; who = next(w for w in ("time","reading","owner") if any(w==x for x,_ in by))
        return no(". ".join(f"{n}: {seen[n][0]}" for n in names),who,min((t for x,t in by if x==who and t),default=None))
    pick,why = free[0],"First choice"
    if pick!=a["provider"]: why = f"Shifted from {a['provider']}: {seen[a['provider']][0]}"
    elif sooner(free,tanks): pick,why = names[1],f"Shifted from {names[0]}: it is forecast to run out before its reset"
    elif len(free)==2 and a["part"]=="experiment" and not sooner(free[::-1],tanks) and seen[names[1]][1]>seen[names[0]][1]: pick,why = names[1],f"More is spare here than on {names[0]}"
    return dict(may_start=True,runs_on=pick,why=why,who=None,until_epoch=None)

def show(c,a,crew,tanks):
    jobs = dict(c.execute("SELECT provider,count(*) FROM (SELECT provider FROM attempts WHERE agent=? UNION ALL SELECT provider FROM task_checks WHERE agent=? UNION ALL SELECT provider FROM owner_runs WHERE agent=?) GROUP BY provider",(a["id"],)*3).fetchall())
    return dict(a,simulated=True,looks_after=is_owner(c,a["id"]),jobs=jobs,used_pct=used(c,a["id"],tanks),**choose(c,a,crew,tanks))
def view(c):
    crew,tanks = members(c),gauges(c)
    return [show(c,a,crew,tanks) for a in crew]
def topics(c,actor):
    """The topics this sign-in sees: Development, the apps it is offered, and any other that has an agent."""
    import sections
    offered = {"Development",*sections.apps(c,actor)}; taken = {a["topic"] for a in members(c)}
    return [dict(id=id,name=name) for id,name in TOPICS.items() if name in offered or id in taken]
def one(c,id):
    crew = members(c)
    a = next((a for a in crew if a["id"]==id),None) or fail(404,"No such agent")
    return show(c,a,crew,gauges(c))
def may_run(c,id,adapter):
    a = one(c,id)
    if is_owner(c,id): fail(409,NO_JOBS)
    if not a["may_start"]: fail(409,a["why"])
    if a["runs_on"]!=adapter: fail(409,f"{a['name']} runs on {a['runs_on']} now. {a['why']}")

def sensible(req):
    if req.fallback==req.provider: fail(422,"The fallback must be another provider")
    if req.part=="experiment" and req.share_pct: fail(422,"An experiment has no share. It uses spare capacity")
    return [getattr(req,f) for f in FIELDS]
def current(c,id,revision):
    if one(c,id)["revision"]!=revision: fail(409,"This agent changed. Refresh first")

@router.post("")
def add(req:New,authorization:str|None=Header(None)):
    values = sensible(req)
    def op(c,actor):
        if c.execute("SELECT 1 FROM crew WHERE id=?",(req.id,)).fetchone(): fail(409,"An agent with this ID exists")
        if len(members(c))>=MOST: fail(409,f"Atlas keeps at most {MOST} agents")
        c.execute(f"INSERT INTO crew(id,revision,{','.join(FIELDS)},enabled) VALUES(?,1,{','.join('?'*len(FIELDS))},0)",(req.id,*values))
        return one(c,req.id)
    return mutate(authorization,"owner","crew:add",req,op)
@router.post("/{id}/change")
def change(id:Id,req:Change,authorization:str|None=Header(None)):
    values = sensible(req)
    def op(c,actor):
        current(c,id,req.revision)
        # A page or program from before topics does not name one. That is no wish to take it away.
        new = {**dict(zip(FIELDS,values)),**({} if "topic" in req.model_fields_set else dict(topic=c.execute("SELECT topic FROM crew WHERE id=?",(id,)).fetchone()[0]))}
        c.execute(f"UPDATE crew SET revision=revision+1,{','.join(f+'=?' for f in FIELDS)} WHERE id=?",(*new.values(),id))
        return one(c,id)
    return mutate(authorization,"owner",f"crew:change:{id}",req,op)
@router.post("/{id}/switch")
def switch(id:Id,req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        current(c,id,req.revision)
        c.execute("UPDATE crew SET revision=revision+1,enabled=? WHERE id=?",(req.enabled,id))
        return one(c,id)
    return mutate(authorization,"owner",f"crew:switch:{id}",req,op)
