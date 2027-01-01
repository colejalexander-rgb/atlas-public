"""Whether a posting is worth reading, and why not. Free rules, run before anyone or any AI reads it.

A dropped posting says why. A kept one carries labels: a stretch, pay under the target, pay unknown, a long drive or a
mention of an employer to watch for, if one is set. The conflict levels are labels to check, not answers.
"""
import functools, math, re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from itertools import islice
try: from .posting import DESCRIPTION, tidy      # inside Atlas, where this folder is a package
except ImportError: from posting import DESCRIPTION, tidy

# ---- Years of experience
WORDS = dict(one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10)
N = "|".join(WORDS)
PAREN = r"(?:\s*\(\s*\d{1,2}(?:\s*-\s*\d{1,2})?\s*\+?\s*\))?"   # five (5), Four to Five (4-5)
YEARS = re.compile(rf"(?<![\w.$,])(\d{{1,2}}(?:\.\d)?|{N})(?![\d,]){PAREN}(\s*(?:\+|plus|or more))?\s*(?:(?:-|to)\s*(?:\d{{1,2}}|{N})\s*)?{PAREN}"
    r"\s*(\+\s*)?(?:years?|yrs?)(?:\(s\)|\b)(?:'|’)?(\s*(?:\+|plus|or more))?",re.I)
ANY_YEARS = re.compile(r"\b(?:years?|yrs?)\b",re.I)
CLAUSE_END = re.compile(r"(?=[\s•·;|])(?:\n|[•·;|]|(?<=[.!?])\s+|\s\*\s|\s{2,}-\s)")
AFTER = re.compile(r"^\s*(?:of\s+)?(?:[\w&/,()'’.:-]+\s+){0,10}?experience",re.I)
JOINED = re.compile(r",?\s*\b(?:plus|and also|along with|in addition to)\b|,\s*and\b",re.I)
OR_ROUTE = re.compile(r"(?:^|\n|[.;•])\s*(?:-\s*)?or\b|\bor\s*(?:\n|$)",re.I)
ASKING = re.compile(r"(?:minimum(?:\s+of)?|min\.?|at\s+least|requires?|required|need|have|bring|with|ideally|prefer(?:ably)?|about|approximately|roughly)\s*:?\s*$",re.I)
NOT_WORK = re.compile(r"^\s*(?:of\s+age|old|of\s+service|of\s+employment|of\s+hire|of\s+(?:tuition|coverage)|(?:degree|college|university|program|contract|term|warranty|vesting|commitment)\b)",re.I)
HISTORY = re.compile(r"\b(?:for|over|after|within|past|last|next|every|spent|since|nearly|almost|the|our|in)(?:\s+(?:more\s+than|over|about|nearly|almost))?\s*$",re.I)
OURS = re.compile(r"\b(?:we|we've|we’ve|our|us|has|company|firm|founded)\b",re.I)
DOING = re.compile(r"\s*(?:in|as|of|working|supporting|with|on|doing|performing|managing|leading|handling|within|at)\b",re.I)
PREFER = re.compile(r"prefer|ideally|nice to have|bonus|desired|a plus",re.I)
PREFERRED = re.compile(r"\b(?:preferred|desired|a plus|nice to have|bonus|ideal)\b",re.I)
MUST = re.compile(r"requir|must|minimum|mandatory",re.I)
OTHERWISE = re.compile(r",\s*or\b|\bor\s+(?:an?|with|equivalent|\d)\b",re.I)
SIDE_NOTE = re.compile(r"\((?=[^()]*\s)[^()]*\)")
NEAR,MENTIONS = 5000,200   # characters read on each side of a mention, and mentions read in one posting
HEAD_END = r"(?:\s+(?:qualifications|skills|experience|requirements|skills\s*(?:&|and)\s*experience))?\W*$"
PREFER_HEAD = re.compile(r"^\W*(?:(?:desired|preferred)(?:\s*(?:/|and|&|or)\s*(?:desired|preferred))?|nice[- ]to[- ]haves?|bonus(?: points)?|pluses|extra credit|additional(?: preferred)?)"+HEAD_END,re.I)
MUST_HEAD = re.compile(r"^\W*(?:required|requirements|minimum|basic|must[- ]haves?|qualifications|what you(?:'|’)?ll (?:need|bring)|who you are|about you|you have|experience)"+HEAD_END,re.I)

