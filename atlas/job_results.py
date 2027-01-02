"""What gets answers (JOB-19): the owner's applications by where the job came from, the resume, how soon and the kind of work, what the
owner refuses, and what good jobs ask for that no resume says. It only reads.
"""
import json, re
from datetime import date, datetime, timedelta, timezone
from math import comb
from statistics import median
from fastapi import APIRouter, Header, Query
from typing import Annotated
import core, job_day, job_list, job_service, job_sources, job_store, word_search
from core import authenticate, store
from job_day import ANSWERS, when
from job_records import REASONS, Moment

router = APIRouter(prefix="/v1/job-search")
EARLY,FEW,BOTH,APART = 14,15,8,.2      # days after which an application can be judged, applications for more than a hint, and what a claim needs
CHANCE = .01                           # how often chance alone may put a line this far ahead of the others
BY_HAND = 1/24                         # days. An answer pressed sooner after "applied" is the owner catching up, not an employer
TIMED = 3                              # answers with sure days, for how long one takes
BOARDS = {**word_search.LABELS,**job_sources.LABELS,job_service.SITE:job_service.LABEL}
UNSAID = {"closed","other"}            # reasons that say nothing about a kind of job, and are not kept each time they are given
SOON = ((2,"First 2 days"),(7,"Within a week"),(None,"Later"))

def grouped(rows,of):
    """[name, sent, answered, reached an interview, said no, still waiting, first sent on], the most applications first (JOB-33).
    A row whose name is not known is left out."""
    found = {}
    for r in rows:
        if (name := of(r)) is None: continue
        g = found.setdefault(name,[name,0,0,0,0,0,None]); g[1] += 1; g[2] += r["answered"]; g[3] += r["interview"]; g[4] += r["no"]; g[5] += r["waiting"]
        g[6] = min(filter(None,(g[6],r["events"][0]["sure"] and r["events"][0]["at"][:10])),default=None)
    return sorted(found.values(),key=lambda g:(-g[1],g[0]))
def chance(line,total,answered):
    """How often the answers would fall on this line at least as much, if they fell on the applications at random (Fisher's exact test)."""
    sent,got = line[1:3]
    return sum(comb(answered,k)*comb(total-answered,sent-k) for k in range(got,min(sent,answered)+1))/comb(total,sent)
def best(groups):
    """The line that was answered most, when there is enough to say so and it has a name. The groups hold only applications old enough to judge."""
    total,answered = sum(g[1] for g in groups),sum(g[2] for g in groups)
    if total<FEW or len(groups)<2: return None
    a,b = sorted(groups,key=lambda g:-g[2]/g[1])[:2]
    return a[0] if a[0] and a[1]>=BOTH and b[1]>=BOTH and a[2]/a[1]-b[2]/b[1]>=APART-1e-9 and chance(a,total,answered)<=CHANCE else None
def soon(r):
    sent = next((e["at"] for e in r["events"] if e["status"]=="applied" and e["sure"]),None)
    if not sent or not when(r["first_seen"]): return None
    days = (when(sent)-when(r["first_seen"])).total_seconds()/86400
    return next(name for most,name in SOON if most is None or days<=most)
def waited(r):
    """Days from sending to the first answer, or None when one of the two is not known for sure."""
    sent = next((e for e in r["events"] if e["status"]=="applied" and e["sure"]),None); back = next((e for e in r["events"] if e["status"] in ANSWERS),None)
    days = (when(back["at"])-when(sent["at"])).total_seconds()/86400 if sent and back and back["sure"] else 0
    return days if days>=BY_HAND else None

def applications(c,every,day,since):
    known,own,rows = job_day.facts(c),{id for id, in c.execute("SELECT id FROM job_own")},[]
    # Where a job came from and when is what the first of its copies says, whichever copy the list shows.
    # One that had closed before is an earlier opening (JOB-17).
    copies,resumes = {},dict(c.execute("SELECT id,resume_variant FROM job_decisions"))
    sources = dict(c.execute("SELECT id,source FROM job_postings"))
    for p in every: copies.setdefault(p["job"],[]).append((p["last_seen"],when(p["first_seen"]) or datetime.max.replace(tzinfo=timezone.utc),bool(p["duplicate_of"]),p["id"],sources[p["id"]],p["first_seen"]))
    by_id = {p["id"]:p for p in every}
    for a in job_day.standings(c,every,day,since)[0]:
        p = by_id[a["id"]]; mine = sorted(m[1:] for m in copies[p["job"]] if m[0]>=p["first_seen"] or m[3]==p["id"]); _,_,_,source,seen = mine[0]; ids = [m[2] for m in mine]
        events = job_day.counted(a["events"]); reached = {e["status"] for e in events}
        answered,first = any(s in reached for s in ANSWERS),events[0]; new = first["sure"] and when(first["at"])>when(since)-timedelta(days=EARLY-1)
        rows.append(dict(id=a["id"],events=events,first_seen=seen,answered=answered,no="rejected" in reached,waiting=not answered and a["open"],interview=bool(reached&{"interview","offer"}),new=new,early=new and not answered and a["open"],
            source="Jobs you added" if own&set(ids) else BOARDS.get(source) or ("Employers’ own sites" if source in job_sources.COMPANY else "Other sites"),
            resume=resumes.get(p["decided_on"] or p["id"]) or "",family=next((f for i in [a["id"],*ids] if (f:=known[i]["family"])),"")))
    return rows
