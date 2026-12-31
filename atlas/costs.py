"""What each provider's subscription costs and has left, from dated readings the owner types in
or a reader the owner has named sends (allowance.py).

Atlas never asks a provider for these. A figure with a missing part is unknown, not zero or an estimate.
"""
from datetime import datetime, timezone
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, add_columns, fail, mutate
from pauses import Name

router = APIRouter(prefix="/v1/costs")
WINDOW = 30*86400

def tables(c):
    add_columns(c,"tasks",accepted_at="REAL")
    add_columns(c,"attempts",effort="TEXT")
    c.execute("""CREATE TABLE IF NOT EXISTS cost_readings(seq INTEGER PRIMARY KEY, provider TEXT NOT NULL, observed REAL NOT NULL,
        allowance_left_pct REAL, resets_at REAL, cost_cents INTEGER, period_start REAL, period_end REAL)""")
    add_columns(c,"cost_readings",short_left_pct="REAL",short_resets_at="REAL")   # the five-hour limit, where a plan has one
    # A reader sends one every few minutes for years, and what is asked for is the newest. A figure that is seldom given has an index of its own.
    c.execute("CREATE INDEX IF NOT EXISTS cost_readings_newest ON cost_readings(provider,observed)")
    for seldom in ("cost_cents","short_left_pct"): c.execute(f"CREATE INDEX IF NOT EXISTS cost_readings_{seldom} ON cost_readings(provider,observed) WHERE {seldom} IS NOT NULL")
    c.execute("CREATE TABLE IF NOT EXISTS pause_log(provider TEXT NOT NULL, began REAL NOT NULL, ended REAL)")
def paused(c,name):
    if not c.execute("SELECT 1 FROM pause_log WHERE provider=? AND ended IS NULL",(name,)).fetchone():
        c.execute("INSERT INTO pause_log VALUES(?,?,NULL)",(name,core.now()))
def resumed(c,name): c.execute("UPDATE pause_log SET ended=? WHERE provider=? AND ended IS NULL",(core.now(),name))

class Reading(Request):
    provider:Name
    observed_at:core.When
    allowance_left_pct:float|None=Field(default=None,ge=0,le=100)
    resets_at:core.When|None=None
    cost_cents:int|None=Field(default=None,ge=0,le=10_000_000)
    period_start:core.When|None=None
    period_end:core.When|None=None
    short_left_pct:float|None=Field(default=None,ge=0,le=100)
    short_resets_at:core.When|None=None
    added:ClassVar=("short_left_pct","short_resets_at")

def latest(c,name,column,*more):
    """The newest observation that has this value, so a partial reading does not erase the rest."""
    return c.execute(f"SELECT {','.join((column,'observed',*more))} FROM cost_readings WHERE provider=? AND {column} IS NOT NULL ORDER BY observed DESC, seq DESC LIMIT 1",(name,)).fetchone()
def features(c,name,start,end):
    """Accepted tasks whose passing attempt used this provider. Unknown if any has no date."""
    dates = [d for d, in c.execute("""SELECT accepted_at FROM tasks t WHERE status='accepted' AND ?=(SELECT provider FROM attempts
        WHERE task=t.id AND outcome='passed' ORDER BY number DESC LIMIT 1)""",(name,))]
    return None if None in dates else sum(start<=d<end for d in dates)
def show(c,name):
    now = core.now()
    seen = c.execute("SELECT max(observed) FROM cost_readings WHERE provider=?",(name,)).fetchone()[0]
    left,reset = latest(c,name,"allowance_left_pct","resets_at"),latest(c,name,"resets_at")
    # After a reset the old percentage describes an allowance that no longer exists.
    current = left and (left[2] is None or now<left[2])
    cost = latest(c,name,"cost_cents","period_start","period_end")
    accepted = features(c,name,cost[2],cost[3]) if cost else None
    blocked = sum(max(0,(now if e is None else e)-max(b,now-WINDOW)) for b,e in c.execute("SELECT began,ended FROM pause_log WHERE provider=?",(name,)))
    iso = lambda t: None if t is None else datetime.fromtimestamp(t,timezone.utc).isoformat()
    return dict(provider=name,reading_at=iso(seen),allowance_left_pct=left[0] if current else None,allowance_read_at=iso(left and left[1]),
        resets_at_epoch=reset[0] if reset and reset[0]>now else None,cost_cents=cost and cost[0],period_start=iso(cost and cost[2]),period_end=iso(cost and cost[3]),
        accepted_in_period=accepted,cost_per_feature_cents=round(cost[0]/accepted) if accepted else None,blocked_seconds=round(blocked),
        efforts={e or "unknown":n for e,n in c.execute("SELECT effort,count(*) FROM attempts WHERE provider=? GROUP BY effort",(name,))})
def view(c): return [show(c,n) for n in Name.__args__]

@router.post("/reading")
def reading(req:Reading,authorization:str|None=Header(None)):
    if req.observed_at.timestamp()>core.now()+60: fail(422,"A reading cannot be from the future")
    if req.allowance_left_pct is None and req.resets_at is None and req.cost_cents is None and req.short_left_pct is None: fail(422,"This reading has no values")
    if (req.short_left_pct is None)!=(req.short_resets_at is None): fail(422,"The five-hour limit needs both what is left and when it resets")
    if (req.cost_cents is None)!=(req.period_start is None) or (req.cost_cents is None)!=(req.period_end is None): fail(422,"A cost needs the period it paid for")
    if req.period_start and req.period_start>=req.period_end: fail(422,"The period ends before it starts")
    def op(c,actor):
        at = lambda t: t and t.timestamp()
        seen = min(at(req.observed_at),core.now())      # a clock a few seconds ahead must not hide the next reading
        c.execute("INSERT INTO cost_readings(provider,observed,allowance_left_pct,resets_at,cost_cents,period_start,period_end,short_left_pct,short_resets_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (req.provider,seen,req.allowance_left_pct,at(req.resets_at),req.cost_cents,at(req.period_start),at(req.period_end),req.short_left_pct,at(req.short_resets_at)))
        return show(c,req.provider)
    return mutate(authorization,"owner","reading",req,op)
