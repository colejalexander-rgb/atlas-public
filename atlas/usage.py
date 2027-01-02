"""AI usage by task: the attempt ledger beside entries the owner types in for work done outside Atlas.

Metadata only, never prompts or output. The two sources are never added together, because the owner
may have typed in what the ledger holds too. A value nobody gave is unknown, and so is any total that includes it.
"""
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator
import core
from core import Request, add_columns, authenticate, fail, mutate, store
from settings import setting
from pauses import Name

router = APIRouter(prefix="/v1/usage")
SHOWN = 30
TOKENS = ("fresh_tokens","cached_tokens","output_tokens","duration_ms")
FIELDS = ("task","provider","model","effort","outcome",*TOKENS)
MOST = 10**12

def tables(c):
    add_columns(c,"attempts",recorded_at="REAL")   # attempts from older versions have no date
    c.execute("""CREATE TABLE IF NOT EXISTS usage_log(id INTEGER PRIMARY KEY, task TEXT NOT NULL, provider TEXT NOT NULL, model TEXT,
        effort TEXT, outcome TEXT, fresh_tokens INTEGER, cached_tokens INTEGER, output_tokens INTEGER, duration_ms INTEGER,
        observed REAL NOT NULL, removed INTEGER NOT NULL DEFAULT 0)""")
    c.execute("CREATE INDEX IF NOT EXISTS attempts_of_provider ON attempts(provider,simulated,recorded_at)")      # when a provider last worked, with every overview

class Entry(Request):
    task_id:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')
    provider:Name
    model:str|None=Field(default=None,max_length=100)
    effort:core.Effort|None=None
    observed_at:core.When
    outcome:Literal["passed","failed"]|None=None
    fresh_tokens:int|None=Field(default=None,ge=0,le=MOST)
    cached_tokens:int|None=Field(default=None,ge=0,le=MOST)
    output_tokens:int|None=Field(default=None,ge=0,le=MOST)
    duration_ms:int|None=Field(default=None,ge=0,le=MOST)

def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def entry(row):
    e = dict(zip(("id",*FIELDS,"observed_at"),row))
    e["observed_at"] = iso(e["observed_at"])
    return e
SELECT = f"SELECT id,{','.join(FIELDS)},observed FROM usage_log WHERE removed=0"

def summary(rows,accepted):
    """One line per task, assistant and model, with what a real program did apart from what the pretend one did."""
    groups = {}
    for r in rows: groups.setdefault((r["task"],r["provider"],r["model"],bool(r.get("simulated"))),[]).append(r)
    def total(found,key):
        values = [r[key] for r in found]
        return None if None in values else sum(values)
    return [dict(task=t,provider=p,model=m,simulated=s,attempts=len(found),passed=sum(r["outcome"]=="passed" for r in found),
                 failed=sum(r["outcome"]=="failed" for r in found),accepted=accepted.get(t),**{k:total(found,k) for k in TOKENS})
            for (t,p,m,s),found in sorted(groups.items(),key=lambda g:(g[0][0],g[0][1],g[0][2] or "",g[0][3]))]

def view(c,attempts):
    # A typed entry may name a task Atlas has never heard of. Its acceptance is then unknown.
    accepted = {i:s=="accepted" for i,s in c.execute("SELECT id,status FROM tasks")}
    typed = [entry(r) for r in c.execute(SELECT+" ORDER BY observed DESC, id DESC")]
    ledger = [a for a in attempts if a["outcome"] not in ("running","paused")]
    return dict(code=code_snapshot(),entries=typed[:SHOWN],total_entries=len(typed),typed=summary(typed,accepted),ledger=summary(ledger,accepted))

@router.post("")
def record(req:Entry,authorization:str|None=Header(None)):
    if req.observed_at.timestamp()>core.now()+60: fail(422,"A reading cannot be from the future")
    def op(c,actor):
        given = (req.task_id,req.provider,req.model,req.effort,req.outcome,*(getattr(req,k) for k in TOKENS))
        id = c.execute(f"INSERT INTO usage_log({','.join(FIELDS)},observed) VALUES({','.join('?'*(len(FIELDS)+1))})",
                       (*given,req.observed_at.timestamp())).lastrowid
        return entry(c.execute(SELECT+" AND id=?",(id,)).fetchone())
    return mutate(authorization,"owner","usage",req,op)

