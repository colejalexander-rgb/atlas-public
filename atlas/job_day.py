"""What Job Search asks of the owner today (JOB-12): a few postings to decide about, the next steps, and where each application stands.

It only reads what job_store.py keeps and stores nothing, so what it leaves out of the picks is still in the list.
"""
import json
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Header, Query
import core, job_decisions, job_list, job_store
from adapters.jobsearch import gate
from adapters.jobsearch.posting import company_key
from core import authenticate, fail, store
from job_records import Moment
from job_store import lead, words_of

router = APIRouter(prefix="/v1/job-search")
GOAL,LEARNS,QUIET,SOON,SAME_WORK = 5,90,7,7,3        # picks a day, days a reason counts, days without an answer, days ahead, refusals of one kind
SENT = ("applied","recruiter_screen","interview","offer","rejected","withdrawn","closed")
OPEN = SENT[:4]
ANSWERS = ("recruiter_screen","interview","offer","rejected")     # as in JOB-01

def when(text):
    try: found = datetime.fromisoformat(text)
    except (TypeError,ValueError): return None
    return found if found.tzinfo else found.replace(tzinfo=timezone.utc)
def yearly(low,high):
    """The most a job pays in a year, or None. The older app keeps small figures as pay by the hour."""
    most = max(low or 0,high or 0)
    return None if not most else most*2080 if most<300 else most
def paid(r): return yearly(r["sal_min"],r["sal_max"]) or yearly(r["salary_min"],r["salary_max"]) or yearly(r["hourly_min"],r["hourly_max"])
FACTS = """SELECT p.id,p.location,p.salary_min,p.salary_max,r.sal_min,r.sal_max,r.senior,r.family,r.yoe,r.work_mode,r.commute_min,r.kw_hits,r.kw_missing,l.hourly_min,l.hourly_max,l.commute_min near_min
 FROM job_postings p LEFT JOIN job_ratings r ON r.id=p.id LEFT JOIN job_locals l ON l.id=p.id"""
def facts(c):
    cursor = c.execute(FACTS); names = [n for n,*_ in cursor.description]
    return {r[0]:dict(zip(names,r)) for r in cursor}

def place(r):
    """Where a job is, or nothing for one that is done from home: refusing that would refuse them all."""
    said = " ".join((r["location"] or "").casefold().split())
    return "" if r["work_mode"]=="remote" or said.startswith("remote") else said
def lessons(c,known):
    """What the owner's reasons of the last 90 days say about other postings."""
    since = datetime.fromtimestamp(core.now(),timezone.utc)-timedelta(days=LEARNS)
    pay,senior,places,kinds = 0,False,set(),{}
    for job,reasons,created in c.execute("SELECT job_id,reasons,created_at FROM job_passes WHERE active=1 AND job_id IS NOT NULL"):
        given,at = set(words_of(reasons)),when(created)
        if not at or at<since: continue
        senior = senior or "too_senior" in given
        if not (r := known.get(job)): continue
        first = lead(c,job)      # a repeat can lack what the posting shown for it says
        if "pay" in given: pay = max(pay,paid(r) or paid(known[first]) or 0)
        if "location" in given and place(r): places.add(place(r))
        if "work" in given and r["family"]: kinds.setdefault(r["family"],set()).add(first)
    kinds = {k for k,jobs in kinds.items() if len(jobs)>=SAME_WORK}
    def against(r):
        """The first of the owner's reasons that holds for this posting too, or None."""
        most = paid(r)
        if pay and most and most<=pay: return "pay"
        if senior and r["senior"]: return "too_senior"
        if place(r) in places: return "location"
        if r["family"] in kinds: return "work"
    return against

def worth(p): return p["status"]=="none" and (not p["duplicate_of"] or p["stands"]) and not p["gone"] and p["rank"] is not None and p["verdict"]!="skip" and not p["dropped"]
def decided_since(c,since):
    """Jobs that had no decision before today and have one now. Adding a job is not deciding about one (JOB-16)."""
    first = {}
    for job,what in c.execute("SELECT job_id,what FROM job_changes WHERE undone IS NULL AND at>=? AND NOT EXISTS(SELECT 1 FROM job_own o WHERE o.id=job_id AND o.at=job_changes.at) ORDER BY id",(since,)):
        before,after,*_ = json.loads(what)
        if after and not before: first.setdefault(lead(c,job),after)
    return len(first)