@dataclass(frozen=True)
class Ask:
    years:float
    preferred:bool
    group:int      # asks in one group are other ways in, and any one will do. -1 when only preferred
    clause:str

def closes(after):
    """Whether "preferred" ends the ask. In mid-sentence, as in "at a large firm (preferred) or a start-up", it is about something else."""
    hits = list(PREFERRED.finditer(after))
    return bool(hits) and len(re.findall(r"\w+",after[hits[-1].end():]))<=3
def is_ask(m,before,after):
    """An ask, and not the company's history, an age or a benefit."""
    if NOT_WORK.search(after): return False
    ours = OURS.search(before[-40:])
    if AFTER.search(after): return not ours
    if ours or HISTORY.search(before): return False
    ranged = m[2] or m[3] or m[4] or "-" in m[0] or " to " in m[0].lower()
    starts = not before.strip(" \t*-:#>") or ASKING.search(before)
    return bool("experience" in before[-90:].lower() or (ranged and (starts or after.strip())) or (starts and DOING.match(after)) or re.match(r"\s*\(?\s*required",after,re.I)
        or (before.rstrip().endswith("(") and after.lstrip().startswith(")") and len(re.findall(r"\w+",after))<=1))   # Pruning (2 Years)

def years_asks(text): return read_years(text)[0]
@functools.lru_cache(maxsize=256)
def read_years(text):
    """The asks, and whether some of the text was left out because it is far longer than a real posting."""
    text = tidy(text,DESCRIPTION)
    if not ANY_YEARS.search(text): return (),False
    text = re.sub(r"[‐-―−]","-",text.replace("**","").replace("__",""))
    ends = [0,*(m.end() for m in CLAUSE_END.finditer(text)),len(text)]
    clauses,section = [],None
    for a,b in zip(ends,ends[1:]):
        clause = text[a:b].strip()
        if clause and len(clause)<=60 and not YEARS.search(clause):
            section = "prefer" if PREFER_HEAD.search(clause) else "must" if MUST_HEAD.search(clause) else section
        clauses.append((a,b,section))
    out,k,last,last_end,group = [],0,-1,-1,-1   # last: the clause of the last required ask
    mentions = list(islice(YEARS.finditer(text),MENTIONS+1)); cut = len(mentions)>MENTIONS
    for m in mentions[:MENTIONS]:
        while k+1<len(clauses) and clauses[k][1]<=m.start(): k += 1
        a,b,section = clauses[k]
        n = m[1].lower()
        years = float(n) if n[0].isdigit() else WORDS[n]
        cut = cut or a<m.start()-NEAR or b>m.end()+NEAR
        a,b = max(a,m.start()-NEAR),min(b,m.end()+NEAR)
        before,after = text[a:m.start()],text[m.end():b]
        if years>15 or not is_ask(m,before,after): continue
        between = text[last_end:m.start()] if last_end>=0 else ""
        # "4+ years, with at least 2 in pruning" is one ask. "5+ years, or 3+ with a degree" is another way in.
        if k==last and not OTHERWISE.search(between): continue
        # "Preferred" is judged on this ask's own words: up to the next ask, without notes in brackets or an earlier item.
        following = YEARS.search(after)
        mine_after = SIDE_NOTE.sub("",after[:following.start()] if following else after)
        mine_before = JOINED.split(before)[-1]
        if MUST.search(mine_before+m[0]+mine_after): preferred = False
        else: preferred = bool(PREFER.search(mine_before)) or closes(mine_after) or section=="prefer"
        if not preferred:
            if not (last_end>=0 and len(between)<400 and (k==last or OR_ROUTE.search(between))): group += 1
            last,last_end = k,m.end()
        out.append(Ask(years,preferred,-1 if preferred else group,text[a:b].strip()))
    return tuple(out),cut
def years_required(text):
    """The smallest required number, a half rounded up. "2+ required, 5+ preferred" means 2."""
    return min((math.ceil(a.years) for a in years_asks(text) if not a.preferred),default=None)

