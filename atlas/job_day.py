"""What Job Search asks of the owner today (JOB-12): a few postings to decide about, the next steps, and where each application stands.

It only reads what job_search.py keeps and stores nothing, so what it leaves out of the picks is still in the list.
"""
import json
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Header, Query
import core, job_search
from adapters.jobsearch.posting import company_key
from core import authenticate, fail, store
from job_records import Moment
from job_search import lead, words_of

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

def place(text): return " ".join((text or "").casefold().split())
def lessons(c,known):
    """What the owner's reasons of the last 90 days say about other postings."""
    since = datetime.fromtimestamp(core.now(),timezone.utc)-timedelta(days=LEARNS)
    pay,senior,places,kinds = 0,False,set(),{}
    for job,reasons,created in c.execute("SELECT job_id,reasons,created_at FROM job_passes WHERE active=1 AND job_id IS NOT NULL"):
        given,at = set(words_of(reasons)),when(created)
        if not at or at<since: continue
        senior = senior or "too_senior" in given
        if not (r := known.get(job)): continue
        if "pay" in given: pay = max(pay,paid(r) or 0)
        if "location" in given and place(r["location"]) and r["work_mode"]!="remote": places.add(place(r["location"]))
        if "work" in given and r["family"]: kinds.setdefault(r["family"],set()).add(lead(c,job))
    kinds = {k for k,jobs in kinds.items() if len(jobs)>=SAME_WORK}
    def against(r):
        """The first of the owner's reasons that holds for this posting too, or None."""
        most = paid(r)
        if pay and most and most<=pay: return "pay"
        if senior and r["senior"]: return "too_senior"
        if place(r["location"]) in places and r["work_mode"]!="remote": return "location"
        if r["family"] in kinds: return "work"
    return against

def worth(p): return p["status"]=="none" and not p["duplicate_of"] and p["active"] and p["link_status"] not in ("closed","broken") and p["rank"] is not None and p["verdict"]!="skip" and not p["dropped"]
def decided_since(c,since):
    """Jobs that had no decision before today and have one now."""
    first = {}
    for job,what in c.execute("SELECT job_id,what FROM job_changes WHERE undone IS NULL AND at>=? ORDER BY id",(since,)):
        before,after,*_ = json.loads(what)
        if after and not before: first.setdefault(lead(c,job),after)
    return len(first)
def candidates(c,every,known):
    against,left,found = lessons(c,known),{},[]
    for p in every:
        if not worth(p): continue
        if why := against(known[p["id"]]): left[why] = left.get(why,0)+1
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
    known = [dict(status="applied",at=row["applied_at"],sure=True)] if row["applied_at"] else []
    for at,what in c.execute("SELECT at,what FROM job_changes WHERE job_id=? AND undone IS NULL ORDER BY id",(row["id"],)):
        before,after,*_ = json.loads(what)
        if after!=before and after in SENT and not (after=="applied" and known): known.append(dict(status=after,at=at,sure=True))
    if not known or known[-1]["status"]!=row["status"]: known.append(dict(status=row["status"],at=row["updated_at"],sure=False))
    return sorted(known,key=lambda e:when(e["at"]) or datetime.min.replace(tzinfo=timezone.utc))
def left_until(text,day):
    # The older app let anything be typed as a date.
    try: return (date.fromisoformat((text or "")[:10])-day).days
    except ValueError: return None
