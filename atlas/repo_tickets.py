"""The open tickets of Atlas's public project, read from GitHub for the owner's page (TICK-01). Reads only.

Each ticket gets one state, from records only: the project's own changes and what the updater says is installed.

A ticket is an open issue that the account in the project's name opened. Anyone can open an issue on a public project,
so of all others only their number is told. No body or comment is kept. GitHub is asked without a key or sign-in, only
while the owner's page asks and live readings are on. The list is held in memory, and an old or failed reading is
never shown as current.
"""
import json, os, re, threading
from datetime import datetime
from pathlib import Path
import httpx
from fastapi import APIRouter, Header
import core, follow, needs_me
from app_notes import APPS
from changes import iso, shown
from core import authenticate, store
from settings import database, setting

router = APIRouter(prefix="/v1/repo-tickets")
REPO = "colejalexander-rgb/atlas-public"
API = "https://api.github.com"
FRESH = 10*60                  # seconds a reading counts as current, and before GitHub is asked again
AGAIN,WAIT = 2*60,10*60        # after GitHub was not reached, and after an answer of its own that gave no list
WHOLE,EACH = 8,3               # seconds for all pages, so that the page's own wait of 10 does not run out, and for one step
LARGEST,PAGES = 12<<20,3       # bytes in one answer, and answers of up to 100 issues and pull requests
SMALL,DEEPEST = 25,8           # closed entries in one page, as one of 100 is megabytes, and pages in one read-through
# GitHub's 60 an hour are shared with the updater and the pull request reader, and it says how many are left. A long read of
# the closed lists stops at the first number, and the short look for what is new at the second. The open tickets always ask.
SPARE,LAST = 30,10
DONE = 14*86400                # how long a ticket that was closed as done is still listed
NO_AREA = "No area named"
AREAS = [*APPS.values(),NO_AREA]
# The words by which a title or a ticket's form names an area.
WORDS = {name:re.compile(rf"\b{'atlas' if name=='Atlas itself' else name.lower().removesuffix('s')}s?\b",re.I) for name in APPS.values()}
FORM = re.compile(r"^### Area and files[ \t]*\r?\n\s*([^\r\n]+)",re.M)

class Trouble(Exception):
    """GitHub gave no usable answer. The text is one of the reasons the page has words for."""

_lock = threading.Lock()
def empty_list():
    """One closed list, kept between reads. mark: the newest change read. reach: how far back it was read. job: where an unfinished read goes on."""
    return dict(items={},mark=None,reach=None,asked=None,etag=None,job=None,trouble=None)
def empty(): return dict(left=None,read=None,tried=None,trouble=None,tickets=[],changes=[],others=0,more=False,soon=False,issues=empty_list(),pulls=empty_list())
_held = empty()
def reset(): _held.update(empty())

# The closed lists are also written beside the database, in no backup, so that a restart does not read them all again. They
# hold what GitHub shows anyone, and a file that cannot be read or written costs only that reading.
def file(): return Path(database()).with_name("tickets-cache.json")
KEPT = 1      # raised when what is kept, the page size or how a title is read changes, so that an older file is read anew
FIELDS = dict(issues={"number","title","area","url","opened_at","closed_at"},pulls={"number","title","url","tickets","state","merged","commit"})
def load():
    try:
        kept = json.loads(file().read_text("utf-8"))
        if kept["version"]!=KEPT: return
        found = {}
        for name,needed in FIELDS.items():
            one = {k:kept[name][k] for k in ("items","mark","reach","asked","etag","job")}
            numbers = [one[k] for k in ("mark","reach","asked") if one["mark"] is not None]
            if not all(isinstance(x,(int,float)) for x in numbers) or not all(needed<=x.keys() for x in one["items"].values()): return
            if one["job"] is not None and not {"page","stop","deep","newest","etag","got"}<=one["job"].keys(): return
            found[name] = dict(empty_list(),**dict(one,items={int(n):x for n,x in one["items"].items()}))
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError): return
    _held.update(found)
def save():
    new = file().with_name("tickets-cache.new")
    try:
        new.write_text(json.dumps(dict(version=KEPT,**{name:_held[name] for name in FIELDS})),"utf-8"); os.replace(new,file())
    except OSError: pass

