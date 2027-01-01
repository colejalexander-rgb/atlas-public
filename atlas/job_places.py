"""Where Atlas looks for jobs, changed on the page (JOB-20): the employers, and the words that LinkedIn, Indeed and Himalayas are asked.

They are the lists that job_fetch.py keeps. A change touches one entry, and every other one stays as it was saved. A link is
never asked for: it only says which board of a known site is meant, and the readers of a fetch ask that site's fixed address.
"""
import json, re, urllib.parse
from typing import Annotated, Any, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError
import core, job_add, job_careers as careers, job_fetch, job_records, job_service as service, job_sites as sites, job_sources as sources, word_search
from core import Request, Strict, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/job-search/places")
READ = 60            # seconds that looking at one employer may take
SITES = dict(greenhouse="Greenhouse",lever="Lever",ashby="Ashby",smartrecruiters="SmartRecruiters",workable="Workable",workday="Workday",icims="iCIMS",ultipro="UKG",oracle="Oracle",adp="ADP",
    paylocity="Paylocity",rippling="Rippling",neogov="NEOGOV",taleo_tbe="Taleo",peoplesoft="PeopleSoft",careers="Own careers site")
UNKNOWN = "Atlas cannot tell from this link which employer's jobs to read. Use the link of the employer's own jobs page, at one of these sites: "+", ".join(v for k,v in SITES.items() if k not in ("peoplesoft","careers"))+". A careers site of the employer's own, with careers or jobs in its name, works too"

# ─── Which employer a link belongs to ────────────────────────────────────────
SHORT = {**{host:site for host,(site,_) in job_add.BOARDS.items()},"jobs.smartrecruiters.com":"smartrecruiters","careers.smartrecruiters.com":"smartrecruiters","apply.workable.com":"workable",
    "ats.rippling.com":"rippling","www.governmentjobs.com":"neogov"}
NOBODY = {"greenhouse":{"embed"},"workable":{"j","api"},"smartrecruiters":{"ni","oneclick-ui","search"},"neogov":{"home"}}      # what stands first in a path there and is no employer
def by_name(u):
    """An employer at a site that knows it by a short name."""
    parts,site = [p for p in u.path.split("/") if p],SHORT.get(u.hostname)
    if parts and re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?",parts[0]) and site=="rippling" and ("-" in parts[0] or parts[1:2] not in ([],["jobs"])): parts = parts[1:]      # a language, and not an employer of two letters
    if site=="neogov": parts = parts[1:] if parts[:1]==["careers"] else []
    if site=="greenhouse" and parts[:1]==["embed"]: parts = urllib.parse.parse_qs(u.query).get("for",[])[:1]
    if not site or not parts or parts[0].lower() in NOBODY.get(site,()) or not re.fullmatch(sources.SLUG,parts[0]): return None
    return dict(ats=site,slug=parts[0].lower() if site in ("greenhouse","neogov") else parts[0],**(dict(region="eu") if u.hostname=="jobs.eu.lever.co" else {})),parts[0]
