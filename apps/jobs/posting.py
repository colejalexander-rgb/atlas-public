"""One job posting: which job it is, and where it is worked from. The rules are those of the older Job Search app.

Everything about the person looking comes from the settings. The ones in example_settings.json are made up, and a private
file outside this repository takes their place. rule-cases.json holds what the older app's own code answers, and
test_gate.py compares.
"""
import copy, functools, hashlib, json, re
from dataclasses import dataclass, field
from pathlib import Path

REMOTE,HYBRID,ONSITE,UNKNOWN = "remote","hybrid","onsite","unknown"
EXAMPLE = json.loads((Path(__file__).parent/"example_settings.json").read_text(encoding="utf-8"))
NAMED = {"commute.towns","employers.aliases","employers.starts_with","titles.families","rating.families","rating.lenses","local.kinds"}   # the owner chooses the names inside
NEEDED = {"commute.towns","titles.families","local.kinds"}
PATTERNS = {"titles.exclude","titles.off_lane","titles.exclude_unless_in_lane","rating.growth_words","local.exclude","local.exclude_in_posting"}
# An empty one switches its rule off.
MAY_BE_EMPTY = {"conflict.name","rating.certificates","rating.missing_degree.pattern","rating.front_line_titles.pattern","rating.unwanted_duties.pattern"}
STATES = dict(zip("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split(),
    """Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming,District of Columbia""".split(",")))
CODES = {name.lower():code.lower() for code,name in STATES.items()}

def example():
    """A copy of the made-up settings, for tests and as a pattern."""
    return copy.deepcopy(EXAMPLE)
def settings(given):
    """The owner's own full set, checked. Nothing missing is filled in: a made-up town must not judge a real job. The
    "rating" and "local" parts may be left out and are not looked at here: one that does not fit must not stop the filters.
    rating.py and local.py check them."""
    alike(unrated(given),unrated(EXAMPLE),"")
    if given["home"]["state"] not in STATES: raise ValueError("home.state is not a two-letter state code")
    c,t = given["commute"],given["titles"]
    if not c["ideal"]<=c["acceptable"]<=c["max"]: raise ValueError("commute.ideal, acceptable and max must rise")
    if given["pay"]["floor"]>given["pay"]["target"]: raise ValueError("pay.floor is above pay.target")
    if not any(given["weights"].values()): raise ValueError("weights would drop every posting")
    if "adjacent" in t["families"]: raise ValueError("titles.families cannot use the name adjacent")
    for where,names in (("titles.in_lane",t["in_lane"]),*(("titles.context",[c["family"],*c["over"]]) for c in t["context"])):
        if lost := set(names)-t["families"].keys(): raise ValueError(f"{where} names an unknown family: {', '.join(sorted(lost))}")
    if set(t["exclude_unless_in_lane"])-set(t["exclude"]): raise ValueError("titles.exclude_unless_in_lane has a pattern that is not in titles.exclude")
    return given
def unrated(group): return {k:v for k,v in group.items() if k not in ("rating","local")} if isinstance(group,dict) else group
def alike(given,example,where):
    """The same shape as the example, with values that can work. The first problem is named."""
    def bad(what): raise ValueError(f"{where or 'The file'} {what}")
    if isinstance(example,dict):
        if not isinstance(given,dict): bad("must be a group of settings")
        pattern = next(iter(example.values())) if where in NAMED else None
        if pattern is None and given.keys()!=example.keys():
            bad("; ".join(f"{word} {', '.join(sorted(names))}" for word,names in (("lacks",example.keys()-given.keys()),("has unknown",given.keys()-example.keys())) if names))
        if where in NEEDED and not given: bad("needs at least one entry, or every posting is dropped")
        for key,value in given.items():
            if pattern is not None: alike(key,"",where)
            alike(value,example[key] if pattern is None else pattern,f"{where}.{key}".lstrip("."))
    elif isinstance(example,list):
        if not isinstance(given,list): bad("must be a list")
        if not given and (where.startswith(("titles.families.","local.kinds.")) or where=="titles.context.terms"): bad("needs at least one entry")
        for value in given:
            if where in PATTERNS: usable(value,bad)
            else: alike(value,example[0],where)
    elif isinstance(example,bool):
        if not isinstance(given,bool): bad("must be true or false")
    elif isinstance(example,(int,float)):
        if isinstance(given,bool) or not isinstance(given,(int,float)) or not 0<=given<float("inf"): bad("must be a number, zero or more")
        if given>(36500 if where=="max_age_days" else 10**9): bad("is too large")
        if isinstance(example,int) and not isinstance(given,int): bad("must be a whole number")
    elif not isinstance(given,str): bad("must be text")
    elif not (given=="" and where in MAY_BE_EMPTY):
        if not any(ch.isalnum() for ch in given): bad("has an entry without a letter or number")
        if given!=" ".join(given.split()): bad(f"has a space too many: {given!r}")   # it would never match