WAITS_TITLE = re.compile(r"\bwaits? for the owner\b",re.I)
PLAN_PART = re.compile(r"^## Order\b",re.M)
SOURCE_PART = re.compile(r"^## User outcome and scope[ \t]*\r?$(.*?)(?=^## |\Z)",re.M|re.S)
REFERENCE = re.compile(r"(?:#|\b[Ii]ssues? #?)(\d{1,7})\b")
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)[: ]+#(\d{1,7})\b",re.I)
def referred(text): return {int(n) for n in REFERENCE.findall(text)}
def named_in(title,body):
    """The tickets a change says it is for: in its title, in the part that says where the request came from, or after "Closes"."""
    body = body if isinstance(body,str) else ""
    return sorted(referred(title)|{int(n) for n in CLOSES.findall(body)}|{n for part in SOURCE_PART.findall(body) for n in referred(part)})

def when(text):
    at = datetime.fromisoformat(text)
    if at.tzinfo is None: raise ValueError
    return at.isoformat()
def named(text): return sorted((found.start(),name) for name,word in WORDS.items() if (found := word.search(text)))
def area(title,body):
    """The ticket form's answer, else what the title names. Of several in a title none is picked."""
    if isinstance(body,str) and (line := FORM.search(body)):
        # Names of files, such as atlas/app.py, name no area. The area is written first.
        if found := named(" ".join(w for w in line[1].split() if "/" not in w and not re.search(r"\w\.\w",w))): return found[0][1]
    if ":" in title and (found := named(title.split(":",1)[0])): return found[0][1]
    found = named(title)
    return found[0][1] if len(found)==1 else NO_AREA

def ask(client,path,until,etag=None,**params):
    """One page of a list of the project's, and its mark for "not changed". None for the page when it has not changed."""
    data = bytearray()
    try:
        with client.stream("GET",f"{API}/repos/{REPO}/{path}",params=params,headers={"If-None-Match":etag} if etag else None,timeout=max(.5,min(EACH,until-core.now()))) as r:
            if (left := r.headers.get("x-ratelimit-remaining","")).isdecimal(): _held["left"] = int(left)
            if etag and r.status_code==304: return None,etag
            if r.status_code==429 or r.status_code==403 and (r.headers.get("x-ratelimit-remaining")=="0" or "retry-after" in r.headers): raise Trouble("limit")
            if r.status_code!=200: raise Trouble("unreachable" if r.status_code>=500 else "refused")
            for part in r.iter_bytes():
                data += part
                if len(data)>LARGEST or core.now()>until: raise Trouble("broken" if len(data)>LARGEST else "unreachable")
            mark = r.headers.get("etag")
    except (httpx.HTTPError,OSError): raise Trouble("unreachable") from None
    try: found = json.loads(bytes(data))
    except (ValueError,RecursionError): raise Trouble("broken") from None
    if not isinstance(found,list): raise Trouble("broken")
    return found,mark

OWNER = REPO.split("/")[0].lower()
def mine(x): return (x["user"] or {}).get("login","").lower()==OWNER
def number_of(x):
    n = x["number"]
    if type(n) is not int or n<1: raise Trouble("broken")
    return n
def change(x,state,merged=None,commit=None):
    n = number_of(x)
    return dict(number=n,title=shown(x["title"],160,"(no title)"),url=f"https://github.com/{REPO}/pull/{n}",tickets=named_in(x["title"],x["body"]),
        state=state,merged=merged and datetime.fromisoformat(when(merged)).timestamp(),commit=commit)
def stamp(text): return datetime.fromisoformat(when(text)).timestamp()

def read_open(client,until):
    """Open tickets and open changes. One odd entry makes the whole answer unusable."""
    tickets,changes,others,more = {},[],set(),False
    try:
        for page in range(1,PAGES+1):
            if core.now()>until: raise Trouble("unreachable")
            found,_ = ask(client,"issues",until,state="open",page=page,per_page=100)
            for x in found:
                if x["state"]!="open": raise Trouble("broken")
                if "pull_request" in x:
                    if mine(x): changes.append(change(x,"draft" if x.get("draft") else "open"))
                    continue
                number = number_of(x)
                if not mine(x): others.add(number); continue
                body = x["body"] if isinstance(x["body"],str) else ""
                plans = sorted(referred(body)-{number}) if x["title"].startswith("Plan:") and PLAN_PART.search(body) else []
                tickets[number] = dict(number=number,title=shown(x["title"],160,"(no title)"),area=area(x["title"],x["body"]),
                    url=f"https://github.com/{REPO}/issues/{number}",opened_at=when(x["created_at"]),changed_at=when(x["updated_at"]),plans=plans)
            if len(found)<100: break
        else: more = True
    except (KeyError,TypeError,ValueError,AttributeError): raise Trouble("broken") from None
    return dict(tickets=[tickets[n] for n in sorted(tickets)],changes=changes,others=len(others),more=more)

