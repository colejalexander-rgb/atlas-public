"""Jobs near home that would bring in money soon, on a list of their own. JOB-22.

The rules are those of the older Job Search app's list of local jobs, without AI. Everything about the person looking is in
the "local" part of the settings. Without that part, or with one that does not fit, there is no such list. The fixed numbers
here are the older app's own. local-cases.json holds what its own code answers, and test_local.py compares.

Only what is given decides: no file, clock or connection.
"""
import json, re
from datetime import timedelta
try:                                            # inside Atlas, where this folder is a package
    from .gate import HOURS, conflict, moment, parse_salary, starting
    from .posting import EXAMPLE, alike
except ImportError:
    from gate import HOURS, conflict, moment, parse_salary, starting
    from posting import EXAMPLE, alike

NEAR = {"local_ideal","local_ok","local_stretch"}
PART_TIME = re.compile(r"\b(part[- ]?time|peak[- ]?time|pt\b|\d{1,2}\s*-\s*\d{1,2}\s*hours|\d{1,2}\s*hours per week)|\b0?\.\d+\s*fte\b",re.I)
ON_CALL = re.compile(r"\b(per diem|prn|on[- ]call|as needed|casual)\b",re.I)
TEMPORARY = re.compile(r"\b(temporary|temp|seasonal|lte|limited[- ]term|project position|contract)\b",re.I)
TO_HIRE = re.compile(r"\b(temp[- ]to[- ]hire|temp[- ]to[- ]perm|contract[- ]to[- ]hire|right[- ]to[- ]hire)\b",re.I)
NIGHTS = re.compile(r"\b(overnight|night shift|nights|3rd shift|third shift|noc)\b",re.I)
WEEKENDS = re.compile(r"\b(weekends? (required|only)|every (other )?weekend|saturday and sunday)\b",re.I)
DAYTIME = re.compile(r"\b(monday\s*(-|through|to|–)\s*friday|m\s*-\s*f\b|weekdays?|business hours|day shift|1st shift)\b",re.I)
FAST = re.compile(r"\b(immediate(ly)? (start|hire|opening)|start (asap|immediately|this week|next week)|hiring now|urgently hiring|now hiring|same[- ]day|weekly pay|paid weekly|sign[- ]on bonus|walk[- ]in interview)",re.I)
START = 1500      # characters of a posting in which its hours and its haste are looked for
MOST = dict(pay=40,commute=20,schedule=15,stability=15,fast=10)      # what each part of the score can reach before it is weighed
STEADY = dict(permanent=15,to_hire=11,temporary=6,on_call=3)

def check(given):
    """The local part, or a ValueError that names what does not fit. Its made-up shape is in example_settings.json."""
    alike(given,{**EXAMPLE["local"],"hourly_floor":.5,"hourly_good":.5},"local")      # pay by the hour may have cents
    if given["hourly_floor"]>given["hourly_good"]: raise ValueError("local.hourly_floor is above local.hourly_good")
    if not any(given["weights"].values()): raise ValueError("local.weights has only zeros")
    if lost := set(given["off"])-given["kinds"].keys(): raise ValueError("local.off names an unknown kind: "+", ".join(sorted(lost)))
    return given
def problem(settings):
    """Why there is no local list although the settings have a part for it, or None."""
    if "local" not in settings: return None
    try: check(settings["local"])
    except (ValueError,RecursionError) as error: return f"The local part of the settings no longer fits, so no local jobs are looked for. {error}"

def kind_of(title,s):
    """The first kind, switched on or not, with a phrase in the title."""
    return next((kind for kind,phrases in s["kinds"].items() if any(starting(p).search(title.lower()) for p in phrases)),None)
def hourly(job):
    """(lowest, highest, the words that said it), an hour. The title goes first, then what the site says, then the posting."""
    low,high,said = parse_salary(job.title)
    if not (low or high): low,high,said = job.salary_min,job.salary_max,job.salary_text
    if not (low or high): low,high,said = parse_salary(job.description)
    low,high = (round(v if v<300 else v/HOURS,2) if v else None for v in (low,high))
    return low or high,high or low,said
def reached(s,top,minutes,part_time,steady,day,nights,weekends,signs):
    """What each part of the score reaches, out of MOST."""
    floor,good,most = s["hourly_floor"],s["hourly_good"],s["commute_max"]
    if top is None: pay = 16
    elif top>=good+4: pay = 40
    elif top>=good: pay = 34+6*(top-good)/4
    else: pay = 24+10*max(0,top-floor)/max(.01,good-floor)
    commute = 20 if minutes<=10 else max(8,20-12*(minutes-10)/max(1,most-10))
    schedule = (15 if day else 12)-3*part_time-8*nights-4*weekends
    return dict(pay=pay,commute=commute,schedule=max(0,schedule),stability=STEADY[steady],fast=min(10,5*sum(x in signs for x in ("starts fast","weekly pay"))))
