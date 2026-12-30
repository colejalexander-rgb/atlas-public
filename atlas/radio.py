"""The private scanner page (roadmap R3 and R4): receiver health and a timeline of decoded public alerts.

Only decoded header text is accepted, never audio, so nothing is recorded. A quiet or unheard
receiver says nothing about whether an alert was issued.
"""
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import core
from settings import setting
from core import Request, acting, add_columns, authenticate, fail, mutate, store
from insights import module

router = APIRouter(prefix="/v1/radio")
MAX_AGE = 5*60
KEEP = 30*86400
SHOWN,MOST,RECEIVERS = 20,200,5
EACH = MOST//RECEIVERS
parse = module("sdr").parse

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS receivers(name TEXT PRIMARY KEY, actor TEXT NOT NULL, at REAL NOT NULL, ok INTEGER NOT NULL, simulated INTEGER NOT NULL)")
    # One row for each receiver that heard an alert, so what one heard never depends on another.
    old = {r[1]:r[5] for r in c.execute("PRAGMA table_info(radio_events)")}
    before = bool(old) and not old["receiver"]   # an alert used to belong only to the receiver that heard it first
    if before: c.execute("ALTER TABLE radio_events RENAME TO radio_events_before")
    c.execute("""CREATE TABLE IF NOT EXISTS radio_events(header TEXT NOT NULL, receiver TEXT NOT NULL, first REAL NOT NULL, last REAL NOT NULL,
        times INTEGER NOT NULL, simulated INTEGER NOT NULL, PRIMARY KEY(header,receiver))""")
    if before:
        c.execute("INSERT INTO radio_events SELECT header,receiver,first,last,times,simulated FROM radio_events_before")
        c.execute("DROP TABLE radio_events_before")
    add_columns(c,"receivers",request_id="TEXT")

class Report(Request):
    receiver:str=Field(min_length=1,max_length=32,pattern=r'^[A-Za-z0-9_.-]+$')
    simulated:bool=True
    decoder:Literal["ok","failed"]
    headers:list[Annotated[str,Field(max_length=268)]]=Field(default=[],max_length=10)

def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def when(issued,heard):
    """A header names a day of the year but no year, so take the one closest to when it was heard."""
    at = datetime.fromtimestamp(heard,timezone.utc)
    options = [datetime(at.year+k,1,1,tzinfo=timezone.utc)+timedelta(days=int(issued[:3])-1,hours=int(issued[3:5]),minutes=int(issued[5:])) for k in (-1,0,1)]
    return min(options,key=lambda t:abs(t.timestamp()-heard))

def view(c):
    now = core.now()
    receivers = [dict(name=n,simulated=bool(s),heard_at=iso(at),state="stale" if now-at>MAX_AGE else "healthy" if ok else "error")
                 for n,at,ok,s in c.execute("SELECT name,at,ok,simulated FROM receivers ORDER BY name")]
    events = []
    # With a single min(), SQLite takes the plain columns from that row: the receiver that heard it first.
    for header,receiver,first,times,sim in c.execute("""SELECT header,receiver,min(first) AS heard,sum(times),simulated FROM radio_events
            WHERE last>=? GROUP BY header ORDER BY heard DESC, header LIMIT ?""",(now-KEEP,SHOWN)):
        e = parse(header)
        ends = when(e["issued"],first)+timedelta(minutes=e["minutes"])
        events.append(dict(event=e["event"],originator=e["originator"],areas=e["areas"],source=e["sender"],receiver=receiver,heard_at=iso(first),
                           times=times,ends_at=ends.isoformat(),active=now<ends.timestamp(),simulated=bool(sim)))
    return dict(recording=False,receivers=receivers,events=events)

@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    for h in req.headers:
        try: parse(h)
        except ValueError as e: fail(422,str(e))
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        if not req.simulated and setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
        old = c.execute("SELECT actor,request_id FROM receivers WHERE name=?",(req.receiver,)).fetchone()
        if old:
            if old[0]!=actor and not c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=1",(old[0],)).fetchone(): fail(403,"Another reporter owns this receiver")
        elif c.execute("SELECT count(*) FROM receivers").fetchone()[0]>=RECEIVERS: fail(409,"Too many receivers")
        # A retry of the same report must not count the alert as heard again.
        said = hashlib.sha256(req.model_dump_json().encode()).hexdigest()
        if old and old[0]==actor and (old[1] or "").split(" ")[0]==req.request_id:
            if old[1]!=req.request_id+" "+said: fail(409,"Request ID reused with different input")
            return dict(accepted=True)
        now = core.now()
        c.execute("INSERT OR REPLACE INTO receivers(name,actor,at,ok,simulated,request_id) VALUES(?,?,?,?,?,?)",(req.receiver,actor,now,req.decoder=="ok",req.simulated,req.request_id+" "+said))
        for h in set(req.headers):
            c.execute("""INSERT INTO radio_events VALUES(?,?,?,?,1,?) ON CONFLICT(header,receiver) DO UPDATE SET last=excluded.last,times=times+1""",
                      (h,req.receiver,now,now,req.simulated))
        c.execute("DELETE FROM radio_events WHERE last<?",(now-KEEP,))
        c.execute("DELETE FROM radio_events WHERE receiver=? AND header IN (SELECT header FROM radio_events WHERE receiver=? ORDER BY last DESC LIMIT -1 OFFSET ?)",(req.receiver,req.receiver,EACH))
        return dict(accepted=True)

class Forget(Request):
    receiver:str=Field(max_length=32)
@router.post("/forget")
def forget(req:Forget,authorization:str|None=Header(None)):
    def op(c,actor):
        # After a restore no receiver is listed, but the alerts it heard are still kept.
        gone = [c.execute(f"DELETE FROM {t} WHERE {k}=?",(req.receiver,)).rowcount for t,k in (("receivers","name"),("radio_events","receiver"))]
        if not any(gone): fail(404,"Unknown receiver")
        return dict(forgotten=req.receiver)
    return mutate(authorization,"owner","radio-forget",req,op)

@router.post("/clear")
def clear(req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        removed = c.execute("SELECT count(DISTINCT header) FROM radio_events").fetchone()[0]
        c.execute("DELETE FROM radio_events")
        return dict(removed=removed)
    return mutate(authorization,"owner","radio-clear",req,op)

@router.get("")
def radio(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return view(c)
