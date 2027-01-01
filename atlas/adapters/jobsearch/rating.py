"""How a kept posting rates: five parts from 0 to 100, a verdict, short reasons and a rank. JOB-09.

The parts are those the older Job Search app works out without AI. The verdict and the rank say only how likely the
employer is to hire (JOB-30): what is asked for and similar work count, and pay, growth, hours and place are facts
beside them. older=True gives the older app's own verdict and rank. Everything about the person looking is in the "rating"
part of the settings. Without that part, or with one that does not fit, nothing is rated. The fixed numbers here are the
older app's own, tuned by hand there. rating-cases.json holds what its own code answers, and test_rating.py compares.

Of a resume only its words and how often it has each are kept, never its text. Without them no posting is compared
with a resume, and no experience gap or missing skill is named. A listed skill that the resume has, and that its words
alone would not show, such as one of two letters or a part of "HTML/CSS", is kept with the count 0: it weighs nothing.

Only what is given decides: no file, clock or connection.
"""
import json, math, re
from collections import Counter
from types import SimpleNamespace
try:                                            # inside Atlas, where this folder is a package
    from .gate import Gate
    from .posting import DESCRIPTION, EXAMPLE, alike, tidy, usable
except ImportError:
    from gate import Gate
    from posting import DESCRIPTION, EXAMPLE, alike, tidy, usable

# ---- The fixed numbers
ACTIONABLE = dict(none=58,held=68,one=50,two=36,more=22)   # by the years asked, against the years held
GAP_OFF,CERTIFICATE_OFF,DEGREE_OFF,LESSON_OFF,BLIND_CAP = 12,25,15,25,60
CLOSE_BASE,CLOSE_TIMES,HIT,MOST_HITS = 36,520,4,6
SKILL_GAP_OFF,MISSING_OFF,MOST_MISSING,SKILL_CAP,FRONT_SKILL_OFF,FRONT_GROWTH_OFF = 9,2,5,95,10,25
PAY = dict(well=90,meets=78,compromise=55,unknown=50,below=15)
WELL = 1.15                      # of the target
GROWTH_WORD = 4
STEADY,DUTY_OFF,TRAVEL_SHARE,SHARE_OFF,TRAVEL_OFF,ON_CALL_OFF,OVERTIME_OFF,CONTRACT_OFF = 64,15,25,25,15,15,10,15
SQUEEZE_FROM = 85      # JOB-30: above this the skill part of the new score rises ever more slowly towards SKILL_CAP
STRETCH_OFF,COMPROMISE_OFF,SKIP_TIMES,SKILL_TO_APPLY,PAY_TO_APPLY = 5,5,.3,55,50

HIRE = dict(actionable=55,skill_fit=45)      # JOB-30: the only parts of the rank, and their weights
SCALE = 3      # kept beside the parts of a rating whose rank is the chance of being hired

# ---- Words
EMPTY = set("""a an and or of in with on for to the as at by from into within using use including include such similar related relevant professional progressive proven recent prior direct hands hands-on
demonstrated work working workplace experience experiences years year minimum preferred required plus strong solid least role roles position positions field fields environment environments setting settings
industry industries organization organizations company companies team teams level type types area areas background knowledge skills skill ability abilities""".split())
WORD = re.compile(r"[a-z][a-z&/-]+")
def words(text): return [w for w in WORD.findall((text or "").lower()) if len(w)>2 and w not in EMPTY]
# A mail or web address says who someone is, so none of its words is counted: the whole run of signs without a space.
ADDRESS = re.compile(r"@|://|www\.|[\w-]\.(?:com|org|net|io|dev|me|edu|info|ai|app|co|uk|us|ca|au|de|gov|biz|xyz|tech|site|online)(?![a-z0-9])",re.I)
AT = re.compile(r"\s?[\[({]\s?at\s?[\])}]\s?",re.I)
DASHES = str.maketrans(dict.fromkeys("‐‑‒–—―−","-"))
def parts(word): return [p for p in re.split(r"[&/-]",word) if p]
def counts(text,leave_out=(),skills=()):
    """The words of a resume and how often it has each, without addresses. A word is left out when it or a part of it,
    such as one half of a double name, is in leave_out, or when it is two of those run together. skills are the listed
    ones: see the count 0 above."""
    named = {p for name in leave_out for w in re.findall(r"[a-z]+(?:[&/-][a-z]+)*",name.lower().translate(DASHES)) for p in parts(w) if len(p)>1}
    out = named|{a+b for a in named for b in named if a!=b}
    clean = " ".join(run for run in AT.sub("@",(text or "").translate(DASHES)).split() if not ADDRESS.search(run))
    found = dict(Counter(w for w in words(clean) if w not in out and not out&set(parts(w))))
    for term in skills:
        key = term.lower()
        if has(clean,key) and not (words(key) and found.keys()>=set(words(key))) and not out&{p for w in key.split() for p in parts(w)}: found[key] = 0
    return found
