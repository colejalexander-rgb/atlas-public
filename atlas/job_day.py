"""What Job Search asks of the owner today (JOB-12): the postings to decide about, best first, the next steps, and where each application stands.

It only reads what job_store.py keeps and stores nothing, so what it leaves out of the picks is still in the list.
"""
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Header, Query
import core, job_apply, job_decisions, job_industry, job_list, job_store, storage
from adapters.jobsearch import gate
from core import authenticate, fail, store
from job_list import paid, yearly
from job_records import Moment
from job_store import SENT, lead, words_of

router = APIRouter(prefix="/v1/job-search")
ASIDE = 200      # left-out jobs listed under "worth a look" (JOB-32)
PAGE,LEARNS,QUIET,SOON,SAME_WORK = 25,90,7,7,3        # picks read at a time, days a reason counts, days without an answer, days ahead, refusals of one kind
OPEN = SENT[:4]
ANSWERS = ("recruiter_screen","interview","offer","rejected")     # as in JOB-01

def when(text):
    try: found = datetime.fromisoformat(text)
    except (TypeError,ValueError): return None
    return found if found.tzinfo else found.replace(tzinfo=timezone.utc)
FACTS = """SELECT p.id,p.location,p.salary_min,p.salary_max,r.sal_min,r.sal_max,r.senior,r.family,r.yoe,r.work_mode,r.bucket,r.commute_min,r.kw_hits,r.kw_missing,l.hourly_min,l.hourly_max,l.commute_min near_min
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

def worth(p): return p["status"]=="none" and p["stands"] and p["rank"] is not None and p["verdict"]!="skip" and not p["dropped"]
def decided_since(c,since):
    """Jobs that had no decision before today and have one now. Adding a job is not deciding about one (JOB-16)."""
    first = {}
    for job,what in c.execute("SELECT job_id,what FROM job_changes WHERE undone IS NULL AND at>=? AND NOT EXISTS(SELECT 1 FROM job_own o WHERE o.id=job_id AND o.at=job_changes.at) ORDER BY id",(since,)):
        before,after,*_ = json.loads(what)
        if after and not before: first.setdefault(lead(c,job),after)
    return len(first)
LIMITS = ("limit_pay","limit_years","limit_drive","limit_title")
_titles = (None,{})      # (the title settings, {title: what they say about it})
def title_rules(s):
    """gate.title_exclusion under these settings, asked once for each title while they stay (SPEED-05)."""
    global _titles
    said,(before,known) = json.dumps(s["titles"]),_titles
    if said!=before or len(known)>100_000: known = {}; _titles = (said,known)
    def excluded(title):
        found = known.get(title)
        if found is None: found = known[title] = gate.title_exclusion(title,s)
        return found
    return excluded
def beyond(p,r,s,excluded):
    """The first of the owner's limits that a posting is known to be beyond, or None (JOB-13)."""
    if not s: return None
    most,drive = paid(r),r["near_min"] if p["local"] else r["commute_min"]
    if most and most<s["pay"]["floor"]: return "limit_pay"
    if r["yoe"] is not None and r["yoe"]>s["years"]["max"]: return "limit_years"
    if r["work_mode"]!="remote" and (drive is not None and drive>s["commute"]["max"] or drive is None and r["bucket"]=="local_reject" and s["commute"]["unlisted_is_far"]): return "limit_drive"      # the second: in a town that is not on the list
    # As at a fetch: "senior" is let through only in the owner's own kinds of work, where the posting is known to ask for few years.
    out,senior = excluded(p["title"])
    if out or senior and (r["family"]=="adjacent" or r["yoe"] is None or r["yoe"]>s["titles"]["senior_max_years"]): return "limit_title"