TRIED = [("Zq Xw","7 Kp","Mv-9 Jj"),("Baker","Bus driver","Night guard II","Cook, days","Florist","Path layer","Tour guide","Welder")]
def usable(pattern,bad):
    if not isinstance(pattern,str): bad("must be text")
    try: found = [[re.search(pattern,text,re.I) for text in texts] for texts in (("",),*TRIED)]
    except (re.error,OverflowError,RecursionError): bad(f"has a pattern that cannot be read: {pattern}")
    if any(m and not m[0] for group in found for m in group) or any(map(all,found[1:])): bad(f"has a pattern that matches any title: {pattern!r}")

# ---- Text from strangers
# Some patterns slow down steeply on long runs of spaces or very long text. So a long gap is shortened, and text far longer
# than a real posting is cut after a whole sentence or place. Job.cut names what was cut, and gate never drops such a posting.
LONG_GAP = re.compile(r"\s{9,}")
TITLE,LOCATION,DESCRIPTION = 1000,20000,200000   # characters kept
def closed(text): return LONG_GAP.sub(lambda m:"\n  " if "\n" in m[0] else "  ",text or "")
def shown(text):
    """One line without control, invisible or direction-changing characters. Each becomes a space, which the keys below read the same way."""
    return text if not text or text.isprintable() else " ".join("".join(x if x.isprintable() or "\ud800"<=x<="\udfff" else " " for x in text).split())
def tidy(text,most):
    text = closed(text)
    return text if len(text)<=most else text[:max(text.rfind(end,0,most) for end in ".!?;|\n")+1 or most]

@dataclass
class Job:
    source:str                       # the site, such as greenhouse
    external_id:str
    company:str
    title:str
    url:str
    location:str=""                  # as posted
    description:str=""               # empty until the full posting is read
    posted_at:str|None=None          # ISO 8601
    work_mode_hint:str|None=None     # when the site has a field for it
    salary_min:float|None=None
    salary_max:float|None=None
    salary_text:str|None=None
    home_search:bool=False           # found in a search for remote jobs placed in the home state
    cut:tuple=()                     # the parts too long to be read whole
    def __post_init__(self):
        for name in ("company","title","location"): setattr(self,name,shown(getattr(self,name)))
        for name,most in dict(company=TITLE,title=TITLE,location=LOCATION,description=DESCRIPTION).items():
            if len(closed(getattr(self,name)))>most: self.cut += (name,)
            setattr(self,name,tidy(getattr(self,name),most))
    @property
    def id(self): return hashlib.sha1(f"{self.source}:{self.external_id}".encode()).hexdigest()[:12]

# ---- The same job on two sites
def norm(s): return re.sub(r"[^a-z0-9]+"," ",(s or "").lower()).strip()
ENDINGS = re.compile(r"(?:\s+(?:inc|incorporated|l\s?l\s?c|ltd|limited|corp|corporation|co|plc|lp|llp|pbc|pllc))+$")
def company_key(name):
    """Without case, punctuation, a leading The and legal endings. Words that tell two employers apart are kept."""
    raw = tidy(name,TITLE).strip().lower()
    s = re.sub(r"[.,'’()]","",raw.replace("&"," and "))
    s = re.sub(r"^the\s+","",re.sub(r"[^\w]+"," ",s).strip())
    return ENDINGS.sub("",s).strip() or raw