def stock(descriptions):
    """How many postings there are, and how many of them hold each word. Made once for all the postings rated at one time."""
    count,held = 0,Counter()
    for text in descriptions: count += 1; held.update(set(words(text)))
    return count,held
MOST_WORDS = 20_000      # in the settings, which are read whole at every look at the page
def rarity(descriptions):
    """stock() in the form that the settings keep: the words that stand in the most postings, and other for the rest."""
    count,held = stock(descriptions)
    ranked = sorted(held.items(),key=lambda x:(-x[1],x[0]))
    rest = [n for _,n in ranked[MOST_WORDS:]]
    # In how many postings a word left out stands, on average over the places where one stands.
    return dict(postings=count,other=round(sum(n*n for n in rest)/sum(rest)) if rest else 0,words=dict(ranked[:MOST_WORDS]))
class Held(dict):
    """The words of rarity(), with its figure for any other word."""
    def __init__(self,given): super().__init__(given["words"]); self.other = given["other"]
    def __missing__(self,word): return self.other
def kept_stock(settings):
    """The stock that the settings hold, in the form of stock(), or None."""
    given = settings["rating"].get("rarity")
    return (given["postings"],Held(given)) if given else None
def weighed(found,stock):
    """found: words and how often, as counts() gives them."""
    count,held = stock
    return {w:(1+math.log(n))*math.log((count+1)/(held[w]+1)) for w,n in found.items() if n}
def closeness(a,b):
    """The cosine of two weighed texts, from 0 to 1."""
    long = math.sqrt(sum(v*v for v in a.values()))*math.sqrt(sum(v*v for v in b.values()))
    return sum(v*b.get(w,0) for w,v in a.items())/long if long else 0.0
def left_out(text,held,stock):
    """What share of a resume's squared length is missing from held, its counts(). It says how much was left out, not what."""
    long = lambda found:sum(v*v for v in weighed(found,stock).values())
    whole = long(Counter(words(text)))
    return min(max(round(1-long(held)/whole,3),0),.999) if whole else 0
def has(text,term): return bool(re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])",text,re.I))

# ---- The years asked for. These read for the largest, where gate.py reads for the smallest.
NUMBERS = dict(one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10)
NUM = r"(\d{1,2}|"+"|".join(NUMBERS)+")"
# Each optional piece takes the spaces before it, so no two free runs of spaces meet: that would slow down steeply.
COUNT = rf"(?<![\d.]){NUM}(?:\s*(?:\+|or more|plus))?(?:\s*(?:-|–|to)\s*\d{{1,2}})?(?:\s*\+)?\s*"
AFTER = r"([\w&/,-]+(?:\s+[\w&/,-]+){0,6})"
ASKS = (re.compile(COUNT+r"years?(?:'|’)?\s+(?:of\s+)?((?:[\w&/,()-]+\s+){0,14}?)experience(?:\s+(?:in|with|working\s+(?:in|with)|supporting|performing|managing)\s+"+AFTER+")?",re.I),
    re.compile(COUNT+r"years?\s+(?:in|supporting|working (?:in|with)|performing|managing|doing)\s+"+AFTER,re.I))
SOFT = re.compile(r"prefer|nice to have|bonus|\bplus\b|ideally|desired",re.I)
MUST = re.compile(r"requir|must|minimum|mandatory",re.I)
SCHOOL = re.compile(r"high school|diploma|in lieu|equivalent combination",re.I)
MOST_YEARS,MOST_GAPS = 15,4
def asks(text):
    """(years, the words that say of what, the text near by) of each ask that is not only a wish."""
    for pattern in ASKS:
        for m in pattern.finditer(text):
            n = m[1].lower()
            years = int(n) if n[0].isdigit() else NUMBERS[n]
            near = text[max(0,m.start()-60):m.end()+30]
            if years<=MOST_YEARS and not (SOFT.search(near) and not MUST.search(near)): yield years," ".join(g for g in m.groups()[1:] if g),near
