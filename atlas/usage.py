"""AI usage by task: the attempt ledger beside entries the owner types in for work done outside Atlas.

Metadata only, never prompts or output. The two sources are never added together, because the owner
may have typed in what the ledger holds too. A value nobody gave is unknown, and so is any total that includes it.
"""
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, add_columns, fail, mutate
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


def code_snapshot():
    import json
    from pathlib import Path
    path = Path(__file__).with_name('loc.json')
    if not path.exists():
        path = path.with_name('loc-baseline.json')
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None