def refused(c,cut):
    """(reason, jobs) of the answers that stand, the most frequent first."""
    given = {}
    for job,reasons,at in c.execute("SELECT job_id,reasons,created_at FROM job_passes WHERE active=1 AND job_id IS NOT NULL"):
        if not when(at) or when(at)<cut: continue
        for r in set(job_store.words_of(reasons))&set(REASONS)-UNSAID: given.setdefault(r,set()).add(job_store.lead(c,job))
    return sorted(((r,len(jobs)) for r,jobs in given.items()),key=lambda g:(-g[1],list(REASONS).index(g[0])))
def lacking(c,every,cut,shown=False):
    """(skill, good jobs that ask for it), and how many good jobs were compared. shown, for the page alone (JOB-33): kinds of
    experience too, each with up to 3 of the jobs. What an AI is told stays as it was."""
    asked,n,names = {},0,dict(c.execute("SELECT id,title FROM job_postings"))
    missing = {id:(job_store.words_of(w),[g for g in job_store.words_of(gaps) if "years of " in g] if shown else []) for id,w,gaps in c.execute("SELECT id,kw_missing,rule_gaps FROM job_ratings WHERE kw_missing IS NOT NULL")}
    first = {}
    for p in every: first.setdefault(p["job"],p) if not p["duplicate_of"] else None
    others = {p["id"] for p in every if first.get(p["job"]) is not p}      # another posting of the same job
    for p in every:
        if p["id"] in others or p["dropped"] or p["verdict"] not in ("apply","maybe") or p["id"] not in missing or not when(p["first_seen"]) or when(p["first_seen"])<cut: continue
        n += 1; skills,years = missing[p["id"]]
        # "3+ years of pruning" and "5+ years of pruning" are one gap.
        for w in {w.casefold() for w in skills}|{re.sub(r"^\d+\+ years of ","experience in ",g.casefold()) for g in years}: asked.setdefault(w,[]).append([p["id"],names[p["id"]],p["company"]])
    found = sorted(((w,len(jobs),jobs[:3]) for w,jobs in asked.items() if len(jobs)>=3),key=lambda g:(-g[1],g[0]))[:5]
    return found if shown else [g[:2] for g in found],n

@router.get("/results")
def results(day:date,since:Moment,week:Annotated[list[Moment],Query(min_length=4,max_length=4)],authorization:str|None=Header(None)):
    """day and since are the owner's own date and the moment it began, as for the day's picks.
    week: when each of the last four weeks began, the newest first. Only the page knows the owner's calendar."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); job_day.own_day(day,since)
        every = job_list.shown(c); rows = applications(c,every,day,since); total = len(rows); cut = datetime.fromtimestamp(core.now(),timezone.utc)-timedelta(days=job_day.LEARNS)
        old = [r for r in rows if not r["new"]]      # one sent last week has had no time for an answer, and would count against what the owner tries now
        by = dict(source=lambda r:r["source"],resume=lambda r:r["resume"],soon=soon,family=lambda r:r["family"]); ways = [dict(key=key,lines=grouped(rows,of),best=best(grouped(old,of))) for key,of in by.items()]
        ways[2]["lines"].sort(key=lambda g:[name for _,name in SOON].index(g[0]))
        times = [d for r in rows if (d := waited(r)) is not None]; skills,compared = lacking(c,every,cut,True)
        sent = [when(r["events"][0]["at"]) for r in rows if r["events"][0]["status"]=="applied" and r["events"][0]["sure"]]; ends = [datetime.max.replace(tzinfo=timezone.utc),*map(when,week)]
        return dict(sent=total,answered=sum(r["answered"] for r in rows),interviews=sum(r["interview"] for r in rows),early=sum(r["early"] for r in rows),few=total<FEW,ways=ways,takes=round(median(times)) if len(times)>=TIMED else None,
            refused=refused(c,cut),skills=skills,compared=compared,weeks=[sum(ends[n+1]<=t<ends[n] for t in sent) for n in range(4)])
