"""How much of a weekly allowance agents may use now, measured from dated readings and forecast to the reset.

The gauge only holds work back. It never switches a provider on, clears a pause or starts anything, and a
reading it cannot trust allows nothing. It is checked when an attempt starts, not while one runs.
"""
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from fastapi import APIRouter, Header
from pydantic import Field
import checks, core, costs
from core import Rev, fail, mutate
from pauses import Name

router = APIRouter(prefix="/v1/fuel")
DAY = 86400
WEEK = 7*DAY
MAX_AGE = 3600        # an older reading may miss what the owner has used since
SHORT_KEEP = 10       # percent of the five-hour limit
WINDOW = 28*DAY       # how far back use is measured
SAME_WEEK = 600       # seconds two readings of one reset time may differ
MIN_HOURS,MIN_JOBS = 24,5
UNMEASURED_JOB = 5    # percent of the week one job counts as until enough are measured
CAREFUL = 1.5         # a measured job counts as this much more
LEAST_JOB = 1         # and never as less than this, because accounts show rounded figures
KEEP = ("keep_early","keep_middle","keep_last")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS fuel(provider TEXT PRIMARY KEY, revision INTEGER NOT NULL, enabled INTEGER NOT NULL,
        keep_early REAL NOT NULL, keep_middle REAL NOT NULL, keep_last REAL NOT NULL)""")
    for name in Name.__args__: c.execute("INSERT OR IGNORE INTO fuel VALUES(?,1,0,40,20,5)",(name,))

class Settings(Rev):
    enabled:bool
    keep_early:float=Field(ge=0,le=100)
    keep_middle:float=Field(ge=0,le=100)
    keep_last:float=Field(ge=0,le=100)

def kept(settings,remaining):
    """Percent of the week that stays free, by the seconds left until the reset."""
    return settings["keep_early" if remaining>3*DAY else "keep_middle" if remaining>DAY else "keep_last"]
def when(t): return datetime.fromtimestamp(t,timezone.utc).strftime("%d %b %H:%M UTC")

def jobs(c,name,now):
    """When each agent job or check on this provider began and ended. Work recorded by hand is the owner's own use.
    A job still running has no end. One whose worker died ended when its lease ran out."""
    return [(began,(None if now<expires else expires) if outcome=="running" else began+(ms or 0)/1000) for began,ms,outcome,expires in c.execute("""SELECT l.started,a.duration_ms,a.outcome,l.expires
        FROM worker_leases l JOIN attempts a ON a.task=l.task AND a.number=l.attempt WHERE l.adapter=? AND l.started>?""",(name,now-WINDOW-DAY))]+checks.runs(c,name,now-WINDOW-DAY)
def measure(c,name,now,read=None):
    """Percent of the week the owner uses per day, percent per job, this week's pace and the jobs since the reading at read. None is unknown."""
    seen = c.execute("""SELECT observed,allowance_left_pct,resets_at FROM cost_readings WHERE provider=? AND allowance_left_pct IS NOT NULL
        AND resets_at IS NOT NULL AND observed>? ORDER BY observed,seq""",(name,now-WINDOW)).fetchall()
    seen = list({row[0]:row for row in seen}.values())      # of two readings at one time, the later entry corrects the first
    ran = jobs(c,name,now)
    begins,ends = sorted(b for b,_ in ran),sorted(e for _,e in ran if e is not None)
    quiet = busy = hours = busy_hours = week = week_hours = 0; ended = 0
    for (t0,left0,reset0),(t1,left1,reset1) in zip(seen,seen[1:]):
        # Across a reset, or when an allowance was refilled, the difference says nothing about use.
        if t1<=t0 or abs(reset1-reset0)>SAME_WEEK or t1>=reset0 or left1>left0: continue
        used,span = left0-left1,(t1-t0)/3600
        if abs(reset1-seen[-1][2])<=SAME_WEEK: week += used; week_hours += span
        over = bisect_right(ends,t0)
        if bisect_left(begins,t1)>over:      # more had begun by its end than were over at its start
            busy += used; busy_hours += span; ended += bisect_right(ends,t1)-over
        else: quiet += used; hours += span
    owner = quiet/hours*24 if hours>=MIN_HOURS else None
    job = max(0,busy-(owner or 0)/24*busy_hours)/ended if ended>=MIN_JOBS else None
    return dict(owner_pct_per_day=owner,job_pct=job,jobs_measured=ended,
        jobs_since_reading=0 if read is None else len(ran)-bisect_left(ends,read),pace_pct_per_day=week/week_hours*24 if week_hours>=MIN_HOURS else None)

