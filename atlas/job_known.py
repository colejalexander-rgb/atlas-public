"""Employers to pick from (JOB-21): the employer registry of the career-ops project, got when the owner asks for it.

It holds names and the links of their jobs pages, under CC BY 4.0 (github.com/career-ops-hq/career-ops/tree/main/employers).
Atlas keeps the names and links that it can read in a file beside the database. Nothing of the download is run.
"""
import gzip, io, json, os, re, sys, tarfile, threading, time, urllib.parse, zlib
from pathlib import Path
import httpx
from fastapi import APIRouter, Header
from pydantic import Field
import core, job_fetch, job_places as places, job_sources as sources
from core import Strict, authenticate, fail, store

router = APIRouter(prefix="/v1/job-search/known")
FROM = "https://codeload.github.com/career-ops-hq/career-ops/tar.gz/refs/heads/main"
WANTED = re.compile(r"[^/]+/employers/boards/(greenhouse|lever|ashby|smartrecruiters|workable|workday|paylocity|rippling|oraclecloud)/[^/]+\.ndjson")
LARGEST,UNPACKED,ONE = 150<<20,1<<30,20<<20      # bytes of the download, of all that is in it, and of one of its files
LONGEST,LEAST,MOST = 600,1000,200_000            # seconds for all of it, and the employers of a list that can be true
SHOWN = 30
_getting = threading.Lock()

def at(): return Path(os.environ["ATLAS_DB"]).with_name("employers-known.txt")
class Passing(io.RawIOBase):
    """A stream that is read once and only so far."""
    def __init__(self,read,most): self.read_on,self.left = read,most
    def readable(self): return True
    def readinto(self,b):
        got = self.read_on(len(b)); self.left -= len(got)
        if self.left<0: raise sources.Trouble("the download is too large")
        b[:len(got)] = got
        return len(got)
def pieces(response):
    """read(n) over the bytes as they come, until the time is up."""
    until,parts,held = time.monotonic()+LONGEST,response.iter_raw(),b""
    def read(n):
        nonlocal held
        if not held:
            held = next(parts,b"")
            if time.monotonic()>until: raise sources.Trouble("it took too long")
        out,held = held[:n],held[n:]
        return out
    return read
def link_of(e):
    """The link of an employer's jobs page, written from what a link was recognized as."""
    slug = e.get("slug")
    return e.get("url") or dict(greenhouse="https://boards.greenhouse.io/",lever="https://jobs.eu.lever.co/" if e.get("region")=="eu" else "https://jobs.lever.co/",ashby="https://jobs.ashbyhq.com/",smartrecruiters="https://jobs.smartrecruiters.com/",
        workable="https://apply.workable.com/",rippling="https://ats.rippling.com/")[e["ats"]]+slug
def employer(line):
    """(name, link) of one row, or None for one that is retired, of another shape or not readable by Atlas."""
    try:
        row = json.loads(line); name = " ".join(row["name"].split()); u = urllib.parse.urlsplit(row["careers_url"])
        if row.get("retired") or not 0<len(name)<=200 or not name.isprintable() or u.scheme!="https" or not u.hostname: return None
        found = places.by_name(u) or places.by_address(u); link = found and link_of(found[0])
    except (*sources.BAD,KeyError): return None
    return (name,link) if link and len(link)<=500 and link.isprintable() else None
def read(stream):
    """The employers in the download, by name."""
    out = {}
    with tarfile.open(fileobj=io.BufferedReader(Passing(gzip.GzipFile(fileobj=io.BufferedReader(Passing(stream,LARGEST))).read,UNPACKED)),mode="r|") as tar:
        for member in tar:
            if not member.isfile() or not WANTED.fullmatch(member.name): continue
            if member.size>ONE: raise sources.Trouble("the list has another shape")
            for line in tar.extractfile(member).read().decode("utf-8","replace").splitlines():
                if found := employer(line): out.setdefault(found[1],found[0])
                if len(out)>MOST: raise sources.Trouble("the list has another shape")
    if len(out)<LEAST: raise sources.Trouble("it holds too few employers to be the whole list")
    return sorted(((name,link) for link,name in out.items()),key=lambda e:(e[0].casefold(),e[1]))
def held():
    """(the day it was got, [(name, link)]), or None."""
    try:
        *lines,end = at().read_text(encoding="utf-8").split("\n"); first,*rest = lines; day,count = first.split("\t"); rows = [tuple(l.split("\t")) for l in rest]
        return (day,rows) if not end and re.fullmatch(r"\d{4}-\d\d-\d\d",day) and len(rows)==int(count) and all(len(r)==2 for r in rows) else None
    except (OSError,ValueError): return None

class Ask(Strict):
    request_id:str|None=Field(default=None,max_length=96)
class Find(Ask):
    words:str=Field(max_length=200)
@router.get("")
def show(authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner")
    have = held()
    return dict(day=have and have[0],employers=len(have[1]) if have else 0,getting=_getting.locked(),fetching=job_fetch.allowed())
@router.post("/get")
def get(req:Ask,authorization:str|None=Header(None)):
    """Download the list. The one held stays unless the new one is whole."""
    with store(False) as c: authenticate(c,authorization,"owner")
    if not job_fetch.allowed(): fail(409,"Fetching is switched off, so Atlas gets nothing from outside")
    if not _getting.acquire(blocking=False): fail(409,"Atlas is getting the list already")
    try:
        with httpx.Client(headers={"User-Agent":sources.CLIENT,"Accept-Encoding":"identity"},follow_redirects=False,trust_env=False,timeout=httpx.Timeout(60,connect=15),transport=sources.TRANSPORT) as http, http.stream("GET",FROM) as r:
            if r.status_code!=200: raise sources.Trouble(f"GitHub answered with status {r.status_code}")
            rows = read(pieces(r))
        day = job_fetch.moment()[:10]; new = at().with_suffix(".new")
        new.write_text(f"{day}\t{len(rows)}\n"+"\n".join("\t".join(r) for r in rows)+"\n",encoding="utf-8",newline="\n"); os.replace(new,at())
    except sources.Trouble as error: fail(409,f"The list was not changed: {error}")
    except httpx.HTTPError: fail(409,"The list was not changed: GitHub could not be reached, or the download was cut off")
    except (tarfile.TarError,EOFError,OSError,zlib.error) as error:
        print("Employer list not kept:",type(error).__name__,file=sys.stderr); fail(409,"The list was not changed: the download was not whole or could not be kept")
    finally: _getting.release()
    return dict(day=day,employers=len(rows))
@router.post("/find")
def find(req:Find,authorization:str|None=Header(None)):
    """The employers with these words in their name. A POST, so that no address or log holds them."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); _,raw,_ = places.held(c)
    words = req.words.casefold().split(); have = held()
    if not words or not have: return dict(rows=[],total=0)
    start = " ".join(words); found = [(n.casefold(),n,link) for n,link in have[1] if all(w in n.casefold() for w in words)]
    found.sort(key=lambda f:(not f[0].startswith(start),len(f[0]),f[0]))
    def row(name,link):
        e,_ = places.at_link(link)
        return dict(name=name,link=link,site=places.SITES[e["ats"]],held=places.listed(raw,e) if raw else None)
    return dict(rows=[row(n,link) for _,n,link in found[:SHOWN]],total=len(found))
