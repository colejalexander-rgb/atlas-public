"""What else the owner changes about the job search on a page (JOB-26): the drive to each town, what counts as a local job, and the employers that stay hidden.

The first two are parts of the Job Search settings, and the rest of those is kept as it is. A hidden employer is an answer, as in job_decisions.py.
"""
import copy, json, re
from collections import Counter
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import core, job_decisions, job_list, job_records, job_store, screen
from adapters.jobsearch import local as near, posting
from adapters.jobsearch.posting import company_key
from core import Request, authenticate, fail, mutate, store
from job_limits import WORD, Word, once, word_of
from job_store import words_of

router = APIRouter(prefix="/v1/job-search")
MISSING = 12                                                   # towns named as missing
# Wide enough for what the older app's files can hold, so that one odd entry does not keep the owner from changing another.
Name = Annotated[str,StringConstraints(min_length=1,max_length=200)]
Minutes = Annotated[int,Field(ge=0,le=9999)]
Hourly = Annotated[float,Field(ge=0,le=1000)]
class Part(BaseModel): model_config = ConfigDict(extra="forbid",strict=True)
class Towns(Part):
    towns:Annotated[dict[Name,Minutes],Field(max_length=2000)]
    unlisted_is_far:bool
class Kind(Part):
    titles:Annotated[list[Word],Field(max_length=2000)]; on:bool
class Local(Part):
    hourly_floor:Hourly; hourly_good:Hourly; commute_max:Minutes; part_time:bool
    kinds:Annotated[dict[Name,Kind],Field(max_length=200)]
    leave_out:list[Word]; companies:list[Name]
class Save(Request):
    revision:int=Field(ge=0,strict=True)
    value:str=Field(max_length=1_000_000)                      # Towns or Local as JSON text. The request log keeps its digest only
    digested:ClassVar=("value",)
class Hide(Request):
    employer:str=Field(min_length=1,max_length=200); hide:bool=Field(strict=True)
    digested:ClassVar=("employer",)

def read(model,text):
    try: return model.model_validate_json(text)
    except ValidationError as error:
        e = error.errors()[0]; raise ValueError(f"{' '.join(str(p) for p in e['loc'] if p!='[key]').replace('_',' ').capitalize() or 'This'}: {e['msg']}.") from None
def tidy(names,what,held=()):
    """(name with single spaces, name as given) for each, none twice whatever its capitals. What is held already stays as it is."""
    found = {}
    for n in names:
        if n in held: found[n] = (n,n)
    known = {n.casefold() for n in found}
    for n in names:
        if n in found: continue
        t = " ".join(n.split())
        if not any(ch.isalnum() for ch in t): raise ValueError(f"“{t}” has no letter or number in it.")
        if t.casefold() in known: raise ValueError(f"{what} “{t}” is there twice.")
        known.add(t.casefold()); found[n] = (t,n)
    return [found[n] for n in names]
def with_towns(s,text):
    new = read(Towns,text)
    if not new.towns: raise ValueError("One town has to stay, or no job near you is ever kept.")
    s = copy.deepcopy(s); s["commute"].update(unlisted_is_far=new.unlisted_is_far,towns={t:new.towns[n] for t,n in tidy(new.towns,"The town",s["commute"]["towns"])})
    return s
FRESH = dict(hourly_floor=0,hourly_good=0,commute_max=0,part_time=True,weights=near.MOST,kinds={},off=[],exclude=[],exclude_in_posting=[],exclude_companies=[],staffing_agencies=[])
def with_local(s,text):
    new = read(Local,text); was = None if near.problem(s) else s.get("local"); kinds = tidy(new.kinds,"The kind",was["kinds"] if was else ())
    if new.hourly_floor>new.hourly_good: raise ValueError("Your lowest pay an hour is above the good one.")
    if not kinds: raise ValueError("A list of local jobs needs one kind of work. Switch every kind off to look for none.")
    if empty := next((t for t,n in kinds if not new.kinds[n].titles),None): raise ValueError(f"“{empty}” needs at least one title. Take the kind away if you do not want it.")
    words = once(new.leave_out)
    if wrong := next((w for w in words if not re.fullmatch(WORD,w)),None): raise ValueError(f"“{wrong}” has more in it than letters, numbers, spaces and hyphens.")
    s = copy.deepcopy(s); part = s["local"] = copy.deepcopy(was or FRESH)
    whole = lambda v:int(v) if v==int(v) else v                 # as the older app writes them
    for name in ("hourly_floor","hourly_good"):
        if part[name]!=getattr(new,name): part[name] = whole(getattr(new,name))
    part.update(commute_max=new.commute_max,part_time=new.part_time)
    held = {w.casefold() for p in part["exclude"] if (w := word_of(p))}; wanted = {w.casefold() for w in words}
    part["exclude"] = [p for p in part["exclude"] if not (w := word_of(p)) or w.casefold() in wanted]+[rf"\b{w}\b" for w in words if w.casefold() not in held]
    part["kinds"] = {t:new.kinds[n].titles if new.kinds[n].titles==part["kinds"].get(t) else once(new.kinds[n].titles) for t,n in kinds}
    off = {t for t,n in kinds if not new.kinds[n].on}; part["off"] = [k for k in part["off"] if k in off]+[t for t,_ in kinds if t in off and t not in part["off"]]
    if new.companies!=part["exclude_companies"]: part["exclude_companies"] = [t for t,_ in tidy(once(new.companies),"The employer",part["exclude_companies"])]
    near.check(part)
    return s
