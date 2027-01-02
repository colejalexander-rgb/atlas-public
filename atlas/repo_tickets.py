"""The open tickets of Atlas's public project, read from GitHub for the owner's page (TICK-01). Reads only.

Each ticket gets one state, from records only: the project's own changes and what the updater says is installed.

A ticket is an open issue that the account in the project's name opened. Anyone can open an issue on a public project,
so of all others only their number is told. No body or comment is kept. GitHub is asked without a key or sign-in, only
while the owner's page asks and live readings are on. The list is held in memory, and an old or failed reading is
never shown as current.
"""
import json, re, threading
from datetime import datetime
import httpx
from fastapi import APIRouter, Header
import core, follow, needs_me
from app_notes import APPS
from changes import iso, shown
from core import authenticate, store
from settings import setting

router = APIRouter(prefix="/v1/repo-tickets")
REPO = "colejalexander-rgb/atlas-public"
API = "https://api.github.com"
FRESH = 10*60                  # seconds a reading counts as current, and before GitHub is asked again
AGAIN,WAIT = 2*60,10*60        # after GitHub was not reached, and after an answer of its own that gave no list
WHOLE,EACH = 8,3               # seconds for all pages, so that the page's own wait of 10 does not run out, and for one step
LARGEST,PAGES = 12<<20,3       # bytes in one answer, and answers of up to 100 issues and pull requests
DONE = 14*86400                # how long a ticket that was closed as done is still listed
NO_AREA = "No area named"
AREAS = [*APPS.values(),NO_AREA]
# The words by which a title or a ticket's form names an area.
WORDS = {name:re.compile(rf"\b{'atlas' if name=='Atlas itself' else name.lower().removesuffix('s')}s?\b",re.I) for name in APPS.values()}
FORM = re.compile(r"^### Area and files[ \t]*\r?\n\s*([^\r\n]+)",re.M)

class Trouble(Exception):
    """GitHub gave no usable answer. The text is one of the reasons the page has words for."""

_lock = threading.Lock()
EMPTY = dict(read=None,tried=None,trouble=None,tickets=[],closed=[],changes=[],since=None,done_since=None,others=0,more=False)
_held = dict(EMPTY)
def reset(): _held.update(EMPTY)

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

def ask(client,path,until,**params):
    """One page of a list of the project's."""
    data = bytearray()
    try:
        with client.stream("GET",f"{API}/repos/{REPO}/{path}",params=dict(params,per_page=100),timeout=max(.5,min(EACH,until-core.now()))) as r:
            if r.status_code==429 or r.status_code==403 and (r.headers.get("x-ratelimit-remaining")=="0" or "retry-after" in r.headers): raise Trouble("limit")
            if r.status_code!=200: raise Trouble("unreachable" if r.status_code>=500 else "refused")
            for part in r.iter_bytes():
                data += part
                if len(data)>LARGEST or core.now()>until: raise Trouble("broken" if len(data)>LARGEST else "unreachable")
    except (httpx.HTTPError,OSError): raise Trouble("unreachable") from None
    try: found = json.loads(bytes(data))
    except (ValueError,RecursionError): raise Trouble("broken") from None
    if not isinstance(found,list): raise Trouble("broken")
    return found