def by_address(u):
    """An employer at a site that knows it by its address. Only what names the board is kept of the link."""
    path = re.sub(r"(/ats/careers/v2/)\w+$",r"\1searchResults",u.path)      # one job at Taleo names its board too
    if u.hostname.endswith(".myworkdayjobs.com"): path = re.sub(r"^/([a-z]{2}-[A-Za-z]{2}|en|es|fr|de|pt|it|nl|ja|zh)/(?!job/|jobs/|details/|login)(?=.)","/",path)      # a language
    e = dict(url=urllib.parse.urlunsplit(("https",u.netloc.lower(),path,u.query,"")))
    if (at := sources.workday_board(e["url"])) and at[2]!="wday": return dict(ats="workday",url=f"https://{at[0]}/{at[2]}"),at[1]
    if (host := sites.icims_host(e)) and host.split(".")[0] not in ("www","login","community"): return dict(ats="icims",url="https://"+host),re.sub(r"^(careers|jobs)-","",host.split(".")[0])
    if at := sites.ultipro_board(e): return dict(ats="ultipro",url=at),""
    if at := sites.oracle_board(e): return dict(ats="oracle",url=sites.oracle_page(*at).removesuffix("/job/")),""
    if at := sites.adp_ids(e): return dict(ats="adp",url=f"{sites.ADP}mdf/recruitment/recruitment.html?cid={at[0]}&ccId={at[1]}"),""
    if at := sites.paylocity_id(e): return dict(ats="paylocity",url=f"{sites.PAYLOCITY}All/{at}"),""
    if at := sites.taleo_board(e): return dict(ats="taleo_tbe",url=f"{at[0]}searchResults?org={at[1]}&cws={at[2]}"),at[1]
    # The employer's own site (JOB-29): its first page, its job pages or its feed.
    if (at := careers.address(e)) and re.search(r"(^|\.)(careers?|jobs)[.-]|\.jobs$",at[0]) and (at[1] or re.match(r"/?$|/([a-z]{2}/|jobs?\b|careers\b|search\b|[a-z-]*careers\b)",u.path)):
        return dict(ats="careers",url=f"https://{at[0]}{at[1]}"),re.sub(r"^(www\.)?(careers?|jobs)[.-]","",at[0]).split(".")[0]
    return None
def at_link(link):
    """(the employer as the lists hold it, without its name, a guess at the name or ""), or a refusal."""
    u = job_add.safe(link)
    if not (found := by_name(u) or by_address(u)) or len(found[0].get("url") or "")>500: fail(422,UNKNOWN)
    return found[0]," ".join(re.sub(r"[-_.]+"," ",found[1]).split()).title()
def same(e):
    """What two entries for one board have in common, or None for one that cannot be read."""
    if not sources.readable(e): return None
    if sources.kind(e)=="paylocity": return "paylocity",sites.paylocity_id(e).lower()      # its scope is the name the owner gave
    if sources.kind(e)=="taleo_tbe": return "taleo_tbe",*map(str.casefold,sites.taleo_board(e))
    if sources.kind(e)=="adp": return "adp",*map(str.casefold,sites.adp_ids(e))      # two with one ID can be two careers pages
    return e["ats"],sources.scope(e)[1].casefold(),e.get("region") or ""
def listed(raw,e):
    """The name under which this board is on the list already, or None."""
    full = lambda e:job_records.Employer.model_validate({"name":"x",**e}).model_dump()
    return next((o["name"] for o in raw["companies"] if same(full(o))==same(full(e))),None)

# ─── The lists as they are saved ─────────────────────────────────────────────
def held(c):
    """(revision, the lists as they were saved, what is wrong with them). Nothing saved yet is an empty list."""
    revision,good,problem = job_fetch.held_searches(c)
    if not revision: return 0,dict(companies=[],remote_boards={}),None
    return revision,good and json.loads(c.execute("SELECT data FROM job_searches").fetchone()[0]),problem
Name = Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=200)]
Term = Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
Place = Annotated[str,StringConstraints(strip_whitespace=True,max_length=100)]
class Part(BaseModel): model_config = ConfigDict(extra="forbid",strict=True)
class AddEmployer(Part): do:Literal["employer"]; link:str=Field(max_length=sources.URL); name:Name; words:list[Term]=Field(default=[],max_length=30); place:Place=""
class AddSearch(Part): do:Literal["search"]; term:Term; remote:bool; location:Place=""; distance:int=Field(default=40,ge=1,le=200)
class AddWord(Part): do:Literal["word"]; term:Term
class Pause(Part): do:Literal["pause"]; n:int=Field(ge=0); on:bool
class Take(Part): do:Literal["take"]; kind:Literal["employers","searches","words"]; n:int=Field(ge=0)
class Back(Part): do:Literal["back"]; kind:Literal["employers","searches","words"]; n:int=Field(ge=0); entry:Any
CHANGE = TypeAdapter(Annotated[AddEmployer|AddSearch|AddWord|Pause|Take|Back,Field(discriminator="do")])
def rows(raw,kind,make=False):
    """The list of one kind, as part of what is saved."""
    if kind=="employers": return raw["companies"]
    if kind=="searches":
        if make: raw.setdefault("jobspy",{k:v for k,v in job_records.WordSearches().model_dump().items() if k!="enabled"})
        return (raw.get("jobspy") or {}).get("searches",[])
    if make: raw["remote_boards"].setdefault("himalayas",dict(searches=[],pages=2))
    return (raw["remote_boards"].get("himalayas") or {}).get("searches",[])