@router.post("/{id}/remove")
def remove(id:int,req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        # Kept but hidden, so a mistaken removal is still on record.
        if not c.execute("UPDATE usage_log SET removed=1 WHERE id=? AND removed=0",(id,)).rowcount: fail(404,"Unknown entry")
        return dict(id=id,removed=True)
    return mutate(authorization,"owner",f"usage-remove:{id}",req,op)


Number = Annotated[int,Field(ge=0,le=10**12,strict=True)]
Model = Annotated[str,Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9 ./_-]{0,47}$')]
Day = Annotated[str,Field(pattern=r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'),AfterValidator(lambda d:date.fromisoformat(d) and d)]     # a day that exists

# A period's first day, its pull requests, and for each model: pull requests, app lines added, app and test lines still
# there, and app lines replaced within 7 days (LOC-02).
Period = tuple[Day,Number,Annotated[list[tuple[Model,Number,Number,Number,Number,Number]],Field(max_length=40)]]

class Work(BaseModel):
    model_config = ConfigDict(extra="forbid")
    week:list[Period]=Field(max_length=60)
    month:list[Period]=Field(max_length=24)

class Counted(BaseModel):
    """What the reader counted on main (LOC-01). Numbers, dates, model names and the titles of merged changes."""
    model_config = ConfigDict(extra="forbid")
    revision:str=Field(pattern=r'^[0-9a-f]{12}$')
    at:Number
    read:Number
    joined:Number|None=None
    trend:list[tuple[Number,Number]]=Field(min_length=1,max_length=200)
    days:list[tuple[Day,Number]]=Field(max_length=4000)
    rows:list[tuple[Model,Number,Number,Number]]=Field(max_length=40)
    # The lines of each area at each point of the trend (LOC-01 v4). A reader from before it sends neither.
    areas:list[Model]|None=Field(default=None,max_length=20)
    split:list[list[Number]]|None=Field(default=None,max_length=200)
    # Each model's lines and the merge at each point (LOC-01 v5): its number, title and how many merges the point holds.
    models:list[Model]|None=Field(default=None,max_length=40)
    held:list[list[Number]]|None=Field(default=None,max_length=200)
    merges:list[tuple[Number,Annotated[str,Field(max_length=100)],Number]]|None=Field(default=None,max_length=200)

    work:Work|None=None

    @model_validator(mode="after")
    def one_row_for_each_point(self):
        if (self.areas is None)!=(self.split is None) or self.split is not None and (len(self.split)!=len(self.trend) or any(len(x)!=len(self.areas) for x in self.split)):
            raise ValueError("The split does not fit the trend")
        given = [x is not None for x in (self.models,self.held,self.merges)]
        if any(given) and (not all(given) or not len(self.held)==len(self.merges)==len(self.trend) or any(len(x) not in (0,len(self.models)) for x in self.held)):
            raise ValueError("The models and merges do not fit the trend")
        return self

# Only in memory: the reader sends it again every ten minutes, and the built count stands in until then.
followed = None

@router.post("/code")
def counted(req:Counted,authorization:str|None=Header(None)):
    global followed
    with store(False) as c: authenticate(c,authorization,"report")
    if setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
    if max(req.at,req.read)>core.now()+300: fail(422,"The count's time is in the future")
    followed = dict(req.model_dump(mode="json",exclude_none=True),checked=int(core.now()))
    return dict(accepted=True)

def built_snapshot():
    path = Path(__file__).with_name('loc.json')
    if not path.exists():
        path = path.with_name('loc-baseline.json')
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None

def code_snapshot():
    """The newer of the count made with this copy and the one the reader last sent."""
    built = built_snapshot()
    # Of two counts of one main, a reader from before LOC-02 sends the one without the work by model.
    if not followed or built and (built.get('at',0),'work' in built)>(followed['at'],'work' in followed): return built
    # A copy that shows recorded figures does not know which revision it runs.
    runs = built.get('revision') if built and not built.get('recorded') else None
    return dict(followed,built=runs)
