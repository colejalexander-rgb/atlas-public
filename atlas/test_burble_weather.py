"""BURBLE-02, SKY-4 to SKY-7: what leaves Atlas and what comes back. A server on this computer plays the services.

The answers have the shape and labels of real ones, read on 30 December 2026. Places and figures are made up.
"""
import csv, gzip, io, json, logging, os, random, shutil, socket, subprocess, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from api_case import ApiCase
import burble_weather as weather

BURBLE = Path(__file__).parent.parent/"apps/burble"
REAL = dict(weather.HOSTS)
DAY = "2026-12-28"          # the test clock starts at 12:00 UTC, which is 10:00 at 30 degrees west
HOME = (12.3456,-30.9876)
PLACES = [dict(name="Example North",dzId=900001,lat=12.5,lon=-30.25),dict(name="Example South",dzId=900002,lat=11.10001,lon=-30.0),
    dict(name="Example Wrong",dzId=900003,lat=12.4,lon=-30.4,geoConfidence="low"),dict(name="Example Far",dzId=900004,lat=40.0,lon=-60.0),dict(name="Example Unplaced",dzId=900005)]
SETTINGS = dict(homeLat=HOME[0],homeLon=HOME[1],maxDistanceMi=150,boards=[dict(dzId=900001,name="Example North")],hiddenDzIds=[900077],dzOverrides={})
FILE,FORECAST = "/data/cache/metars.cache.csv.gz","/v1/forecast"

class Services(BaseHTTPRequestHandler):
    """seen holds (path, query, headers). change maps the start of a path to another answer."""
    seen,change,busy,most = [],{},0,0
    guard = threading.Lock()
    def log_message(self,*a): pass
    def do_GET(self):
        cls = Services; u = urlsplit(self.path); q = {k:v[0] for k,v in parse_qs(u.query).items()}
        with cls.guard: cls.seen.append((u.path,q,dict(self.headers))); cls.busy += 1; cls.most = max(cls.most,cls.busy)
        counted = True
        try:
            other = next((v for k,v in cls.change.items() if u.path.startswith(k)),None)
            status,head,body = other(self,q) if other else (200,{},self.usual(u.path,q))
            if status is None: return
            data = body if isinstance(body,bytes) else json.dumps(body).encode()
            with cls.guard: cls.busy -= 1; counted = False
            self.send_response(status)
            for k,v in {"Content-Length":len(data),**head}.items(): self.send_header(k,str(v))
            self.end_headers(); self.wfile.write(data)
        except OSError: pass
        finally:
            if counted:
                with cls.guard: cls.busy -= 1
            self.close_connection = True
    def usual(self,path,q):
        if path==FORECAST: return everywhere(q)
        if path==FILE: return file(report())
def forecast(lat,lon,day=DAY,**more):
    known = dict(cloud_cover_low=5,cloud_cover_mid=5,cloud_cover_high=0,precipitation_probability=5,precipitation=0,wind_speed_10m=6,wind_gusts_10m=8,visibility=16000)
    units = dict(time="iso8601",wind_speed_10m="kn",wind_gusts_10m="kn",precipitation="mm",visibility="m",**dict.fromkeys(("cloud_cover_low","cloud_cover_mid","cloud_cover_high","precipitation_probability"),"%"))
    return {"latitude":lat+.02,"longitude":lon-.02,"generationtime_ms":1.5,"utc_offset_seconds":round(lon/15)*3600,"timezone":"Etc/GMT+2","elevation":0,"hourly_units":units,
            "hourly":{"time":[f"{day}T{h:02}:00" for h in range(24)],**{k:[v]*24 for k,v in known.items()}},**more}
def pairs(q): return list(zip(q["latitude"].split(","),q["longitude"].split(",")))
def everywhere(q,**more):
    """One place gives an answer and several give a list, as the real service does."""
    all = [forecast(float(a),float(b),**more) for a,b in pairs(q)]
    return all if len(all)>1 else all[0]