def read():
    """Open tickets, tickets closed as done, changes, and what of all that is missing. One odd entry makes the whole answer unusable."""
    tickets,others,more,until = {},set(),False,core.now()+WHOLE
    owner = REPO.split("/")[0].lower()
    mine = lambda x:(x["user"] or {}).get("login","").lower()==owner
    changes,closed = {},[]
    def number_of(x):
        n = x["number"]
        if type(n) is not int or n<1: raise Trouble("broken")
        return n
    def change(x,state,merged=None,commit=None):
        n = number_of(x)
        changes[n] = dict(number=n,title=shown(x["title"],160,"(no title)"),url=f"https://github.com/{REPO}/pull/{n}",tickets=named_in(x["title"],x["body"]),
            state=state,merged=merged and datetime.fromisoformat(when(merged)).timestamp(),commit=commit)
    headers = {"User-Agent":"atlas-tickets","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    with httpx.Client(headers=headers,follow_redirects=False,trust_env=False,timeout=EACH) as client:
        def listed(path,**params):
            if core.now()>until: raise Trouble("unreachable")
            return ask(client,path,until,**params)
        try:
            for page in range(1,PAGES+1):
                found = listed("issues",state="open",page=page)
                for x in found:
                    if x["state"]!="open": raise Trouble("broken")
                    if "pull_request" in x:
                        if mine(x): change(x,"draft" if x.get("draft") else "open")
                        continue
                    number = number_of(x)
                    if not mine(x): others.add(number); continue
                    body = x["body"] if isinstance(x["body"],str) else ""
                    plans = sorted(referred(body)-{number}) if x["title"].startswith("Plan:") and PLAN_PART.search(body) else []
                    tickets[number] = dict(number=number,title=shown(x["title"],160,"(no title)"),area=area(x["title"],x["body"]),
                        url=f"https://github.com/{REPO}/issues/{number}",opened_at=when(x["created_at"]),changed_at=when(x["updated_at"]),plans=plans)
                if len(found)<100: break
            else: more = True
            recent = dict(state="closed",sort="updated",direction="desc")
            pulls = listed("pulls",**recent)
            for x in pulls:
                if x["merged_at"] and mine(x):
                    change(x,"merged",x["merged_at"],str(x["merge_commit_sha"]))
            ended = listed("issues",**recent)
            for x in ended:
                if "pull_request" in x or not mine(x) or x["state_reason"]!="completed": continue
                at = datetime.fromisoformat(when(x["closed_at"])).timestamp()
                if core.now()-at<DONE:
                    closed.append(dict(number=number_of(x),title=shown(x["title"],160,"(no title)"),area=area(x["title"],x["body"]),
                        url=f"https://github.com/{REPO}/issues/{x['number']}",opened_at=when(x["created_at"]),closed_at=when(x["closed_at"])))
        except (KeyError,TypeError,ValueError,AttributeError): raise Trouble("broken") from None
    # With a full page, older ones exist. The pages are sorted by the last change, so its oldest says how far back they reach.
    try:
        since = min(datetime.fromisoformat(when(x["updated_at"])).timestamp() for x in pulls) if len(pulls)>=100 else None
        done_since = min(datetime.fromisoformat(when(x["updated_at"])).timestamp() for x in ended) if len(ended)>=100 else None
    except (KeyError,TypeError,ValueError,AttributeError): raise Trouble("broken") from None
    return dict(tickets=[tickets[n] for n in sorted(tickets)],closed=sorted(closed,key=lambda t:t["number"]),changes=[changes[n] for n in sorted(changes)],since=since,done_since=done_since,others=len(others),more=more)

def refresh(live,most=0,force=False):
    """Read GitHub when that is due. most: do not try again sooner than this after the last try, whatever came of it. force: ask
    although the last reading is still current, but not before the wait after a failure is over."""
    with _lock:
        if live and (due(core.now()) or force and not _held["trouble"]) and not (most and _held["tried"] is not None and 0<=core.now()-_held["tried"]<most):
            try: found = read(); _held.update(found,read=core.now(),tried=core.now(),trouble=None)
            except Trouble as e: _held.update(tried=core.now(),trouble=str(e))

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
    return _held["read"] is None or not 0<=now-_held["read"]<FRESH
def view(live,commit=None):
    now,at = core.now(),_held["read"]
    current = live and not _held["trouble"] and at is not None and 0<=now-at<FRESH
    changes,since = _held["changes"],_held["since"]
    until = installed_until(changes,commit)
    planned = {n for t in _held["tickets"] for n in t["plans"]}
    def told(t,closed):
        got = state_of(t,changes,until,since,planned,closed)
        return got and dict({k:v for k,v in t.items() if k!="plans"},**got)
    return dict(state="off" if not live else "current" if current else "unknown",trouble=_held["trouble"],read_at=iso(at),tried_at=iso(_held["tried"]),
        tickets=[told(t,False) for t in _held["tickets"]],done=[x for t in _held["closed"] if (x := told(t,True))],others=_held["others"],more=_held["more"],done_since=iso(_held["done_since"]),areas=AREAS,url=f"https://github.com/{REPO}/issues")
def asking():
    return setting("LIVE_STATUS")=="on" and setting("TICKETS")!="off"      # the checks in a browser set it, to ask nothing

@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:      # closed before GitHub is asked
        authenticate(c,authorization,"owner"); commit = follow.installed(c)
    live = asking(); refresh(live)
    with _lock: found = view(live,commit); waiting = needs_me.pulls(_held["changes"],found["state"])
    # A list that was cut off may miss a change that waits.
    with store(False) as c: return dict(found,needs=needs_me.view(c,waiting,"unknown" if found["more"] and found["state"]=="current" else found["state"]))