def applications(c,day,since):
    found,seen,ahead = [],set(),datetime.combine(day,datetime.min.time(),timezone.utc)-when(since)      # ahead: from UTC to the owner's own clock
    # Two copies of one posting can each have a decision. The one that was changed last is the application.
    for row in job_search.rows(c,"decisions",f"status IN ({','.join('?'*len(SENT))}) ORDER BY updated_at DESC,id",*SENT):
        if (job := lead(c,row["id"])) in seen: continue
        seen.add(job)
        title,company = c.execute("SELECT title,company FROM job_postings WHERE id=?",(row["id"],)).fetchone()
        events,days = stages(c,row),left_until(row["next_action_at"],day)
        last = max(filter(None,(when(row["updated_at"]),*(when(e["at"]) for e in events))),default=None)
        silent = max(0,(day-(last+ahead).date()).days) if last else 0
        found.append(dict(id=row["id"],title=title,company=company,status=row["status"],open=row["status"] in OPEN,events=events,next_action=row["next_action"],next_day=(row["next_action_at"] or "")[:10] if days is not None else None,days=days,
            silent=silent,quiet=row["status"]=="applied" and silent>=QUIET and (days is None or days<0)))
    found.sort(key=lambda a:a["events"][0]["at"],reverse=True); found.sort(key=lambda a:not a["open"])
    return found
def steps(c,applied,day):
    """What to do next. Saved postings can have a step too."""
    rows = [dict(a,saved=False) for a in applied if a["open"]]
    for id,title,company,step,at in c.execute("SELECT d.id,p.title,p.company,d.next_action,d.next_action_at FROM job_decisions d JOIN job_postings p ON p.id=d.id WHERE d.status IN ('shortlisted','ready_to_apply') AND d.next_action_at<>'' ORDER BY d.id"):
        rows.append(dict(id=id,title=title,company=company,next_action=step,next_day=at[:10],days=left_until(at,day),status="shortlisted",quiet=False,silent=0,saved=True))
    found = []
    for r in rows:
        days = r["days"]
        kind = "late" if days is not None and days<0 else "offer" if r["status"]=="offer" and days is None else "today" if days==0 else "quiet" if r["quiet"] else "soon" if days is not None and days<=SOON else None
        if kind: found.append(dict({k:r[k] for k in ("id","title","company","status","next_action","next_day","days","silent")},kind=kind))
    order = ("late","offer","today","quiet","soon")
    return sorted(found,key=lambda s:(order.index(s["kind"]),s["days"] or 0,-s["silent"],s["id"]))

@router.get("/day")
def the_day(day:date,since:Moment,more:int=Query(0,ge=0,le=20),authorization:str|None=Header(None)):
    """day is the owner's own date and since the moment it began, because Atlas does not know where the owner is."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if abs(when(since)-datetime.fromtimestamp(core.now(),timezone.utc))>timedelta(days=2): fail(422,"The day on this device is not today's")
        every,known = job_search.shown(c),facts(c)
        found,left = candidates(c,every,known); decided = decided_since(c,since)
        _,own,problem = job_search.saved(c); own = own or {}
        picks,hiding = [],job_search.hidings(c)
        for p in few(found,max(0,GOAL*(more+1)-decided)):
            r = known[p["id"]]
            picks.append(dict(job_search.reasons(c,p),version=job_search.standing(c,p,hiding)["version"],new=p["first_seen"]>=since,yearly=paid(r),years=r["yoe"],mode=r["work_mode"],
                commute=r["near_min"] if p["local"] else r["commute_min"],have=words_of(r["kw_hits"]),missing=words_of(r["kw_missing"]),compared=r["kw_missing"] is not None))
        applied = applications(c,day,since)
        reached = lambda a,which:any(e["status"] in which for e in a["events"])
        last = c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
        return dict(held=len(every),goal=GOAL*(more+1),decided=decided,picks=picks,waiting=len(found),left_out=left,problem=problem,
            floor=own.get("pay",{}).get("floor"),your_years=own.get("rating",{}).get("experience_years"),
            way=dict(found=len(every),worth=len(found)+sum(left.values()),applied=len(applied),answered=sum(reached(a,ANSWERS) for a in applied),offers=sum(reached(a,("offer",)) for a in applied)),
            steps=steps(c,applied,day),applications=applied,as_of=last and last[0],newest=max((p["first_seen"] for p in every),default=None))