HEAD = ["raw_text","station_id","observation_time","latitude","longitude","wind_speed_kt"]+["sky_cover","cloud_base_ft_agl"]*4+["flight_category","vert_vis_ft"]
def report(raw="METAR ZZZA 281130Z AUTO 10SM CLR 07/05 A3012 RMK AO2",*layers,lat="12.4000",lon="-30.3000",id="ZZZA",at="2026-12-28T11:30:00.000Z",up=""):
    sky = [x for l in layers for x in l]
    return [raw,id,at,lat,lon,"6",*sky,*[""]*(8-len(sky)),"VFR",up]
def file(*rows,head=HEAD,others=4000):
    """The station file: these reports, and enough others far away."""
    out = io.StringIO(); csv.writer(out).writerows([head,*rows,*(report(id=f"Y{n}",lat="-70.0",lon="100.0") for n in range(others))])
    return gzip.compress(out.getvalue().encode(),1)
def says(status=200,body=b"{}",**head): return lambda *a:(status,{k.replace("_","-"):v for k,v in head.items()},body)
def slowly(first,part):
    """Sends a little at a time, so that no single wait is long."""
    def answer(s,q):
        s.wfile.write(first)
        for _ in range(100): s.wfile.write(part); s.wfile.flush(); time.sleep(.03)
        return None,None,None
    return answer

class Case(ApiCase):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1",0),Services); self.server.daemon_threads = True; self.server.block_on_close = False
        threading.Thread(target=self.server.serve_forever,args=(.01,),daemon=True).start()
        self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)
        Services.seen,Services.change,Services.busy,Services.most = [],{},0,0
        here = patch.dict(weather.HOSTS,dict.fromkeys(REAL,f"http://127.0.0.1:{self.server.server_port}")); here.start(); self.addCleanup(here.stop)
        self.forget(); self.addCleanup(self.forget)
        clean = patch.dict(os.environ,{"ATLAS_BURBLE_WEATHER":"on"}); clean.start(); self.addCleanup(clean.stop)
        self.take()
    def take(self,places=PLACES,**more): self.ok("owner","burble/import",settings=json.dumps({**SETTINGS,**more}),places=json.dumps(places),replace=True)
    def weather(self,day=DAY,code=200): return self.get("owner","burble/weather?day="+day,code)
    def forget(self):
        for held in (weather._kept,weather._pause,weather._used,weather._good,weather._built): held.clear()
    def again(self,change,**more): self.forget(); Services.seen = []; Services.change = change; return self.weather(**more)
    def paths(self): return sorted(p for p,_,_ in Services.seen)
    def how(self,answer,name): return next((s["state"],s["asked"],s["failed"],s["why"]) for s in answer["services"] if s["name"]==name)

