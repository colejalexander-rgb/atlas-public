"""Titles the owner does not search for that their skills fit (JOB-33): suggestions only. It changes nothing.

A fetch notes one where the site's list already gave the posting's text, and what Atlas holds adds to them. The same
rules that pick and rate a posting decide, with the title counted as a searched one.
"""
import json, re
from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, Header
import core, job_day, job_record, job_store
from adapters.jobsearch import gate, posting, rating
from core import authenticate, store

router = APIRouter(prefix="/v1/job-search/roles")
SKILLS,POSTINGS,ROLES,EXAMPLES = 3,2,5,3      # skills a posting must name, postings a title needs, titles shown, postings shown of one
LEVEL = re.compile(r"(?<![\w-])(?:senior|sr|junior|jr|lead|entry[ -]level|remote|hybrid|i{1,3}|iv|[1-5])(?![\w-])\.?",re.I)
APART = re.compile(r"\s+[-–—|/]\s+|[,:;]|\s@\s|\sat\s",re.I)

def role_of(title):
    """The title without its level, team and place, as a phrase that could be searched for, or an empty text."""
    for piece in APART.split(re.sub(r"\([^)]*\)|\[[^\]]*\]"," ",title or "")):
        words = " ".join(LEVEL.sub(" ",piece).lower().split())
        if re.search(r"[a-z]{2}",words):
            return words if len(words)<=60 and len(words.split())<=5 and gate.starting(words).search(title.lower()) else ""
    return ""
def unsearched(title,s):
    """The role of a title that no searched phrase, general word or leave-out rule covers, or an empty text.
    One word alone is not suggested: searched, it would match every title that holds it."""
    t = (title or "").lower()
    if gate.phrases_in(title,s) or gate.word_in(s["titles"]["generic"],t) or gate.title_exclusion(title,s)[0]: return ""
    role = role_of(title); return role if " " in role else ""

class Judge:
    """For one fetch: which dropped titles are worth noting. learned: rating.lessons() of the owner's answers."""
    def __init__(self,settings,learned=()):
        self.settings,self.learned,self.skills = settings,learned,[]
        if rating.problem(settings): return
        s = settings["rating"]; resumes = [r for r in s.get("resumes",{}).values() if r]
        if not resumes: return
        listed = "\n".join(s["skills"]); held = set(rating.words(listed)).union(*({w for w,n in r.items() if n} for r in resumes))
        mine = lambda t:rating.has(listed,t) or any(t.lower() in r for r in resumes) or bool(rating.words(t)) and held.issuperset(rating.words(t))
        self.skills = [t for t in {t.lower():t for t in (*s["common_skills"],*s["skills"])}.values() if mine(t)]
    def note(self,job,place):
        """What is kept of a posting dropped for its title alone, or None where its title is not worth suggesting."""
        s = self.settings
        if len(self.skills)<SKILLS or not job.description or not (role := unsearched(job.title,s)): return None
        text = job.description.lower(); have = [t for t in self.skills if t.lower() in text and rating.has(job.description,t)]
        if len(have)<SKILLS: return None
        try: return self.judged(job,place,role,have)
        except (ValueError,TypeError,LookupError,AttributeError,OverflowError): return None      # a fetch goes on as it did
    def judged(self,job,place,role,have):
        s = self.settings; tried = dict(s,titles=dict(s["titles"],families={**s["titles"]["families"],"suggested":[role]})); now = datetime.fromtimestamp(core.now(),timezone.utc)
        g = gate.gate(job,tried,place,now); key = posting.job_key(job,s)
        if not g.passed: return None
        rated = rating.rate(job,g,place,tried,now,lessons=self.learned)
        if not rated or rated["rule_verdict"]=="skip": return None
        return dict(key=key,have=have[:12],lack=[*json.loads(rated["kw_missing"] or "[]"),*json.loads(rated["rule_gaps"])][:8])

def fact(entries,skill):
    """The first checked line of the record that says a skill, or the checked entry that does, or an empty text."""
    for e in entries:
        for line in e["lines"]:
            if line["checked"] and rating.has(line["text"],skill): return line["text"]
    return next((e["title"] for e in entries if e["checked"] and rating.has(e["title"],skill)),"")
def seen(c,s):
    """(role, posting) of every posting whose title could be suggested: those a fetch noted and those Atlas holds."""
    for id,why,about,_ in job_store.dropped(c):
        if why=="family" and about and "have" in about and (role := unsearched(about["title"],s)): yield role,dict(about,id=None)
    every,known = job_day.held(c)
    for p in job_day.sift(c,every,known,s)[0]:      # what the limits and earlier answers leave, as for the picks
        if p["local"] or not (role := unsearched(p["title"],s)): continue
        have,lack = (job_store.words_of(known[p["id"]][k]) for k in ("kw_hits","kw_missing"))
        if len(have)>=SKILLS: yield role,dict(id=p["id"],key=p["job"],title=p["title"],company=p["company"],location=p["location"],url=None,have=have,lack=lack)
def found(c,s):
    refused = {role_of(title) for title,reasons in c.execute("SELECT title,reasons FROM job_passes WHERE active=1") if "work" in job_store.words_of(reasons)}
    roles,entries = {},job_record.held(c)["entries"]
    for role,p in seen(c,s):
        if role not in refused: roles.setdefault(role,{}).setdefault(p["key"],p)      # one job listed twice is one posting
    out = []
    for role,held in sorted(roles.items(),key=lambda r:(-len(r[1]),r[0])):
        if len(held)<POSTINGS or len(out)==ROLES: break
        have,lack = (Counter(w for p in held.values() for w in dict.fromkeys(x.casefold() for x in p[k])) for k in ("have","lack"))
        out.append(dict(role=role,jobs=len(held),have=[[w,fact(entries,w)] for w,_ in have.most_common(6)],lack=[list(x) for x in lack.most_common(5)],
            examples=[{k:p[k] for k in ("id","title","company","location","url")} for p in list(held.values())[:EXAMPLES]]))
    return out

@router.get("")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        _,s,problem = job_store.saved(c)
        if problem: return dict(problem=problem,roles=[],kinds=[])
        if rating.problem(s) or not any(s["rating"].get("resumes",{}).values()): return dict(problem="Suggestions need the rating settings with your resumes’ words",roles=[],kinds=[])
        return dict(problem=None,roles=found(c,s),kinds=list(s["titles"]["families"]))