def closed_issue(items,x):
    if "pull_request" in x or not mine(x): return
    n = number_of(x)
    if x["state_reason"]!="completed": items.pop(n,None); return
    items[n] = dict(number=n,title=shown(x["title"],160,"(no title)"),area=area(x["title"],x["body"]),
        url=f"https://github.com/{REPO}/issues/{n}",opened_at=when(x["created_at"]),closed_at=when(x["closed_at"]))
def closed_pull(items,x):
    if x["merged_at"] and mine(x): items[number_of(x)] = change(x,"merged",x["merged_at"],str(x["merge_commit_sha"]))

def follow_list(client,until,held,path,floor,keep):
    """Bring one closed list up to date, newest change first: back to what was read before, or else to floor. Each page
    that arrives is kept, and an unfinished read goes on from there the next time. True when pages arrived and more are left."""
    job,got = held["job"],0
    def new(stop,deep): return dict(page=1,stop=stop,deep=deep,newest=None,etag=None,got=0)
    resumed = bool(job) and job["newest"] is not None
    if job:
        # An entry that left the list since then moved the others up: one page is read again, if that still gets further.
        if job["got"]>1: job["page"] = max(1,job["page"]-1)
    else:
        # Deeper than last time: an old ticket was opened again.
        deeper = held["mark"] is not None and floor<min(held["reach"],held["asked"])      # not again when the page limit ended it
        job = new(floor if deeper or held["mark"] is None else held["mark"],deeper or held["mark"] is None)
    try:
        while True:
            if core.now()>=until: raise Trouble("unreachable")
            if _held["left"] is not None and _held["left"]<=(SPARE if job["deep"] else LAST): raise Trouble("spare")
            found,etag = ask(client,path,until,held["etag"] if job["page"]==1 and not job["deep"] else None,
                state="closed",sort="updated",direction="desc",page=job["page"],per_page=SMALL)
            if found is None: break
            stamps = [stamp(x["updated_at"]) for x in found]
            for x in found: keep(held["items"],x)
            if job["page"]==1 and job["newest"] is None: job.update(newest=max(stamps,default=job["stop"]),etag=etag)
            job["page"] += 1; got += 1
            short = len(found)<SMALL
            if short or min(stamps)<job["stop"] or job["page"]>DEEPEST:
                # With a gap too long to close, only what was just read counts as complete.
                if short: held["reach"] = float("-inf")
                elif job["deep"] or min(stamps)>=job["stop"]: held["reach"] = min(stamps)
                held.update(mark=job["newest"],etag=job["etag"])
                if job["deep"]: held["asked"] = job["stop"]
                if not resumed: break
                # Read over several times: what changed meanwhile is at the top.
                resumed,job = False,new(held["mark"],False)
            held["job"] = job
        held.update(job=None,trouble=None)
    except (KeyError,TypeError,ValueError,AttributeError): held.update(job=None,trouble="broken")
    except Trouble as e:
        held["trouble"] = str(e)
        if str(e)=="broken": held["job"] = None
    if held["job"]: held["job"]["got"] = got
    return bool(got) and held["job"] is not None and held["trouble"] not in ("limit","spare")

def read_closed(client,until):
    """The closed lists. What they fail to give never hides the open tickets."""
    # Half of the time that is left at most, so that a slow list of tickets does not keep the changes from being read.
    soon = follow_list(client,core.now()+(until-core.now())/2,_held["issues"],"issues",core.now()-DONE,closed_issue)
    if _held["issues"]["trouble"]=="limit": _held["pulls"]["trouble"] = "limit"; return soon
    # Changes that name a ticket are no older than the ticket.
    floor = min([stamp(t["opened_at"]) for t in [*_held["tickets"],*recently_closed()]] or [core.now()-DONE])
    return follow_list(client,until,_held["pulls"],"pulls",floor,closed_pull) or soon

def recently_closed():
    now,open_now = core.now(),{t["number"] for t in _held["tickets"]}
    return [t for n,t in sorted(_held["issues"]["items"].items()) if n not in open_now and now-stamp(t["closed_at"])<DONE]
def open_changes():
    """The open changes, less those already read as merged a moment later."""
    return [x for x in _held["changes"] if x["number"] not in _held["pulls"]["items"]]
def complete(held): return held["mark"] is not None and not held["job"] and not held["trouble"]

