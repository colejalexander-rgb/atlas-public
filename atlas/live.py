"""LIVE-01. One stream for each open page: what this computer reads about itself several times a second, and word of which
tables were written, so that the page reads that part again. It only reads. The last hour of these readings is held in
memory for the short graphs, MON-01 v3, and starts over with Atlas. Nothing of it is stored.

Inside its container Atlas still sees the computer's processor, memory and uptime, its temperature sensors and what its
drives have read and written, so no program on the computer is needed for these. It does not see the computer's network, so
linux/network_reader.py runs there and sends what the network cards have counted, MON-01 v4. That is held in memory too."""
import asyncio, json, logging, signal, sqlite3, threading, time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import Field
import core, storage
from core import Strict, authenticate, fail, store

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
_disks = deque(maxlen=16)      # (when, what each whole drive has read and written)
_last = None                   # the newest reading, shared by every stream
_net = None                    # the newest the network program sent: (when it came, the computer's uptime then, the cards)
_speed = None                  # and what follows from it and the one before: (when, received and sent, in bytes a second)
SAME_BOOT = 30                 # seconds two accounts of the last start may differ by and still be the same computer
EVERY = 5                      # seconds between two readings that are held for the short graphs
# A short range's name, the seconds in one point of its graphs and how many points it has.
RANGES = {"10m":(EVERY,120),"1h":(10,360)}
FIGURES = ("cpu","memory","temp","read","write","received","sent")
_held = deque(maxlen=3600//EVERY)      # (when, the figures)
_open = _others = 0
_sending = threading.Lock()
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
    total,idle = ticks()
    while _ticks and now-_ticks[0][0]>STALE: _ticks.popleft()      # or the first figure would be the average of a long rest
    old = next((x for x in reversed(_ticks) if now-x[0]>=WINDOW),_ticks[0] if _ticks else None)
    _ticks.append((now,total,idle))
    return share(old and old[1:],total,idle)
def memory():
    m = {k:int(v.split()[0]) for k,v in (line.split(":") for line in (ROOT/"proc/meminfo").read_text().splitlines())}
    return round(100*(1-m["MemAvailable"]/m["MemTotal"]),1)
def temperature():
    found = [attempt(lambda:int(t.read_text())/1000) for h in (ROOT/"sys/class/hwmon").iterdir()
             if attempt(lambda:(h/"name").read_text().strip()) in SENSORS for t in h.glob("temp*_input")]
    return max((x for x in found if x is not None),default=None)
def counters():
    """The bytes each whole drive has read and written since the start. Partitions, volumes and mirrors would count them twice,
    and memory disks not at all: only a drive that stands for a device is taken. A sector here is always 512 bytes."""
    found = {}
    for line in (ROOT/"proc/diskstats").read_text().splitlines():
        f = line.split()
        if (ROOT/"sys/block"/f[2]/"device").exists(): found[f[2]] = (512*int(f[5]),512*int(f[9]))
    return found or None
def speeds(old,new,seconds):
    """Bytes a second, read and written, over drives that were there both times."""
    both = [n for n in new if n in old and new[n][0]>=old[n][0] and new[n][1]>=old[n][1]]
    if not both or seconds<=0: return None,None
    return tuple(round(sum(new[n][i]-old[n][i] for n in both)/seconds) for i in (0,1))
def drives(now):
    new = attempt(counters)
    while _disks and now-_disks[0][0]>STALE: _disks.popleft()
    old = next((x for x in reversed(_disks) if now-x[0]>=WINDOW),_disks[0] if _disks else None)
    if new is None: return None,None
    _disks.append((now,new))
    return speeds(old[1],new,now-old[0]) if old else (None,None)
Count = Annotated[int,Field(ge=0,lt=2**64)]
Card = Annotated[str,Field(min_length=1,max_length=32,pattern=r'^[A-Za-z0-9_.:@-]+$')]
class Network(Strict):
    """What the computer's network cards have received and sent since it started, and how long ago that was."""
    uptime_s:float = Field(ge=0,le=10**10)
    cards:dict[Card,tuple[Count,Count]] = Field(max_length=16)

def network(now):
    """What the computer receives and sends, in bytes a second. Unknown once the program has been quiet for a while."""
    said = _speed
    return said[1] if said and now-said[0]<=STALE else (None,None)
@router.post("/network")
def counted(req:Network,authorization:str|None=Header(None)):
    """Taken from the computer Atlas runs on only, told by when it started. Nothing is written, so it holds during a stop too
    and no open page is told."""
    global _net,_speed
    with store(False) as c: authenticate(c,authorization,"report")
    mine = booted()
    if mine is None or abs(core.now()-req.uptime_s-mine)>SAME_BOOT: fail(409,"This is not the computer Atlas runs on")
    now = time.monotonic()
    with _sending:
        old = _net if _net and now-_net[0]<=STALE else None
        seconds = req.uptime_s-old[1] if old else 0
        if old and seconds<=0: return {}       # sent again, or overtaken by a newer one
        if old and seconds<=STALE: _speed = now,speeds(old[2],req.cards,seconds)
        _net = now,req.uptime_s,req.cards
    return {}

def ticks():
    n = [int(x) for x in (ROOT/"proc/stat").read_text().splitlines()[0].split()[1:9]]
    return sum(n),n[3]+n[4]
def share(old,total,idle):
    if old is None or total<=old[0]: return None
    return round(min(100,max(0,100*(1-(idle-old[1])/(total-old[0])))),1)

def hold(before):
    """Keep one reading for the short graphs: the processor and the drives as their average since the one before,
    which is what this gives back for the next. A pause in between, as after sleep, is not averaged over."""
    now = time.monotonic()
    seen = _net if _net and now-_net[0]<=STALE else None
    here = now,attempt(ticks),attempt(counters),seen
    old = before if before and now-before[0]<2*EVERY else None
    if old:
        read,write = speeds(old[2],here[2],now-old[0]) if old[2] and here[2] else (None,None)
        processor = share(old[1],*here[1]) if here[1] else None
        # Between the program's own two readings, by its own clock, so that a late arrival does not change the speed.
        was = old[3]
        received,sent = speeds(was[2],seen[2],seen[1]-was[1]) if was and seen and seen[1]-was[1]<2*EVERY else (None,None)
        _held.append((core.now(),(processor,attempt(memory),attempt(temperature),read,write,received,sent)))
    return here
async def forever():
    before = None
    while True:
        try: before = await asyncio.to_thread(hold,before)
        except Exception: logging.exception("A reading for the short graphs failed"); before = None
        await asyncio.sleep(pause(time.time()))
def pause(now):
    """Seconds until the middle of the next step of the graphs, so that the work of reading never pushes a step out."""
    wait = EVERY-(now-EVERY/2)%EVERY
    return wait if wait>1 else wait+EVERY

def recent(name):
    """The graphs of the last minutes: a point for each step, where a step nothing was read in has no figures."""
    step,count = RANGES[name]
    last = int(core.now()//step)
    steps = {}
    for at,figures in list(_held): steps.setdefault(int(at//step),[]).append(figures)
    points = []
    for n in range(last-count+1,last+1):
        point = dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat())
        for i,key in enumerate(FIGURES):
            seen = [f[i] for f in steps.get(n,()) if f[i] is not None]
            point[key] = round(sum(seen)/len(seen),1) if seen else None
            point[key+"_max"] = max(seen,default=None)
        points.append(point)
    return dict(range=name,step=step,points=points)

def booted():
    """When the computer started, as Atlas sees it. Unknown where that cannot be read."""
    return attempt(lambda:core.now()-float((ROOT/"proc/uptime").read_text().split()[0]))

def sample():
    """One reading for all pages, taken again only when the last is a tick old."""
    global _last
    now = time.monotonic()
    if _last is None or now-_last[0]>=TICK*.8:
        read,write = drives(now)
        received,sent = network(now)
        _last = now,dict(cpu=attempt(lambda:cpu(now)),memory=attempt(memory),temp=attempt(temperature),read=read,write=write,received=received,sent=sent)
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
