"""GigCheck's shift log, weekly plan and settings, kept in Atlas. The rules are those of the older GigCheck app.

These are the owner's own records, not sample data, so only the owner's sign-in reads or writes them. Amounts are whole
cents and hundredths of a mile, so nothing is lost to rounding. apps/gigcheck/engine-cases.json holds what the older app's
own code answers, and test_gig.py compares.
"""
from datetime import date, timedelta
from typing import Annotated, ClassVar
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field, ValidationError
import core
from core import Request, Rev, Strict, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/gig")
PLATFORMS = ("Spark","DoorDash","Uber","Uber Package")
DAYS = ("Mon","Tue","Wed","Thu","Fri","Sat","Sun")
PERIODS = ("Morning","Midday","Afternoon","Evening","Overnight","Unrecorded")
SHOWN,UNDO = 100,10
VEHICLE = ("gas_cents","mpg100","upkeep_cents","wear_cents")
SETTINGS = ("hourly_cents","cost_cents","extra100","goal_cents",*VEHICLE)
FIGURES = ("day","start","platform","gross_cents","miles100","minutes")
SHIFT = ("id",*FIGURES,"rate_cents","net_cents")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS gig_settings(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, hourly_cents INTEGER NOT NULL,
        cost_cents INTEGER NOT NULL, extra100 INTEGER NOT NULL, goal_cents INTEGER NOT NULL, gas_cents INTEGER, mpg100 INTEGER, upkeep_cents INTEGER, wear_cents INTEGER)""")
    # The same example figures the older app starts with.
    c.execute("INSERT OR IGNORE INTO gig_settings VALUES(1,1,2000,25,0,50000,NULL,NULL,NULL,NULL)")
    c.execute("""CREATE TABLE IF NOT EXISTS gig_shifts(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, day TEXT NOT NULL, start TEXT,
        platform TEXT NOT NULL, gross_cents INTEGER NOT NULL, miles100 INTEGER NOT NULL, minutes INTEGER NOT NULL, rate_cents INTEGER NOT NULL,
        net_cents INTEGER NOT NULL, saved REAL, removed INTEGER NOT NULL DEFAULT 0)""")

def real_day(text):
    if date.fromisoformat(text).isoformat()!=text: raise ValueError("Write the day as YYYY-MM-DD")
    return text
def known(platform):
    if platform not in PLATFORMS: raise ValueError("Choose one of "+", ".join(PLATFORMS))
    return platform
Day = Annotated[str,Field(pattern=r'^\d{4}-\d\d-\d\d$'),AfterValidator(real_day)]
Whole = Annotated[int,Field(strict=True)]
ShiftId = Annotated[str,Field(pattern=r'^[A-Za-z0-9_-]{1,64}$')]

class Vehicle(Strict):
    gas_cents:Whole=Field(ge=0,le=2500)       # a gallon
    mpg100:Whole=Field(ge=100,le=20000)
    upkeep_cents:Whole=Field(ge=0,le=200)     # a mile
    wear_cents:Whole=Field(ge=0,le=200)
class Costs(Strict):
    hourly_cents:Whole=Field(ge=100,le=50000)
    extra100:Whole=Field(ge=0,le=20000)
    goal_cents:Whole=Field(ge=100,le=5000000)
    cost_cents:Whole|None=Field(default=None,ge=0,le=500)   # worked out when the vehicle is given
    vehicle:Vehicle|None=None
class NewSettings(Rev,Costs): pass
class Figures(Strict):
    day:Day
    start:str|None=Field(default=None,pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    platform:Annotated[str,AfterValidator(known)]
    gross_cents:Whole=Field(ge=0,le=1000000)
    miles100:Whole=Field(ge=0,le=200000)
    minutes:Whole=Field(ge=1,le=1440)
class NewShift(Request,Figures): id:ShiftId
class Old(Figures):
    """A shift from the older app, with the cost rate and result it was saved with."""
    id:ShiftId
    rate_cents:Whole=Field(ge=0,le=500)
    net_cents:Whole
class Records(Strict):
    shifts:list[Old]=Field(max_length=20000)
    settings:Costs|None=None
class Import(Request):
    records:str=Field(max_length=8_000_000)   # a Records object as JSON. The request log keeps its digest only
    replace_settings:bool=False
    digested:ClassVar=("records",)
class Removed(Request): removed:bool
class Spark(Strict):
    """One bonus for a number of trips, and how likely it is with and without this one, in hundredths of a percent."""
    bonus_cents:Whole=Field(ge=1,le=500000)
    completed:Whole=Field(ge=0,le=499)
    required:Whole=Field(ge=1,le=500)
    take100:Whole=Field(ge=0,le=10000)
    skip100:Whole=Field(ge=0,le=10000)
class Offer(Strict):
    pay_cents:Whole=Field(ge=1,le=50000)
    miles100:Whole=Field(ge=1,le=50000)
    back100:Whole|None=Field(default=None,ge=0,le=50000)   # instead of the saved miles back
    minutes:Whole|None=Field(default=None,ge=1,le=1440)
    tolls_cents:Whole=Field(default=0,ge=0,le=50000)
    spark:Spark|None=None
    request_id:str|None=None   # the page sends one with every body. An answer that is not kept needs none

def half_up(n,d):
    """n/d to the nearest whole number, a half upward, as the older app rounds."""
    return (2*n+d)//(2*d)
def vehicle_rate(v): return half_up(v["gas_cents"]*100,v["mpg100"])+v["upkeep_cents"]+v["wear_cents"]
def left(gross_cents,miles100,rate_cents): return gross_cents-half_up(miles100*rate_cents,100)
def budget(cents,hourly_cents): return max(0,cents*60//hourly_cents)

def offer(o,s):
    miles = o["miles100"]+(s["extra100"] if o.get("back100") is None else o["back100"])
    net,minutes = left(o["pay_cents"],miles,s["cost_cents"])-o.get("tolls_cents",0),o["minutes"]
    costs = o["pay_cents"]-net
    out = dict(miles100=miles,cost_cents=costs,net_cents=net,budget=budget(net,s["hourly_cents"]),
        hourly_cents=half_up(net*60,minutes) if minutes else None,meets=net*60>=minutes*s["hourly_cents"] if minutes else None,
        minimum_cents=costs-(-minutes*s["hourly_cents"]//60) if minutes else None)   # the least pay that would meet it
    if b := o.get("spark"):
        # Exact. The older app multiplies fractions the computer cannot hold, so near half a cent it can be one cent off.
        change = half_up(b["bonus_cents"]*(b["take100"]-b["skip100"]),10000)
        out["scenario"] = dict(remaining=b["required"]-b["completed"],change_cents=change,budget=budget(net+change,s["hourly_cents"]),
            hourly_cents=half_up((net+change)*60,minutes) if minutes else None)
    return out

def period(start):
    if start is None: return 5
    hour = int(start[:2])
    return 4 if hour<5 else 0 if hour<11 else 1 if hour<14 else 2 if hour<17 else 3 if hour<22 else 4
def insights(rows,today):
    """The week from Monday to today, and every shift up to today by weekday, time of day and platform."""
    now = date.fromisoformat(today)
    monday = (now-timedelta(days=now.weekday())).isoformat() if now>date(1,1,7) else today
    empty = lambda:dict(cents=0,minutes=0,count=0)
    week,days,periods,platforms = empty(),[empty() for _ in DAYS],[empty() for _ in PERIODS],[empty() for _ in PLATFORMS]
    for r in rows:
        if r["day"]>today: continue
        for group in (*([week] if r["day"]>=monday else []),days[date.fromisoformat(r["day"]).weekday()],periods[period(r["start"])],platforms[PLATFORMS.index(r["platform"])]):
            group["cents"] += r["net_cents"]; group["minutes"] += r["minutes"]; group["count"] += 1
    named = lambda labels,groups:[dict(label=l,**g) for l,g in zip(labels,groups) if g["count"]]
    return dict(today=today,start=monday,week=week,days=named(DAYS,days),periods=named(PERIODS,periods),by_platform=named(PLATFORMS,platforms))

def settings(c):
    revision,*values = c.execute(f"SELECT revision,{','.join(SETTINGS)} FROM gig_settings").fetchone()
    s = dict(zip(SETTINGS,values))
    vehicle = {k:s.pop(k) for k in VEHICLE}
    return dict(revision=revision,**s,vehicle=vehicle if vehicle["mpg100"] is not None else None)
def shifts(c,removed=False):
    """In the order they were saved."""
    return [dict(zip(SHIFT,row)) for row in c.execute(f"SELECT {','.join(SHIFT)} FROM gig_shifts WHERE removed=? ORDER BY seq",(removed,))]
def costed(req):
    """The settings as they are kept. With a vehicle its rate is worked out, and a rate given beside it has to agree."""
    s,v = req.model_dump(include={"hourly_cents","cost_cents","extra100","goal_cents"}),req.vehicle and req.vehicle.model_dump()
    if v:
        rate = vehicle_rate(v)
        if s["cost_cents"] not in (None,rate): fail(422,"The cost per mile does not match the vehicle")
        if rate>500: fail(422,"The vehicle comes to more than $5.00 a mile. Check its figures")
        s["cost_cents"] = rate
    if s["cost_cents"] is None: fail(422,"Give a cost per mile or a vehicle")
    return dict(s,vehicle=v)
def keep(c,s):
    v = s["vehicle"] or dict.fromkeys(VEHICLE)
    row = {**s,**v}
    c.execute(f"UPDATE gig_settings SET revision=revision+1,{','.join(k+'=?' for k in SETTINGS)}",[row[k] for k in SETTINGS])
def add(c,row,saved):
    c.execute(f"INSERT INTO gig_shifts({','.join(SHIFT)},saved) VALUES({','.join('?'*len(SHIFT))},?)",(*[row[k] for k in SHIFT],saved))
def find(c,id):
    row = c.execute(f"SELECT {','.join(SHIFT)},removed FROM gig_shifts WHERE id=?",(id,)).fetchone()
    return row and dict(zip((*SHIFT,"removed"),row))

@router.get("")
def view(today:Day,authorization:str|None=Header(None)):
    """today is the day where the owner is, which only the device in their hand knows."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        rows,gone = shifts(c),shifts(c,True)
        return dict(simulated=False,settings=settings(c),platforms=PLATFORMS,count=len(rows),shifts=rows[:-SHOWN-1:-1],removed=gone[:-UNDO-1:-1],removed_count=len(gone),**insights(rows,today))