def local_of(s):
    if near.problem(s) or "local" not in s: return None
    p = s["local"]
    return dict(hourly_floor=p["hourly_floor"],hourly_good=p["hourly_good"],commute_max=p["commute_max"],part_time=p["part_time"],kinds={k:dict(titles=v,on=k not in p["off"]) for k,v in p["kinds"].items()},
        leave_out=once([w for x in p["exclude"] if (w := word_of(x))]),companies=p["exclude_companies"])
def missing(c,s,gone=None):
    """Towns of the home state that open postings name and the list lacks, with the number of jobs."""
    found,names,home = Counter(),{},s["home"]["state"]
    dropped = Counter(about["location"] for id,why,about,at in (job_store.dropped(c) if gone is None else gone) if why=="town").items()      # which the list also lacks (JOB-27)
    for text,jobs in [*c.execute("SELECT location,count(DISTINCT dedupe_key) FROM job_postings WHERE active=1 AND duplicate_of IS NULL AND location<>'' GROUP BY location"),*dropped]:
        if len(text)<=300 and (town := posting.home_town(text,home)) and len(town)<=80 and not posting.drive(text,s): names.setdefault(town.casefold(),town); found[town.casefold()] += jobs
    return [dict(town=names[k],jobs=n) for k,n in sorted(found.items(),key=lambda x:(-x[1],x[0]))[:MISSING]]
def hidden(c):
    """Each hidden employer once, with the day of its first answer and how many jobs that hides now."""
    out,jobs = {},Counter(company_key(p["company"]) for p in job_list.shown(c) if p["status"]=="hidden" and p["stands"])
    for h in job_decisions.hidings(c):
        if key := company_key(h["company"]): out.setdefault(key,dict(name=h["company"].strip(),since=h["created_at"],jobs=jobs[key]))
    return sorted(out.values(),key=lambda e:e["name"].casefold())

@router.get("/options")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        revision,s,problem = job_store.saved(c); part = (s or {}).get("local")
        return dict(revision=revision,problem=problem,towns=s and s["commute"]["towns"],unlisted_is_far=s and s["commute"]["unlisted_is_far"],furthest=s and s["commute"]["max"],missing=missing(c,s) if s else [],
            local=s and local_of(s),local_problem=s and near.problem(s),patterns=sum(not word_of(p) for p in part["exclude"])+len(part["exclude_in_posting"]) if s and part and not near.problem(s) else 0)
@router.post("/options/{part}")
def save(part:Literal["towns","local"],req:Save,authorization:str|None=Header(None)):
    def op(c,actor):
        revision,s,problem = job_store.saved(c)
        if problem: fail(409,problem)
        if revision!=req.revision: fail(409,"The settings were changed elsewhere")
        try: s = job_records.settings(json.dumps((with_towns if part=="towns" else with_local)(s,req.value)))
        except (ValueError,RecursionError) as error: fail(422,str(error))
        c.execute("INSERT OR REPLACE INTO job_settings VALUES(1,?,?,?)",(revision+1,json.dumps(s),core.now()))
        return dict(revision=revision+1)
    return mutate(authorization,"owner",f"job-search:options-{part}",req,op)

@router.get("/hidden")
def listed(authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner"); return dict(employers=hidden(c))
@router.post("/hidden")
def hide(req:Hide,authorization:str|None=Header(None)):
    """Hide an employer by its name, or show it again. What stands on no posting is kept under the employer's own key."""
    def op(c,actor):
        name = " ".join(req.employer.split()); key = company_key(name)
        if not key or not any(ch.isalnum() for ch in key): fail(422,"Nothing was saved. This names no employer")
        if screen.secret(name): fail(422,screen.MESSAGE)
        held = [h for h in job_decisions.hidings(c) if company_key(h["company"])==key]
        if bool(held)==req.hide: return dict(changed=0)
        if req.hide: job_decisions.keep(c,key,[None,None,"hide"],[("passes",None,job_decisions.answer(None,dict(company=name),["company"]))])
        # An answer that was given about a posting is changed under that posting, so that Undo there still finds it as its own last change.
        else:
            for h in held:
                on = h["job_id"] or key; stage = (job_store.held(c,"decisions",on) or {}).get("status"); job_decisions.keep(c,on,[stage,stage,"show"],job_decisions.shown_again([h]))
        return dict(changed=1)
    return mutate(authorization,"owner","job-search:hidden",req,op)