# ---- Pay
MONEY = r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*([kK])?"
RANGE = re.compile(MONEY+r"\s*(?:USD\s*)?(?:-|–|—|to)\s*"+MONEY+r"(?:\s*(?:USD|usd))?\s*(?:/|per|an|a)?\s*(hour|hr|year|yr|annual|annually|month)?",re.I)
SINGLE = re.compile(MONEY+r"\s*(?:/|per|an|a)\s*(hour|hr|year|yr)",re.I)
ELSE = re.compile(r"[ \t]*(?:USD[ \t]*)?(?:/|per\b|an?\b)[ \t]*(?:day|week|shift|visit|session)\b(?![ \t]*(?:shift|in the life))",re.I)   # a small range with no unit is then not by the hour
ONCE = re.compile(r"(?:sign(?:-| )?on|signing|referral|retention) bonus(?:es)?\b[^.\n$]{0,20}$",re.I)      # money paid once is not the pay
HOURS = 2080   # in a full-time year
def parse_salary(text):
    """The first likely range as (low, high, its words), a year."""
    text = tidy(text,DESCRIPTION)
    amount = lambda v,k:float(v.replace(",",""))*(1000 if k else 1)
    for m in RANGE.finditer(text):
        low,high,unit = amount(m[1],m[2]),amount(m[3],m[4]),(m[5] or "").lower()
        if m[4] and not m[2] and low<1000 and low*1000<=high: low *= 1000      # "$60-$80k"
        hourly = unit in ("hour","hr") or (not unit and high<200)
        if ONCE.search(text,max(0,m.start()-60),m.start()): continue
        if not unit and high<200 and ELSE.match(text,m.end(4) if m[4] else m.end(3)): continue
        if high<low or (hourly and not 7<=high<=300): continue
        times = 12 if unit=="month" else HOURS if hourly else 1
        if 15000<=high*times<=600000: return low*times,high*times,m[0].strip()
    if m := SINGLE.search(text):
        value = amount(m[1],m[2])*(HOURS if m[3].lower() in ("hour","hr") else 1)
        if 15000<=value<=600000: return value,value,m[0].strip()
    return None,None,None
def salary_lane(low,high,pay):
    top = high or low
    return "unknown" if not top else "below" if top<pay["floor"] else "compromise" if top<pay["target"] else "meets"

# ---- The title
@functools.lru_cache(maxsize=4096)
def starting(phrase): return re.compile(rf"(?<!\w){re.escape(phrase.lower())}")   # "pot" is not in "Depot"
def word_in(words,text): return any(re.search(rf"(?<!\w){re.escape(w.lower())}s?(?!\w)",text) for w in words)
def phrases_in(title,s): return [(family,p) for family,phrases in s["titles"]["families"].items() for p in phrases if starting(p).search((title or "").lower())]
def plain_role(title,s):
    """A role such as helper, in a title that names no work outside the owner's field."""
    t = (title or "").lower()
    return not any(re.search(p,t,re.I) for p in s["titles"]["off_lane"]) and word_in(s["titles"]["roles"],t)
def job_family(title,description,s,similarity=None):
    """The first family with a phrase in the title. A plain title needs two words of a family's field in the posting, or one
    when the posting reads like a resume. similarity says how much, from 0 to 1."""
    t,cfg,found = (title or "").lower(),s["titles"],phrases_in(title,s)
    text = t+" "+(description or "").lower()
    count = lambda c:sum(term.lower() in text for term in c["terms"])
    if found: return next((c["family"] for c in cfg["context"] if found[0][0] in c["over"] and count(c)>=2),found[0][0])
    close = similarity is not None and similarity>=cfg["min_similarity"] and plain_role(title,s)
    if word_in(cfg["generic"],t):
        for c in cfg["context"]:
            if count(c)>=(1 if close else 2): return c["family"]
    return "adjacent" if close and cfg["adjacent"] else None