class Leaving(Case):
    def test_the_hosts_are_fixed_and_https(self):
        self.assertEqual(["https://api.open-meteo.com","https://aviationweather.gov"],list(REAL.values()))
    def test_off_until_the_owner_says_on(self):
        for value in (None,"","off","1","true","ON"):
            os.environ.pop("ATLAS_BURBLE_WEATHER",None)
            if value is not None: os.environ["ATLAS_BURBLE_WEATHER"] = value
            a = self.weather()
            self.assertEqual((False,["off"]*2,[900001,900002]),(a["fetching"],[s["state"] for s in a["services"]],sorted(a["got"]["stationsMissing"])))
        self.assertEqual([],Services.seen)
    def test_no_compose_file_switches_it_on(self):
        passed = "ATLAS_BURBLE_WEATHER: ${ATLAS_BURBLE_WEATHER:-}"   # empty unless the owner sets it
        for name in ("compose.yaml","atlas/compose.yaml","atlas/compose.desktop.yaml","atlas/compose.installed.yaml"):
            file = BURBLE.parent/name
            if not file.is_file(): continue
            lines = [l.split("#")[0].strip() for l in file.read_text(encoding="utf-8").splitlines() if "BURBLE" in l.split("#")[0]]
            self.assertEqual([passed] if name=="atlas/compose.yaml" else [],lines,name)
    def test_the_older_name_does_not_switch_it_on(self):
        del os.environ["ATLAS_BURBLE_WEATHER"]
        with patch.dict(os.environ,{"RELAY_BURBLE_WEATHER":"on"}): self.assertFalse(self.weather()["fetching"])
        self.assertEqual([],Services.seen)
    def test_only_the_list_leaves(self):
        self.weather(); self.assertEqual([FILE,FORECAST],self.paths()); seen = [(path,q,{k.lower():v for k,v in head.items()}) for path,q,head in Services.seen]
        for _,_,head in seen: self.assertRegex(head.pop("host"),r"^127\.0\.0\.1:\d+$")   # the test's own address, whose port may hold any digits
        everything = json.dumps(seen)
        for private in ("12.34","30.98","12.35","30.99","Example","9000","synthetic-owner","150"): self.assertNotIn(private,everything)
        for path,q,head in Services.seen:
            head = {k.lower():v for k,v in head.items()}
            self.assertEqual({"host","accept","accept-encoding","connection","user-agent"},set(head)); self.assertEqual("weather-reader/1.0",head["user-agent"])
            self.assertEqual({"latitude","longitude","hourly","wind_speed_unit","precipitation_unit","timezone","forecast_days"} if path==FORECAST else set(),set(q))
        self.assertEqual([("11.10","-30.00"),("12.40","-30.40"),("12.50","-30.25"),("40.00","-60.00")],next(pairs(q) for p,q,_ in Services.seen if p==FORECAST))
    def test_nothing_about_the_owner_changes_what_is_asked(self):
        rnd = random.Random(1); places = [dict(name="x",dzId=n,lat=rnd.uniform(25,48),lon=rnd.uniform(-120,-70),geoConfidence=rnd.choice(("low","high"))) for n in range(1,121)]
        asked = []
        for home,miles,boards in (((30.1,-85.2),250,[1,2]),((45.3,-110.4),40,[]),((-20.5,100.5),25,[119,77,5,3])):
            rnd.shuffle(places)
            self.take(places,homeLat=home[0],homeLon=home[1],maxDistanceMi=miles,boards=[dict(dzId=n,name="x") for n in boards],hiddenDzIds=boards,preferences=dict(maximumWindKt=10+len(boards)))
            self.again({}); asked.append(sorted((p,json.dumps(q)) for p,q,_ in Services.seen))
        self.assertEqual(4,len(asked[0])); self.assertEqual([asked[0]]*3,asked)
        for p,q,_ in Services.seen:
            if p==FORECAST: self.assertEqual(sorted(pairs(q),key=lambda x:tuple(map(float,x))),pairs(q))
    def test_a_redirect_is_not_followed(self):
        a = self.again({"/":says(302,Location=f"http://127.0.0.1:{self.server.server_port}/elsewhere")})
        self.assertEqual([("failed","sent us to another address")]*2,[(s["state"],s["why"]) for s in a["services"]]); self.assertNotIn("/elsewhere",self.paths())
    def test_no_cookie_is_sent_back(self):
        self.take([dict(name="x",dzId=n,lat=n/10,lon=-30) for n in range(1,301)])
        self.again({FORECAST:lambda s,q:(200,{"Set-Cookie":"who=you; Path=/"},everywhere(q))}); self.assertEqual(7,len(Services.seen))
        self.assertFalse([h for _,_,h in Services.seen if "cookie" in {k.lower() for k in h}])
    def test_a_proxy_in_the_environment_is_not_used(self):
        with patch.dict(os.environ,{"HTTP_PROXY":"http://127.0.0.1:9","ALL_PROXY":"http://127.0.0.1:9","NO_PROXY":""}): self.assertEqual({"ok"},{s["state"] for s in self.weather()["services"]})
    def test_a_position_has_two_decimals(self):
        self.assertEqual(["10.00","-30.25","0.00","0.00","1.23"],[weather.short(n) for n in (10,-30.25,0.0,-.001,1.23456)])
    def test_no_address_is_written_to_a_log(self):
        with self.assertLogs(level="DEBUG") as heard: logging.getLogger("x").warning("something"); self.again({FORECAST:says(500)})
        self.assertFalse([line for line in heard.output if "12.5" in line or "11.1" in line],heard.output)