_held = (None,None,None)      # (storage.unchanged_since, job_list.shown, facts)
def held(c):
    """(job_list.shown(c), facts(c)), kept in memory until a job table is written (SPEED-05). Only for a reading that changes nothing.
    The postings are copies, which the caller may add to and sort."""
    global _held
    key,kept = storage.unchanged_since(c,"job_"),_held
    if key is None or kept[0]!=key:
        _held = kept = (None,None,None)      # let the old list go before the new one is built, so that both are not in memory
        kept = (key,job_list.shown(c),facts(c))
        if key is not None: _held = kept
    return [dict(p) for p in kept[1]],kept[2]
def sift(c,every,known,own):
    """(the postings to decide about in their order, [(posting, why it is left out)])."""
    against,left,found,excluded = lessons(c,known),[],[],own and title_rules(own)
    for p in every:
        if not worth(p): continue
        if why := beyond(p,known[p["id"]],own,excluded) or against(known[p["id"]]): left.append((p,why))
        else: found.append(p)
    found.sort(key=lambda p:p["id"]); found.sort(key=lambda p:p["first_seen"],reverse=True); job_list.arrange(found,"best")      # as All jobs does: local jobs last (JOB-22)
    return found,left
def candidates(c,every,known,own):
    """(the postings to decide about, how many each reason leaves out)."""
    found,left = sift(c,every,known,own); return found,dict(Counter(why for _,why in left))

def stages(c,row):
    """What is known of one application, in order. sure is False for a day that only says when the older app last changed it."""
    changes = [(at,json.loads(what),next((r for r in json.loads(done) if r[0]=="decisions"),None)) for at,what,done in c.execute("SELECT at,what,rows FROM job_changes WHERE job_id=? AND undone IS NULL ORDER BY id",(row["id"],))]
    changes = [change for change in changes if change[2]]
    # What stood before the owner's first change here is what the older app said.
    was = changes[0][2][2] if changes else row
    known = [dict(status="applied",at=was["applied_at"],sure=True)] if was and was["applied_at"] else []
    if was and was["status"] in SENT and not (was["status"]=="applied" and known): known.append(dict(status=was["status"],at=was["updated_at"],sure=False))
    return known+[dict(status=after,at=at,sure=True) for at,(before,after,*_),_ in changes if after!=before and after in SENT]
def counted(events):
    """The stages that count (JOB-19). Choosing Applied again after another stage is how the owner takes that one back."""
    last = max((n for n,e in enumerate(events) if e["status"]=="applied"),default=0)
    return [e for n,e in enumerate(events) if n>=last or e["status"]=="applied"]
def next_day(text):
    # The older app let anything be typed as a date.
    try: return date.fromisoformat((text or "")[:10])
    except ValueError: return None
def standings(c,every,day,since):
    """(applications, saved postings with a next step), each with the posting it leads to."""
    applied,saved,ahead = [],[],datetime.combine(day,datetime.min.time(),timezone.utc)-when(since)      # ahead: from UTC to the owner's own clock
    # The next steps that stand for an interview (JOB-18). One whose day has passed is not late.
    about_step = job_list.talked(c)
    held_talks = {id:(json.loads(talks or "[]"),offer is not None) for id,talks,offer in c.execute("SELECT id,json_extract(data,'$.talks'),json_extract(data,'$.offer') FROM job_talks")}
    for row,p in job_list.lines(c,every):
        step = next_day(row["next_action_at"]); talk,accepted = about_step(row["id"],row["next_action"],row["next_action_at"])
        a = dict(id=p["id"],title=p["title"],company=p["company"],status=row["status"],next_action=row["next_action"],next_day=step and step.isoformat(),days=(step-day).days if step else None,silent=0,quiet=False,
            talk=talk,accepted=accepted)
        # The names for the follow-up note, as the application's page fills them in (JOB-32).
        copy = job_apply.copy_of(c,row) or {}
        # Where the application's page offers no note, neither does Today: with an offer written down, or a talk still to come (the page tells which).
        talks,offer = held_talks.get(row["id"],((),False))
        if not offer: a["fill"] = dict(title=copy.get("title") or p["title"],company=copy.get("company") or p["company"],applied_at=row["applied_at"],**(dict(talks=talks) if talks else {}))
        if row["status"] in job_list.PREPARING: saved.append(a)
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
        follow = "fill" in r and r["status"] in OPEN and (kind=="quiet" or kind in ("late","today") and r["next_action"]=="Follow up")
        if kind: found.append(dict({k:r[k] for k in ("id","title","company","status","next_action","next_day","days","silent")},kind=kind,**({"fill":r["fill"]} if follow else {})))
    order = ("after","late","offer","today","quiet","soon")
    return sorted(found,key=lambda s:(order.index(s["kind"]),s["days"] or 0,-s["silent"],s["id"]))