def title_exclusion(title,s):
    """(the pattern that drops the title, the senior pattern that drops it unless few years are asked)."""
    cfg,found,bare,senior = s["titles"],phrases_in(title,s),(title or "").lower(),None
    for _,phrase in found: bare = starting(phrase).sub(" ",bare)   # so "Shop Staff" is not dropped for "staff"
    in_lane = any(family in cfg["in_lane"] for family,_ in found)
    for pattern in cfg["exclude"]:
        m = re.search(pattern,bare,re.I)
        if not m or (in_lane and pattern in cfg["exclude_unless_in_lane"]): continue
        if not cfg["senior_max_years"] or not re.fullmatch(r"senior|sr\.?",m[0].strip(),re.I): return pattern,None
        senior = senior or pattern
    return None,senior

# ---- A license, and an optional employer to watch for
REQUIRED = re.compile(r"\b(required|must|minimum|need to have|requirement)\b",re.I)
def either(words): return "|".join(re.escape(w) for w in words) or r"(?!)"   # no words match nothing
def license_required(text,s):
    for m in re.finditer(rf"\b(active|current|valid|unrestricted)\s+(\w+\s+){{0,3}}({either(s['licenses'])})\s+licen[sc]e",text or "",re.I):
        near = text[max(0,m.start()-80):m.end()+80]
        if REQUIRED.search(near) and not re.search(r"prefer|plus|nice to have",near,re.I): return m[0]
def conflict(job,s):
    """red, yellow, clear or none, with a reason."""
    c,company,title,text = s["conflict"],job.company or "",job.title or "",job.description or ""
    name,n = c["name"],re.escape(c["name"])
    if not name: return "none","no employer to watch for is set"
    if company.lower() in map(str.lower,c["clear_employers"]): return "clear","you marked this employer as no conflict"
    if re.search(rf"(?<!\w){n}(?!\w)",title,re.I) and not re.search(rf"{n} ({either(c['not_in_title'])})",title,re.I): return "red",f"{name} in the job title"
    for m in re.finditer(rf"({n}\s+(\w+\s+){{0,3}}({either(c['credentials'])})|{re.escape(c['holder'])} in {n}|{n}[- ]{re.escape(c['holder'])})",text,re.I):
        near = text[max(0,m.start()-120):m.end()+120]
        if REQUIRED.search(near) and not re.search(r"prefer|plus|nice to have|ideal",near,re.I): return "red",f"requires a {name} credential: \"{near.strip()[:140]}\""
    for other in c["competitors"]:
        if re.search(rf"(?<!\w){re.escape(other)}(?!\w)",company,re.I): return "yellow",f"{other} may compete with {name}: check it yourself"
    # Capitals count here.
    said = re.search(rf"(?<!\w)({n}|{re.escape(name.upper())})(?!\w)(?!\s+({either(c['not_followed_by'])}))|(?<!\w)({either(c['products'])})(?!\w)",text)
    field = re.compile(rf"(?<!\w)({either(c['field_words'])})(?!\w)",re.I)
    if said and field.search(text): return "yellow",f"posting mentions {said[0]}: likely a customer of {name}, check it yourself"
    if field.search(f"{title} {text}"): return "yellow",f"{c['field']} employer, {name} relationship unknown"
    return "none",f"not {c['field']}"

# ---- The decision
# The furthest a slider on the page may go. Past these a posting is dropped for good.
MAX_MINUTES,MAX_YEARS,MAX_DAYS = 60,6,60
def moment(text):
    try: d = datetime.fromisoformat((text or "").replace("Z","+00:00"))
    except ValueError: return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

@dataclass
class Gate:
    passed:bool
    reasons:list=field(default_factory=list)   # why it was dropped, or labels when it was kept
    years:int|None=None
    family:str|None=None
    conflict:str="none"
    conflict_why:str=""
    low:float|None=None
    high:float|None=None
    pay_from:str|None=None
    lane:str="unknown"
    read_posting:bool=False   # dropped for now. Read the full posting, then judge again
    eligible:bool=False       # fails nothing, or only what a slider can change: pay, years, age, drive, a senior title
    senior:bool=False