def refresh(live,most=0,force=False):
    """Read GitHub when that is due. most: do not try again sooner than this after the last try, whatever came of it. force: ask
    although the last reading is still current, but not before the wait after a failure is over."""
    with _lock:
        if live and (due(core.now()) or force and not _held["trouble"]) and not (most and _held["tried"] is not None and 0<=core.now()-_held["tried"]<most):
            if _held["tried"] is None: load()
            until = core.now()+WHOLE
            headers = {"User-Agent":"atlas-tickets","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
            with httpx.Client(headers=headers,follow_redirects=False,trust_env=False,timeout=EACH) as client:
                try: found = read_open(client,until)
                except Trouble as e: _held.update(tried=core.now(),trouble=str(e),soon=False)
                else:
                    _held.update(found,read=core.now(),tried=core.now(),trouble=None)
                    _held["soon"] = read_closed(client,until)
                    save()

def installed_until(changes,commit):
    """The time of the newest merge that is installed, or None when the installed commit is none of the merges read."""
    return next((x["merged"] for x in changes if x["commit"]==commit),None) if commit else None
def state_of(ticket,changes,until,since,planned,closed):
    """One state and, where a record is missing, a word on it."""
    mine = [x for x in changes if ticket["number"] in x["tickets"]]
    done = [x for x in mine if x["merged"]]
    links = [dict(number=x["number"],url=x["url"]) for x in mine]
    waiting = [x for x in done if until is None or x["merged"]>until]
    note = "Whether it runs here is not known." if done and until is None else None
    older = since is not None and datetime.fromisoformat(ticket["opened_at"]).timestamp()<since
    if closed:
        if not done: return dict(state="unknown",note="Its changes were not read.",changes=links) if older else None
        return dict(state="merged" if waiting else "live",note=note,changes=links)
    if any(x["state"]=="open" for x in mine): state,note = "in review",None
    elif mine and len(done)<len(mine): state,note = "building",None
    elif done: state = "merged" if waiting else "installed"
    elif older: state,note = "unknown","Its older changes were not read."
    else: state = "planned" if ticket["number"] in planned else "asked"
    return dict(state=state,note=note,changes=links)

def due(now):
    if _held["trouble"]: return not 0<=now-_held["tried"]<(AGAIN if _held["trouble"]=="unreachable" else WAIT)
    return _held["read"] is None or not 0<=now-_held["read"]<(AGAIN if _held["soon"] else FRESH)      # a long list is read in parts
def view(live,commit=None):
    now,at = core.now(),_held["read"]
    current = live and not _held["trouble"] and at is not None and 0<=now-at<FRESH
    merged,ended = _held["pulls"],_held["issues"]
    changes = sorted([*merged["items"].values(),*open_changes()],key=lambda x:x["number"])
    # While merged changes are missing, no ticket without one is said to be only asked for.
    since = merged["reach"] if complete(merged) else float("inf")
    until = installed_until(changes,commit)
    planned = {n for t in _held["tickets"] for n in t["plans"]}
    def told(t,closed):
        got = state_of(t,changes,until,since,planned,closed)
        if got and got["changes"] and got["state"] in ("merged","installed","live") and not complete(merged): got["note"] = got["note"] or "Newer changes may be missing."
        return got and dict({k:v for k,v in t.items() if k!="plans"},**got)
    missing = []
    if at is not None and not complete(merged): missing.append("Merged changes could not all be read yet, so how far a ticket is may be unknown.")
    if at is not None and not complete(ended): missing.append("Recently closed tickets could not all be read yet.")
    reach = ended["reach"]
    return dict(missing=missing,state="off" if not live else "current" if current else "unknown",trouble=_held["trouble"],read_at=iso(at),tried_at=iso(_held["tried"]),
        tickets=[told(t,False) for t in _held["tickets"]],done=[x for t in recently_closed() if at is not None and (x := told(t,True))],others=_held["others"],more=_held["more"],
        done_since=iso(reach) if complete(ended) and reach>now-DONE else None,areas=AREAS,url=f"https://github.com/{REPO}/issues")
def asking():
    return setting("LIVE_STATUS")=="on" and setting("TICKETS")!="off"      # the checks in a browser set it, to ask nothing

@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:      # closed before GitHub is asked
        authenticate(c,authorization,"owner"); commit = follow.installed(c)
    live = asking(); refresh(live)
    with _lock: found = view(live,commit); waiting = needs_me.pulls(open_changes(),found["state"])
    # A list that was cut off may miss a change that waits.
    with store(False) as c: return dict(found,needs=needs_me.view(c,waiting,"unknown" if found["more"] and found["state"]=="current" else found["state"]))