class Coming(Case):
    def test_answers_are_shared_for_twenty_minutes_and_failures_for_one(self):
        first = self.weather(); self.assertEqual(2,len(Services.seen)); self.clock += 1199
        again = self.weather(); self.assertEqual((2,first["got"]),(len(Services.seen),again["got"])); self.assertEqual(first["now"]+1199000,again["now"])
        self.clock += 1; self.weather(); self.assertEqual(4,len(Services.seen))
        self.again({FORECAST:says(503)}); self.clock += 59; self.weather(); self.assertEqual(2,len(Services.seen))
        Services.change = {}; self.clock += 1; a = self.weather(); self.assertEqual(("ok",1,0,None),self.how(a,weather.FORECAST)); self.assertEqual([FILE,FORECAST,FORECAST],self.paths())
        self.assertEqual({str(id):int(self.clock*1000) for id in (900001,900002)},a["got"]["fetchedAt"])
    def test_one_reader_waits_and_the_rest_are_refused_at_once(self):
        Services.change = {FORECAST:lambda s,q:(time.sleep(1.5),(200,{},everywhere(q)))[1]}
        codes,times = [],[]
        def read():
            began = time.monotonic(); codes.append(self.http.get("/v1/burble/weather?day="+DAY,headers={"Authorization":"Bearer "+self.tokens["owner"]}).status_code); times.append(time.monotonic()-began)
        readers = [threading.Thread(target=read) for _ in range(45)]
        for t in readers: t.start()
        time.sleep(.6); began = time.monotonic(); self.assertEqual(200,self.http.get("/v1/health").status_code); self.assertLess(time.monotonic()-began,.5)
        for t in readers: t.join()
        self.assertEqual((2,43,2),(codes.count(200),codes.count(503),len(Services.seen))); self.assertEqual(200,self.http.get("/v1/health").status_code)
        self.weather()      # the turns were given back
    def test_what_is_kept_is_read_while_others_wait(self):
        self.weather()
        with weather._lock: self.weather()
    def test_many_refreshes_at_once_build_one_answer(self):
        self.take([dict(name="x",dzId=n,lat=10+n/100,lon=-30.0) for n in range(1,218)],maxDistanceMi=1000)
        with patch.object(weather,"build",wraps=weather.build) as build:
            first = self.weather(); self.assertEqual(217,len(first["got"]["forecasts"])); answers = []
            readers = [threading.Thread(target=lambda:answers.append(self.http.get("/v1/burble/weather?day=2026-12-29",headers={"Authorization":"Bearer "+self.tokens["owner"]}))) for _ in range(45)]
            for t in readers: t.start()
            began = time.monotonic(); self.assertEqual(200,self.http.get("/v1/health").status_code); self.assertLess(time.monotonic()-began,2)
            for t in readers: t.join()
            self.assertEqual(({200},1),({r.status_code for r in answers},build.call_count)); self.assertEqual(first["got"],answers[0].json()["got"])
            self.take(maxDistanceMi=120); self.assertEqual({"900001","900002"},set(self.weather()["got"]["forecasts"])); self.assertEqual(2,build.call_count)
    def test_a_daily_limit_is_named_and_waited_for(self):
        a = self.again({FORECAST:says(429)}); self.assertEqual(("failed",1,1,"daily limit reached"),self.how(a,weather.FORECAST)); self.assertEqual("ok",self.how(a,weather.STATIONS)[0])
        Services.change = {}; self.take([*PLACES,dict(name="x",dzId=1,lat=1,lon=1)])      # another list does not get round it
        for later in (0,60,3539): self.clock += later; self.assertEqual("daily limit reached",self.how(self.weather(),weather.FORECAST)[3])
        self.assertEqual(1,self.paths().count(FORECAST)); self.clock += 60; self.assertEqual("ok",self.how(self.weather(),weather.FORECAST)[0])
    def test_constant_use_stays_below_the_free_limit(self):
        self.take([dict(name="x",dzId=n,lat=n/10,lon=-30) for n in range(1,301)]); self.clock += 43200; day = "2026-12-29"      # midnight
        with patch.object(weather,"DAILY",700):
            said = []
            for _ in range(4): said.append(self.how(self.weather(day),weather.FORECAST)[3]); self.clock += 1200
            self.assertEqual([None,None]+["daily limit reached"]*2,said); self.assertEqual(600,sum(len(pairs(q)) for p,q,_ in Services.seen if p==FORECAST))
            self.clock += 86400-4800; self.assertEqual("ok",self.how(self.weather(day),weather.FORECAST)[0])
        self.assertLess(weather.DAILY,10_000)
    def test_few_requests_at_once(self):
        self.take([dict(name="x",dzId=n,lat=n/10,lon=-30) for n in range(1,401)]); a = self.again({FORECAST:lambda s,q:(time.sleep(.1),(200,{},everywhere(q)))[1]})
        self.assertEqual(("ok",8,0,None),self.how(a,weather.FORECAST)); self.assertTrue(1<Services.most<=3,Services.most)
    def test_memory_has_a_limit(self):
        self.take([dict(name="x",dzId=n,lat=n/10,lon=-30) for n in range(1,301)]); self.weather()
        held = lambda:sum(len(e[0] or b"") for e in weather._kept.values())
        self.assertGreater(held(),100_000); self.assertLessEqual(weather.MOST_HELD,12_000_000)
        with patch.object(weather,"MOST_HELD",100_000): a = self.again({}); self.assertLessEqual(held(),100_000)
        self.assertEqual(["ok"]*2,[s["state"] for s in a["services"]])
        self.clock += 1200; self.take(); self.weather(); self.assertEqual(2,len(weather._kept),"What is old is dropped")
    def test_a_service_that_fails_is_named_and_the_rest_arrives(self):
        two = lambda **more:json.dumps([forecast(1,1,**more)]*4)
        cases = [(says(500),"refused with status 500"),(says(204,b""),"refused with status 204"),(says(body=b"<html>"),"answer not readable"),(says(body=b"[1]"),"answer not readable"),(says(body=b"[1,2,3,4]"),"answer not readable"),(says(body=b"\xff"),"answer not readable"),(says(body=b"["*99999),"answer not readable"),
            (says(body=json.dumps(forecast(1,1)).encode()),"answer not readable"),(says(body=[forecast(1,1)]*3),"answer not readable"),(says(body=two().replace("16000","1e999").encode()),"answer not readable"),(says(body=two(hourly_units="\ud800").encode()),"answer not readable"),(says(Content_Encoding="gzip"),"answer not readable"),(says(body=b" "*(weather.LARGEST+1)),"answer too large")]
        for change,why in cases:
            a = self.again({FORECAST:change}); self.assertEqual(("failed",1,1,why),self.how(a,weather.FORECAST)); self.assertEqual("ok",self.how(a,weather.STATIONS)[0]); self.assertEqual([None]*2,list(a["got"]["forecasts"].values()))
        a = self.again({FORECAST:lambda s,q:(200,{},[None,*everywhere(q)[1:]])}); self.assertEqual([False,True],[bool(a["got"]["forecasts"][i]) for i in ("900002","900001")])
        self.server.shutdown(); self.server.server_close()
        self.assertEqual(["could not be reached"]*2,[s["why"] for s in self.again({})["services"]])
    def test_no_sender_outlasts_the_clock(self):
        start = b"HTTP/1.1 200 OK\r\n"
        for name,change in dict(silent=lambda s,q:(time.sleep(3),(None,None,None))[1],headers=slowly(start,b"X-A: b\r\n"),body=slowly(start+b"Content-Length: 9000\r\n\r\n",b" "),
                                chunks=slowly(start+b"Transfer-Encoding: chunked\r\n\r\n",b"1\r\n \r\n")).items():
            for limits in (dict(EACH=.4),dict(WHOLE=.4)):
                with patch.multiple(weather,**limits): began = time.monotonic(); a = self.again({FORECAST:change,FILE:change} if "WHOLE" in limits else {FORECAST:change})
                self.assertLess(time.monotonic()-began,1.5,(name,limits)); self.assertEqual("no answer in time",self.how(a,weather.FORECAST)[3],name)
                self.assertFalse(weather._lock.locked())
    def test_a_name_lookup_that_hangs_does_not_either(self):
        ask = socket.getaddrinfo; stop = threading.Event(); self.addCleanup(stop.set)
        def hang(host,*a,**k): return (stop.wait(4),ask("127.0.0.1",*a,**k))[1] if "slow.example" in str(host) else ask(host,*a,**k)
        with patch.dict(weather.HOSTS,{weather.FORECAST:"http://slow.example"}),patch("socket.getaddrinfo",hang),patch.object(weather,"EACH",.4): began = time.monotonic(); a = self.weather()
        self.assertLess(time.monotonic()-began,1.5); self.assertEqual("no answer in time",self.how(a,weather.FORECAST)[3])
    def test_what_is_needed_first(self):
        for day in ("2026-12-26","2027-01-08"): self.weather(day,422)
        for day in ("2026-12-27","2027-01-07"): self.weather(day)
        self.assertEqual(422,self.http.get("/v1/burble/weather?day=x",headers={"Authorization":"Bearer "+self.tokens["owner"]}).status_code)
        self.take(homeLat=None,homeLon=None); self.again({},code=422); self.assertEqual([],Services.seen)
        self.take([]); self.assertEqual(["not asked"]*2,[s["state"] for s in self.again({})["services"]]); self.assertEqual([],Services.seen)

