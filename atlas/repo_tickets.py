"""The open tickets of Atlas's public project, read from GitHub for the owner's page (TICK-01). Reads only.

A ticket is an open issue that the account in the project's name opened. Anyone can open an issue on a public project,
so of all others only their number is told. No body or comment is kept. GitHub is asked without a key or sign-in, only
while the owner's page asks and live readings are on. The list is held in memory, and an old or failed reading is
never shown as current.
"""
import json, re, threading
from datetime import datetime
import httpx
from fastapi import APIRouter, Header
import core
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
NO_AREA = "No area named"
AREAS = [*APPS.values(),NO_AREA]
# The words by which a title or a ticket's form names an area.
WORDS = {name:re.compile(rf"\b{'atlas' if name=='Atlas itself' else name.lower().removesuffix('s')}s?\b",re.I) for name in APPS.values()}
FORM = re.compile(r"^### Area and files[ \t]*\r?\n\s*([^\r\n]+)",re.M)

class Trouble(Exception):
    """GitHub gave no usable answer. The text is one of the reasons the page has words for."""

_lock = threading.Lock()
_held = dict(read=None,tried=None,trouble=None,tickets=[],others=0,more=False)
def reset(): _held.update(read=None,tried=None,trouble=None,tickets=[],others=0,more=False)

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

def ask(client,page,until):
    """One page of the open issues and pull requests."""
    data = bytearray()
    try:
        with client.stream("GET",f"{API}/repos/{REPO}/issues",params=dict(state="open",per_page=100,page=page),timeout=max(.5,min(EACH,until-core.now()))) as r:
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
    """(tickets, issues of other accounts, whether there are more than were read). One odd entry makes the whole answer unusable."""
    tickets,others,more,until = {},set(),False,core.now()+WHOLE
    owner = REPO.split("/")[0].lower()
    headers = {"User-Agent":"atlas-tickets","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    with httpx.Client(headers=headers,follow_redirects=False,trust_env=False,timeout=EACH) as client:
        for page in range(1,PAGES+1):
            if core.now()>until: raise Trouble("unreachable")
            found = ask(client,page,until)
            try:
                for x in found:
                    if "pull_request" in x: continue
                    number = x["number"]
                    if type(number) is not int or number<1 or x["state"]!="open": raise Trouble("broken")
                    if (x["user"] or {}).get("login","").lower()!=owner: others.add(number); continue
                    tickets[number] = dict(number=number,title=shown(x["title"],160,"(no title)"),area=area(x["title"],x["body"]),
                        url=f"https://github.com/{REPO}/issues/{number}",opened_at=when(x["created_at"]),changed_at=when(x["updated_at"]))
            except (KeyError,TypeError,ValueError,AttributeError): raise Trouble("broken") from None
            if len(found)<100: break
        else: more = True
    return [tickets[n] for n in sorted(tickets)],len(others),more

def due(now):
    if _held["trouble"]: return not 0<=now-_held["tried"]<(AGAIN if _held["trouble"]=="unreachable" else WAIT)
    return _held["read"] is None or not 0<=now-_held["read"]<FRESH
def view(live):
    now,at = core.now(),_held["read"]
    current = live and not _held["trouble"] and at is not None and 0<=now-at<FRESH
    return dict(state="off" if not live else "current" if current else "unknown",trouble=_held["trouble"],read_at=iso(at),tried_at=iso(_held["tried"]),
        tickets=_held["tickets"],others=_held["others"],more=_held["more"],areas=AREAS,url=f"https://github.com/{REPO}/issues")

@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner")      # closed before GitHub is asked
    live = setting("LIVE_STATUS")=="on" and setting("TICKETS")!="off"      # the checks in a browser set it, to ask nothing
    with _lock:
        if live and due(core.now()):
            try:
                tickets,others,more = read()
                _held.update(read=core.now(),tried=core.now(),trouble=None,tickets=tickets,others=others,more=more)
            except Trouble as e: _held.update(tried=core.now(),trouble=str(e))
        return view(live)