@router.get("/shifts")
def every(authorization:str|None=Header(None)):
    """All of them in the order they were saved, for a copy or a comparison."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(shifts=shifts(c),removed=shifts(c,True),settings=settings(c))
@router.post("/offer")
def check_offer(req:Offer,authorization:str|None=Header(None)):
    """Worked out with the saved settings and kept nowhere."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if req.spark and req.spark.completed>=req.spark.required: fail(422,"The trips done must be fewer than the trips needed")
        return offer(req.model_dump(),settings(c))

# What a change returns is written to the audit list, so it never holds an amount.
@router.post("/settings")
def change(req:NewSettings,authorization:str|None=Header(None)):
    def op(c,actor):
        if settings(c)["revision"]!=req.revision: fail(409,"The settings changed. Refresh first")
        keep(c,costed(req))
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","gig:settings",req,op)
@router.post("/shifts")
def save(req:NewShift,authorization:str|None=Header(None)):
    def op(c,actor):
        row = req.model_dump(include={"id",*FIGURES})
        if old := find(c,req.id):
            if any(old[k]!=row[k] for k in FIGURES): fail(409,"This shift is already saved with other figures")
            if old["removed"]: fail(409,"This shift was removed. Put it back instead of saving it again")
            return dict(id=req.id,added=False)
        rate = settings(c)["cost_cents"]
        add(c,dict(row,rate_cents=rate,net_cents=left(req.gross_cents,req.miles100,rate)),core.now())
        return dict(id=req.id,added=True)
    return mutate(authorization,"owner","gig:shift",req,op)