def total(weights,got): return round(100*sum(weights[k]*(got[k]/MOST[k]) for k in MOST)/sum(weights.values()),1)
def score(s,*given): return total(s["weights"],reached(s,*given))

def hours(job,s):
    """(part-time, how steady, daytime, nights, weekends, what it says of haste and of the employer), from what the posting says."""
    title,text,kinds = job.title or "",job.description or "",getattr(job,"employment_type",None) or ""
    head,employer,signs = f"{title} {kinds} {text[:START]}",(job.company or "").lower(),[]
    part_time = bool(PART_TIME.search(title) or PART_TIME.search(kinds))
    steady = "permanent"
    if TO_HIRE.search(head): steady = "to_hire"; signs.append("temp-to-hire")
    elif ON_CALL.search(title): steady = "on_call"
    elif TEMPORARY.search(title) or TEMPORARY.search(kinds): steady = "temporary"
    if m := FAST.search(head): signs.append("weekly pay" if "weekly" in m[0].lower() else "starts fast")
    if any(name.lower() in employer for name in s["staffing_agencies"]): signs.append("staffing agency")
    return part_time,steady,bool(DAYTIME.search(head)),bool(NIGHTS.search(head)),bool(WEEKENDS.search(head)),signs

PARTS = dict(pay="Pay",commute="Drive",schedule="Hours",stability="Steadiness",fast="Quick start and pay")
KINDS = dict(permanent="a lasting job",to_hire="temp-to-hire",temporary="temporary",on_call="per diem or on call")
def explain(job,row,s):
    """The sum behind the score of a local job that is held (JOB-30): its parts out of 100, their weights and words. row holds hourly_max and commute_min."""
    top,minutes = row["hourly_max"],row["commute_min"]
    if minutes is None: return None
    part_time,steady,day,nights,weekends,signs = hours(job,s)
    got = reached(s,top,minutes,part_time,steady,day,nights,weekends,signs)
    floor,good,quick = s["hourly_floor"],s["hourly_good"],[x for x in ("starts fast","weekly pay") if x in signs]
    why = dict(pay=["No pay is stated" if top is None else f"Up to ${top:,.2f} an hour. Your lowest is ${floor:,.2f} and good is ${good:,.2f}"],
        commute=[f"{minutes:g} minutes one way, of at most {s['commute_max']}"],
        schedule=["Daytime or weekdays said" if day else "No daytime or weekdays said",*(w for yes,w in ((part_time,"Part-time takes off"),(nights,"Nights take off"),(weekends,"Weekends take off")) if yes)],
        stability=[f"It reads as {KINDS[steady]}"],fast=["Says: "+", ".join(quick) if quick else "Says nothing of a quick start or weekly pay"])
    why = {k:[*why[k],f"{got[k]:.4g} of {MOST[k]}"] for k in MOST}
    parts = {k:got[k]/MOST[k]*100 for k in MOST}
    return parts,s["weights"],why,total(s["weights"],got)

ONLY_START = "only the start of its text was read, open the original"      # Adzuna gives no more (JOB-28)
def judge(job,place,settings,now):
    """What the local list says of a posting, under the names job_records.Local has, or None when it does not belong there.
    place comes from posting.where. The part has to pass check(), see problem()."""
    s = settings.get("local")
    if not s: return None
    title,text,kinds = job.title or "",job.description or "",getattr(job,"employment_type",None) or ""
    kind = kind_of(title,s)
    if not kind or kind in s["off"]: return None
    if any(re.search(p,title,re.I) for p in s["exclude"]) or any(re.search(p,text,re.I) for p in s["exclude_in_posting"]): return None
    employer = (job.company or "").lower()
    if any(re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)",employer) for name in s["exclude_companies"]): return None
    if place.mode=="remote" or place.bucket not in NEAR or place.minutes is None or place.minutes>s["commute_max"]: return None
    limit,posted = settings["max_age_days"],moment(job.posted_at)
    if limit and posted and job.source not in settings["direct_sources"] and posted<now-timedelta(days=limit): return None
    low,high,said = hourly(job)
    if high is not None and high<s["hourly_floor"]: return None

    remarks = []
    if job.source=="adzuna": remarks.append(ONLY_START)
    if high is None: remarks.append("pay not posted")
    part_time,steady,day,nights,weekends,signs = hours(job,s)
    if part_time:
        if not s["part_time"]: return None
        remarks.append("part-time")
    if steady=="on_call": remarks.append("per diem / on call")
    elif steady=="temporary": remarks.append("temporary")
    if nights: remarks.append("nights")
    if weekends: remarks.append("weekends")
    level,why = conflict(job,settings)
    return dict(passed=1,eligible=1,career=0,part_time=int(part_time),kind=kind,reasons=json.dumps(remarks),signals=json.dumps(signs),hourly_min=low,hourly_max=high,pay_source=said,
        commute_min=place.minutes,score=score(s,high,place.minutes,part_time,steady,day,nights,weekends,signs),conflict=level,conflict_why=why)