def employer_key(name,s):
    """company_key with the other names of one employer folded in."""
    k = company_key(name)
    k = re.sub(r" (us|usa|u s|north america)$","",k) or k
    k = {company_key(a):company_key(b) for a,b in s["employers"]["aliases"].items()}.get(k,k)
    return next((company_key(b) for a,b in s["employers"]["starts_with"].items() if (k+" ").startswith(company_key(a)+" ")),k)

TAG = r"(?:remote|hybrid|on-?site|in[- ]office|work from home|wfh)(?:\s*(?:[-,/(]\s*)?(?:us|usa|u\.s\.?|united states|nationwide|only|anywhere))*"
TAIL = re.compile(r"[\s,|/–—-]*[(\[]?\s*"+TAG+r"\s*[)\]]?\s*$",re.I)
HEAD = re.compile(r"^\s*[(\[]?\s*"+TAG+r"\s*[)\]]?\s*[-–—:|]\s*",re.I)
def title_key(title):
    title = tidy(title,TITLE)
    t = re.sub(r"(?i)\(\s*any city\b[^)]*\)"," ",title)
    for _ in range(2): t = HEAD.sub("",TAIL.sub("",t))   # "Gardener - Remote (Hybrid)" has two
    return re.sub(r"\bjr\b","junior",re.sub(r"\bsr\b","senior",norm(t) or norm(title)))

COUNTRY = re.compile(r"united states( of america)?|usa|us|u s")
US_REMOTE = re.compile(r"(remote|anywhere|work from home|work at home|home|virtual|telecommute|united states( of america)?|usa|us|u s|nationwide)"
    r"( (remote|anywhere|united states|usa|us|only|nationwide|in the world|in the us|in the u s|united states of america))*")
def place_key(location,hint=None):
    """The town of the first place listed, a state's code when only the state is given, or "remote" for the whole US.

    The state is left out beside a town: some sites give only the town, and one employer rarely posts one title in two
    towns of the same name."""
    first = re.split(r"[;|/]",tidy(location,LOCATION))[0]
    if US_REMOTE.fullmatch(norm(first)) or (hint==REMOTE and not norm(first)): return "remote"
    s = first
    if m := re.search(r"\(([^()]*,\s*[A-Za-z]{2})\)\s*$",s): s = m[1]                                          # North Campus (Exampleton, OH)
    s = s.split(">")[-1]                                                                                       # United States > Exampleton : 1 Sample Lane
    if m := re.match(r"^\s*(?:USA|US|United States)[ -]([A-Z]{2})[ -]([A-Za-z .'-]+?)(?:\s+\d.*)?$",s): s = f"{m[2]}, {m[1]}"      # USA-OH-Exampleton
    if m := re.match(r"^\s*(?:United States|USA|US)\s+-\s+([A-Za-z ]+?)\s+-\s+([A-Za-z .'-]+)$",s): s = f"{m[2]}, {m[1]}"         # United States - Ohio - Exampleton
    m = re.match(r"^\s*([A-Z]{2})(?:\s+-\s+|\s+)([A-Z][A-Za-z.']+(?: [A-Z][A-Za-z.']+){0,2})\s*$",s)                              # OH - Exampleton
    if m and m[1] in STATES and "remote" not in m[2].lower(): s = f"{m[2]}, {m[1]}"
    s = re.sub(r"\b\d{5}(-\d{4})?\b"," ",s.split(":")[0])
    parts = [p for p in map(norm,s.split(",")) if p and not COUNTRY.fullmatch(p)]
    if not parts: return norm(first)
    town = re.sub(r"^greater (.+?)( metropolitan| metro)? area$",r"\1",parts[0])
    if town in CODES: return CODES[town]
    codes = set(CODES.values())
    if len(parts)==1:
        if m := re.match(r"^[A-Z]{2}-.+ - ([A-Za-z .]+)$",s.strip()): town = norm(m[1])                      # OH-Sample Garden - Exampleton
        for name in CODES:
            if m := re.match(rf"^(?:university|univ) of {name} (\w+(?: \w+)?)$",town): town = m[1]; break
        words = town.split()
        if len(words)>1 and words[-1] in codes: town = " ".join(words[:-1])
        for name in CODES:
            if town.endswith(" "+name): town = town[:-len(name)-1]; break
    if US_REMOTE.fullmatch(town) or not town:   # one posting per state, and the state decides who can take it
        state = [w for p in parts for w in p.split() if w in codes]+[CODES[p] for p in parts if p in CODES]
        return "remote "+state[-1] if state else "remote"
    for short,full in dict(ft="fort",st="saint",mt="mount").items(): town = re.sub(rf"\b{short}\b",full,town)
    return re.sub(r"\b(de|mc|la|le) (\w)",r"\1\2",town)