def read_asks(text,held):
    """(the largest number of years asked for, or None, and the kinds of experience asked for that are not held)."""
    largest,gaps = None,{}
    for years,phrase,near in asks(text):
        # Once a number is kept, a longer route for someone with less schooling is not a second demand.
        if largest is None or not SCHOOL.search(near): largest = years if largest is None else max(largest,years)
        if not years or len(gaps)==MOST_GAPS: continue
        phrase = " ".join(phrase.split())
        pieces = [w for w in map(words,re.split(r"\sor\s|,",phrase,flags=re.I)) if w]
        if pieces and all(2*sum(w not in held and w.removesuffix("s") not in held for w in piece)>=len(piece) for piece in pieces):
            gaps[f"{years}+ years of {phrase}"[:90]] = None
    return largest,list(gaps)

# ---- Duties and hours
TRAVEL = re.compile(r"travel\D{0,30}?(\d{1,2})\s*%|travel(?:\s*:|\s+is|\s+up\s+to)?\s*(100)\s*%|(?<!\d)(\d{1,2})\s*%\s*(?:of\s+the\s+time\s+)?travel"     # 100 only right beside the word,
                    r"|(?<!\d)(100)\s*%\s*(?:of\s+the\s+time\s+)?travel(?!\s+(?:reimburs|cost|expense|paid|insurance))",re.I)            # or "100% remote" would read as travel
TRAVELS = re.compile(r"overnight travel|extensive travel|travel required",re.I)
ON_CALL = re.compile(r"on-call|oncall|after-hours support|24/7",re.I)
OVERTIME = re.compile(r"overtime|(?<!\d)50\+? hours|weekend(?:\(s\)|s)? (?:required|as needed)",re.I)
CONTRACT = re.compile(r"\b(?:contract|temporary|temp-to-hire|part-time)\b",re.I)

def found(pattern,text): return bool(pattern) and bool(re.search(pattern,text,re.I))      # an empty pattern is a rule switched off
def certificates(pattern,text):
    """The listed certificates that the text requires."""
    if not pattern: return []
    near = lambda m:text[max(0,m.start()-80):m.end()+40]
    return sorted({m[0] for m in re.finditer(pattern,text,re.I) if MUST.search(near(m))})
def lessons(passes):
    """(title, detail) of every standing answer "Needs experience I don't have" that says which. passes: the stored rows."""
    def reasons(row):
        try: given = json.loads(row["reasons"] or "[]")
        except (ValueError,RecursionError): return []
        return given if isinstance(given,list) else []
    return [(row["title"] or "",row["detail"]) for row in passes if row["active"] and row["detail"] and "experience" in reasons(row)]
def passed_on(lessons,posting_text):
    """The answers "needs experience I don't have" whose words this posting all holds, as (detail, title)."""
    out = []
    for title,detail in lessons:
        wanted = words(detail)      # numbers and empty words say nothing
        if wanted and all(w in posting_text for w in wanted): out.append((detail,title))
    return out