@router.post("/shifts/{id}/removed")
def remove(id:ShiftId,req:Removed,authorization:str|None=Header(None)):
    def op(c,actor):
        if not find(c,id): fail(404,"No such shift")
        c.execute("UPDATE gig_shifts SET removed=? WHERE id=?",(req.removed,id))
        return dict(id=id,removed=req.removed)
    return mutate(authorization,"owner",f"gig:shift:{id}",req,op)
@router.post("/import")
def take(req:Import,authorization:str|None=Header(None)):
    """Shifts and settings from the older app, all of them or none. A second run adds nothing."""
    def op(c,actor):
        try: given = Records.model_validate_json(req.records)
        except ValidationError as error:
            first = error.errors()[0]; where = first["loc"]
            fail(422,(f"Shift {where[1]+1}" if where[:1]==("shifts",) and len(where)>1 else "The file")+f" cannot be read: {'.'.join(str(p) for p in where[2:] or where)}. Nothing was imported")
        added = 0
        for n,old in enumerate(given.shifts,1):
            row = old.model_dump()
            if row["net_cents"]!=left(row["gross_cents"],row["miles100"],row["rate_cents"]): fail(422,f"Shift {n} ({old.id}) does not add up. Nothing was imported")
            here = find(c,old.id)
            if here and any(here[k]!=row[k] for k in SHIFT): fail(409,f"Shift {n} ({old.id}) is already in Atlas with other figures. Nothing was imported")
            if not here: add(c,row,None); added += 1
        place = {id:n for n,(id,) in enumerate(c.execute("SELECT id FROM gig_shifts ORDER BY seq"))}
        order = [place[old.id] for old in given.shifts]
        if order!=sorted(order): fail(409,"Atlas already holds some of these shifts in another order. Nothing was imported")
        now,result = settings(c),"none"
        if given.settings:
            new = costed(given.settings)
            if new=={k:v for k,v in now.items() if k!="revision"}: result = "same"
            elif now["revision"]==1 or req.replace_settings: keep(c,new); result = "imported"
            else: result = "kept"
        return dict(added=added,already=len(given.shifts)-added,settings=result)
    return mutate(authorization,"owner","gig:import",req,op)
