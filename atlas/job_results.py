"""What gets answers (JOB-19): the owner's applications by where the job came from, the resume, how soon and the kind of work, what the
owner refuses, and what good jobs ask for that no resume says. It only reads.
"""
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from statistics import median
from fastapi import APIRouter, Header
import core, job_day, job_list, job_sources, job_store, word_search
from core import authenticate, store
from job_day import ANSWERS, when
from job_records import REASONS, Moment

router = APIRouter(prefix="/v1/job-search")
EARLY,FEW,BOTH,APART = 14,15,8,.2      # days without an answer that say nothing yet, applications for more than a hint, and what a claim needs
TIMED = 3                              # answers with sure days, for how long one takes
BOARDS = {**word_search.LABELS,**job_sources.LABELS}
SOON = ((2,"First 2 days"),(7,"Within a week"),(None,"Later"))

def grouped(rows,of):
    """[name, sent, answered, reached an interview], the most applications first. A row whose name is not known is left out."""
    found = {}
    for r in rows:
        if (name := of(r)) is None: continue
        g = found.setdefault(name,[name,0,0,0]); g[1] += 1; g[2] += r["answered"]; g[3] += r["interview"]
    return sorted(found.values(),key=lambda g:(-g[1],g[0]))
def best(groups,total):
    """The line that was answered most, when there is enough to say so and it has a name."""
    if total<FEW or len(groups)<2: return None
    a,b = sorted(groups,key=lambda g:-g[2]/g[1])[:2]
    return a[0] if a[0] and a[1]>=BOTH and b[1]>=BOTH and a[2]/a[1]-b[2]/b[1]>=APART-1e-9 else None
def soon(r):
    sent = next((e["at"] for e in r["events"] if e["status"]=="applied" and e["sure"]),None)
    if not sent or not when(r["first_seen"]): return None
    days = (when(sent)-when(r["first_seen"])).total_seconds()/86400
    return next(name for most,name in SOON if most is None or days<=most)
def waited(r):
    """Days from sending to the first answer, or None when one of the two is not known for sure."""
    sent = next((e for e in r["events"] if e["status"]=="applied" and e["sure"]),None); back = next((e for e in r["events"] if e["status"] in ANSWERS),None)
    return None if not sent or not back or not back["sure"] else max(0,(when(back["at"])-when(sent["at"])).total_seconds()/86400)

def applications(c,every,day,since):
    known,by_id = job_day.facts(c),{p["id"]:p for p in every}
    sources,resumes,yours = (dict(c.execute(q)) for q in ("SELECT id,source FROM job_postings","SELECT id,resume_variant FROM job_decisions","SELECT id,at FROM job_own"))
    rows = []
    for a in job_day.standings(c,every,day,since)[0]:
        p = by_id[a["id"]]; reached = {e["status"] for e in a["events"]}; answered = any(s in reached for s in ANSWERS)
        rows.append(dict(events=a["events"],first_seen=p["first_seen"],answered=answered,interview=bool(reached&{"interview","offer"}),early=not answered and a["open"] and when(a["events"][0]["at"])>when(since)-timedelta(days=EARLY-1),
            source="Jobs you added" if a["id"] in yours else BOARDS.get(sources[a["id"]],"Employers’ own sites"),resume=resumes.get(p["decided_on"] or p["id"]) or "",family=known[a["id"]]["family"] or ""))
    return rows
def refused(c,cut):
    """(reason, jobs) of the answers that stand, the most frequent first."""
    given = {}
    for job,reasons,at in c.execute("SELECT job_id,reasons,created_at FROM job_passes WHERE active=1 AND job_id IS NOT NULL"):
        if not when(at) or when(at)<cut: continue
        for r in set(job_store.words_of(reasons))&set(REASONS): given.setdefault(r,set()).add(job_store.lead(c,job))
    return sorted(((r,len(jobs)) for r,jobs in given.items()),key=lambda g:(-g[1],list(REASONS).index(g[0])))
def lacking(c,every,cut):
    """(skill, good jobs that ask for it), and how many good jobs were compared."""
    asked,n = Counter(),0
    missing = dict(c.execute("SELECT id,kw_missing FROM job_ratings WHERE kw_missing IS NOT NULL"))
    for p in every:
        if p["duplicate_of"] or p["dropped"] or p["verdict"] not in ("apply","maybe") or p["id"] not in missing or not when(p["first_seen"]) or when(p["first_seen"])<cut: continue
        n += 1; asked.update({w.casefold() for w in job_store.words_of(missing[p["id"]])})
    return sorted(((w,k) for w,k in asked.items() if k>=3),key=lambda g:(-g[1],g[0]))[:5],n

@router.get("/results")
def results(day:date,since:Moment,authorization:str|None=Header(None)):
    """day and since are the owner's own date and the moment it began, as for the day's picks."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); job_day.own_day(day,since)
        every = job_list.shown(c); rows = applications(c,every,day,since); total = len(rows); cut = datetime.fromtimestamp(core.now(),timezone.utc)-timedelta(days=job_day.LEARNS)
        ways = [dict(key=key,lines=lines,best=best(lines,total)) for key,lines in (("source",grouped(rows,lambda r:r["source"])),("resume",grouped(rows,lambda r:r["resume"])),
            ("soon",sorted(grouped(rows,soon),key=lambda g:[name for _,name in SOON].index(g[0]))),("family",grouped(rows,lambda r:r["family"])))]
        times = [d for r in rows if (d := waited(r)) is not None]; skills,compared = lacking(c,every,cut)
        sent = [when(r["events"][0]["at"]) for r in rows if r["events"][0]["status"]=="applied" and r["events"][0]["sure"]]; end = when(since)+timedelta(days=1)
        return dict(sent=total,answered=sum(r["answered"] for r in rows),interviews=sum(r["interview"] for r in rows),early=sum(r["early"] for r in rows),few=total<FEW,ways=ways,takes=round(median(times)) if len(times)>=TIMED else None,
            refused=refused(c,cut),skills=skills,compared=compared,weeks=[sum(end-timedelta(days=7*(n+1))<=t<end-timedelta(days=7*n) for t in sent) for n in range(4)])