class Stations(Case):
    def read(self,*rows,**more): return self.again({FILE:says(body=file(*rows,**more))})
    def test_a_report_reaches_the_page_as_board_takes_it(self):
        a = self.read(report("METAR ZZZA 281130Z BKN040 OVC060",("BKN","4000"),("OVC","6000")),report("SPECI ZZZB VV003",("OVX","300"),id="ZZZB",up="3"),report(id="ZZZC",lat="20.0"))
        self.assertEqual([dict(icaoId="ZZZA",lat=12.4,lon=-30.3,obsTime=1798457400,clouds=[dict(cover="BKN",base=4000),dict(cover="OVC",base=6000)],vertVis=None),
            dict(icaoId="ZZZB",lat=12.4,lon=-30.3,obsTime=1798457400,clouds=[dict(cover="OVX",base=300)],vertVis="3")],a["got"]["metars"]); self.assertEqual([],a["got"]["stationsMissing"])
    def test_only_a_word_for_a_clear_sky_is_a_clear_sky(self):
        for text,word in {"10SM CLR 07/05":"CLR","SKC":"SKC","9999 NSC":"NSC","NCD":"NCD","CAVOK 01/00":"CAVOK","10SM 11/11 RMK CLR":None,"10SM 11/11 TEMPO SKC":None,"OVC003":None,"CLR OVC002":None,"OVC002 CLR":None,"CAVOK VV///":None,"CLR RMK OVC002":"CLR","10SM XCLRX":None,"":None}.items():
            m, = self.read(report("METAR ZZZA 281130Z AUTO "+text))["got"]["metars"]; self.assertEqual([dict(cover=word,base=None)] if word else None,m["clouds"],text)
        for base in ("low","nan"): self.assertEqual([None],[m["clouds"] for m in self.read(report("x",("OVC",base)))["got"]["metars"]])
    def test_a_file_that_cannot_be_trusted_is_missing(self):
        name = lambda old,new:[new if h==old else h for h in HEAD]; low = report("METAR ZZZA OVC003",("OVC","300")); good = file(low)
        half = lambda **more:[report(id=f"X{n}",**more) for n in range(99)]
        bad = dict(renamed_position=file(low,head=name("latitude","lat")),renamed_clouds=file(low,head=name("sky_cover","sky")),renamed_base=file(low,head=name("cloud_base_ft_agl","base")),renamed_both=file(low,head=[h.replace("sky","s").replace("cloud_base","c") for h in HEAD]),twice=file(low,head=name("wind_speed_kt","latitude")),renamed_vertical=file(low,head=name("vert_vis_ft","x")),
            renamed_time=file(low,head=name("observation_time","x")),short=file(low,others=3998),repeated=file(low,*[report(id="Y0",lat="-70.0",lon="100.0")]*2000,others=3998),empty=gzip.compress(b""),only_a_heading=file(others=0),cut=file(low,others=6000)[:-20],not_packed=b"error: down",json=b"[null]",
            unplaced=file(*half(lat="")),stand_in=file(*half(lat="-99.9900")),far_off=file(*half(lat="91")),unnamed=file(*[report(id="") for _ in range(99)]),undated=file(*half(at="soon")),not_a_number=file(*half(lon="nan")),
            narrow=file(*[["error: down"]]*99))
        for why,body in bad.items():
            a = self.again({FILE:says(body=body)}); self.assertEqual(("failed","answer not readable",[900001,900002],[]),(self.how(a,weather.STATIONS)[0],self.how(a,weather.STATIONS)[3],sorted(a["got"]["stationsMissing"]),a["got"]["metars"]),why)
        with patch.object(weather,"UNPACKED",1000): self.assertEqual("failed",self.how(self.read(low),weather.STATIONS)[0])
        a = self.read(low,report(lat="",id="ZZZB"),report(lat="-99.9900",id="ZZZC")); self.assertEqual((["ZZZA"],[],2),([m["icaoId"] for m in a["got"]["metars"]],a["got"]["stationsMissing"],a["stations_left_out"]),"The real file has a few without a position")
        self.assertIsNone(self.again({FILE:says(500)})["stations_left_out"])
    def test_a_file_much_shorter_than_the_last_is_missing(self):
        again = [report(id="Y0",lat="-70.0",lon="100.0")]*2000      # one station many times over is one, in this file and in the last
        self.read(report(),*again,others=5000)
        for others,later,state in ((4200,1200,"failed"),(4300,1200,"ok"),(5000,1200,"ok"),(4200,86000,"failed"),(4200,1200,"ok")):
            Services.change = {FILE:says(body=file(report(),*again,others=others))}; self.clock += later
            self.assertEqual(state,self.how(self.weather(day="2026-12-29"),weather.STATIONS)[0],(others,later))
    def test_a_station_across_the_date_line_is_near(self):
        for here,there in ((179.95,-179.95),(-179.95,179.95)):
            self.take([dict(name="x",dzId=1,lat=12,lon=here)],boards=[dict(dzId=1,name="x")]); self.assertEqual(1,len(self.read(report("x",("OVC","300"),lat="12",lon=str(there)))["got"]["metars"]))
    def test_every_station_that_counts_is_passed_on(self):
        for lat in (0.5,12,48,-60,71):
            step = 64/111.2; east = step/weather.math.cos(weather.math.radians(lat))
            self.take([dict(name="x",dzId=1,lat=lat,lon=-30)],boards=[dict(dzId=1,name="x")])
            a = self.read(*[report(id=f"Z{n}",lat=str(lat+dy*step),lon=str(-30+dx*east)) for n,(dy,dx) in enumerate(((1,0),(-1,0),(0,1),(0,-1)))]); self.assertEqual(4,len(a["got"]["metars"]),lat)

