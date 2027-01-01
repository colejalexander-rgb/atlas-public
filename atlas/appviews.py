"""Read-only pages for Job Search, GigCheck and Finance. Each runs its real module on sample data in memory."""
import importlib.util, json
from contextlib import closing
from datetime import date
from pathlib import Path
from fastapi import APIRouter, Header
from adapters.jobsearch.jobsearch import Tracker, calendar_day, screen
from adapters.jobsearch.report import followups, profiles, weekly
from core import authenticate, fail, sensible, store
from insights import ROOT, module

router = APIRouter(prefix="/v1/apps")
SAMPLES = Path(__file__).parent/"adapters/jobsearch/synthetic_jobs.json"
APPLIED,FOLLOW_UP = "2026-12-28","2027-01-04"
# Follow-ups on the two sample jobs not applied for: a day late and a day early at the sample date.
OTHERS = ("2027-01-03","2027-01-05")
BANK = """date,amount,description
2026-12-01,1200.00,Sample income
2026-12-03,-25.00,Same purchase
2026-12-03,-25.00,Same purchase
2026-12-04,-500.00,Sample rent
"""
AS_OF,MONTHLY_TARGET = "2026-12-28",250000
BILLS = [dict(name="rent",day=4,cents=50000),dict(name="phone",day=20,cents=4000),dict(name="insurance",day=29,cents=9500)]
INCOME = [dict(name="pay",day=15,cents=120000)]

def bills():
    spec = importlib.util.spec_from_file_location("bills",ROOT/"apps/finance/bills.py")
    found = importlib.util.module_from_spec(spec); spec.loader.exec_module(found)
    return found

def jobs(as_of=FOLLOW_UP):
    samples = [j for j in json.loads(SAMPLES.read_text()) if j.get("synthetic")]
    t = Tracker(":memory:")
    with closing(t.db):
        rows = []
        for j in samples:
            s = screen(j); t.add(j,APPLIED)
            rows.append(dict(key=s["key"],company=s["company"],title=s["title"],lane=s["lane"],score=s["score"],salary_min=s["salary_min"],salary_max=s["salary_max"],
                             reasons=s["reject"]+s["review"],warnings=s["warnings"],profiles=profiles(j),stage="found"))
        ready = next(r for r in rows if r["lane"]=="ready"); ready["stage"] = "applied"
        t.event(ready["key"],"sample-apply","applied",APPLIED,"DEMO",FOLLOW_UP)
        for n,(r,day) in enumerate(zip((r for r in rows if r is not ready),OTHERS)): t.event(r["key"],f"sample-check-{n}","found",APPLIED,next_action_at=day)
        s,split,weeks = t.summary(as_of),followups(t,as_of),weekly(t,as_of)
    row,today = {r["key"]:r for r in rows},date.fromisoformat(as_of)
    # Enough to act on without looking the job up: who, how late, how far it got and what is still open.
    def named(due):
        for d in due:
            r = row[d["job_key"]]
            yield dict(title=r["title"],date=d["next_action_at"],company=r["company"],stage=r["stage"],days_late=(today-date.fromisoformat(d["next_action_at"][:10])).days,open=r["reasons"])
    return dict(tracked=s["tracked"],applied=s["applications_recorded"],as_of=as_of,list=rows,weeks=weeks,
                due=list(named(s["followups_due"])),overdue=list(named(split["overdue"])),due_today=list(named(split["due_today"])))

def gigcheck():
    bridge = module("bridge")
    with closing(module("finance").db()) as c:
        bridge.setup(c)
        bridge.import_csv(c,(ROOT/"apps/bridge/sample-GigCheck-shifts.csv").read_text())
        rows = [dict(id=i,**{k:v for k,v in json.loads(p).items() if k in ("date","app","payCents","vehicleCents","tollCents","preTaxCents","spendableCents","hourlyCents","miles100","minutes100")})
                for i,p in c.execute("SELECT shift_id,payload FROM gc_bridge_shifts")]
        return dict(shifts=sorted(rows,key=lambda r:(r["date"],r["id"]),reverse=True),totals=bridge.summarize(c))

def finance(gig_cents):
    f,b = module("finance"),bills()
    with closing(f.db()) as c:
        f.import_csv(c,"synthetic-checking","example",BANK,"2026-12-01","2026-12-31")
        books = f.reconcile(c,"synthetic-checking","2026-12-01","2026-12-31","1500","2150")
        due = b.match(c,"synthetic-checking",BILLS,"2026-12-01","2026-12-31",AS_OF)
        return dict(reconciliation=books,as_of=AS_OF,bills=due,
            runway=b.runway(books["calculated_ending"],BILLS,INCOME,AS_OF,matched=due),
            gig=b.target(gig_cents,MONTHLY_TARGET),
            transactions=[dict(date=d,amount=a,description=t) for d,a,t in c.execute("SELECT posted,amount,description FROM tx ORDER BY posted DESC, identity")],
            loan=f.loan(8000,".07",200),loan_extra=f.loan(8000,".07",200,100))

@router.get("")
def apps(as_of:str=FOLLOW_UP,authorization:str|None=Header(None)):
    """as_of moves the Job Search sample to another day. Nothing reads the clock."""
    with store(False) as c: authenticate(c,authorization,"read")
    try: sensible(calendar_day(as_of))
    except ValueError: fail(422,"Write as_of as YYYY-MM-DD")
    gig = gigcheck()
    return dict(simulated=True,jobs=jobs(as_of),gigcheck=gig,finance=finance(gig["totals"]["spendableCents"]))
