"""LIVE-01. One stream for each open page: what this computer reads about itself several times a second, and word of which
tables were written, so that the page reads that part again. It only reads, and it keeps nothing.

Inside its container Atlas still sees the computer's processor, memory and uptime, and its temperature sensors, so no
program on the computer is needed for these."""
import asyncio, json, sqlite3, time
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
SENSORS = ("coretemp","k10temp","zenpower","cpu_thermal","acpitz")
ROOT = Path("/")
_ticks = deque(maxlen=16)      # (when, all, idle)
_last = None                   # the newest reading, shared by every stream
_open = 0

def attempt(read):
    """A value that cannot be read is unknown, never zero."""
    try: return read()
    except (OSError,ValueError,IndexError,KeyError,ZeroDivisionError): return None
def cpu(now):
    n = [int(x) for x in (ROOT/"proc/stat").read_text().splitlines()[0].split()[1:9]]
    total,idle = sum(n),n[3]+n[4]
    old = next((x for x in reversed(_ticks) if now-x[0]>=WINDOW),_ticks[0] if _ticks else None)
    _ticks.append((now,total,idle))
    if old is None or total<=old[1]: return None
    return round(min(100,max(0,100*(1-(idle-old[2])/(total-old[1])))),1)
def memory():
    m = {k:int(v.split()[0]) for k,v in (line.split(":") for line in (ROOT/"proc/meminfo").read_text().splitlines())}
    return round(100*(1-m["MemAvailable"]/m["MemTotal"]),1)
def temperature():
    found = [int(t.read_text())/1000 for h in (ROOT/"sys/class/hwmon").iterdir()
             if (h/"name").read_text().strip() in SENSORS for t in h.glob("temp*_input")]
    return max(found) if found else None
def sample():
    """One reading for all pages, taken again only when the last is a tick old."""
    global _last
    now = time.monotonic()
    if _last is None or now-_last[0]>=TICK*.8:
        _last = now,dict(cpu=attempt(lambda:cpu(now)),memory=attempt(memory),temp=attempt(temperature))
    return _last[1]

def still(authorization):
    """Whether the sign-in holds. A busy database says nothing either way."""
    try:
        with store(False) as c: authenticate(c,authorization,"read")
    except HTTPException: return False
    except sqlite3.OperationalError: pass
    return True
def message(kind,data): return f"event: {kind}\ndata: {json.dumps(data,separators=(',',':'))}\n\n"

async def stream(authorization):
    global _open
    _open += 1
    try:
        seen,_ = storage.written_since(None)
        checked = time.monotonic()
        while True:
            if time.monotonic()-checked>=CHECK:
                if not await asyncio.to_thread(still,authorization): return
                checked = time.monotonic()
            yield message("now",sample())
            seen,tables = storage.written_since(seen)
            if tables: yield message("changed",tables)
            await asyncio.sleep(TICK)
    finally: _open -= 1

def signed_in(authorization):
    with store(False) as c: authenticate(c,authorization,"read")

@router.get("")
async def live(authorization:Annotated[str|None,Header()]=None):
    await asyncio.to_thread(signed_in,authorization)
    if _open>=MOST: fail(429,"Too many pages are open at once")
    return StreamingResponse(stream(authorization),media_type="text/event-stream",headers={"X-Accel-Buffering":"no"})
