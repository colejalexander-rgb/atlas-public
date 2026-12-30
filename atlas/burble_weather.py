"""Ask two public weather services about the drop zones. Off unless ATLAS_BURBLE_WEATHER=on.

Nothing else in Atlas sends a request outside. The hosts are fixed here, and no address comes from a caller or an
answer. Each refresh asks for the whole list and for the stations of the whole world, so what is sent does not depend
on where the owner lives, which boards are kept or how far the owner drives. Problems are named in plain words and
never with the address asked, because that holds positions.
"""
import asyncio, csv, io, json, logging, math, os, re, zlib
from datetime import datetime
from threading import BoundedSemaphore, Lock
import httpx
import core

HOSTS = {"Open-Meteo":"https://api.open-meteo.com","Aviation Weather Center":"https://aviationweather.gov"}
FORECAST,STATIONS = HOSTS
CLIENT = "weather-reader/1.0"
FRESH,AGAIN = 20*60,60            # seconds an answer is kept, as in the older app, and a failure
EACH,WHOLE = 15,30                # seconds for one request, and for all of them
LARGEST,UNPACKED = 2_000_000,8_000_000      # bytes of an answer. The largest seen were 0.7 and 1.0 million
MOST_HELD = 12_000_000            # bytes in memory
AT_ONCE,TOGETHER = 3,50           # requests, and places in one
FEWEST,SHARE = 4000,.85           # stations, and how many of the last good file. A shorter file is not whole. It had 5,112
DAILY,PAUSE = 9000,3600           # places a day, below the free limit of 10,000, and seconds without asking after a 429
DONE = "daily limit reached"
HOURLY = ("cloud_cover_low","cloud_cover_mid","cloud_cover_high","precipitation_probability","precipitation","wind_speed_10m","wind_gusts_10m","visibility")
COLUMNS = ("raw_text","station_id","observation_time","latitude","longitude","vert_vis_ft")
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)      # at INFO they write each address, with its positions

_kept,_lock,_turns = {},Lock(),BoundedSemaphore(2)      # one fetches and one waits
_pause,_used,_good = {},{},{}     # {service: until}, {day: places asked}, {"count", "at"} of the last good station file
_built,_building = {},Lock()      # the last answer for the page, ready to send

class Trouble(Exception):
    """A service did not give a usable answer. The text is shown to the owner."""

# Not settings.setting(): an older name must not switch this on.
def allowed(): return os.environ.get("ATLAS_BURBLE_WEATHER")=="on"

# ─── One request ─────────────────────────────────────────────────────────────
async def ask(service,path,params,turn,until):
    """The answer as bytes, or Trouble. The clock is outside the request, so it covers the name lookup and a slow sender."""
    data = bytearray()
    headers = {"User-Agent":CLIENT,"Accept":"*/*","Accept-Encoding":"identity"}
    try:
        async with asyncio.timeout_at(until),turn,asyncio.timeout(EACH):
            # A client of its own for each request, so no cookie is ever sent back.
            async with httpx.AsyncClient(headers=headers,follow_redirects=False,trust_env=False,timeout=None) as http,http.stream("GET",HOSTS[service]+path,params=params) as r:
                if r.is_redirect: raise Trouble("sent us to another address")
                if r.status_code==429: _pause[service] = core.now()+PAUSE; raise Trouble(DONE)
                if r.status_code!=200: raise Trouble(f"refused with status {r.status_code}")
                if r.headers.get("content-encoding","identity")!="identity": raise Trouble("answer not readable")   # a small packed answer can unpack to a huge one
                async for part in r.aiter_raw():
                    data += part
                    if len(data)>LARGEST: raise Trouble("answer too large")
    except TimeoutError: raise Trouble("no answer in time") from None
    except (httpx.HTTPError,OSError): raise Trouble("could not be reached") from None
    return bytes(data)

# ─── Reading the answers ─────────────────────────────────────────────────────
def pick(source,keys): return {k:source[k] for k in keys if k in source}
def forecasts(data,places):
    """One forecast for each place, None where one cannot be read."""
    answers = json.loads(data)
    if len(places)==1 and isinstance(answers,dict): answers = [answers]
    if not isinstance(answers,list) or len(answers)!=len(places): raise ValueError
    def one(a):
        if not isinstance(a,dict) or not isinstance(a.get("hourly"),dict) or not isinstance(a["hourly"].get("time"),list): return None
        return dict(pick(a,("latitude","longitude","utc_offset_seconds","hourly_units")),hourly=pick(a["hourly"],("time",*HOURLY)))
    out = [one(a) for a in answers]
    if not any(out): raise ValueError
    return out
def finite(text,most):
    n = float(text)
    if not abs(n)<=most: raise ValueError
    return n
