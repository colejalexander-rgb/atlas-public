"""What the job search is set to look for, in one answer for the page, and what each of its rules leaves out (JOB-27).

It reads the settings, the postings that Atlas holds and the notes that job_fetch.py keeps of those it dropped. It changes nothing.
"""
from collections import Counter
from typing import Literal
from fastapi import APIRouter, Header, Query
import job_day, job_fetch, job_list, job_options, job_store
from adapters.jobsearch import posting
from core import authenticate, store
from job_limits import word_of

router = APIRouter(prefix="/v1/job-search/looks")
PAGE = 25
RULES = ("family","title","pay","drive","town","place","years","old","license","watch","hidden","answers")
LISTED = RULES[1:]                                             # of a title that is not looked for only the number is known

def held_back(c,s,read):
    """(how many undecided postings are weak matches or without a rating, [(posting, the rule)] of the others that are not picked, each under the first rule that leaves it out)."""
    every,known = read
    def rule(p,why):
        if why=="limit_drive" and known[p["id"]]["near_min" if p["local"] else "commute_min"] is None: return "town"
        return why.removeprefix("limit_") if why in job_day.LIMITS else "answers"
    return sum(p["status"]=="none" and p["stands"] and not job_day.worth(p) for p in every),[(p,"hidden") for p in every if p["status"]=="hidden" and p["stands"]]+[(p,rule(p,why)) for p,why in job_day.sift(c,every,known,s)[1]]
def looked_for(c,s):
    titles,drive = s["titles"],s["commute"]; words = [word_of(p) for p in titles["exclude"]]; searches = job_fetch.held_searches(c)[1]
    sites = [job_fetch.gap(site)>0 for _,site,_ in job_fetch.planned(searches)] if searches else []
    return dict(titles=titles["families"],leave_out=list(dict.fromkeys(filter(None,words))),patterns=words.count(None),senior_max_years=titles["senior_max_years"],
        pay=dict(floor=s["pay"]["floor"],target=s["pay"]["target"]),years=s["years"]["max"],drive=drive["max"],towns=len(drive["towns"]),unlisted_is_far=drive["unlisted_is_far"],
        remote=s["weights"].get("remote",0)>0,move_to=s["home"]["move_to"] if s["weights"].get("relocate",0)>0 else [],state=posting.STATES[s["home"]["state"]],
        max_age_days=s["max_age_days"],licenses=s["licenses"],watch=None if s["conflict"]["show_red"] else s["conflict"]["name"] or None,employers=sites.count(False),searches=sites.count(True),local="local" in s)

@router.get("")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        _,s,problem = job_store.saved(c)
        if problem: return dict(problem=problem,looks=None)
        dropped = job_store.dropped(c); left = Counter(why for _,why,_,_ in dropped if why); other,held = held_back(c,s,job_day.held(c)); left.update(rule for _,rule in held)
        return dict(problem=None,looks=looked_for(c,s),left={k:left[k] for k in RULES},unsaid=sum(not why for _,why,_,_ in dropped),missing=job_options.missing(c,s,dropped),other=other,at=(job_fetch.state(c).get("last") or {}).get("at"))
@router.get("/{rule}")
def behind(rule:Literal[LISTED],start:int=Query(0,ge=0,le=1_000_000),size:int=Query(PAGE,ge=1,le=1000),authorization:str|None=Header(None)):
    """The jobs that one rule leaves out: first those Atlas holds, the newest first, then those it dropped."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        _,s,problem = job_store.saved(c)
        if problem: return dict(found=0,rows=[])
        mine = sorted((p for p,why in held_back(c,s,job_day.held(c))[1] if why==rule),key=lambda p:(p["first_seen"],p["id"]),reverse=True)
        every = [dict({k:p[k] for k in ("id","title","company","location")},url=None,held=True) for p in mine]+[dict(about,id=id,held=False) for id,why,about,_ in job_store.dropped(c) if why==rule and about]
        part,marks = job_list.part_of(every,start,size); return dict(found=len(every),rows=part,**marks)