# ---- The part of the settings
def check(given):
    """The rating part, or a ValueError that names what does not fit. Made-up shapes come from example_settings.json.
    A kind's "why" may be left out, and so may the word counts of the resumes, what share of each was left out, and the counts of the older app's postings."""
    if not isinstance(given,dict): raise ValueError("rating must be a group of settings")
    def shape(part):      # without what may be left out
        out = {k:v for k,v in part.items() if k not in ("resumes","rarity","left_out")}
        if isinstance(out.get("families"),dict): out["families"] = {n:{k:v for k,v in f.items() if k!="why"} if isinstance(f,dict) else f for n,f in out["families"].items()}
        return out
    alike(shape(given),{**shape(EXAMPLE["rating"]),"tiers":dict(strong=.5,good=.5)},"rating")      # a limit may have a fraction
    resumes = given.get("resumes",{})
    if not isinstance(resumes,dict): raise ValueError("rating.resumes must be a group of word counts")
    skills = {t.lower() for t in (*given["skills"],*given["common_skills"])}
    for name,held in resumes.items():
        where = f"rating.resumes.{str(name)[:40]}"
        if name not in given["families"]: raise ValueError(f"{where} is for no kind in rating.families")
        if not isinstance(held,dict) or not all(type(n) is int and 0<=n<=10**6 and (n==0 or WORD.fullmatch(w)) for w,n in held.items()):
            raise ValueError(f"{where} must be word counts, never the text of a resume")
        if any(n==0 and w not in skills for w,n in held.items()): raise ValueError(f"{where} has a skill that is no longer listed. Make the word counts again")
    if "rarity" in given: counted(given["rarity"])
    shares = given.get("left_out",{})
    if not isinstance(shares,dict) or not all(type(n) in (int,float) and 0<=n<1 for n in shares.values()): raise ValueError("rating.left_out must hold a share from 0 to less than 1 for each resume")
    if shares.keys()-resumes.keys(): raise ValueError("rating.left_out is for a resume that has no word counts. Make the word counts again")
    if given["fallback_family"] not in given["families"]: raise ValueError("rating.fallback_family names no kind in rating.families")
    if given["tiers"]["good"]>given["tiers"]["strong"]: raise ValueError("rating.tiers.good is above tiers.strong")
    if not given["verdict"]["skip_gaps"]: raise ValueError("rating.verdict.skip_gaps 0 would skip every posting")
    for name,kind in given["families"].items():
        if "why" in kind: alike(kind["why"],"",f"rating.families.{name}.why")
        if max(kind["skill"],kind["growth"])>100: raise ValueError(f"rating.families.{name} has a start above 100")
    if "other" not in given["families"]: raise ValueError("rating.families lacks other, which a kind without its own numbers uses")
    for name,weights in given["lenses"].items():
        if not any(weights.values()): raise ValueError(f"rating.lenses.{name} has only zero weights")
    if given["lens"] not in given["lenses"]: raise ValueError("rating.lens names no set in rating.lenses")
    for name in ("certificates","missing_degree","front_line_titles","unwanted_duties"):
        where,pattern = (f"rating.{name}",given[name]) if name=="certificates" else (f"rating.{name}.pattern",given[name]["pattern"])
        def bad(what): raise ValueError(f"{where} {what}")
        if pattern: usable(pattern,bad)
    return given
def counted(given):
    """Refuse what rarity() does not make."""
    def bad(what): raise ValueError(f"rating.rarity {what}. Make it again from a copy of the older app")
    if not isinstance(given,dict) or given.keys()!={"postings","other","words"} or not isinstance(given["words"],dict): bad("must hold postings, other and words")
    postings,whole = given["postings"],lambda n,least:type(n) is int and least<=n<=given["postings"]
    if type(postings) is not int or not 1<=postings<=10**8 or not whole(given["other"],0): bad("has a number that cannot be")
    if not 1<=len(given["words"])<=MOST_WORDS: bad(f"must hold 1 to {MOST_WORDS} words")
    if not all(whole(n,1) and WORD.fullmatch(w) for w,n in given["words"].items()): bad("must say for each word in how many of the postings it stands")
def problem(settings):
    """Why nothing is rated with these settings, or None."""
    if "rating" not in settings: return "The settings have no rating part, so no posting is rated"
    try: check(settings["rating"])
    except (ValueError,RecursionError) as error: return f"The rating part of the settings no longer fits, so no posting is rated. {error}"

# ---- The rating
def stored(posting,row,settings,now,stock=None,lessons=(),told=None,older=False):
    """rate() for a posting that is held already, from the columns of its rating. posting has title and description."""
    job = SimpleNamespace(title=posting["title"],description=posting["description"],employment_type=row["employment_type"])
    gated = Gate(bool(row["passed"]),[],row["yoe"],row["family"],low=row["sal_min"],high=row["sal_max"],lane=row["salary_lane"] or "unknown",eligible=bool(row["eligible"]),senior=bool(row["senior"]))
    return rate(job,gated,SimpleNamespace(weight=row["loc_weight"] or 0,note=row.get("loc_note")),settings,now,stock,lessons,told,older)

PARTS = dict(actionable="What they ask for",skill_fit="Similar work and skills",compensation="Pay",trajectory="Growth",sustainability="Hours and steadiness",location="Place")
def squeeze(value):
    """A part above SQUEEZE_FROM, brought under SKILL_CAP without making two values equal (JOB-30)."""
    over,room = value-SQUEEZE_FROM,SKILL_CAP-SQUEEZE_FROM
    return value if over<=0 else SQUEEZE_FROM+room*over/(over+room)