@unittest.skipUnless((BURBLE/"weather-cases.json").is_file() and shutil.which("node"),"needs the burble folder and Node, which the image leaves out")
class Scored(Case):
    def test_the_older_app_chooses_the_same_drop_zones(self):
        cases = json.loads((BURBLE/"weather-cases.json").read_text(encoding="utf-8"))
        for request,_,answer in cases["rank"]:
            if "rows" not in answer: continue
            r = dict(request,catalog=cases["catalog"],boardDzIds=request["boardDzIds"] or [],dzOverrides={k:o for k,o in (request["dzOverrides"] or {}).items() if None not in (o.get("lat"),o.get("lon"))})      # Atlas refuses half a position
            self.assertEqual({x["dzId"]:x["distanceMi"] for x in answer["rows"] if not x["needsLocation"]},weather.candidates(r))
    def board(self,answer):
        script = "const B=require(process.argv[1]);let t='';process.stdin.on('data',d=>t+=d).on('end',()=>{const a=JSON.parse(t);console.log(JSON.stringify(B.board(a.request,a.got,a.now).rows))})"
        done = subprocess.run(["node","-e",script,str(BURBLE/"weather.js")],input=json.dumps(answer),capture_output=True,text=True,encoding="utf-8",timeout=30)
        self.assertEqual("",done.stderr); return {r["dzId"]:(r["shown"],r["doubts"]) for r in json.loads(done.stdout)}
    def test_a_low_cloud_across_the_date_line_counts(self):
        self.take([dict(name="x",dzId=1,lat=12,lon=179.95)],boards=[dict(dzId=1,name="x")]); low = report("METAR ZZZA OVC003",("OVC","300"),lat="12",lon="-179.95")
        self.assertEqual("No-Go",self.board(self.again({FILE:says(body=file(low))}))[1][0])
    def one(self,*rows,**more): return self.board(self.again({FILE:says(body=file(*rows,**more))}))[900001]
    def test_what_atlas_returns_goes_into_board_as_it_is(self):
        self.assertEqual({900001:("Excellent",[]),900002:("Excellent",[])},self.board(self.weather()))
        self.clock += 1199; self.assertEqual("Excellent",self.board(self.weather())[900001][0])
        self.assertEqual({("Not known",("station reports missing",))},{(s,tuple(d)) for s,d in self.board(self.again({FILE:says(500)})).values()})
        self.assertEqual({"No data"},{s for s,_ in self.board(self.again({FORECAST:says(500)})).values()})
        self.assertEqual("No-Go",self.one(report("METAR ZZZA 281130Z OVC003",("OVC","300")))[0])
        os.environ["ATLAS_BURBLE_WEATHER"] = "off"; self.assertEqual({"No data"},{s for s,_ in self.board(self.weather()).values()})
    def test_a_sky_that_cannot_be_read_is_never_good(self):
        self.clock -= 1200
        for why,rows,more in (("said nowhere",[report("METAR ZZZA 281130Z AUTO 10SM 11/11")],{}),("only in the text",[report("METAR ZZZA 281130Z OVC003")],{}),("no position",[report("x",("OVC","300"),lat="")]*99,{}),
                              ("another name",[report("METAR ZZZA OVC003",("OVC","300"))],dict(head=[h.replace("latitude","lat") for h in HEAD])),("both",[report("METAR ZZZA 281130Z CLR OVC002")],{}),("obscured",[report("VV003",("OVX","300"),up="3")],{})):
            shown,doubts = self.one(*rows,**more); self.assertEqual(("Not known",True),(shown,bool(doubts)),why)

if __name__=="__main__": unittest.main()
