"""The shape of the owner's Job Search records and settings. Atlas and the importer check with this same code.

Nothing here changes a value: a space at the end of a note stays. A problem names the record and the field, never what was in it.
"""
import json, re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError
from adapters.jobsearch import posting
import job_sources as sources
import job_sites,job_careers      # add their sites to the sources

# The older app's stages. Shortlisted is saved, and passed is hidden: the owner decided not to apply.
STATUSES = ("shortlisted","ready_to_apply","applied","recruiter_screen","interview","offer","rejected","withdrawn","closed","passed")
PART = 8_000_000   # characters in one part of an import
# The older app's reasons for "not interested", in the words it puts into a note. It learns from LESSONS, and from other only with a note.
REASONS = dict(experience="Needs experience I don't have",too_senior="Too senior for me",work="Not the kind of work I want",pay="Pay too low",schedule="Hours, travel or on-call",
    location="Location or commute",company="Not this company",closed="Posting is closed or filled",other="Something else")
LESSONS = {"experience","too_senior","work","pay","schedule","location"}

def moment(text):
    """The one way the older app writes a time, so that two can be compared as text."""
    try: right = datetime.fromisoformat(text).isoformat(timespec="seconds")==text and text.endswith("+00:00")
    except ValueError: right = False   # Python's own message repeats the text
    if not right: raise ValueError("Not a time in UTC")
    return text
Moment = Annotated[str,AfterValidator(moment)]
Text = str|None
Number = int|float|None
Flag = Annotated[int,Field(ge=0,le=1)]
Id = Annotated[str,Field(pattern=r'^[0-9a-f]{12}$')]

class Row(BaseModel): model_config = ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
class Posting(Row):
    id:Id
    source:str; external_id:str; company:str; title:str
    url:Text; location:Text; description:Text; posted_at:Text; work_mode_hint:Text
    salary_min:Number; salary_max:Number; salary_text:Text
    extra:Text                 # JSON, as the site gave it
    dedupe_key:Text
    duplicate_of:Id|None       # the copy that is shown in its place
    first_seen:Moment; last_seen:Moment
    active:Flag
    digested_at:Moment|None    # when it was first in a daily list
    link_status:Text; link_checked_at:Moment|None; link_final_url:Text
class Decision(Row):
    id:Id                      # the posting's
    status:Literal[STATUSES]
    applied_at:Moment|None; updated_at:Moment
    notes:Text
    resume_variant:Text        # the name of the resume that was sent, not the resume
    next_action:Text; next_action_at:Text
    lane:Text
class Pass(Row):
    """A "not interested" answer. One without a posting hides an employer."""
    id:Annotated[int,Field(ge=1)]
    job_id:Text; title:Text; company:Text
    reasons:str                # a JSON list
    detail:Text; note:Text
    created_at:Moment
    active:Flag                # 0 when the owner took it back
class Rating(Row):
    id:Id                      # the posting's
    passed:Flag; eligible:Flag|None; senior:Flag|None; rescore_due:Flag|None
    reasons:Text               # why it was dropped, or labels
    work_mode:Text; bucket:Text; loc_weight:Number; loc_note:Text; commute_min:Number
    home:Text; home_why:Text; mobility:Text; mobility_evidence:Text
    conflict:Text; conflict_why:Text
    yoe:Number; family:Text; employment_type:Text
    sal_min:Number; sal_max:Number; sal_source:Text; salary_lane:Text
    kw_score:Number; kw_hits:Text; kw_missing:Text
    ai_fit:Number; ai_verdict:Text; ai_summary:Text; ai_why:Text; ai_flags:Text; ai_model:Text; ai_scored_at:Moment|None; ai_reads:Text
    components:Text; why_not:Text; gaps:Text
    rule_components:Text; rule_verdict:Text; rule_why:Text; rule_why_not:Text; rule_gaps:Text
    rank:Number; scored_at:Moment
# What Atlas writes when it rates a posting that a copy holds (JOB-30). Such a row keeps these when the next copy says nothing else new.
RATED = {"kw_score","kw_hits","kw_missing","rule_components","rule_verdict","rule_why","rule_why_not","rule_gaps","rank","scored_at"}
class Local(Row):
    """The rating on the older app's second list, of local jobs. Its reasons are apart from the first list's."""
    id:Id                      # the posting's
    passed:Flag; eligible:Flag|None; career:Flag|None; part_time:Flag|None
    kind:Text; reasons:Text; signals:Text
    hourly_min:Number; hourly_max:Number; pay_source:Text; commute_min:Number; score:Number
    conflict:Text; conflict_why:Text
    scored_at:Moment