def sky(row,layers):
    """The cloud layers, or None when they cannot be known. With none, only the report's own word for a clear sky counts. A sensor that is out leaves none either."""
    try: found = [dict(cover=row[c],base=finite(row[b],1e6) if row[b] else None) for c,b in layers if row[c] or row[b]]
    except ValueError: return None
    if found: return found
    text = re.split(r"\b(?:RMK|TEMPO|BECMG|NOSIG)\b",row[0])[0]
    word = re.search(r"\b(CLR|SKC|NSC|NCD|CAVOK)\b",text)
    return [dict(cover=word[1],base=None)] if word and not re.search(r"(?:FEW|SCT|BKN|OVC|OVX|VV)[\d/]",text) else None
def stations(data,_):
    unpack = zlib.decompressobj(31)
    text = unpack.decompress(data,UNPACKED)
    if not unpack.eof: raise ValueError      # cut short, or too large
    rows = [r for r in csv.reader(io.StringIO(text.decode())) if r]
    head,rows = rows[0],rows[1:]
    layers = list(zip(*([n for n,h in enumerate(head) if h==name] for name in ("sky_cover","cloud_base_ft_agl"))))
    if head[0]!="raw_text" or any(head.count(c)!=1 for c in COLUMNS) or len(layers)!=4 or head.count("sky_cover")!=head.count("cloud_base_ft_agl"): raise ValueError
    _,named,seen,north,east,up = map(head.index,COLUMNS)
    out = []
    for r in rows:
        try:
            if len(r)!=len(head) or not r[named]: continue
            out.append(dict(icaoId=r[named],lat=finite(r[north],90),lon=finite(r[east],180),obsTime=int(datetime.fromisoformat(r[seen]).timestamp()),
                            clouds=sky(r,layers),vertVis=r[up] or None))
        except (ValueError,OverflowError): pass
    # A few lines have no position, or -99.99. More of them, or too few in all, means that stations are missing and nobody would know.
    lost,now,found = len(rows)-len(out),core.now(),len({r["icaoId"] for r in out})      # one station many times over is one
    if found<FEWEST or lost*50>len(rows): raise ValueError
    if _good and 0<=now-_good["at"]<86400 and found<_good["count"]*SHARE: raise ValueError
    _good.update(count=found,at=now)
    return dict(left_out=lost,reports=out)

# ─── What is kept ────────────────────────────────────────────────────────────
def plan(places):
    """{key: (service, path, parameters, reader)}. The key holds the places asked for."""
    asked = {("stations",):(STATIONS,"/data/cache/metars.cache.csv.gz",None,stations)} if places else {}
    for n in range(0,len(places),TOGETHER):
        some = tuple(places[n:n+TOGETHER])
        asked[some] = (FORECAST,"/v1/forecast",dict(latitude=",".join(p[0] for p in some),longitude=",".join(p[1] for p in some),hourly=",".join(HOURLY),
            wind_speed_unit="kn",precipitation_unit="mm",timezone="auto",forecast_days=10),forecasts)
    return asked
def current(entry): return 0<=core.now()-entry[1]<(AGAIN if entry[2] else FRESH)
def recent(keys): return {k:e for k in keys if (e := _kept.get(k)) and current(e)}
def keep(new):
    for k in [k for k,e in list(_kept.items()) if not current(e)]: del _kept[k]
    _kept.update(new)
    # In JSON, because the same as Python objects is many times larger.
    while sum(len(e[0] or b"") for e in _kept.values())>MOST_HELD: del _kept[min(_kept,key=lambda k:_kept[k][1])]