def table(parts,weights,why,cuts,rank,names=PARTS,digits=1):
    """The sum behind a rank, as the page shows it (JOB-30). Each line adds what it moves the total by when rounded, so the lines add up to it."""
    whole,run,shown,out,below = sum(weights.values()),0,0,[],[]
    for key,value in parts.items():
        run += weights[key]*value; now = round(run/whole,digits)
        out.append(dict(name=names[key],score=round(value,digits),weight=weights[key],points=round(now-shown,digits),why=why[key])); shown = now
    for what,after in [*cuts,*([("A score does not go below 0",0)] if rank<0 else [])]:
        now = round(after,digits); below.append(dict(what=what,points=round(now-shown,digits))); shown = now
    total,last = round(max(rank,0),digits),(below or out)[-1]
    last["points"] = round(last["points"]+total-shown,digits)      # a half that the sum and the rank round apart
    return dict(parts=out,cuts=below,total=total,weights=whole)

def rate(job,gated,place,settings,now,stock=None,lessons=(),told=None,older=False):
    """The rating of a posting that gate.py kept, under the names job_records.Rating has. None where nothing is rated:
    the settings have no rating part, or the posting is dropped for good. The part has to pass check(), see problem().

    stock is kept_stock(), or stock() over every posting listed. Without it no posting is compared with a resume. lessons are what
    lessons() gives. now is not used: the rules ask nothing of the day. Without word counts of a resume, kw_score and
    kw_missing are None, which says that nothing was compared. told: a dict that gets table(), the sum behind the rank in words."""
    s = settings.get("rating")
    if not s or not (gated.passed or gated.eligible): return None
    title,text = job.title or "",tidy(job.description,DESCRIPTION)
    blank = not text.strip()
    resumes = {k:v for k,v in s.get("resumes",{}).items() if v}
    listed = "\n".join(s["skills"])
    held = set(words(listed)).union(*({w for w,n in r.items() if n} for r in resumes.values()))
    # Of the resumes only words are known, so a skill of several words is held when each of them is.
    mine = lambda term:has(listed,term) or any(term.lower() in r for r in resumes.values()) or bool(words(term)) and held.issuperset(words(term))
    kinds = s["families"]
    kind = gated.family if gated.family in kinds else "other"

    hits = [t for t in s["skills"] if has(text,t)]
    asked_common = [t for t in s["common_skills"] if has(text,t)]
    missing = [t for t in asked_common if not mine(t)] if resumes else []
    asked = {t.lower() for t in [*asked_common,*hits]}
    score = round(100*(len(asked)-len({t.lower() for t in missing}))/len(asked)) if asked else 0

    close = None
    if stock and resumes and not blank:
        own = gated.family if gated.family in resumes else s["fallback_family"]
        against = [k for k in resumes if k==own or gated.family=="adjacent"]
        if against:
            here = weighed(Counter(words(text)),stock)
            # The words left out of a resume would make it longer, and so every posting a little less close.
            close = max(closeness(here,weighed(resumes[k],stock))*math.sqrt(1-s.get("left_out",{}).get(k,0)) for k in against)

    why,why_not = [],[]
    because = {k:[] for k in PARTS}
    def say(part,words): because[part].append(words)
    # ---- A realistic chance now
    largest,gaps = read_asks(text,held)
    if not resumes: gaps = []      # every ask would be a gap, and nearly every posting a skip
    years = max((y for y in (largest,gated.years) if y is not None),default=None)
    have = s["experience_years"]
    if years is None: say("actionable",f"The posting states no years of experience: {ACTIONABLE['none']}")
    else: say("actionable",f"Asks for {years}+ years and you have about {have}: {ACTIONABLE['held' if years<=have else 'one' if years<=have+1 else 'two' if years<=have+2 else 'more']}")
    if years is None: actionable = ACTIONABLE["none"]
    elif years<=have: actionable = ACTIONABLE["held"]
    elif years<=have+1: actionable = ACTIONABLE["one"]; why_not.append(f"asks for {years}+ years (you have about {have})")
    elif years<=have+2: actionable = ACTIONABLE["two"]; why_not.append(f"stretch: asks for {years}+ years")
    else: actionable = ACTIONABLE["more"]; why_not.append(f"asks for {years}+ years")
    actionable -= GAP_OFF*len(gaps)
    for gap in gaps: say("actionable",f"−{GAP_OFF} for experience you do not list: {gap}")
    if needed := certificates(s["certificates"],text): actionable -= CERTIFICATE_OFF; gaps.append("certification: "+", ".join(needed)); say("actionable",f"−{CERTIFICATE_OFF} for a certificate it requires: {', '.join(needed)}")
    if found(s["missing_degree"]["pattern"],text): actionable -= DEGREE_OFF; gaps.append(s["missing_degree"]["gap"]); say("actionable",f"−{DEGREE_OFF}: {s['missing_degree']['gap']}")
    taught = passed_on(lessons,f"{title} {text}".lower())
    if taught:
        actionable -= LESSON_OFF; say("actionable",f"−{LESSON_OFF}: you passed on a job asking for {taught[0][0]}")
        why_not += list(dict.fromkeys(f"asks for {detail} (you passed on {about} for this)" for detail,about in taught))[:2]
    if blank: actionable = min(actionable,BLIND_CAP); why_not.append("no description to check requirements against"); say("actionable",f"No description to check, so at most {BLIND_CAP}")

    # ---- Skill fit
    skill = CLOSE_BASE+CLOSE_TIMES*close if close is not None else kinds[kind]["skill"]+HIT*min(len(hits),MOST_HITS)
    if older: skill = round(skill)      # the new score keeps every difference, so that equal tops stay rare (JOB-30)
    if close is not None: say("skill_fit",f"Starts at {round(skill,2):g}, from how close the words of the posting are to your resume")
    else: say("skill_fit",f"Starts at {skill}: {kinds[kind]['skill']} for {kind} work, plus {HIT} for each of your skills it names ({min(len(hits),MOST_HITS)} counted, at most {MOST_HITS}). Not compared with a resume")
    if gaps: say("skill_fit",f"−{SKILL_GAP_OFF*len(gaps)}: {SKILL_GAP_OFF} for each of {len(gaps)} gaps above")
    if missing: say("skill_fit",f"−{MISSING_OFF*min(len(missing),MOST_MISSING)} for skills it asks that your resume lacks: {', '.join(missing[:MOST_MISSING])}")
    skill -= SKILL_GAP_OFF*len(gaps)+MISSING_OFF*min(len(missing),MOST_MISSING)
    if older and skill>SKILL_CAP: skill = SKILL_CAP; say("skill_fit",f"This part goes up to {SKILL_CAP}")
    elif not older and skill>SQUEEZE_FROM:
        say("skill_fit",f"Above {SQUEEZE_FROM} this part rises ever more slowly and stays under {SKILL_CAP}, so {round(skill,2):g} counts as {round(squeeze(skill),2):g}")
        skill = squeeze(skill)
    front = found(s["front_line_titles"]["pattern"],title)
    if front and older: skill -= FRONT_SKILL_OFF; say("skill_fit",f"−{FRONT_SKILL_OFF} for a front-line title")
    if hits: why.append("mentions your skills: "+", ".join(hits[:5]))

    # ---- Pay
    target = settings["pay"]["target"]
    if gated.lane=="meets":
        compensation = PAY["well" if (gated.high or gated.low or 0)>=WELL*target else "meets"]; why.append("pay meets your target")
    else: compensation = PAY[gated.lane]
    dollars = f"${target:,.0f}"
    say("compensation",dict(meets=f"Pay is {'well above' if compensation==PAY['well'] else 'at or above'} your target of {dollars}",compromise=f"Pay is under your target of {dollars} and not under your lowest",
        unknown="No pay is stated",below="Pay is under your lowest")[gated.lane]+f": {compensation}")

    # ---- Growth
    grows = sum(found(p,text) for p in s["growth_words"])
    trajectory = kinds[kind]["growth"]+GROWTH_WORD*grows
    say("trajectory",f"Starts at {kinds[kind]['growth']} for {kind} work")
    if grows: say("trajectory",f"+{GROWTH_WORD*grows} for growth words in the posting ({grows}, at {GROWTH_WORD} each)")
    if front: trajectory -= FRONT_GROWTH_OFF; why_not.append(s["front_line_titles"]["why_not"]); say("trajectory",f"−{FRONT_GROWTH_OFF}: {s['front_line_titles']['why_not']}")
    if trajectory>100: say("trajectory","This part goes up to 100")
    trajectory = min(trajectory,100)
    if kinds[kind].get("why"): why.append(kinds[kind]["why"])
    if gated.family=="adjacent": why_not.append("adjacent title: outside your target families, but the posting reads close to your resumes")

    # ---- Sustainability
    steady = STEADY; say("sustainability",f"Starts at {STEADY}")
    def off(points,words): why_not.append(words); say("sustainability",f"−{points}: {words}"); return points
    if found(s["unwanted_duties"]["pattern"],text): steady -= off(DUTY_OFF,s["unwanted_duties"]["why_not"])
    share = max((int(next(filter(None,m.groups()))) for m in TRAVEL.finditer(text)),default=0)
    if share>=TRAVEL_SHARE: steady -= off(SHARE_OFF,f"travel up to {share}%")
    elif TRAVELS.search(text): steady -= off(TRAVEL_OFF,"travel required")
    if ON_CALL.search(text): steady -= off(ON_CALL_OFF,"on-call or after-hours support")
    if OVERTIME.search(text): steady -= off(OVERTIME_OFF,"overtime or weekends")
    if CONTRACT.search(f"{title}\n{getattr(job,'employment_type',None) or ''}"): steady -= off(CONTRACT_OFF,"contract, temp or part-time")

    parts = {k:max(v,0) for k,v in dict(actionable=actionable,skill_fit=skill,compensation=compensation,trajectory=trajectory,sustainability=steady).items()}
    cut_at = s["verdict"]
    if parts["actionable"]<cut_at["skip_below"] or len(gaps)>=cut_at["skip_gaps"] or taught: verdict = "skip"
    elif parts["actionable"]>=cut_at["apply_from"] and parts["skill_fit"]>=SKILL_TO_APPLY and not gaps and (not older or parts["compensation"]>=PAY_TO_APPLY and not front): verdict = "apply"
    else: verdict = "maybe"

    weights = s["lenses"][s["lens"]] if older else HIRE
    for k,v in dict(actionable=actionable,skill_fit=skill,trajectory=trajectory,sustainability=steady).items():
        if v<0: say(k,"A part does not go below 0")
    every = dict(parts,location=round(100*place.weight))
    rank = sum(weights[k]*every[k] for k in weights)/sum(weights.values())
    digits = 1 if older else 2
    if older: rank = round(rank,1)
    cuts = []
    senior_kept = gated.senior and gated.years is not None and gated.years<=settings["titles"]["senior_max_years"]
    def cut(words,after): cuts.append((words,after)); return after
    if senior_kept or (gated.years or 0)>settings["years"]["stretch"]:
        rank = cut("A senior title, kept for the few years it asks" if senior_kept else f"Asks for {gated.years} years, more than the {settings['years']['stretch']} you count as no stretch",rank-STRETCH_OFF)
    if gated.lane=="compromise" and older: rank = cut("Pay under your target",rank-COMPROMISE_OFF)
    if verdict=="skip":
        because_of = [*([f"a realistic chance under {cut_at['skip_below']}"] if parts["actionable"]<cut_at["skip_below"] else []),*([f"{len(gaps)} gaps"] if len(gaps)>=cut_at["skip_gaps"] else []),*(["an answer you gave before"] if taught else [])]
        rank = cut(f"Times {SKIP_TIMES} because it is a “Long shot”: {' and '.join(because_of)}",rank*SKIP_TIMES)
    if told is not None:
        because["location"].append(f"{getattr(place,'note',None) or 'How the place counts'}: {every['location']}")
        counted = {k:v for k,v in every.items() if k in weights}
        told.update(table(counted,weights,because,cuts,rank,digits=digits),facts=[dict(name=PARTS[k],score=v,why=because[k]) for k,v in every.items() if k not in counted])
    said = lambda values:json.dumps(values)
    return dict(kw_score=score if resumes else None,kw_hits=said(hits),kw_missing=said(missing[:12]) if resumes else None,rule_components=said(parts if older else dict({k:round(v,2) for k,v in parts.items()},scale=SCALE)),rule_verdict=verdict,
        rule_why=said(why[:3]),rule_why_not=said(why_not[:4]),rule_gaps=said(gaps[:4]),rank=round(max(rank,0),digits))
