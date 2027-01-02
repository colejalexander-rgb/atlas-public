"""Allowance readings that a program sends instead of the owner typing them in. FUEL-03.

Off until the owner names one limited sign-in for a provider. That sign-in can then add readings of that provider's
allowance and nothing else. install/allowance_reader.py takes them. Atlas itself never asks a provider.
"""
import hashlib
from datetime import datetime, timezone
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, Rev, acting, authenticate, fail, mutate, store, stringify
from pauses import Name

router = APIRouter(prefix="/v1/allowance")
SLACK = 60            # seconds a reader's clock may be ahead
OLDEST = 3600         # the gauge believes no older reading either (fuel.MAX_AGE)
APART = 60            # seconds between two readings, so that a broken reader cannot fill the database
WEEK = 8*86400        # a reset further away than this is no weekly one. A day of room for clocks and zones
SHORT = 6*3600        # the same for the five-hour limit

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS allowance_readers(provider TEXT PRIMARY KEY, revision INTEGER NOT NULL, reader TEXT,
        request_id TEXT, payload TEXT, sent REAL)""")
    for name in Name.__args__: c.execute("INSERT OR IGNORE INTO allowance_readers(provider,revision) VALUES(?,1)",(name,))

class Choice(Rev):
    reader:str|None=Field(default=None,max_length=64)       # None switches automatic readings off
class Reading(Request):
    observed_at:core.When
    left_pct:float=Field(ge=0,le=100)
    resets_at:core.When
    short_left_pct:float|None=Field(default=None,ge=0,le=100)
    short_resets_at:core.When|None=None

def show(c,name):
    revision,reader,sent = c.execute("SELECT revision,reader,sent FROM allowance_readers WHERE provider=?",(name,)).fetchone()
    signed_in = bool(reader and c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=0",(reader,)).fetchone())
    return dict(provider=name,revision=revision,reader=reader,signed_in=signed_in,last_sent=None if sent is None else datetime.fromtimestamp(sent,timezone.utc).isoformat())

@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return dict(readers=[show(c,n) for n in Name.__args__])

@router.post("/{name}")
def choose(name:Name,req:Choice,authorization:str|None=Header(None)):
    def op(c,actor):
        if show(c,name)["revision"]!=req.revision: fail(409,"The reader changed. Refresh first")
        if req.reader is not None:
            row = c.execute("SELECT scope FROM identities WHERE name=? AND revoked=0",(req.reader,)).fetchone()
            if not row: fail(404,"There is no such sign-in")
            if row[0]!="report": fail(409,"Name a sign-in that can only send readings")
        # Another reader has not been heard yet, so the last one's time is not its own (MON-02).
        c.execute("UPDATE allowance_readers SET revision=revision+1,sent=CASE WHEN reader IS ? THEN sent END,reader=? WHERE provider=?",(req.reader,req.reader,name))
        return show(c,name)
    return mutate(authorization,"owner",f"allowance:{name}",req,op)

@router.post("/{name}/report")
def report(name:Name,req:Reading,authorization:str|None=Header(None)):
    at,reset = req.observed_at.timestamp(),req.resets_at.timestamp()
    # Like other readings it is not written into the history, which would soon hold little else.
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        reader,request,payload,sent = c.execute("SELECT reader,request_id,payload,sent FROM allowance_readers WHERE provider=?",(name,)).fetchone()
        if reader is None or actor!=reader: fail(403,"The owner has not named this sign-in for these readings")
        given = hashlib.sha256(stringify(dict(actor=actor,input=req.model_dump(mode="json"))).encode()).hexdigest()
        if request==req.request_id:
            if payload!=given: fail(409,"Request ID reused with different input")
            return dict(provider=name,accepted=True)
        now = core.now()
        if at>now+SLACK: fail(422,"A reading cannot be from the future")
        if at<now-OLDEST: fail(422,"This reading is more than an hour old")
        if not now<reset<=now+WEEK: fail(422,"That is no reset of a weekly allowance")
        if (req.short_left_pct is None)!=(req.short_resets_at is None): fail(422,"The five-hour limit needs both what is left and when it resets")
        short = req.short_resets_at and req.short_resets_at.timestamp()
        if short is not None and not now<short<=now+SHORT: fail(422,"That is no reset of the five-hour limit")
        seen = min(at,now)      # a clock a few seconds ahead must not hide the next reading
        if sent is not None and seen<sent+APART: fail(409,"A reading from about that time or later is already stored")
        c.execute("INSERT INTO cost_readings(provider,observed,allowance_left_pct,resets_at,short_left_pct,short_resets_at) VALUES(?,?,?,?,?,?)",
            (name,seen,req.left_pct,reset,req.short_left_pct,short))
        c.execute("UPDATE allowance_readers SET request_id=?,payload=?,sent=? WHERE provider=?",(req.request_id,given,seen,name))
        return dict(provider=name,accepted=True)