def place_keys(location,hint=None):
    parts = [p for p in re.split(r"[;|]",tidy(location,LOCATION)) if p.strip()] or [""]
    return list(dict.fromkeys(place_key(p,hint) for p in parts))
def job_key(job,s):
    """Two postings with one key are one job. One whose employer, title or place was cut is never taken for another."""
    parts = [employer_key(job.company,s),title_key(job.title),place_key(job.location,job.work_mode_hint)]
    return "|".join(parts+[job.id] if set(job.cut)-{"description"} else parts)

# ---- Remote, hybrid or on site
# "Virtual" and "distributed" are not here: they turn up in titles that say nothing of where the work is done.
AWAY = re.compile(r"\b(remote|work(ing)?[ -](from|at)[ -]home|wfh|anywhere|telecommut\w*|teleworker)\b",re.I)
MIXED = re.compile(r"\bhybrid\b",re.I)
OFFICE = re.compile(r"\b(on-?site|in[- ]office|in[- ]person)\b",re.I)
SAYS = [(REMOTE,re.compile(r"\b(fully remote|100% remote|remote[- ]first|remote position|remote role|this (role|position) is remote|work remotely from anywhere in the (us|u\.s\.|united states))\b",re.I)),
    (HYBRID,re.compile(r"\b(hybrid (role|position|schedule|work)|\d days?\s*(a|per|/)\s*week in (the )?office)\b",re.I)),
    (REMOTE,re.compile(r"\bwork (from|at) home\b",re.I)),   # weaker: often a perk of a hybrid job
    (ONSITE,re.compile(r"\b(this (role|position) is (fully )?on-?site|must work on-?site|100% on-?site)\b",re.I))]
def work_mode(job):
    where = f"{job.location} {job.title}"
    if job.work_mode_hint: return REMOTE if AWAY.search(job.location or "") else job.work_mode_hint
    if AWAY.search(where): return HYBRID if MIXED.search(where) and not re.search(r"\bor remote\b",where,re.I) else REMOTE
    if MIXED.search(where): return HYBRID
    if OFFICE.search(where): return ONSITE
    return next((mode for mode,said in SAYS if said.search(job.description or "")),ONSITE if (job.location or "").strip() else UNKNOWN)

# ---- States named in a text
STATE_NAME = re.compile(r"\b("+"|".join(STATES.values())+r")\b")
# IN, OR and ME are words too, so a code counts only after a comma, a bracket, a dash, "in" or "and", or in a list.
STATE_CODE = re.compile(r"(?:,\s*|\(|\s-\s|\b(?:in|and)\s)("+"|".join(STATES)+r")\b(?![a-z])")
STATE_LIST = re.compile(r"\b("+"|".join(STATES)+r")\b(?=\s*[,;/)]|\s*$|\s+and\b|\s+or\b)")
CAPITALS = re.compile(r"(?<![A-Za-z])([A-Z]{2})(?![A-Za-z])")
def states_in(text): return {CODES[n.lower()].upper() for n in STATE_NAME.findall(text)}|set(STATE_CODE.findall(text))
def loose_states(text): return states_in(text)|{c for c in CAPITALS.findall(text) if c in STATES}
# "These states: OH, TX." names two. STATE_CODE misses the first, since only a colon or a word is before it.
ANY_STATE = "(?:"+"|".join([*STATES,*STATES.values()])+r")\b"
SHORT_LIST = re.compile(rf"(?::|\b(?:following|these|eligible|approved|listed) states)\s*({ANY_STATE}(?:\s*(?:[,/&]\s*(?:(?:and|or)\s+)?|(?:and|or)\s+){ANY_STATE})+)")
def listed_states(text,whole=True):
    found,short = STATE_LIST.findall(text),set().union(*(loose_states(m[1]) for m in SHORT_LIST.finditer(text))) if whole else set()
    return states_in(text)|(set(found) if len(found)>=3 else set())|(short if len(short)>=2 else set())