def own_day(day,since):
    """Refuse a day that cannot be today where the owner is."""
    if abs(when(since)-datetime.fromtimestamp(core.now(),timezone.utc))>timedelta(days=2) or abs(datetime.combine(day,datetime.min.time(),timezone.utc)-when(since))>timedelta(hours=15): fail(422,"The day on this device is not today's")
@router.get("/day")
def the_day(day:date,since:Moment,start:int=Query(0,ge=0,le=1_000_000),size:int=Query(PAGE,ge=1,le=1000),sort:Literal[job_list.SORTS]="best",role:int=Query(0,ge=0,le=1000),industry:int=Query(0,ge=0,le=len(job_industry.CHOICES)),authorization:str|None=Header(None)):
    """day is the owner's own date and since the moment it began, because Atlas does not know where the owner is.
    start and size name a part of the one list (JOB-27). A later part comes without the rest of the page."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        own_day(day,since)
        every,known = held(c)
        _,own,problem = job_store.saved(c); own = own or {}
        found,left = sift(c,every,known,own); left.sort(key=lambda x:(-(x[0]["rank"] or 0),x[0]["id"]))      # the best of the left out, should the list be cut
        aside = [dict(id=p["id"],title=p["title"],company=p["company"],why=why) for p,why in left[:ASIDE]]; left = dict(Counter(why for _,why in left)); worth_ = len(found); names = job_list.role_names(own)
        found = job_list.of_industry(c,job_list.of_role(found,names,min(role,len(names)+1)),industry)
        if sort!="best": job_list.arrange(found,sort)      # "best" is the order sift() made
        part,marks = job_list.part_of(found,start,size); picks,hiding = [],job_decisions.hidings(c)
        for p in part:
            r = known[p["id"]]
            picks.append(dict(job_list.reasons(c,p),version=job_decisions.standing(c,p,hiding)["version"],new=p["first_seen"]>=since,yearly=paid(r),years=r["yoe"],mode=r["work_mode"],
                commute=r["near_min"] if p["local"] else r["commute_min"],have=words_of(r["kw_hits"]),missing=words_of(r["kw_missing"]),compared=r["kw_missing"] is not None))
        if start: return dict(picks=picks,waiting=len(found),**marks)
        decided = decided_since(c,since); applied,saved = standings(c,every,day,since)
        reached = lambda a,which:any(e["status"] in which for e in counted(a["events"]))
        due = steps([a for a in applied if a["open"]]+saved)
        for a in applied: a.pop("fill",None); a.update(answered=reached(a,ANSWERS),offer=reached(a,("offer",)))
        last = c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
        return dict(held=len(every),roles=job_list.role_words(names),industries=job_industry.CHOICES,decided=decided,picks=picks,waiting=len(found),unfiltered=worth_,**marks,left_out=left,aside=aside,problem=problem,
            floor=own.get("pay",{}).get("floor"),your_years=own.get("rating",{}).get("experience_years"),
            way=dict(found=sum(not job_list.set_aside(p) for p in every),worth=worth_+sum(left.values()),applied=len(applied),answered=sum(reached(a,ANSWERS) for a in applied),offers=sum(reached(a,("offer",)) for a in applied)),
            steps=due,saved=len(saved),applications=applied,note=job_apply.held(c)["note"] if any("fill" in s for s in due) else None,as_of=last and last[0],newest=max((p["first_seen"] for p in every),default=None))