def decide(settings,week,short,use,now):
    """What the gauge says now. A value it cannot know is None."""
    out = dict(may_start=False,why="",kept_pct=None,usable_pct=None,job_counts_as_pct=None,resets_at_epoch=None,opens_at_epoch=None,left_at_reset_pct=None,runs_out_at_epoch=None)
    left,read,reset = week or (None,None,None)
    job = out["job_counts_as_pct"] = UNMEASURED_JOB if use["job_pct"] is None else max(LEAST_JOB,use["job_pct"]*CAREFUL)
    if not week: problem = "Nobody has read the weekly allowance yet"
    elif reset is None: problem = "The last allowance reading has no reset time"
    elif now>=reset: problem = "The week has reset since the last allowance reading"
    elif read>now: problem = "The last allowance reading is dated ahead of Atlas's clock"
    elif now-read>MAX_AGE: problem = "The last allowance reading is more than an hour old"; out["resets_at_epoch"] = reset      # what is left may have changed, the reset has not
    else:
        problem = None
        per_day = use["owner_pct_per_day"] or 0
        since = use["jobs_since_reading"]; left = max(0,left-since*job); room = left-job
        def keep(t): return min(100,max(kept(settings,reset-t),per_day*(reset-t)/DAY))
        if use["owner_pct_per_day"] is not None: out["left_at_reset_pct"] = max(0,left-per_day*(reset-now)/DAY)
        pace = use["pace_pct_per_day"]
        if pace and read+week[0]/pace*DAY<reset: out["runs_out_at_epoch"] = read+week[0]/pace*DAY
        low = bool(short and now<short[2] and short[0]<=SHORT_KEEP)
        out.update(resets_at_epoch=reset,kept_pct=keep(now),usable_pct=0 if low or room<=keep(now) else left-keep(now))
        if low or room<=keep(now):
            begin = short[2] if low else now
            # With nothing else used, the amount kept falls at the two steps and as the owner's remaining days run down.
            later = {reset-3*DAY,reset-DAY,*([reset-room/per_day*DAY+1] if per_day else [])}
            out["opens_at_epoch"] = next((t for t in (begin,*sorted(t for t in later if t>begin)) if t<reset and room>keep(t)),max(reset,begin))
            out["why"] = f"The five-hour limit is nearly used up. It resets {when(short[2])}" if low else \
                f"{'About ' if since else ''}{left:.3g}% of the week is left{f' after {since} job{"s"[:since>1]} since the reading' if since else ''}. {keep(now):.3g}% is kept for the owner and a job may take {job:.2g}%"
        else: out.update(may_start=True,why=f"Agents may use {left-keep(now):.3g}% of the week now")
    if problem: out["why"] = problem
    if not settings["enabled"]: out.update(may_start=True,why="The fuel gauge is off",opens_at_epoch=None)
    return out

def week_began(c,name):
    """When the week now running began, by the last reset anyone recorded, however old. None if there is none."""
    last,now = costs.latest(c,name,"resets_at"),core.now()
    return last and (last[0]-WEEK if now<last[0] else now-(now-last[0])%WEEK)
def show(c,name):
    revision,enabled,*keep = c.execute(f"SELECT revision,enabled,{','.join(KEEP)} FROM fuel WHERE provider=?",(name,)).fetchone()
    week = costs.latest(c,name,"allowance_left_pct","resets_at")
    settings,use = dict(enabled=bool(enabled),**dict(zip(KEEP,keep))),measure(c,name,core.now(),week and week[1])
    return dict(provider=name,revision=revision,**settings,**use,simulated=True,week_began_epoch=week_began(c,name),**decide(settings,
        week,costs.latest(c,name,"short_left_pct","short_resets_at"),use,core.now()))
def halfway(c,name,keep=50):
    """Why a text of the owner's own may not go to this provider now, or None: less than keep percent of the week is left, or nobody knows. It counts with the gauge off too."""
    week = costs.latest(c,name,"allowance_left_pct","resets_at")
    g = decide(dict(enabled=True,**dict.fromkeys(KEEP,keep)),week,costs.latest(c,name,"short_left_pct","short_resets_at"),measure(c,name,core.now(),week and week[1]),core.now())
    return None if g["may_start"] else g["why"]
def view(c): return [show(c,n) for n in Name.__args__]
def may_run(c,name):
    if not c.execute("SELECT enabled FROM fuel WHERE provider=?",(name,)).fetchone()[0]: return
    g = show(c,name)
    if not g["may_start"]: fail(409,g["why"])

@router.post("/{name}")
def change(name:Name,req:Settings,authorization:str|None=Header(None)):
    if not req.keep_early>=req.keep_middle>=req.keep_last: fail(422,"The amount kept cannot grow as the reset comes closer")
    def op(c,actor):
        if show(c,name)["revision"]!=req.revision: fail(409,"The fuel gauge changed. Refresh first")
        c.execute("UPDATE fuel SET revision=revision+1,enabled=?,keep_early=?,keep_middle=?,keep_last=? WHERE provider=?",
                  (req.enabled,req.keep_early,req.keep_middle,req.keep_last,name))
        return show(c,name)
    return mutate(authorization,"owner",f"fuel:{name}",req,op)