def remote_states(location):
    """From the remote parts of a list of places only. An office in the same list says nothing of where one may live."""
    return set().union(*(loose_states(p) for p in re.split(r"[;|]",location or "") if AWAY.search(p)))

# ---- May someone in the home state take this remote job
ABROAD = re.compile(r"\b(uk|united kingdom|england|london|canada|toronto|vancouver|emea|europe|eu|apac|latam|india|bangalore|bengaluru|hyderabad|germany|berlin|france|paris|spain|portugal|poland|"
    r"ireland|dublin|netherlands|amsterdam|israel|tel aviv|singapore|japan|tokyo|australia|sydney|mexico|brazil|argentina|colombia|philippines|romania|ukraine|serbia|sweden|switzerland|denmark|"
    r"norway|finland|italy|czech|south africa|nigeria|kenya|pakistan|vietnam|china|korea|taiwan|new zealand|bangladesh|dhaka)\b",re.I)
IN_US = re.compile(r"\b(us|u\.s\.a?\.?|usa|united states|america|americas|north america)\b",re.I)
SENTENCE = re.compile(r"(?<![A-Z]\.[A-Z])(?<=[.!?;\n])\s+")
SHORT = re.compile(r"\b(Dist|St|Mt|Ft|Wash|Penn|Mass|Calif|Conn|Fla|Ga|Ill|Ind|Mich|Minn|Miss|Mo|Nev|Okla|Ore|Tenn|Tex|Va|Wis|Wyo|Ariz|Ark|Colo|Del|Kan|Ky|La|Md|Neb|Vt|No|Inc|Co|Corp|Ltd|etc|approx|vs|e\.g|i\.e)\.")
NOT = re.compile(r"\b(not|unable|cannot|can't|excluding|except|exclude[sd]?|outside of|prohibit\w*|ineligible|do not|don't)\b",re.I)
HIRING = re.compile(r"\bstates?\b|\bhire\b|\bresid|\blocated\b",re.I)
LIST = re.compile(r"\b(following states|these states|states?:|eligible states|approved states|hire in|hiring in|reside in|residents of|located in|live in|based in|work from)\b",re.I)
# States named for a perk or a pay law, not for where one may live.
PERK = re.compile(r"\b(internet|reimburs\w*|stipend|allowance|expenses?|bi-?weekly payment|pay (range|transparency|scale)|salary range|compensation range|minimum wage|paid (sick|leave))\b",re.I)
US_WIDE = re.compile(r"\b(anywhere in the (us|u\.s\.|usa|united states|country)|all 50 states|any (us|u\.s\.) state|any state in the|nationwide remote|remote nationwide)(?!\w)",re.I)
def sentences(text,whole):
    """A list of states that runs on into the next sentence is one sentence."""
    out,end,names = [],"",False   # the end of the last one, and whether it names states
    for s in SENTENCE.split(SHORT.sub(lambda m:m[1].replace(".",""),text)):
        here = bool(listed_states(s,whole))
        if names and here and re.search(r"[,;]\s*$|\band\s*$|\bor\s*$",end.rstrip(".")) and not LIST.search(s): out[-1].append(s); end = (end+" "+s)[-200:]
        else: out.append([s]); end,names = s[-200:],here
    return [" ".join(parts) for parts in out]