def changed(raw,text):
    """The lists with one change, checked by the rules that a fetch uses."""
    try: do = CHANGE.validate_json(text)
    except ValidationError as error:
        first = error.errors()[0]; at = next((p for p in reversed(first["loc"]) if isinstance(p,str)),"change"); name = dict(term="words",words="titles",location="place",distance="miles").get(at,at)
        raise ValueError(f"The {name} cannot be used: {first['msg']}") from None
    if do.do=="employer":
        e = job_records.Employer.model_validate({**at_link(do.link)[0],"name":do.name,"search":do.words,"place":do.place or None}).model_dump()
        if other := listed(raw,e): raise ValueError(f"These jobs are on your list already, as “{other}”.")
        if do.words and e["ats"]!="workday": raise ValueError("Only a Workday employer is searched by words.")
        if any(o["name"].casefold()==do.name.casefold() and o["ats"]==e["ats"] for o in raw["companies"]): raise ValueError(f"Another employer at {SITES[e['ats']]} has this name already. Give this one a name of its own.")
        raw["companies"].append(e)
    elif do.do=="search":
        if not do.remote and not do.location: raise ValueError("A search needs a place, or it is for remote work.")
        s = job_records.WordSearch(term=do.term,remote=do.remote,location=None if do.remote else do.location,distance=40 if do.remote else do.distance).model_dump(); have = rows(raw,"searches",True)
        alike = lambda s:(s["term"].casefold(),s["remote"],(s["location"] or "").casefold())
        if any(alike(o)==alike(s) for o in have): raise ValueError("This search is on your list already.")
        have.append(s)
    elif do.do=="word":
        have = rows(raw,"words",True)
        if do.term.casefold() in map(str.casefold,have): raise ValueError("Himalayas is asked for this already.")
        have.append(do.term)
    else:
        have = rows(raw,getattr(do,"kind","employers"),do.do=="back")
        if do.do=="back": have.insert(do.n,do.entry)
        elif do.n>=len(have): raise ValueError("It is not on the list any more.")
        elif do.do=="pause": have[do.n]["enabled"] = do.on
        elif do.kind!="employers" and len(have)==1: raise ValueError("The last one stays. Add another first, then take this one away.")
        else: del have[do.n]
    if not any(raw.values()): raise ValueError("The last one stays, as Atlas would have nowhere to look. Pause it instead.")
    job_records.searches(json.dumps(raw),saved=True)
    return raw

# ─── What the page shows ─────────────────────────────────────────────────────
def shown(c):
    revision,raw,problem = held(c)
    out = dict(revision=revision,problem=problem,fetching=job_fetch.allowed(),asking=word_search.allowed())
    if problem: return out
    last = (job_fetch.state(c).get("last") or {}); results = last.get("sources",[])
    def went(name):
        """How the last fetch went. When several sources had this name, only that it was asked is known."""
        mine = [r for r in results if r["name"]==name]
        if len(mine)>1 and all(r.get("asked") is False for r in mine): return dict(ok=None,why=None,found=None,at=None,later=mine[0]["why"])
        if len(mine)==1 and mine[0].get("asked") is False: return {**dict.fromkeys(("ok","why","found","at")),**(mine[0].get("before") or {}),"later":mine[0]["why"]}
        return None if not mine else {k:mine[0].get(k) for k in ("ok","why","found")} if len(mine)==1 else dict(ok=None,why=None,found=None)
    def employer(entry):
        e = job_records.Employer.model_validate(entry).model_dump(); kind = sources.kind(e)
        return dict(name=e["name"],site=SITES.get(kind,e["ats"]),on=e["enabled"],readable=sources.readable(e),words=e["search"],place=e["place"],last=went(f"{e['name']} ({e['ats']})"),entry=entry)
    jobspy = raw.get("jobspy") or {}
    given = job_fetch.state(c).get("service"); mine = {e["name"] for e in raw["companies"]}      # how many postings of each Workday employer Adzuna had (JOB-28)
    return dict(out,at=last.get("at"),service=dict(on=service.allowed(),last=went(service.LABEL),at=given and job_fetch.moment(given["at"]),seen={n:k for n,k in given["seen"].items() if n in mine} if given else {}),employers=[employer(e) for e in raw["companies"]],
        searches=[dict(term=s["term"],remote=s.get("remote",False),location=s.get("location"),distance=s.get("distance",40),sites=s.get("sites") or jobspy["sites"],entry=s) for s in rows(raw,"searches")],
        words=[dict(term=w,entry=w) for w in rows(raw,"words")],boards=[dict(name=sources.LABELS[k],groups=v.get("industries") or v.get("categories") or []) for k,v in raw["remote_boards"].items() if k!="himalayas"],
        asked={name:went(name) for name in ("LinkedIn","Indeed","Himalayas")})

