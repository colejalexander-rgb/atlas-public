"""The owner's Burble settings and list of drop zones, and the weather for them. apps/burble/weather.js does the scoring.

These show where the owner jumps and lives, so only the owner's sign-in reads or changes them. What a change returns is
written to the audit list, and a refusal is shown and logged, so neither holds more than a count or the name of a field.
Both are kept in the older app's own shape, which is what board() in apps/burble/weather.js takes.
"""
import json, re
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, ClassVar
from fastapi import APIRouter, Header, Response
from pydantic import BeforeValidator, Field, TypeAdapter, ValidationError
import burble_loads
import burble_weather as weather
import core
from core import Request, Rev, Strict, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/burble")
NOTHING = "Nothing was changed"

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS burble_settings(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, data TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS burble_places(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, data TEXT NOT NULL)")
    c.execute("INSERT OR IGNORE INTO burble_settings VALUES(1,1,?)",(json.dumps(Settings().model_dump()),))
    c.execute("INSERT OR IGNORE INTO burble_places VALUES(1,1,'[]')")

def number(low,high): return Annotated[float,Field(strict=True,ge=low,le=high,allow_inf_nan=False)]
Lat,Lon = number(-90,90),number(-180,180)
Id = Annotated[int,Field(strict=True,ge=1,le=2**53-1)]
Name = Annotated[str,Field(min_length=1,max_length=150)]
def id_text(key):
    # A key like 007 would be another drop zone in the page than here.
    if not isinstance(key,str) or not re.fullmatch(r"[1-9][0-9]{0,15}",key) or int(key)>2**53-1: raise ValueError("Not a drop zone number")
    return key

class Wishes(Strict):
    """What the owner likes to jump in, inside the older app's limits. The defaults are its general ones."""
    minimumCeilingFt:number(3000,14000)=8000
    maximumWindKt:number(8,27)=18
    maximumPrecipChance:number(5,95)=30
    minimumVisibilitySm:number(4,10)=5
class Board(Strict):
    dzId:Id
    name:Name
class Position(Strict):
    lat:Lat
    lon:Lon
    label:Annotated[str,Field(max_length=500)]|None=None
    icaoId:Annotated[str,Field(max_length=100)]|None=None
class Settings(Strict):
    homeLat:Lat|None=None      # no default: a made-up home would rank the wrong places
    homeLon:Lon|None=None
    maxDistanceMi:number(25,1000)=250
    preferences:Wishes=Wishes()
    boards:list[Board]=Field(default=[],max_length=500)
    columns:Annotated[int,Field(strict=True,ge=1,le=3)]|None=None      # as many as fit, until it is set
    hiddenDzIds:list[Id]=Field(default=[],max_length=1000)
    dzOverrides:dict[Annotated[str,BeforeValidator(id_text)],Position]=Field(default={},max_length=200)
class Place(Strict):
    name:Name
    dzId:Id
    lat:Lat|None=None
    lon:Lon|None=None
    state:Annotated[str,Field(max_length=80)]|None=None
    geoConfidence:Annotated[str,Field(pattern=r'^[a-z]{1,20}$')]|None=None
PLACES = TypeAdapter(Annotated[list[Place],Field(max_length=400)])      # each refresh asks about all of them

# Sent as one JSON text, so that the request record keeps its digest and not the settings.
class Change(Rev):
    settings:str=Field(max_length=300_000)
    digested:ClassVar=("settings",)
class Import(Request):
    settings:str=Field(max_length=300_000)
    places:str=Field(max_length=1_000_000)
    replace:bool=False
    digested:ClassVar=("settings","places")

LIMITS = dict(ge="at least",le="at most",min_length="at least this long:",max_length="at most this long:")
def field(error):
    """Where the first problem is and the limit it broke, without a value or a drop zone number."""
    known = {*Settings.model_fields,*Wishes.model_fields,*Position.model_fields,*Place.model_fields}
    first = error.errors()[0]
    parts = [f"entry {p+1}" if isinstance(p,int) else p if p in known else "entry" for p in first["loc"]]
    limits = [f"{words} {int(first['ctx'][k]):,}" for k,words in LIMITS.items() if k in first.get("ctx",{})]
    return (", ".join(dict.fromkeys(parts)) or "the file")+(f" has to be {limits[0]}" if limits else "")
def once(ids,what):
    if len(set(ids))!=len(ids): fail(422,f"The {what} name one drop zone twice. {NOTHING}")
def read_settings(text):
    try: s = Settings.model_validate_json(text)
    except ValidationError as error: fail(422,f"The settings cannot be read: {field(error)}. {NOTHING}")
    if (s.homeLat is None)!=(s.homeLon is None): fail(422,f"The home position needs both numbers. {NOTHING}")
    if 0 in (s.homeLat,s.homeLon): fail(422,f"One number of the home position is 0, which is what an empty box was saved as. Enter both. If it really is 0, enter 0.0001. {NOTHING}")
    once([b.dzId for b in s.boards],"boards"); once(s.hiddenDzIds,"hidden drop zones")
    return s.model_dump()
def read_places(text):
    try: places = PLACES.validate_json(text)
    except ValidationError as error: fail(422,f"The drop zones cannot be read: {field(error)}. {NOTHING}")
    once([p.dzId for p in places],"list")
    for n,p in enumerate(places,1):
        if (p.lat is None)!=(p.lon is None): fail(422,f"Drop zone {n} has half a position. {NOTHING}")
    return [p.model_dump(exclude_none=True) for p in places]

def held(c,table):
    revision,data = c.execute(f"SELECT revision,data FROM {table}").fetchone()
    return revision,json.loads(data)
def keep(c,table,data): c.execute(f"UPDATE {table} SET revision=revision+1,data=?",(json.dumps(data),))

@router.get("")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        (revision,settings),(listed,places) = held(c,"burble_settings"),held(c,"burble_places")
    return dict(simulated=False,revision=revision,settings=settings,places_revision=listed,places=places,fetching=weather.allowed(),load_boards=burble_loads.on())
@router.post("/settings")
def change(req:Change,authorization:str|None=Header(None)):
    def op(c,actor):
        new = read_settings(req.settings)
        if held(c,"burble_settings")[0]!=req.revision: fail(409,"The settings changed. Refresh first")
        keep(c,"burble_settings",new)
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","burble:settings",req,op)
@router.post("/import")
def take(req:Import,authorization:str|None=Header(None)):
    """The older app's settings and list, both or neither. A second run changes nothing."""
    def op(c,actor):
        out = {}
        for table,new in (("burble_settings",read_settings(req.settings)),("burble_places",read_places(req.places))):
            revision,now = held(c,table)
            if now==new: how = "same"
            elif revision==1 or req.replace: keep(c,table,new); how = "imported"
            else: how = "kept"
            out[table.removeprefix("burble_")] = how
        return out
    return mutate(authorization,"owner","burble:import",req,op)
@router.get("/weather")
def fetch(day:date,authorization:str|None=Header(None)):
    """What board() takes: its request, the answers and the time. Nothing leaves Atlas unless fetching is switched on."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        settings,places = held(c,"burble_settings")[1],held(c,"burble_places")[1]
    if settings["homeLat"] is None: fail(422,"Set the home position first")
    today = datetime.fromtimestamp(core.now(),timezone.utc).date()
    if not today-timedelta(days=1)<=day<=today+timedelta(days=10): fail(422,"Choose a day from today to ten days ahead")
    # The database is free again while the services answer.
    request = dict(day=day.isoformat(),catalog=places,boardDzIds=[b["dzId"] for b in settings["boards"]],
        **{k:settings[k] for k in ("homeLat","homeLon","maxDistanceMi","preferences","dzOverrides")})
    if (found := weather.gather(request)) is None: fail(503,"The weather is already being fetched. Try again in half a minute")
    told,got = found
    return Response(json.dumps(dict(simulated=False,request=request,**told))[:-1]+f',"got":{got}}}',media_type="application/json")