def named(states): return ", ".join(sorted(states)) if len(states)<=12 else f"{len(states)} states"
def eligibility(job,home):
    """As reading gives it, and whether the posting only seems closed to the home state. Reading a short list whole may keep a
    job the older app dropped, never the other way round: a wrong drop is never seen, and a label is."""
    now = reading(job,home,True)
    if now[0]=="excluded" and (before := reading(job,home,False))[0]!="excluded": return ("unstated",now[1],*before[2:]),True
    return now,False
def reading(job,home,whole):
    """(home state, evidence, a later move, evidence). Home is excluded, listed, eligible, likely or unstated. A move is
    us_wide, limited, home_only or unknown."""
    loc,desc,wide = job.location or "",job.description or "",lambda states:"limited" if len(states)<40 else "us_wide"
    if there := remote_states(loc):
        if home in there: return "listed",f"location lists {home} among {len(there)} remote state(s)","home_only" if there=={home} else wide(there),"remote in "+named(there)
        return "excluded",f"remote only in {named(there)} (not {home}): {loc[:80]}","limited",""
    away = AWAY.search(loc)
    there = listed_states(loc,whole) if away else states_in(loc)
    if away and there and not IN_US.search(loc.replace("US-","US ")):
        if home in there: return "listed",f"location: {loc[:80]}","home_only" if there=={home} else "limited","location lists "+", ".join(sorted(there))
        return "excluded",f"location limited to {', '.join(sorted(there))}: {loc[:80]}","limited",""
    status,why,move,move_why = "unstated","","unknown",""
    for sentence in sentences(desc,whole):
        codes = set() if len(sentence)>1200 or PERK.search(sentence) else listed_states(sentence,whole)
        said = sentence.strip()
        if codes and NOT.search(sentence) and HIRING.search(sentence):
            if home in codes: return "excluded",said[:220],"limited",said[:220]
            status,why,move,move_why = "eligible",f"excluded states don't include {home}: {said[:160]}","limited",said[:220]
        elif len(codes)>=2 and LIST.search(sentence):
            if home not in codes: return "excluded",f"{home} not among listed states: {said[:200]}","limited",said[:220]
            status,why,move,move_why = "listed",said[:220],wide(codes),said[:220]
    if status=="unstated" and away and re.search(r"\bnationwide\b|\ball (50 )?states\b",loc,re.I): return "eligible",f"location: {loc[:80]}","us_wide",f"location: {loc[:80]}"
    if m := US_WIDE.search(desc):
        if move=="unknown": move,move_why = "us_wide",desc[max(0,m.start()-60):m.end()+60].strip()
        if status=="unstated": status,why = "eligible",move_why
    # The posting is silent. These two are evidence, not a promise.
    if status=="unstated" and job.home_search: status,why = "likely",f"found in a search for remote jobs in {STATES[home]}"
    if status=="unstated" and not away and there=={home}: status,why = "likely",f"the posting's only location is in {STATES[home]}: {loc[:80]}"
    return status,why,move,move_why

# ---- The drive to a local job
@functools.lru_cache(maxsize=4096)
def town_pattern(town):
    """A town as sites spell it: LaSample is also "La Sample", Mount Sample "Mt. Sample". A county is not its town."""
    short = dict(mount=r"(?:mount|mt\.?)",fort=r"(?:fort|ft\.?)",saint=r"(?:saint|st\.?)")
    words = [short.get(w.lower()) or r"[\s-]?".join(map(re.escape,re.split(r"(?<=[a-z])(?=[A-Z])",w))) for w in re.split(r"[\s-]+",town.strip())]
    return re.compile(r"(?<!\w)"+r"[\s-]*".join(words)+r"(?!\w)(?!\s+county\b)",re.I)
def drive(text,s):
    """The shortest one among the towns named, or None. A town beside another state's name is another town."""
    parts = [p for p in re.split(r"[;|]",text) if not (there := loose_states(p)) or s["home"]["state"] in there]
    return min(((minutes,town) for p in parts for town,minutes in s["commute"]["towns"].items() if town_pattern(town).search(p)),key=lambda d:d[0],default=None)
