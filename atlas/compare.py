"""ChatGPT/Codex beside Claude Code for one month (roadmap AG5b).

Subscription cost is every paid period's share of the month, from dated readings and never from estimates. The API equivalent is a separate
figure: tokens typed into the usage log priced at the newest dated rate. Ledger attempts are simulated.
A feature handed between providers is counted once in the combined figure and listed as mixed.
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, authenticate, fail, mutate, store
from pauses import Name

router = APIRouter(prefix="/v1/compare")
MOST = 10**6

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS api_rates(provider TEXT NOT NULL, observed REAL NOT NULL, fresh INTEGER NOT NULL, cached INTEGER NOT NULL, output INTEGER NOT NULL)")

class Rate(Request):
    provider:Name
    observed_at:core.When
    # Cents per million tokens, as published on the day it was read.
    fresh_cents:int=Field(ge=0,le=MOST)
    cached_cents:int=Field(ge=0,le=MOST)
    output_cents:int=Field(ge=0,le=MOST)

def bounds(month):
    year,m = map(int,month.split("-"))
    start = datetime(year,m,1,tzinfo=timezone.utc)
    end = datetime(year+m//12,m%12+1,1,tzinfo=timezone.utc)
    return start.timestamp(),end.timestamp()

def paid(c,name,start,end):
    """What the paid periods cost inside this month, or None if any day so far has no reading.

    A period costs the same each day. Each day is priced once, by the newest reading that covers it, so a
    correction replaces what it covers and overlapping periods are not added together. Days are whole: a
    period typed as midnight in the owner's time zone starts and ends on the nearest UTC day.
    """
    day = lambda t: round(t/86400)
    first,last,today = day(start),day(end),int(core.now()//86400)
    free,total = [(first,last)],0
    for cents,began,ends in c.execute("""SELECT cost_cents,period_start,period_end FROM cost_readings WHERE provider=? AND cost_cents IS NOT NULL
            AND period_end>period_start ORDER BY observed DESC, seq DESC""",(name,)):
        began = day(began); ends = max(began+1,day(ends))
        left = []
        for a,b in free:
            x,y = max(a,began),min(b,ends)
            if x>=y: left.append((a,b)); continue
            total += cents*(y-x)/(ends-began)
            left += [(p,q) for p,q in ((a,x),(y,b)) if p<q]
        free = left
    # A month still to come has no days so far, so all of it must be covered.
    needed = last if today<first else min(last,today+1)
    return None if any(a<needed for a,_ in free) else round(total)

def view(c,month=None):
    month = month or datetime.fromtimestamp(core.now(),timezone.utc).strftime("%Y-%m")
    start,end = bounds(month)
    attempts = {}
    for task,number,provider,outcome,at in c.execute("SELECT task,number,provider,outcome,recorded_at FROM attempts ORDER BY task,number"):
        attempts.setdefault(task,[]).append((number,provider,outcome,at))
    accepted = [t for t, in c.execute("SELECT id FROM tasks WHERE status='accepted' AND accepted_at>=? AND accepted_at<?",(start,end))]
    used = {t:{p for _,p,o,_ in attempts.get(t,[]) if o!="paused" and p in Name.__args__} for t in accepted}
    providers,costs = [],[]
    for name in Name.__args__:
        inside,retries,rework = [],0,0
        for rows in attempts.values():
            passed = next((n for n,_,o,_ in rows if o=="passed"),None)
            for n,p,o,at in rows:
                if p!=name or at is None or not start<=at<end or o in ("running","paused"): continue
                inside.append(o); retries += n>1; rework += passed is not None and n>passed
        cost = paid(c,name,start,end)
        rate = c.execute("SELECT fresh,cached,output FROM api_rates WHERE provider=? AND observed<? ORDER BY observed DESC, rowid DESC LIMIT 1",(name,end)).fetchone()
        typed = c.execute("SELECT fresh_tokens,cached_tokens,output_tokens FROM usage_log WHERE removed=0 AND provider=? AND observed>=? AND observed<?",(name,start,end)).fetchall()
        known = rate and typed and all(v is not None for row in typed for v in row)
        costs.append(cost)
        providers.append(dict(provider=name,attempts=len(inside),failed=sum(o in ("failed","interrupted") for o in inside),retries=retries,rework=rework,
            accepted_alone=sum(used[t]=={name} for t in accepted),subscription_cents=cost,
            api_equivalent_cents=round(sum(v*r for row in typed for v,r in zip(row,rate))/1e6) if known else None,typed_entries=len(typed)))
    spend = None if None in costs else sum(costs)
    undated = sum(at is None for rows in attempts.values() for _,_,_,at in rows)
    return dict(month=month,providers=providers,undated_attempts=undated,
        combined=dict(accepted=len(accepted),mixed=sum(len(used[t])>1 for t in accepted),subscription_cents=spend,
                      cost_per_feature_cents=round(spend/len(accepted)) if spend is not None and accepted else None))

@router.post("/rate")
def rate(req:Rate,authorization:str|None=Header(None)):
    if req.observed_at.timestamp()>core.now()+60: fail(422,"A rate cannot be from the future")
    def op(c,actor):
        c.execute("INSERT INTO api_rates VALUES(?,?,?,?,?)",(req.provider,req.observed_at.timestamp(),req.fresh_cents,req.cached_cents,req.output_cents))
        return dict(provider=req.provider,saved=True)
    return mutate(authorization,"owner","rate",req,op)

@router.get("")
def compare(month:str|None=None,authorization:str|None=Header(None)):
    import re
    if month is not None and not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])",month): fail(422,"Write the month as 2026-12")
    with store(False) as c:
        authenticate(c,authorization,"read")
        return view(c,month)