LIMITS = ("limit_pay","limit_years","limit_drive","limit_title")
def beyond(p,r,s):
    """The first of the owner's limits that a posting is known to be beyond, or None (JOB-13)."""
    if not s: return None
    most,drive = paid(r),r["near_min"] if p["local"] else r["commute_min"]
    if most and most<s["pay"]["floor"]: return "limit_pay"
    if r["yoe"] is not None and r["yoe"]>s["years"]["max"]: return "limit_years"
    if r["work_mode"]!="remote" and drive is not None and drive>s["commute"]["max"]: return "limit_drive"
    # As at a fetch: "senior" is let through only in the owner's own kinds of work, where the posting is known to ask for few years.
    out,senior = gate.title_exclusion(p["title"],s)
    if out or senior and (r["family"]=="adjacent" or r["yoe"] is None or r["yoe"]>s["titles"]["senior_max_years"]): return "limit_title"
def candidates(c,every,known,own):
    against,left,found = lessons(c,known),{},[]
    for p in every:
        if not worth(p): continue
        if why := beyond(p,known[p["id"]],own) or against(known[p["id"]]): left[why] = left.get(why,0)+1
        else: found.append(p)
    found.sort(key=lambda p:p["id"]); found.sort(key=lambda p:p["first_seen"],reverse=True); found.sort(key=lambda p:(p["verdict"]=="apply",p["rank"]),reverse=True)
    return found,left
def few(found,most):
    """The best of each employer. A posting without an employer's name stands for itself."""
    seen,few = set(),[]
    for p in found:
        key = company_key(p["company"]) or p["id"]
        if len(few)<most and key not in seen: seen.add(key); few.append(p)
    return few

def stages(c,row):
    """What is known of one application, in order. sure is False for a day that only says when the older app last changed it."""
    changes = [(at,json.loads(what),next((r for r in json.loads(done) if r[0]=="decisions"),None)) for at,what,done in c.execute("SELECT at,what,rows FROM job_changes WHERE job_id=? AND undone IS NULL ORDER BY id",(row["id"],))]
    changes = [change for change in changes if change[2]]
    # What stood before the owner's first change here is what the older app said.
    was = changes[0][2][2] if changes else row
    known = [dict(status="applied",at=was["applied_at"],sure=True)] if was and was["applied_at"] else []
    if was and was["status"] in SENT and not (was["status"]=="applied" and known): known.append(dict(status=was["status"],at=was["updated_at"],sure=False))
    return known+[dict(status=after,at=at,sure=True) for at,(before,after,*_),_ in changes if after!=before and after in SENT]
def next_day(text):
    # The older app let anything be typed as a date.
    try: return date.fromisoformat((text or "")[:10])
    except ValueError: return None
def lines(same,held):
    """[(decision, the posting it leads to)] of one job: what was sent, and what was saved after that. same: its postings.
    Of several decisions the last one counts, and of two made together that of the posting shown for the others."""
    by_id = {p["id"]:p for p in same}
    rows = sorted((held[id] for id in by_id if id in held),key=lambda r:(r["updated_at"] or "",not by_id[r["id"]]["duplicate_of"],r["id"]))
    if not rows or rows[-1]["status"]=="passed": return []
    last,sent = rows[-1],[r for r in rows if r["status"] in SENT]
    sent = sorted(sent,key=lambda r:bool(r["applied_at"]) or r["status"]!="closed")[-1:]      # one that only closed was never applied to
    return [(r,led_to(r,same)) for r in [*sent,*([last] if last["status"] not in SENT else [])]]
def led_to(row,same):
    """The posting a decision is about. One that had closed before the owner applied gives way to the one that was listed then (JOB-17)."""
    own,sent = next(p for p in same if p["id"]==row["id"]),row["applied_at"] if row["status"] in SENT else None
    # While the posting shown for its repeats is open, it is the one the list shows.
    if shown := next((p for p in same if p["id"]==own["duplicate_of"] and p["gone"]!="closed"),None): return shown
    if own["gone"]!="closed" or row["status"] in SENT and (not sent or own["last_seen"]>=sent): return own
    later = [p for p in same if p["first_seen"]>own["last_seen"] and (not sent or p["first_seen"]<=sent)]
    return max(later,key=lambda p:(not sent and p["gone"] is None,p["first_seen"],p["id"]),default=own)