def spared(asked):
    """The requests that may be sent now. Counts the places in them."""
    now,day = core.now(),int(core.now()//86400)
    for old in [d for d in _used if d!=day]: del _used[old]
    places = sum(len(k) for k,v in asked.items() if v[0]==FORECAST)
    full = _used.get(day,0)+places>DAILY      # all or none, so that no drop zone is always the one left out
    out = {k:v for k,v in asked.items() if now>=_pause.get(v[0],0) and not (full and v[0]==FORECAST)}
    _used[day] = _used.get(day,0)+sum(len(k) for k,v in out.items() if v[0]==FORECAST)
    return out
def fetch(wanted):
    """{key: (answer as JSON, when, trouble)}, always within WHOLE seconds."""
    asked = spared(wanted)
    async def every():
        turn,until = asyncio.Semaphore(AT_ONCE),asyncio.get_running_loop().time()+WHOLE
        return await asyncio.gather(*(ask(service,path,params,turn,until) for service,path,params,_ in asked.values()),return_exceptions=True)
    # Not asyncio.run(), which would wait at the end for a name lookup that hangs.
    loop = asyncio.new_event_loop()
    try:
        answers = loop.run_until_complete(every())
        loop.run_until_complete(loop.shutdown_asyncgens())
    finally: loop.close()
    out = {k:(None,core.now(),DONE) for k in wanted if k not in asked}
    for (key,(*_,reader)),data in zip(asked.items(),answers):
        answer,trouble = None,None
        try:
            if isinstance(data,BaseException): raise data
            answer = json.dumps(reader(data,key),ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()      # what could not be sent on is refused here
        except Trouble as error: trouble = str(error)
        except (ValueError,TypeError,LookupError,RecursionError,zlib.error,csv.Error): trouble = "answer not readable"
        out[key] = (answer,core.now(),trouble)
    return out
def answers(places):
    """Each answer from memory if it is recent, else from the service. None when others are already waiting."""
    asked = plan(places)
    if len(held := recent(asked))==len(asked): return held
    if not _turns.acquire(blocking=False): return None
    try:
        with _lock:      # a second reader waits here and then finds the answers kept
            held = recent(asked)
            if missing := {k:v for k,v in asked.items() if k not in held}: new = fetch(missing); keep(new); held |= new
        return held
    finally: _turns.release()

# ─── Which drop zones ────────────────────────────────────────────────────────
def miles(lat1,lon1,lat2,lon2):
    a,b,c,d = map(math.radians,(lat1,lat2,lat2-lat1,lon2-lon1))
    h = min(1,math.sin(c/2)**2+math.cos(a)*math.cos(b)*math.sin(d/2)**2)
    return 3958.8*2*math.atan2(math.sqrt(h),math.sqrt(1-h))
def spots(request):
    """{number: (lat, lon, entry in the list, is corrected)} of every drop zone with a position."""
    listed = {p["dzId"]:p for p in request["catalog"]}
    own = {int(k):v for k,v in request["dzOverrides"].items()}
    found = {id:(own.get(id) or listed[id],listed.get(id,{}),id in own) for id in {**listed,**own}}
    return {id:(s["lat"],s["lon"],p,o) for id,(s,p,o) in found.items() if s.get("lat") is not None and s.get("lon") is not None}
def candidates(request):
    """{number: miles} of the ones the page shows, as the older app chooses them. Only for what goes to the page, never for what is asked."""
    boards,out = set(request["boardDzIds"]),{}
    listed = {p["dzId"] for p in request["catalog"]}
    for id,(lat,lon,p,own) in spots(request).items():
        far = math.floor(miles(request["homeLat"],request["homeLon"],lat,lon)+.5)
        if id in boards or (id in listed and far<=request["maxDistanceMi"] and (own or p.get("geoConfidence")!="low")): out[id] = far
    return out
def short(n):
    """Two decimals, about a kilometre. The forecast's own squares are larger."""
    text = f"{n:.2f}"
    return "0.00" if text=="-0.00" else text

# ─── All of it ───────────────────────────────────────────────────────────────
def build(request,held):
    """(what board() needs beside the request, as JSON; stations left out)"""
    got = dict(forecasts={},grids={},metars=[],fetchedAt={},stationsMissing=[])
    everywhere,chosen,found,lost = spots(request),candidates(request),{},None
    for key,(data,at,_) in held.items():
        if key!=("stations",) and data: found |= {p:(a,at) for p,a in zip(key,json.loads(data))}
    for id in chosen:
        lat,lon,*_ = everywhere[id]
        answer,at = found.get((short(lat),short(lon)),(None,0))
        if held: got["forecasts"][id] = answer
        if answer: got["fetchedAt"][id] = int(at*1000)
    reports = held.get(("stations",),(None,))[0]
    if reports is None: got["stationsMissing"] = list(chosen)
    else:
        file = json.loads(reports); lost = file["left_out"]
        # board() looks 65 km around. Degrees of longitude shrink towards the poles, and start again at the date line.
        near = [(lat,lon,.7/max(.05,math.cos(math.radians(lat)))) for lat,lon,*_ in (everywhere[id] for id in chosen)]
        got["metars"] = [m for m in file["reports"] if any(abs(m["lat"]-lat)<.7 and abs((m["lon"]-lon+180)%360-180)<side for lat,lon,side in near)]
    return json.dumps(got),lost
def gather(request):
    """(how each service did, what board() needs beside the request as JSON). None when others are already waiting."""
    held = {}
    if allowed():
        # Sorted by position, so that the order says nothing about the owner either.
        held = answers(sorted({(short(lat),short(lon)) for lat,lon,*_ in spots(request).values()},key=lambda p:(float(p[0]),float(p[1]))))
        if held is None: return None
    # Many readers at once get the same text. Building it for each would keep the rest of Atlas waiting.
    key = json.dumps([{k:v for k,v in request.items() if k!="day"},[(k,at) for k,(_,at,_) in held.items()]])
    with _building:
        if _built.get("key")!=key: _built.update(key=key,answer=build(request,held))
        got,lost = _built["answer"]
    def told(name,entries):
        why = [e[2] for e in entries if e[2]]
        state = "off" if not allowed() else "not asked" if not entries else "ok" if not why else "failed" if len(why)==len(entries) else "partly"
        return dict(name=name,state=state,asked=len(entries),failed=len(why),why=max(sorted(set(why)),key=why.count) if why else None)
    mine = {FORECAST:[e for k,e in held.items() if k!=("stations",)],STATIONS:[e for k,e in held.items() if k==("stations",)]}
    return dict(now=int(core.now()*1000),fetching=allowed(),stations_left_out=lost,services=[told(n,e) for n,e in mine.items()]),got