class Change(BaseModel):
    """What the owner does to a decision (JOB-06). None leaves a field as it is, and an empty text empties it."""
    model_config = ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
    status:Literal[STATUSES]|None = None
    note:str = Field(default="",max_length=2000)         # added below the earlier ones
    day:str = Field(default="",max_length=10)            # the note's, where the owner is
    next_action:str|None = Field(default=None,max_length=500)
    next_action_at:Annotated[str,Field(pattern=r'^([0-9]{4}-[0-9]{2}-[0-9]{2})?$')]|None = None
    resume_variant:str|None = Field(default=None,max_length=200)
    reasons:list[Literal[tuple(REASONS)]]|None = Field(default=None,max_length=len(REASONS))   # an empty list only hides
    detail:str = Field(default="",max_length=200)        # which experience is missing
    employer:Literal["hide","show"]|None = None
    take_back:int|None = None                            # the ID of an answer

KINDS = dict(postings=Posting,decisions=Decision,passes=Pass,ratings=Rating,locals=Local)

def checked(kind,row):
    try: return KINDS[kind].model_validate(row).model_dump()
    except ValidationError as error:
        first = error.errors()[0]
        name = row.get("id") if isinstance(row,dict) else None
        raise ValueError(f"{kind}, ID {str(name)[:20]}: {'.'.join(str(p)[:40] for p in first['loc']) or 'the row'}: {first['msg'][:200]}") from None

def change(text):
    """The problem names the field, never what was typed."""
    try: given = Change.model_validate_json(text)
    except ValidationError as error:
        first = error.errors()[0]
        raise ValueError(f"{'.'.join(str(p)[:40] for p in first['loc']) or 'the change'}: {first['msg'][:200]}") from None
    done = given.model_fields_set
    if not done or ({"employer","take_back"}&done and len(done)>1): raise ValueError("Give one change at a time")
    if given.reasons is not None and given.status!="passed": raise ValueError("Reasons belong to Not interested")
    if given.next_action_at: date(given.next_action_at)
    return given
def date(text):
    try: return datetime.strptime(text,"%Y-%m-%d").date()
    except ValueError: raise ValueError("That is not a day") from None

def loaded(text):
    """JSON from the owner's own file. A name given twice is refused."""
    def once(pairs):
        if len(found := dict(pairs))<len(pairs): raise ValueError("The file names a setting twice: "+", ".join(sorted(k for k,n in Counter(k for k,_ in pairs).items() if n>1)))
        return found
    try: return json.loads(text,object_pairs_hook=once)
    except json.JSONDecodeError as error: raise ValueError(f"The file is not JSON: line {error.lineno}, {error.msg}") from None
    except RecursionError: raise ValueError("The file is nested too deeply") from None
def settings(text):
    """The owner's own settings, checked by the rules that use them. The order is kept, as the first job family wins."""
    given = loaded(text)
    posting.settings(given)
    if posting.unrated(given)==posting.unrated(posting.EXAMPLE): raise ValueError("These are the made-up example settings. Give your own")
    return given

# ---- Where new postings are asked for (JOB-07). The names are the older app's own, so that its lists fit.
Term = Annotated[str,Field(min_length=1,max_length=100)]
Terms = Annotated[list[Term],Field(max_length=30)]
Category = Annotated[str,Field(pattern=r'^[a-z0-9&-]{1,80}$')]
Sites = list[Literal["linkedin","indeed"]]
class Listed(BaseModel): model_config = ConfigDict(extra="ignore",strict=True)     # the older app has more settings than Atlas reads
class Employer(Listed):
    name:Annotated[str,Field(min_length=1,max_length=200)]
    ats:Annotated[str,Field(pattern=r'^[a-z0-9_]{1,30}$')]
    slug:str|None=None
    url:Annotated[str,Field(max_length=500)]|None=None
    search:Terms=[]
    max_pages:int=Field(default=5,ge=1,le=10)
    region:str|None=None
    system:Literal["peoplesoft"]|None=None      # the reader, when `ats` is a name of the owner's own (JOB-11 v2)
    state:Annotated[str,Field(pattern=r'^[A-Z]{2}$')]|None=None      # where the towns are, for a site that names only the town
    place:Annotated[str,Field(max_length=100)]|None=None
    enabled:bool=True
class Himalayas(Listed): enabled:bool=True; searches:Terms=[]; pages:int=Field(default=2,ge=1,le=3)
class Jobicy(Listed): enabled:bool=True; industries:Annotated[list[Category],Field(max_length=10)]=[]
class Categories(Listed): enabled:bool=True; categories:Annotated[list[Category],Field(max_length=10)]=[]
class WordSearch(Listed):
    term:Term
    remote:bool=False
    location:Annotated[str,Field(max_length=100)]|None=None
    distance:int=Field(default=40,ge=0,le=200)               # miles
    sites:Sites=[]                                           # those of the group when empty, as with the next two
    results_wanted:int|None=Field(default=None,ge=1,le=1000)
    hours_old:int|None=Field(default=None,ge=1,le=720)