NO_TOWN = re.compile(r"(remote|hybrid|united states|usa|us|anywhere|statewide|multiple|various|several|tbd|(multiple|various|several) locations)",re.I)
def home_town(text,home):
    """The town in "Farsample, OH". None when only the state, a county or "Statewide" is named."""
    for part in re.split(r"[;|]",text):
        # Piece by piece, because one pattern for all of it slows down steeply on a long place.
        pieces = part.split(",")
        before = (re.search(r"[A-Z].+",re.split(r"[^A-Za-z.'\- ]",a)[-1]) for a,b in zip(pieces,pieces[1:]) if re.match(rf"\s*(?:{home}|{STATES[home]})\b",b))
        if m := next(filter(None,before),None):
            town = m[0].strip()
            if not re.search(r"\bcounty$",town,re.I) and not NO_TOWN.fullmatch(town) and town!=STATES[home]: return town

@dataclass
class Where:
    mode:str
    bucket:str       # one of the names in weights, or a dropped one: local_reject, elsewhere, remote_foreign, remote_home_excluded
    weight:float     # 0 drops the job
    note:str
    minutes:int|None=None
    home:str="n/a"   # remote only, as the next three
    home_why:str=""
    move:str="n/a"
    move_why:str=""
    flags:list=field(default_factory=list)
LOCAL = {"local_ideal","local_ok","local_stretch","commute_unverified","relocate"}
SHOWS = dict(remote={"remote"},local=LOCAL,both={"remote","unknown"}|LOCAL)

def where(job,s):
    mode,text,home,c = work_mode(job),job.location or "",s["home"]["state"],s["commute"]
    state = STATES[home]
    def fit(bucket,note,**more): return Where(mode,bucket,float(s["weights"].get(bucket,0)),note,**more)
    if mode==REMOTE:
        if ABROAD.search(text) and not IN_US.search(text) and not states_in(text): return fit("remote_foreign",f"remote outside the US: {text[:60]}")
        (status,why,move,move_why),doubt = eligibility(job,home)
        more = dict(home=status,home_why=why,move=move,move_why=move_why)
        if status=="excluded": return fit("remote_home_excluded",f"remote, but not open to {state}",**more)
        note = dict(listed=f"remote, {state} listed",eligible="remote (US)",likely=f"remote, {state} likely (found in a {state} remote search)",unstated=f"remote, {state} eligibility not stated")[status]
        flags = dict(home_only=[f"remote-location-locked: {state} only, future move needs approval"],limited=["future move limited to listed states"]).get(move,[])
        if doubt: flags.append(f"seems not open to {state}, read the original")
        return fit("remote",note,flags=flags,**more)
    if found := drive(text,s):
        minutes,town = found
        note = f"{'hybrid' if mode==HYBRID else 'on-site'} in {town}, ~{minutes} min drive "
        if minutes>c["max"]: return fit("local_reject",note+f"(over the {c['max']}-min cap)",minutes=minutes)
        bucket = "local_ideal" if minutes<=c["ideal"] else "local_ok" if minutes<=c["acceptable"] else "local_stretch"
        return fit(bucket,note+"(town estimate, verify site)",minutes=minutes,flags=["long commute"] if bucket=="local_stretch" else [])
    # "OH" or "OH, United States" alone names the state, and no town.
    if re.search(rf",\s*{home}\b|\b{state}\b|(?:^|[;|])\s*(?:USA?-)?{home}\s*(?:,\s*(?:USA?|United States)\s*)?(?:$|[;|])",text):
        town = home_town(text,home)
        if town and c["unlisted_is_far"]: return fit("local_reject",f"in {town}, {home}: not on your commute list, so likely over {c['max']} min")
        return fit("commute_unverified",f"in {state}, commute unknown: check the actual site",flags=["commute unverified"])
    if place := next((p for p in s["home"]["move_to"] if re.search(rf"(?<!\w){re.escape(p)}(?!\w)",text,re.I)),None): return fit("relocate",f"would need to move ({place})")
    if mode==UNKNOWN or not text.strip(): return fit("unknown","location not stated")
    return fit("elsewhere",f"{mode} in {text[:60]}")
