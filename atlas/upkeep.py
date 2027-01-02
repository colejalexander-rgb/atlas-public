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
SPARE = 3600          # how long after its next turn a job that tried once may still be catching up
UNDER_WAY = job_fetch.RUN+300      # a try this young may still be running
DOUBT = 72*3600       # this long without going well, and one failed try is enough
COPY = 48*3600
UNREAD = "Atlas cannot read how this job is doing"

def moment(text): return datetime.fromisoformat(text).timestamp()

# One for each job. added is when it was listed, or None. Each gives None when the job is not set up, and otherwise
# when it last went well, what else is wrong, and when it began to try lately, where that is kept.
# A job that never went well counts from when it was set up or listed.
def bank_sync(added):
    data = bank.status()      # a file, so the database is not held for it
    if not data["connected"]: return None
    return moment(data["last_good"] or data["since"]),None,bank.times(bank.load())
def job_fetching(added):
    if not job_fetch.allowed(): return None
    with store(False,patient=True) as c:
        if job_fetch.problem(c): return None
        data = job_fetch.state(c)
    last,tries = data.get("last"),job_fetch.times(data)
    if not last: return added or core.now(),None,tries
    asked = [x for x in last["sources"] if x.get("asked") is not False and x.get("why")!="asked a short time ago"]      # the others say nothing of this run
    failed = asked and not any(x["ok"] for x in asked)
    return moment(last["at"]),"Every source of the last run failed" if failed else None,tries
def job_copy(added):
    with store(False,patient=True) as c: row = c.execute("SELECT finished FROM job_import WHERE one=2").fetchone()
    # An import made once, long ago, does not mean that a copy comes every day.
    if added is None and (not row or core.now()-row[0]>COPY): return None
    return row[0] if row else added,None,()
def allowance_reader(added):
    # The time of its last reading. A restore forgets which sign-in was the reader and keeps this, so a reader that was
    # not set up again on a new computer is still told.
    with store(False,patient=True) as c: heard, = c.execute("SELECT max(sent) FROM allowance_readers").fetchone()
    if heard is None or added is None and core.now()-heard>COPY: return None
    return heard,None,()
def pr_reader(added):
    with store(False,patient=True) as c:
        heard, = c.execute("SELECT max(tried) FROM change_latest JOIN change_projects USING(repo) WHERE simulated=0").fetchone()
    return None if heard is None else (heard,None,())

# An ID, a name, the check, how long it may go without going well, how often it tries by itself, and the words for late.
JOBS = (("atlas-bank-sync","Bank sync",bank_sync,13*3600,bank.EVERY,"No good sync for 13 hours"),
    ("atlas-job-fetch","Job fetching",job_fetching,25*3600,job_fetch.EVERY,"No finished run for 25 hours"),
    ("atlas-job-copy","Job Search daily copy",job_copy,COPY,0,"No copy for 48 hours"),
    ("atlas-pull-requests","Pull request reader",pr_reader,3600,0,"Nothing heard for an hour, so pull requests and line counts stand still"),
    ("atlas-allowance","Allowance reader",allowance_reader,3600,0,"Nothing heard for an hour, so the allowance figures stand still"))

def judge(good,wrong,tries,limit,every,late,told,catching_up):
    """The state and the reason. told is whether it is already told as not well."""
    if wrong: return "unhealthy",wrong
    if core.now()-good<=limit: return "running",None
    # One failed try is not enough: after a night off the second is only due at the job's next turn, and then needs time to end.
    # Old tries are forgotten after a day, so a computer that is on for a few hours a day would show one for ever without DOUBT.
    since = [t for t in tries if t>good]
    missed = [t for t in since if core.now()-t>UNDER_WAY]
    once = since and len(missed)<2 and core.now()-since[-1]<=every+SPARE and core.now()-good<=DOUBT
    # What is told already stays so. Calling it running would tell of a recovery that did not happen.
    if not told and (catching_up or once): return "running",None
    return "stopped",late

def send(id,name,state,reason):
    with store() as c:
        row = c.execute("SELECT retired FROM services WHERE id=?",(id,)).fetchone()
        if not row: services.add(c,id,name,None,None,0)
        elif row[0] is not None: return
        services.take(c,ACTOR,services.Report(request_id=uuid.uuid4().hex,service=id,simulated=False,state=state,reason=reason,observed_at=services.iso(core.now())),notice=False)      # the check every 30 seconds tells them together

def said(job,error): print("Atlas job reading failed:",job,type(error).__name__,file=sys.stderr)
def turn(catching_up):
    """Send one reading for each job. One that fails holds up no other."""
    if setting("LIVE_STATUS")!="on": return
    with store(False,patient=True) as c:
        listed = {r[0]:r[1:] for r in c.execute("SELECT id,added,retired FROM services")}
        # The alerts remember a problem across a restart, a restore and a minute in which the job could not be read.
        told = {s for s, in c.execute("SELECT source FROM alerts WHERE key='state' AND told='problem' AND clear_since IS NULL")}
    for id,name,check,limit,every,late in JOBS:
        added,retired = listed.get(id,(None,None))
        if retired is not None: continue
        try:
            try:
                if not (found := check(added)): continue
                state,reason = judge(*found,limit,every,late,"service:"+id in told,catching_up)
            except Exception as error:
                said(id,error)
                if added is None: continue      # it may never have been set up
                state,reason = "unknown",UNREAD
            send(id,name,state,reason)
        except Exception as error: said(id,error)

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
        except Exception as error: said("all",error)
        await asyncio.sleep(EVERY)