class WordSearches(Listed):
    """What LinkedIn and Indeed are asked through JobSpy (JOB-10)."""
    enabled:bool=True
    sites:Annotated[Sites,Field(min_length=1)]=["linkedin","indeed"]
    results_wanted:int=Field(default=30,ge=1,le=1000)
    hours_old:int=Field(default=72,ge=1,le=720)
    searches:Annotated[list[WordSearch],Field(max_length=100)]=[]
BOARDS = dict(himalayas=(Himalayas,"searches"),jobicy=(Jobicy,None),remotive=(Categories,"categories"),weworkremotely=(Categories,"categories"))
EXAMPLE_SEARCHES = Path(__file__).parent/"adapters/jobsearch/example_searches.json"

def part(model,given,where):
    try: return model.model_validate(given).model_dump()
    except ValidationError as error:
        first = error.errors()[0]
        raise ValueError(f"{'.'.join([where,*(str(p)[:40] for p in first['loc'])])}: {first['msg'][:200]}") from None
GROUPS,ONLY = {"companies","remote_boards","jobspy"},"Give companies, remote_boards and jobspy, and nothing else"
def searches(text,saved=False):
    """The employers and searches, checked. A board is read only when it is named here. In a list saved by an earlier
    version an address on a site it did not read may be wrong. That employer is not read, and the others are."""
    given = loaded(text)
    if not isinstance(given,dict) or set(given)-GROUPS: raise ValueError(ONLY)
    companies,boards = given.get("companies") or [],given.get("remote_boards") or {}
    if not isinstance(companies,list) or not isinstance(boards,dict) or len(companies)>300: raise ValueError("companies is a list of at most 300, and remote_boards a group")
    out = dict(companies=[],remote_boards={})
    for n,entry in enumerate(companies,1):
        e = part(Employer,entry,f"companies.{n}")
        bad = lambda what:ValueError(f"companies.{n}.{what}")
        if e["system"] and (e["ats"] in sources.COMPANY or e["ats"] in BOARDS) and e["ats"]!=e["system"]: raise bad("system cannot go with a site that has its own reader")
        if e["ats"]=="workday":
            if not e["url"] or not sources.workday_board(e["url"]): raise bad("url must be a careers address at myworkdayjobs.com, with the site's name after it")
        elif sources.kind(e) in sources.CHECK:
            if not saved and (wrong := sources.CHECK[sources.kind(e)](e)): raise bad(wrong)
        elif e["ats"] in sources.COMPANY and not re.fullmatch(sources.SLUG,e["slug"] or ""): raise bad("slug must be the board's short name")
        out["companies"].append(e)
    own = {}
    for n,e in enumerate(out["companies"],1):
        if sources.kind(e)!="peoplesoft" or own.setdefault(e["ats"],e["url"])==e["url"]: continue
        if saved: e["url"] = None      # not read, and the others are
        else: raise ValueError(f"companies.{n}.ats is the name of another site. Its postings could not be told apart")
    for name,(model,needs) in BOARDS.items():
        if name not in boards: continue
        cfg = part(model,boards[name] or {},f"remote_boards.{name}")
        if not cfg.pop("enabled") or boards.get("enabled") is False: continue
        if needs and not cfg[needs]: raise ValueError(f"remote_boards.{name}.{needs} needs at least one entry")
        out["remote_boards"][name] = cfg
    if given.get("jobspy") is not None:      # left out unless it is given, so that a list saved before stays as it was
        # One that is switched off is not looked at: the older app knows sites that Atlas does not.
        if not (isinstance(given["jobspy"],dict) and given["jobspy"].get("enabled") is False):
            cfg = part(WordSearches,given["jobspy"],"jobspy"); del cfg["enabled"]
            if not cfg["searches"]: raise ValueError("jobspy.searches needs at least one entry")
            out["jobspy"] = cfg
    if not any(out.values()): raise ValueError("The file names no employer and no board")
    if out==example_searches(): raise ValueError("These are the made-up example searches. Give your own")
    return out
def example_searches():
    given = json.loads(EXAMPLE_SEARCHES.read_text(encoding="utf-8"))
    return dict(companies=[Employer.model_validate(e).model_dump() for e in given["companies"]],
        remote_boards={n:{k:v for k,v in BOARDS[n][0].model_validate(c).model_dump().items() if k!="enabled"} for n,c in given["remote_boards"].items()})