def standings(c,every,day,since):
    """(applications, saved postings with a next step). A job has one line in each, whichever of its postings a decision is on."""
    applied,saved,ahead = [],[],datetime.combine(day,datetime.min.time(),timezone.utc)-when(since)      # ahead: from UTC to the owner's own clock
    held = {row["id"]:row for row in job_store.rows(c,"decisions")}
    # The next steps that stand for an interview (JOB-18). One whose day has passed is not late.
    talks,accepted = {},set()
    for id,steps,yes in c.execute("SELECT id,steps,json_extract(data,'$.offer.accepted') FROM job_talks"):
        talks[id] = json.loads(steps)
        if yes: accepted.add(id)
    jobs = {}
    for p in every: jobs.setdefault(p["job"],[]).append(p)
    for row,p in ((row,p) for same in jobs.values() for row,p in lines(same,held)):
        step = next_day(row["next_action_at"])
        a = dict(id=p["id"],title=p["title"],company=p["company"],status=row["status"],next_action=row["next_action"],next_day=step and step.isoformat(),days=(step-day).days if step else None,silent=0,quiet=False,
            talk=[row["next_action"],row["next_action_at"]] in talks.get(row["id"],()) and row["next_action"].startswith(("Interview","Phone screen")),accepted=row["id"] in accepted and row["next_action"] in (None,"","First day","Answer the offer"))
        if row["status"] in ("shortlisted","ready_to_apply"): saved.append(a)
        if row["status"] not in SENT: continue
        events = stages(c,row)
        # A posting that only closed was never applied to.
        if not row["applied_at"] and all(e["status"]=="closed" for e in events): continue
        last = max(filter(None,(when(row["updated_at"]),*(when(e["at"]) for e in events))))
        silent = max(0,(day-(last+ahead).date()).days)
        applied.append(dict(a,open=row["status"] in OPEN,events=events,silent=silent,quiet=row["status"]=="applied" and silent>=QUIET and (a["days"] is None or a["days"]<0)))
    applied.sort(key=lambda a:a["id"]); applied.sort(key=lambda a:a["events"][0]["at"],reverse=True); applied.sort(key=lambda a:not a["open"])
    return applied,saved
def steps(rows):
    """What to do next."""
    found = []
    for r in rows:
        days = r["days"]
        # Once the owner has accepted only the first day is left to come.
        if r["accepted"] and (days is None or days<0): continue
        kind = "after" if r["talk"] and days<0 else "late" if days is not None and days<0 else "offer" if r["status"]=="offer" and days is None else "today" if days==0 else "quiet" if r["quiet"] else "soon" if days is not None and days<=SOON else None
        if kind: found.append(dict({k:r[k] for k in ("id","title","company","status","next_action","next_day","days","silent")},kind=kind))
    order = ("after","late","offer","today","quiet","soon")
    return sorted(found,key=lambda s:(order.index(s["kind"]),s["days"] or 0,-s["silent"],s["id"]))

def own_day(day,since):
    """Refuse a day that cannot be today where the owner is."""
    if abs(when(since)-datetime.fromtimestamp(core.now(),timezone.utc))>timedelta(days=2) or abs(datetime.combine(day,datetime.min.time(),timezone.utc)-when(since))>timedelta(hours=15): fail(422,"The day on this device is not today's")
@router.get("/day")
def the_day(day:date,since:Moment,goal:int=Query(GOAL,ge=1,le=1000),authorization:str|None=Header(None)):
    """day is the owner's own date and since the moment it began, because Atlas does not know where the owner is.
    goal is how many to decide about today. For five more, the page asks for five above what is decided."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        own_day(day,since)
        every,known = job_list.shown(c),facts(c)
        _,own,problem = job_store.saved(c); own = own or {}
        found,left = candidates(c,every,known,own); decided = decided_since(c,since)
        picks,hiding = [],job_decisions.hidings(c)
        for p in few(found,max(0,goal-decided)):
            r = known[p["id"]]
            picks.append(dict(job_list.reasons(c,p),version=job_decisions.standing(c,p,hiding)["version"],new=p["first_seen"]>=since,yearly=paid(r),years=r["yoe"],mode=r["work_mode"],
                commute=r["near_min"] if p["local"] else r["commute_min"],have=words_of(r["kw_hits"]),missing=words_of(r["kw_missing"]),compared=r["kw_missing"] is not None))
        applied,saved = standings(c,every,day,since)
        reached = lambda a,which:any(e["status"] in which for e in a["events"])
        last = c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
        return dict(held=len(every),goal=goal,decided=decided,picks=picks,waiting=len(found),left_out=left,problem=problem,
            floor=own.get("pay",{}).get("floor"),your_years=own.get("rating",{}).get("experience_years"),
            way=dict(found=len(every),worth=len(found)+sum(left.values()),applied=len(applied),answered=sum(reached(a,ANSWERS) for a in applied),offers=sum(reached(a,("offer",)) for a in applied)),
            steps=steps([a for a in applied if a["open"]]+saved),applications=applied,as_of=last and last[0],newest=max((p["first_seen"] for p in every),default=None))
