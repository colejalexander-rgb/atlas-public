"""The shape of the owner's Job Search records and settings. Atlas and the importer check with this same code.

Nothing here changes a value: a space at the end of a note stays. A problem names the record and the field, never what was in it.
"""
import json
from datetime import datetime
from typing import Annotated, Literal
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError
from adapters.jobsearch import posting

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

def settings(text):
    """The owner's own settings, checked by the rules that use them. The order is kept, as the first job family wins."""
    def once(pairs):
        if len(found := dict(pairs))<len(pairs): raise ValueError("The file names a setting twice: "+", ".join(sorted({k for k,_ in pairs if sum(k==q for q,_ in pairs)>1})))
        return found
    try: given = json.loads(text,object_pairs_hook=once)
    except json.JSONDecodeError as error: raise ValueError(f"The file is not JSON: line {error.lineno}, {error.msg}") from None
    except RecursionError: raise ValueError("The file is nested too deeply") from None
    posting.settings(given)
    if given==posting.EXAMPLE: raise ValueError("These are the made-up example settings. Give your own")
    return given