RULES = (("title not","family"),("title excluded","title"),("posted over","old"),("pay tops out","pay"),("asks for","years"),("requires a license","license"))
def rule_of(reason,place):
    """Which rule a dropped posting failed, from the reason decide() gave for it (JOB-27)."""
    if reason.startswith("location: "): return "place" if place.bucket!="local_reject" else "town" if place.minutes is None else "drive"
    return next((rule for start,rule in RULES if reason.startswith(start)),"watch")      # what is left is the employer to watch for
CUT = "text was cut, read the original"
def gate(job,s,place,now,similarity=None,wide=False):
    """The decision. When part of the text was left out, it might have said otherwise: the posting is kept, with the label first."""
    g = decide(job,s,place,now,similarity,wide)
    if job.cut or read_years(job.description)[1]: g.passed,g.eligible,g.reasons = True,True,[CUT,*g.reasons]
    return g
def decide(job,s,place,now,similarity,wide):
    """place comes from posting.where. similarity(description) says how close a posting reads to a resume, and without it only
    titles count. wide keeps pay under the floor."""
    title,text,cfg = job.title or "",job.description or "",s["titles"]
    blank,close,unread = not text.strip(),None,False
    if similarity and not phrases_in(title,s) and plain_role(title,s) and (cfg["adjacent"] or word_in(cfg["generic"],title.lower())):
        if blank: unread = True
        else: close = similarity(text)
    family = job_family(title,text,s,close)
    if not family and not unread: return Gate(False,["title not in a target family"])
    out,senior = title_exclusion(title,s)
    if senior and family in (None,"adjacent"): out = senior   # an adjacent title is a stretch already
    if out: return Gate(False,[f"title excluded ({out})"],family=family)

    years = years_required(text)
    # What a slider can change is collected, and the first is the reason shown. Anything else drops the posting at once.
    soft,senior_unread = [],bool(senior) and blank
    def drop(why,**more): return Gate(False,[soft[0] if soft else why],years,family,**more)
    if senior and not blank and (years is None or years>cfg["senior_max_years"]): soft.append(f"title excluded ({senior})")
    if place.weight<=0:
        if place.bucket!="local_reject" or place.minutes is None or place.minutes>MAX_MINUTES: return drop(f"location: {place.note}")
        soft.append(f"location: {place.note}")
    limit,posted = s["max_age_days"],moment(job.posted_at)
    # A company's own board drops a closed job by itself, so its postings do not age.
    if limit and posted and job.source not in s["direct_sources"] and posted<now-timedelta(days=limit):
        soft.append(f"posted over {limit} days ago")
        if (now-posted).days>max(MAX_DAYS,limit): return drop("")
    if senior_unread or not family:
        return Gate(False,[soft[0] if soft else f"title excluded ({senior})" if senior_unread else "title not in a target family"],family=family,read_posting=not soft)

    labels = list(place.flags)
    if senior and not soft: labels.append(f"stretch: senior title (asks for {years}+ years)")
    low,high,source = job.salary_min,job.salary_max,job.salary_text or ("posted" if job.salary_max else None)
    if not (low or high): low,high,source = parse_salary(text)
    low,high = (v*HOURS if v and v<300 else v for v in (low,high))   # some sites give an hourly rate without saying so
    pay = s["pay"]; lane = salary_lane(low,high,pay)
    if lane=="below" and not wide: soft.append(f"pay tops out at ${high or low:,.0f}, below floor")
    if lane=="compromise": labels.append(f"compromise pay ({pay['floor']/1000:g}-{pay['target']/1000:g}k): your call")
    if lane=="unknown": labels.append("salary unknown")
    if years is not None:
        if years>s["years"]["max"]:
            soft.append(f"asks for {years}+ years")
            if years>max(MAX_YEARS,s["years"]["max"]): return drop("")
        if years>s["years"]["stretch"]: labels.append(f"stretch: asks for {years}+ years")
    if needed := license_required(text,s): return drop(f"requires a license: {needed}")
    level,why = conflict(job,s)
    if level=="red" and not s["conflict"]["show_red"]: return drop(f"{s['conflict']['name']} risk RED: {why}",conflict=level,conflict_why=why)
    return Gate(not soft,soft+labels,years,family,level,why,low,high,source,lane,False,True,bool(senior))
