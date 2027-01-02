"""LIVE-01. One stream for each open page: what this computer reads about itself several times a second, and word of which
tables were written, so that the page reads that part again. It only reads, and it keeps nothing.

Inside its container Atlas still sees the computer's processor, memory and uptime, and its temperature sensors, so no
program on the computer is needed for these."""
import asyncio, json, signal, sqlite3, threading, time
from collections import deque
from pathlib import Path
from typing import Annotated
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
import storage
from core import authenticate, fail, store

router = APIRouter(prefix="/v1/live")
TICK = .25          # seconds between two messages
WINDOW = .5         # seconds the processor share is taken over. Shorter jumps about
CHECK = 2           # seconds between looks at whether the sign-in still holds
MOST = 12           # streams at a time. Each is one open page
OTHERS = 4          # of those, for sign-ins that are not the owner's, so that they cannot keep the owner out
STALE = 3           # seconds. A processor reading older than this is not compared with
SENSORS = ("coretemp","k10temp","zenpower","cpu_thermal","acpitz")
ROOT = Path("/")
_ticks = deque(maxlen=16)      # (when, all, idle)
_last = None                   # the newest reading, shared by every stream
_open = _others = 0
_stopping = _watched = False

def watch_for_stop():
    """A stream never ends by itself, and a stop waits for what is being answered. So the signal that stops Atlas ends them,
    and writes that are under way still get their time."""
    global _watched
    if _watched or threading.current_thread() is not threading.main_thread(): return
    _watched = True
    for number in (signal.SIGINT,signal.SIGTERM):
        def told(n,frame,before=signal.getsignal(number)):
            global _stopping
            _stopping = True
            if callable(before): before(n,frame)
        if callable(signal.getsignal(number)): signal.signal(number,told)

def attempt(read):
    """A value that cannot be read is unknown, never zero."""
    try: return read()
    except (OSError,ValueError,IndexError,KeyError,ZeroDivisionError): return None
def cpu(now):
    n = [int(x) for x in (ROOT/"proc/stat").read_text().splitlines()[0].split()[1:9]]
    total,idle = sum(n),n[3]+n[4]
    while _ticks and now-_ticks[0][0]>STALE: _ticks.popleft()      # or the first figure would be the average of a long rest
    old = next((x for x in reversed(_ticks) if now-x[0]>=WINDOW),_ticks[0] if _ticks else None)
    _ticks.append((now,total,idle))
    if old is None or total<=old[1]: return None
    return round(min(100,max(0,100*(1-(idle-old[2])/(total-old[1])))),1)
def memory():
    m = {k:int(v.split()[0]) for k,v in (line.split(":") for line in (ROOT/"proc/meminfo").read_text().splitlines())}
    return round(100*(1-m["MemAvailable"]/m["MemTotal"]),1)
def temperature():
    found = [attempt(lambda:int(t.read_text())/1000) for h in (ROOT/"sys/class/hwmon").iterdir()
             if attempt(lambda:(h/"name").read_text().strip()) in SENSORS for t in h.glob("temp*_input")]
    return max((x for x in found if x is not None),default=None)
def sample():
    """One reading for all pages, taken again only when the last is a tick old."""
    global _last
    now = time.monotonic()
    if _last is None or now-_last[0]>=TICK*.8:
        _last = now,dict(cpu=attempt(lambda:cpu(now)),memory=attempt(memory),temp=attempt(temperature))
    return _last[1]

def who(authorization):
    with store(False) as c: return authenticate(c,authorization,"read")
def still(authorization):
    """Whether the sign-in holds. A busy database says nothing either way."""
    try: who(authorization)
    except HTTPException: return False
    except sqlite3.OperationalError: pass
    return True
def message(kind,data): return f"event: {kind}\ndata: {json.dumps(data,separators=(',',':'))}\n\n"

async def stream(authorization,owner):
    seen,_ = storage.written_since(None)
    checked = time.monotonic()
    while not _stopping:
        if time.monotonic()-checked>=CHECK:
            if not await asyncio.to_thread(still,authorization): return
            checked = time.monotonic()
        yield message("now",sample())
        # What was written names the owner's apps, so no other sign-in is told. Its page reads at its own checks.
        if owner:
            seen,tables = storage.written_since(seen)
            if tables: yield message("changed",tables)
        await asyncio.sleep(TICK)

class Placed(StreamingResponse):
    """Holds one of the places until the answer is over, also when nothing of it was ever sent."""
    def __init__(self,owner,*args,**kwargs): super().__init__(*args,**kwargs); self.owner = owner
    async def __call__(self,scope,receive,send):
        try: await super().__call__(scope,receive,send)
        finally: leave(self.owner)
def leave(owner):
    global _open,_others
    _open -= 1; _others -= not owner

@router.get("")
async def live(authorization:Annotated[str|None,Header()]=None):
    global _open,_others
    owner = await asyncio.to_thread(who,authorization)=="owner"
    # Nothing may wait between the count and taking the place, or many at once would all get in.
    if _open>=MOST or not owner and _others>=OTHERS: fail(429,"Too many pages are open at once")
    watch_for_stop()
    _open += 1; _others += not owner
    return Placed(owner,stream(authorization,owner),media_type="text/event-stream",headers={"X-Accel-Buffering":"no"})
