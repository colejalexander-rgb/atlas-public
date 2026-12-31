"""The limits of the job search that the owner changes on the page (JOB-13): pay, drive, years and titles.

They are a part of the Job Search settings. The rest of the settings is kept as it is, and none of it is sent to the page.
"""
import copy, json, re
from typing import Annotated, ClassVar
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import core, job_day, job_records, job_search
from adapters.jobsearch import rating as scoring
from core import Request, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/job-search/limits")
Word = Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=80)]
Number = Annotated[int,Field(ge=0,le=1_000_000)]
class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    pay_floor:Number; pay_target:Number
    commute_ideal:Number; commute_acceptable:Number; commute_max:Number
    years_stretch:Number; years_max:Number
    experience:Number|None                                     # None where the settings have no rating part
    leave_out:list[Word]=Field(max_length=300)
    look_for:dict[str,Annotated[list[Word],Field(max_length=300)]]
NUMBERS = {f"{group}_{name}":(group,name) for group,name in (("pay","floor"),("pay","target"),("commute","ideal"),("commute","acceptable"),("commute","max"),("years","stretch"),("years","max"))}
class Try(Request):
    limits:str=Field(max_length=100_000)                       # Limits as JSON text. The request log keeps its digest only
class Save(Request):
    revision:int=Field(ge=0,strict=True)
    limits:str=Field(max_length=100_000)
    digested:ClassVar=("limits",)

WORD = r"[^\W_](?:[^\W_]|[ -](?=[^\W_]))*"                      # letters and numbers, with single spaces and hyphens between
def word_of(pattern):
    """The word that a title rule stands for, or None for one that is more than a word."""
    m = re.fullmatch(rf"\\b({WORD})\\b",pattern.replace(r"\-","-").replace(r"\ "," "))
    return m and m[1]
def limits_of(s):
    words = [w for p in s["titles"]["exclude"] if (w := word_of(p))]
    return dict({k:s[group][name] for k,(group,name) in NUMBERS.items()},experience=s.get("rating",{}).get("experience_years"),
        leave_out=list({w.casefold():w for w in reversed(words)}.values())[::-1],look_for=s["titles"]["families"])
def once(words):
    """Each word once, whatever its capitals, with single spaces."""
    return list({w.casefold():w for w in (" ".join(w.split()) for w in reversed(words))}.values())[::-1]
def changed(s,text):
    """The settings with these limits, checked by the rules that use them."""
    try: new = Limits.model_validate_json(text)
    except ValidationError as error:
        e = error.errors()[0]; raise ValueError(f"{str(e['loc'][0]).replace('_',' ').capitalize() if e['loc'] else 'The limits'}: {e['msg']}.") from None
    if new.pay_floor>new.pay_target: raise ValueError("Your lowest pay is above the pay you hope for.")
    if not new.commute_ideal<=new.commute_acceptable<=new.commute_max: raise ValueError("The three drives must get longer: near, fine, furthest.")
    if new.years_stretch>new.years_max: raise ValueError("The years from which a job is a stretch are above the most years.")
    if new.look_for.keys()!=s["titles"]["families"].keys(): raise ValueError("The kinds of work are not the ones Atlas holds.")
    if empty := next((k for k,v in new.look_for.items() if not v),None): raise ValueError(f"“{empty}” needs at least one title, or its jobs are no longer found.")
    if (new.experience is None)!=("rating" not in s): raise ValueError("Your years of experience need the rating settings.")
    words = once(new.leave_out)
    if wrong := next((w for w in words if not re.fullmatch(WORD,w)),None): raise ValueError(f"“{wrong}” has more in it than letters, numbers, spaces and hyphens.")
    s = copy.deepcopy(s)
    for k,(group,name) in NUMBERS.items(): s[group][name] = getattr(new,k)
    if new.experience is not None: s["rating"]["experience_years"] = new.experience
    titles = s["titles"]; held = {w.casefold() for p in titles["exclude"] if (w := word_of(p))}; wanted = {w.casefold() for w in words}
    stays = lambda p:not (w := word_of(p)) or w.casefold() in wanted
    titles["exclude"] = [p for p in titles["exclude"] if stays(p)]+[rf"\b{w}\b" for w in words if w.casefold() not in held]
    titles["exclude_unless_in_lane"] = [p for p in titles["exclude_unless_in_lane"] if stays(p)]
    for family,phrases in new.look_for.items():
        if phrases!=titles["families"][family]: titles["families"][family] = once(phrases)
    s = job_records.settings(json.dumps(s))
    if "rating" in s: scoring.check(s["rating"])
    return s
def effect(c,s):
    """How many jobs that wait for a decision stay, and why the others do not."""
    found,left = job_day.candidates(c,job_search.shown(c),job_day.facts(c),s)
    return dict(stay=len(found),left={k:n for k,n in left.items() if k in job_day.LIMITS})

@router.get("")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        revision,s,problem = job_search.saved(c)
        if problem: return dict(revision=revision,problem=problem,limits=None)
        return dict(revision=revision,problem=None,limits=limits_of(s),patterns=sum(not word_of(p) for p in s["titles"]["exclude"]),effect=effect(c,s))
@router.post("/try")
def attempt(req:Try,authorization:str|None=Header(None)):
    """What these limits would leave. It changes nothing. It is a POST so that no limit is in an address or a log."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        try: return effect(c,changed(job_search.settings(c),req.limits))
        except (ValueError,RecursionError) as error: fail(422,str(error))
@router.post("")
def save(req:Save,authorization:str|None=Header(None)):
    def op(c,actor):
        revision,s,problem = job_search.saved(c)
        if problem: fail(409,problem)
        if revision!=req.revision: fail(409,"The limits were changed elsewhere")
        try: s = changed(s,req.limits)
        except (ValueError,RecursionError) as error: fail(422,str(error))
        c.execute("INSERT OR REPLACE INTO job_settings VALUES(1,?,?,?)",(revision+1,json.dumps(s),core.now()))
        return dict(revision=revision+1)
    return mutate(authorization,"owner","job-search:limits",req,op)
