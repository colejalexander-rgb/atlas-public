"""Atlas's own timed jobs on Services. SERV-05.

Every minute each job that is set up sends one reading, as a reporter outside Atlas would, so the list, its history and its
notices hold for these too. Nothing here runs, restarts or changes a job. The reasons are fixed words: no error text, name,
address or amount of a job reaches a reading. Nothing is sent while live readings are off.
"""
import asyncio, sys, uuid
from datetime import datetime
import bank, core, job_fetch, services
from core import store
from settings import setting

ACTOR = "atlas"
EVERY = 60
CATCH_UP = 30*60      # after a start, a job that is only late counts as running
COPY = 48*3600
UNREAD = "Atlas cannot read how this job is doing"

def moment(text): return datetime.fromisoformat(text).timestamp()

# One for each job. added is when it was listed, or None. Each gives None when the job is not set up, and otherwise
# when it last went well and what else is wrong. A job that never went well counts from when it was set up or listed.
def bank_sync(added):
    data = bank.status()      # a file, so the database is not held for it
    if not data["connected"]: return None
    return moment(data["last_good"] or data["since"]),None
def job_fetching(added):
    if not job_fetch.allowed(): return None
    with store(False) as c:
        if job_fetch.problem(c): return None
        last = job_fetch.state(c).get("last")
    if not last: return added or core.now(),None
    failed = last["sources"] and not any(x["ok"] for x in last["sources"])
    return moment(last["at"]),"Every source of the last run failed" if failed else None
def job_copy(added):
    with store(False) as c: row = c.execute("SELECT finished FROM job_import WHERE one=2").fetchone()
    # An import made once, long ago, does not mean that a copy comes every day.
    if added is None and (not row or core.now()-row[0]>COPY): return None
    return row[0] if row else added,None
def pr_reader(added):
    with store(False) as c:
        heard, = c.execute("SELECT max(tried) FROM change_latest JOIN change_projects USING(repo) WHERE simulated=0").fetchone()
    return None if heard is None else (heard,None)

# An ID, a name, the check, how long it may go without going well, and the words for that.
JOBS = (("atlas-bank-sync","Bank sync",bank_sync,13*3600,"No good sync for 13 hours"),
    ("atlas-job-fetch","Job fetching",job_fetching,25*3600,"No finished run for 25 hours"),
    ("atlas-job-copy","Job Search daily copy",job_copy,COPY,"No copy for 48 hours"),
    ("atlas-pull-requests","Pull request reader",pr_reader,3600,"Nothing heard from it for an hour"))

def judge(good,wrong,limit,late,before,catching_up):
    """The state and the reason. before is the state that was sent last."""
    if wrong: return "unhealthy",wrong
    # What was already not well before the start stays so. Calling it running would tell of a recovery that did not happen.
    if core.now()-good<=limit or catching_up and before not in ("stopped","unhealthy"): return "running",None
    return "stopped",late

def send(id,name,state,reason):
    with store() as c:
        row = c.execute("SELECT retired FROM services WHERE id=?",(id,)).fetchone()
        if not row: services.add(c,id,name,None,None,0)
        elif row[0] is not None: return
        services.take(c,ACTOR,services.Report(request_id=uuid.uuid4().hex,service=id,simulated=False,state=state,reason=reason,observed_at=services.iso(core.now())))

def said(error): print("Atlas job reading failed:",type(error).__name__,file=sys.stderr)
def turn(catching_up):
    """Send one reading for each job. One that fails holds up no other."""
    if setting("LIVE_STATUS")!="on": return
    with store(False) as c:
        listed = {r[0]:r[1:] for r in c.execute("SELECT id,added,retired,state FROM services LEFT JOIN service_latest ON service=id")}
    for id,name,check,limit,late in JOBS:
        added,retired,before = listed.get(id,(None,None,None))
        if retired is not None: continue
        try:
            try:
                if not (found := check(added)): continue
                state,reason = judge(*found,limit,late,before,catching_up)
            except Exception as error:
                said(error)
                if added is None: continue      # it may never have been set up
                state,reason = "unknown",UNREAD
            send(id,name,state,reason)
        except Exception as error: said(error)

class Watch:
    """One run of Atlas. A silence too long between two turns means that the computer slept, which counts as a new start."""
    def __init__(self): self.woke = self.turned = core.now()
    def tick(self):
        now = core.now()
        if now-self.turned>services.MAX_AGE: self.woke = now
        self.turned = now
        turn(now-self.woke<CATCH_UP)

async def forever():
    watch = Watch()
    while True:
        # The first turn is at once, so a job is heard from before the alerts ask for it.
        try: await asyncio.to_thread(watch.tick)
        except Exception as error: said(error)
        await asyncio.sleep(EVERY)