class Look(Strict):
    link:str=Field(min_length=1,max_length=sources.URL)
    request_id:str|None=Field(default=None,max_length=96)
class Change(Request):
    revision:int=Field(ge=0,strict=True)
    change:str=Field(max_length=20_000)      # as JSON text. The request log keeps its digest only
    digested:ClassVar=("change",)
@router.get("")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return shown(c)
@router.post("/look")
def look(req:Look,authorization:str|None=Header(None)):
    """What the board behind a link holds now, read as a fetch reads it. Kept is only that a site asked to be left alone."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); _,raw,problem = held(c); alone = job_fetch.left_alone(job_fetch.state(c))
    if problem: fail(409,problem)
    entry,name = at_link(req.link); e = job_records.Employer.model_validate({**entry,"name":name or "x"}).model_dump()
    out = dict(site=SITES[e["ats"]],words=e["ats"]=="workday",name=name,held=listed(raw,e),found=None,whole=False,why=None)
    if out["held"]: return out
    if not job_fetch.allowed(): return dict(out,why="Fetching is switched off, so Atlas did not ask the site")
    with job_fetch._lock:      # so that no fetch begins in between
        if job_fetch._running: return dict(out,why="A fetch is running, so Atlas did not ask the site too")
        if not job_fetch.looking.acquire(blocking=False): fail(409,"Atlas is reading another link")
    try:
        web = sources.Web(READ,alone)
        try: jobs,whole,_ = sources.COMPANY[e["ats"]](e,web); out.update(found=len(jobs),whole=whole)
        except sources.Trouble as error: out["why"] = f"The site could not be read: {error}"
        except sources.BAD: out["why"] = "The site's answer was not readable"
        if web.asked:
            with store() as c:
                data = job_fetch.state(c); data.setdefault("later",{}).update({k:core.now()+s for k,s in web.asked.items()}); job_fetch.keep(c,data)
    finally:
        job_fetch.looking.release(); web.close()
    return out
@router.post("")
def change(req:Change,authorization:str|None=Header(None)):
    def op(c,actor):
        revision,raw,problem = held(c)
        if problem: fail(409,problem)
        if revision!=req.revision: fail(409,"The lists were changed elsewhere")
        before = len(raw["companies"])
        try: raw = changed(raw,req.change)
        except (ValueError,RecursionError) as error: fail(422,str(error))
        if len(raw["companies"])>before:      # one that is new under an earlier name was not read yet
            new,data = raw["companies"][-1],job_fetch.state(c); last = data.get("last") or {}
            if json.loads(req.change)["do"]=="employer" and last: job_fetch.keep(c,{**data,"last":{**last,"sources":[r for r in last["sources"] if r["name"]!=f"{new['name']} ({new['ats']})"]}})
        c.execute("INSERT OR REPLACE INTO job_searches VALUES(1,?,?,?)",(revision+1,json.dumps(raw),core.now()))
        return dict(revision=revision+1)
    return mutate(authorization,"owner","job-search:places",req,op)
