"""BURBLE-03 in Chromium: the owner's drop zones with fetching off, with weather, with old, partial and no weather, and the settings. Every place is made up and the weather comes from a server on this computer."""
import csv, gzip, html, io, json, os, re, socket, subprocess, sys, tempfile, threading, time, urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#bur button,#bur input,#bur select,#bur summary,#bur a')].filter(n=>n.offsetParent&&(n.type==='checkbox'?n.parentElement:n).getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#bur input,#bur select')].filter(n=>!n.labels.length||!n.labels[0].textContent.trim()).length"
# The text of a choice against the room its box has. The arrow takes about 20 pixels.
CUT = "[...document.querySelectorAll('#bur select')].filter(n=>n.offsetParent).filter(n=>{const s=getComputedStyle(n),c=document.createElement('canvas').getContext('2d');c.font=s.font;return c.measureText(n.selectedOptions[0].text).width+20>n.clientWidth-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight)}).map(n=>n.selectedOptions[0].text)"
GOOD = re.compile(r"\b(Excellent|Good|Marginal|Poor)\b")
PLACES = [dict(name="Example Calm",dzId=900001,lat=12.5,lon=-30.25,state="Example"),dict(name="Example Rain",dzId=900002,lat=12.0,lon=-30.5),dict(name="Example Breeze",dzId=900003,lat=11.6,lon=-30.1),
    dict(name="Example Gap",dzId=900004,lat=12.9,lon=-30.9),dict(name="Example Silence with a rather long name on the Eastern Shore",dzId=900005,lat=11.3,lon=-30.6),dict(name="Example Faraway",dzId=900006,lat=40.0,lon=-60.0),
    dict(name="Example Doubtful",dzId=900007,lat=12.1,lon=-30.2,geoConfidence="low"),dict(name="Example Unplaced",dzId=900008),dict(name="Example Hidden",dzId=900009,lat=12.2,lon=-30.3)]
HOME = dict(homeLat=12.3456,homeLon=-30.4321)
OWN = dict(HOME,maxDistanceMi=175,boards=[dict(dzId=900003,name="Example Breeze")],hiddenDzIds=[900009])

class Weather(BaseHTTPRequestHandler):
    """Both services. broken holds the starts of the paths that fail, slow the seconds to wait."""
    broken,slow,seen = (),0,[]
    def log_message(self,*a): pass
    def do_GET(self):
        u = urlsplit(self.path); q = {k:v[0].split(",") for k,v in parse_qs(u.query).items()}; Weather.seen.append(self.path); time.sleep(Weather.slow)
        down = u.path.startswith(Weather.broken) if Weather.broken else False
        body = b"{}" if down else json.dumps([forecast(*map(float,p)) for p in zip(q["latitude"],q["longitude"])]).encode() if u.path=="/v1/forecast" else directory() if u.path=="/dzlist.html" else stations()
        self.send_response(503 if down else 200); self.send_header("Content-Length",str(len(body))); self.end_headers()
        try: self.wfile.write(body)
        except OSError: pass
LISTED = {900001:"Example Calm",900003:"Example Breeze",5:"Éxample Söns® <b> &dz_id=1# of the rather long Eastern Shore",6:"Example Twice",7:"Example Twice",**{1000+n:f"Example Field {n:02}" for n in range(60)}}
def directory():
    rows = "".join(f'<tr><td>{html.escape(n)}</td><td><a href="https://dzm.burblesoft.com/jumper_manifest_public?dz_id={i}">x</a></td></tr>' for i,n in LISTED.items()); return f"DZLIST VERSION: 2026-12-31<table>{rows}</table>".encode()
def forecast(lat,lon):
    if lat==11.3: return None
    offset = round(lon/15)*3600
    first = datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=1); times = [(first+timedelta(hours=n)).strftime("%Y-%m-%dT%H:%M") for n in range(288)]
    known = dict(cloud_cover_low=5,cloud_cover_mid=5,cloud_cover_high=0,precipitation_probability=5,precipitation=2 if lat==12.0 else 0,wind_speed_10m=27 if lat==11.6 else 6,wind_gusts_10m=29 if lat==11.6 else 8,visibility=16000)
    hours = {k:[v]*288 for k,v in known.items()}
    if lat==12.9: hours["visibility"] = [None if n%24==12 else 16000 for n in range(288)]
    units = dict(time="iso8601",wind_speed_10m="kn",wind_gusts_10m="kn",precipitation="mm",visibility="m",**dict.fromkeys(("cloud_cover_low","cloud_cover_mid","cloud_cover_high","precipitation_probability"),"%"))
    return dict(latitude=lat,longitude=lon,utc_offset_seconds=offset,hourly_units=units,hourly=dict(time=times,**hours))
def stations():
    head = ["raw_text","station_id","observation_time","latitude","longitude"]+["sky_cover","cloud_base_ft_agl"]*4+["vert_vis_ft"]; at = (datetime.now(timezone.utc)-timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:00.000Z")
    row = lambda id,lat,lon:[f"METAR {id} AUTO 10SM CLR 07/05",id,at,lat,lon,*[""]*9]
    out = io.StringIO(); csv.writer(out).writerows([head,row("ZZZA","12.4","-30.3"),*(row(f"X{n}","-99.99","-99.99") for n in range(3)),*(row(f"Y{n}","-70.0","100.0") for n in range(4100))]); return gzip.compress(out.getvalue().encode(),1)

START = "import os,sys,uvicorn,app,storage,burble_directory,burble_weather as w; burble_directory.FROM=sys.argv[2]+'/dzlist.html'; w.HOSTS.update(dict.fromkeys(w.HOSTS,sys.argv[2])); storage.READ_WAIT=storage.WRITE_WAIT; uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[1]),log_level='critical')"
@contextmanager
def fetching(source,broken=(),slow=0):
    """Atlas with fetching switched on for this check only, and pointed at the made-up services."""
    Weather.broken,Weather.slow = broken,slow
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
        p = subprocess.Popen([sys.executable,"-B","-c",START,str(port),source],env={**os.environ,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":TOKEN,"ATLAS_BURBLE_WEATHER":"on"},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(150):
                try: urllib.request.urlopen(url+"/v1/health").close(); break
                except OSError: time.sleep(.1)
            else: raise RuntimeError("Server did not start")
            yield url
        finally: p.terminate(); p.wait(timeout=10)
asks = iter(range(10**6))
def call(url,path,token=TOKEN,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"r{next(asks)}")).encode() if body else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=60) as a: return json.load(a)
def bring(url,settings=OWN,places=PLACES): call(url,"burble/import",settings=json.dumps(settings),places=json.dumps(places),replace=True)

os.environ.pop("ATLAS_BURBLE_WEATHER",None)
fake = ThreadingHTTPServer(("127.0.0.1",0),Weather); fake.daemon_threads = True; threading.Thread(target=fake.serve_forever,daemon=True).start(); source = f"http://127.0.0.1:{fake.server_port}"
with browser() as b:
    errors,logged = [],[]
    def fresh(url,token=TOKEN,clock=False):
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:logged.append(m.text))
        if clock: page.clock.install()
        sign_in(page,url,token); return page
    def every(page,name):
        page.evaluate("for(const n of document.querySelectorAll('#bur details'))n.open=true"); page.wait_for_timeout(50)
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"DZVIEW-8 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"DZVIEW-8 {name} {width}: too small {page.evaluate(SMALL)}"); picture(page,f"burble-{name}-open-{width}-{theme}") if width in (390,1440) else None
        page.evaluate("for(const n of document.querySelectorAll('#bur details'))n.open=false"); page.wait_for_timeout(50)
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"DZVIEW-8 {name} {width} {theme} closed scrolls sideways"); expect("settings" in name or not page.evaluate(CUT),f"DZVIEW-8 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"burble-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844)); expect(not page.evaluate(NAMELESS),f"DZVIEW-8 {name}: a field without a label")
    title = lambda page:page.locator("#bur .big").inner_text()
    lines = lambda page:page.locator("#bur .dz summary").evaluate_all("a=>a.map(n=>[...n.children].map(c=>c.textContent))")
    words = lambda page:[l[1] for l in lines(page)]
    line = lambda page,name:next(l for l in lines(page) if l[0]==name)
    row = lambda page,name:page.locator("#bur .dz",has=page.locator("summary span",has_text=re.compile("^"+name)))
    text = lambda page:page.locator("#bur").inner_text()
    choose = lambda page,name:page.locator("#bur label",has_text=re.compile("^"+name)).locator("select")   # the text of a label holds the options too
    tomorrow = lambda page:choose(page,"Day").select_option(index=1)

    # ---- Fetching is off, as it is today.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, server(d) as url:
        page = fresh(url); section(page,"Apps","Burble"); page.get_by_text("No drop zones are in Atlas yet",exact=False).wait_for(); tag = lambda:page.locator("header .tag").inner_text()
        expect("Bringing them in is done once" in text(page) and ".py" not in text(page) and not GOOD.search(text(page)) and tag()=="Sandbox · Sample data","DZVIEW-5 nothing imported: "+text(page)+tag()); every(page,"empty")
        bring(url); section(page,"Apps","Finance"); section(page,"Apps","Burble"); comes(lambda:title(page),"Weather fetching is switched off"); expect(title(page)=="Weather fetching is switched off","DZVIEW-5 off: "+title(page))
        seen = text(page); expect(words(page)==["Not known"]*5 and not GOOD.search(seen) and "This is a choice and not a fault" in seen and "not a safety decision" in seen and tag().endswith("except Burble"),"DZVIEW-3 off: "+seen+tag())
        expect(not page.get_by_role("button",name="Ask again").is_visible() and [l[0] for l in lines(page)][:2]==["Example Calm","Example Rain"] and line(page,"Example Breeze")[2]=="56 miles · always listed","DZVIEW-1 off, nearest first: "+str(lines(page)))
        expect(all(f"Not listed: {t} (1)" in seen for t in ("farther than 175 miles","hidden by you","position not trusted","position not known")),"DZVIEW-1 what is left out: "+seen)
        row(page,"Example Calm").locator("summary").click(); expect("Weather fetching is switched off." in row(page,"Example Calm").inner_text(),"DZVIEW-3 a row says why"); page.get_by_text("No-Go limits",exact=True).click(); expect(all(w in text(page) for w in ("Ceiling at or below 2,500 ft","Visibility below 3 SM","Gusts count at 85 percent")),"DZVIEW-2 the limits"); every(page,"off")

        # The load boards are the provider's own pages (BURBLE-04). They are never visited here: a link is pressed only after its address is swapped for Atlas's own.
        asked = []; page.context.on("request",lambda r:asked.append(r.url)); BOARD = "https://dzm.burblesoft.com/jmp?dz_id="
        def opened(link):
            where = link.get_attribute("href"); link.evaluate("(a,to)=>a.href=to",url+"/?opened")
            with page.context.expect_page() as new: link.click()
            n = new.value; n.wait_for_load_state(); alone = n.evaluate("window.opener===null&&document.referrer===''"); n.close(); link.evaluate("(a,to)=>a.href=to",where); return where,alone
        tab = lambda name:page.locator("#bur .tabs").get_by_text(name,exact=True).click(); links = lambda:page.locator("#bur .board a").evaluate_all("a=>a.map(n=>[n.ariaLabel,n.href])")
        row(page,"Example Calm").locator("summary").click(); calm = row(page,"Example Calm").get_by_role("link",name="Open load board of Example Calm"); expect(opened(calm)==(BOARD+"900001",True),"BOARD-5 the link in a row"); row(page,"Example Calm").locator("summary").click(); expect(row(page,"Example Breeze").locator("a").get_attribute("href")==BOARD+"900003","BOARD-5 the link of a board")
        s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],boards=[dict(dzId=900009,name="Example Hidden"),dict(dzId=900003,name="Example Breeze"),dict(dzId=900077,name="&dz_id=1#<b>")])))
        section(page,"Apps","Finance"); section(page,"Apps","Burble"); comes(lambda:page.evaluate("bur.data.settings.boards.length"),3); tab("Load boards"); seen = text(page)
        expect(links()==[["Open load board of Example Hidden",BOARD+"900009"],["Open load board of Example Breeze",BOARD+"900003"],["Open load board of &dz_id=1#<b>",BOARD+"900077"]] and not page.locator("#bur .board b").count(),f"BOARD-1 and BOARD-2 the boards: {links()}")
        expect("Burble’s own page" in seen and "outside Atlas" in seen and "Not every drop zone" in seen,"BOARD-4 what is said: "+seen); every(page,"boards")
        expect(opened(page.locator("#bur .board a").nth(1))==(BOARD+"900003",True),"BOARD-3 a tab of its own"); expect(not any("burblesoft" in a for a in asked),f"BOARD-3 asked without a press: {asked}")
        page.locator("#bur .board a").nth(1).focus(); s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],homeLat=None,homeLon=None,columns=2))); page.evaluate("loadBur()"); comes(lambda:page.evaluate("bur.data.settings.columns"),2)
        expect(len(links())==3 and page.evaluate("document.activeElement.href")==BOARD+"900003",f"BOARD-4 without a home position, and the keyboard keeps its place: {links()}")
        page.route("**/v1/burble",lambda r:r.abort()); page.evaluate("loadBur()"); page.locator("#bur").get_by_text("The settings could not be read again",exact=False).locator("visible=true").wait_for(); expect(len(links())==3,"BOARD-4 Atlas not answering empties the boards"); page.unroute("**/v1/burble")
        s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],boards=[]))); section(page,"Apps","Finance"); section(page,"Apps","Burble"); page.get_by_text("No boards yet",exact=False).wait_for(); expect(not links(),"BOARD-4 without boards"); every(page,"no-boards")
        s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(OWN)); section(page,"Apps","Finance"); section(page,"Apps","Burble"); comes(lambda:page.evaluate("bur.data.settings.boards.length"),1)

        # The settings, on a phone.
        page.locator("#bur .tabs").get_by_text("Settings").click(); field = lambda name:page.locator("#bur").get_by_label(name,exact=True); home = page.locator("#bur form").nth(0); one = page.locator("#bur form").nth(1); said = lambda f:f.locator("[role=status]").inner_text(); save = lambda f:f.get_by_role("button",name="Save").click(); kept = lambda:call(url,"burble")["settings"]
        expect([field(n).input_value() for n in ("Home latitude","Home longitude","Farthest distance, miles","Wind up to, kt")]==["12.3456","-30.4321","175","18"],"DZVIEW-6 what is saved shows"); every(page,"settings")
        for name,bad,back in (("Home latitude","91","12.3456"),("Wind up to, kt","28","18"),("Farthest distance, miles","24","175"),("Farthest distance, miles","1e2","175")):
            field(name).fill(bad); save(home); expect(name+": enter a number from" in said(home) and field(name).input_value()==bad and page.evaluate("document.activeElement.value")==bad,f"DZVIEW-6 {name} {bad}: "+said(home)); field(name).fill(back)
        for name,other in (("Home latitude","Home longitude"),("Home longitude","Home latitude")):
            was = field(name).input_value(); field(name).fill(""); save(home); expect(name+" is empty" in said(home) and page.evaluate("document.activeElement.said")==name and field(other).input_value()!="",f"DZVIEW-6 half a home position: {said(home)}"); field(name).fill(was)
        field("Home longitude").fill("0"); save(home); comes(lambda:"is 0" in said(home),True); expect("One number of the home position is 0" in said(home) and field("Home longitude").input_value()=="0","DZVIEW-6 Atlas refuses: "+said(home)); field("Home longitude").fill("-30.4321")
        field("Farthest distance, miles").fill("60.5"); choose(page,"Columns on a wide screen").select_option("1"); save(home); expect(comes(lambda:said(home),"Saved.")=="Saved.","DZVIEW-6 saving: "+said(home)); k = kept(); expect((k["maxDistanceMi"],k["columns"],k["homeLat"],k["hiddenDzIds"])==(60.5,1,12.3456,[900009]),f"DZVIEW-6 saved: {k}")
        # Another view saved in between, and a lost connection.
        field("Wind up to, kt").fill("20"); s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],maxDistanceMi=90))); save(home); comes(lambda:"not saved" in said(home),True)
        expect("not saved: Wind up to, kt. It is" in said(home) and field("Farthest distance, miles").input_value()=="90" and field("Wind up to, kt").input_value()=="20" and kept()["preferences"]["maximumWindKt"]==18,"DZVIEW-6 an old view: "+said(home)); every(page,"settings-conflict"); expect(field("Wind up to, kt").input_value()=="20","DZVIEW-6 what was typed is lost"); save(home); comes(lambda:said(home),"Saved."); expect((kept()["preferences"]["maximumWindKt"],kept()["maxDistanceMi"])==(20,90),"DZVIEW-6 saved again")
        page.route("**/v1/burble/settings",lambda r:r.abort()); field("Rain chance up to, %").fill("40"); save(home); comes(lambda:"did not answer" in said(home),True); expect("did not answer" in said(home) and field("Rain chance up to, %").input_value()=="40","DZVIEW-6 a lost save: "+said(home)); page.unroute("**/v1/burble/settings"); save(home); comes(lambda:said(home),"Saved."); expect(kept()["preferences"]["maximumPrecipChance"]==40,"DZVIEW-6 the same save again")
        # A save that arrived although its answer was lost. Burble is opened again before the owner saves again.
        def arrives_unanswered(route): route.fetch(); route.abort()
        reopen = lambda:(section(page,"Apps","Finance"),section(page,"Apps","Burble"))
        page.route("**/v1/burble/settings",arrives_unanswered); field("Rain chance up to, %").fill("45"); save(home); comes(lambda:"did not answer" in said(home),True); page.unroute("**/v1/burble/settings"); reopen(); comes(lambda:page.evaluate("bur.data.settings.preferences.maximumPrecipChance"),45)
        save(home); comes(lambda:said(home).startswith("Saved."),True); expect(said(home)=="Saved. Atlas already holds this." and kept()["preferences"]["maximumPrecipChance"]==45,"DZVIEW-6 saved, but the answer was lost: "+said(home))
        # Something typed in one form stays savable while the other one is saved.
        one.get_by_text("Hide it").click(); field("Ceiling at least, ft").fill("7000"); save(home); comes(lambda:said(home),"Saved."); hid = int(choose(page,"Drop zone").input_value()); save(one); comes(lambda:said(one)!="" and "Working" not in said(one),True); expect(said(one)=="Saved." and hid in kept()["hiddenDzIds"] and kept()["preferences"]["minimumCeilingFt"]==7000,"DZVIEW-6 one form after the other: "+said(one)); one.get_by_label("Hide it").uncheck(); save(one); comes(lambda:hid in kept()["hiddenDzIds"],False); comes(lambda:said(one),"Saved.")
        # Two changes to one drop zone: hidden elsewhere, always listed here.
        s = call(url,"burble"); one.get_by_text("Always list it",exact=False).click(); listed = hid in [x["dzId"] for x in s["settings"]["boards"]]; call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],hiddenDzIds=[900009,hid]))); save(one); comes(lambda:"not saved" in said(one),True); expect("not saved: Always list it. It is" in said(one) and one.get_by_label("Hide it").is_checked(),"DZVIEW-6 a conflict about one drop zone: "+said(one)); save(one); comes(lambda:said(one),"Saved."); k = kept(); expect(hid in k["hiddenDzIds"] and (hid in [x["dzId"] for x in k["boards"]])!=listed,f"DZVIEW-6 one drop zone after a conflict: {k}")
        # Nothing is different from what the form was filled with, while another tab has saved. That is no success.
        def elsewhere(**new): s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],**new)))
        same = "Nothing was changed. This shows what Atlas holds now."; far = field("Farthest distance, miles"); was = far.input_value()
        for typed,other in ((True,600),(False,90)):
            if typed: far.fill("50"); far.fill(was)
            elsewhere(maxDistanceMi=other); save(home); comes(lambda:said(home)!="" and "Working" not in said(home),True); expect((said(home),far.input_value(),kept()["maxDistanceMi"])==(same,str(other),other),f"DZVIEW-6 nothing changed, typed {typed}: {said(home)} {far.input_value()}")
        choose(page,"Drop zone").select_option(label="Example Rain"); tick = one.get_by_label("Hide it")
        for typed,other in ((True,[900002]),(False,[])):
            if typed: tick.check(); tick.uncheck()
            elsewhere(hiddenDzIds=other); save(one); comes(lambda:said(one)!="" and "Working" not in said(one),True); expect((said(one),tick.is_checked(),kept()["hiddenDzIds"])==(same,bool(other),other),f"DZVIEW-6 nothing changed about one drop zone, typed {typed}: {said(one)}")
        # A position typed and then unticked is no change either, alone or beside one.
        spot = one.get_by_text("Use another position",exact=False); theirs = {"900002":dict(lat=12.01,lon=-30.51,label=None,icaoId=None)}
        for beside in (False,True):
            choose(page,"Drop zone").select_option(label="Example Rain"); spot.click(); one.get_by_label("Latitude",exact=True).fill("13"); spot.click()
            if beside: tick.check()
            elsewhere(dzOverrides=theirs); save(one); comes(lambda:said(one)!="" and "Working" not in said(one),True); first = said(one); expect("Its position" not in first and (("not saved: Hide it. It is" in first) if beside else first==same) and one.get_by_label("Latitude",exact=True).input_value()=="12.01",f"DZVIEW-6 a position typed and unticked: {first}")
            if beside: save(one); comes(lambda:said(one),"Saved."); expect(kept()["hiddenDzIds"]==[900002],"DZVIEW-6 what stood beside it is saved")
            expect(kept()["dzOverrides"]==theirs,f"DZVIEW-6 a position set elsewhere is removed: {kept()['dzOverrides']}"); elsewhere(dzOverrides={},hiddenDzIds=[]); reopen(); comes(lambda:page.evaluate("Object.keys(bur.data.settings.dzOverrides).length"),0)
        # Unticking one that was set still takes it out.
        elsewhere(dzOverrides=theirs); reopen(); comes(lambda:spot.locator("input").is_checked(),True); spot.click(); save(one); comes(lambda:said(one),"Saved."); expect(kept()["dzOverrides"]=={},"DZVIEW-6 a position taken out")
        s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],hiddenDzIds=[900009],boards=[dict(dzId=900003,name="Example Breeze")]))); reopen(); comes(lambda:page.evaluate("bur.data.settings.hiddenDzIds.length"),1)
        # One drop zone: hide it, list it always, and correct its position.
        pick = choose(page,"Drop zone"); pick.select_option(label="Example Hidden"); expect(one.get_by_label("Hide it").is_checked(),"DZVIEW-6 hidden shows"); one.get_by_label("Hide it").uncheck(); save(one); comes(lambda:said(one),"Saved."); expect(kept()["hiddenDzIds"]==[],"DZVIEW-6 shown again")
        pick.select_option(label="Example Doubtful"); expect(said(one)=="" and not one.get_by_label("Latitude",exact=True).is_visible(),"DZVIEW-6 another drop zone"); one.get_by_text("Use another position",exact=False).click(); one.get_by_label("Latitude",exact=True).fill("12.1"); save(one); expect("Longitude: enter a number" in said(one),"DZVIEW-6 half a position: "+said(one)); one.get_by_label("Longitude",exact=True).fill("-30.2"); one.get_by_label("Name of the place (optional)").fill("Example strip"); one.get_by_label("Airport code (optional)").fill("ZZZB"); save(one); comes(lambda:said(one),"Saved.")
        expect(kept()["dzOverrides"]=={"900007":dict(lat=12.1,lon=-30.2,label="Example strip",icaoId="ZZZB")} and pick.locator("option:checked").inner_text()=="Example Doubtful","DZVIEW-6 a corrected position: "+str(kept()["dzOverrides"]))
        pick.select_option("new"); one.get_by_label("Its number at Burble").fill("900050"); one.get_by_label("Its name").fill("Example Guest"); save(one); expect("Tick that first" in said(one),"DZVIEW-6 off the list: "+said(one)); one.get_by_text("Always list it",exact=False).click(); save(one); comes(lambda:said(one),"Saved."); expect(dict(dzId=900050,name="Example Guest") in kept()["boards"] and choose(page,"Drop zone").locator("option:checked").inner_text()=="Example Guest" and not one.get_by_label("Its name").is_visible(),"DZVIEW-6 one that is not on the list")
        # While a save is on its way, another drop zone does not take the form over.
        waiting = []; page.route("**/v1/burble/settings",lambda r:waiting.append(r)); was = pick.locator("option:checked").inner_text(); at = "Example Hidden"; pick.select_option(label=at); one.get_by_label("Hide it").check(); one.get_by_role("button",name="Save",exact=True).evaluate("b=>b.click()"); comes(lambda:(page.wait_for_timeout(50),len(waiting))[1],1)
        page.get_by_role("button",name="Change Example Doubtful").click(); expect("Still saving" in said(one) and pick.locator("option:checked").inner_text()==at,"DZVIEW-6 another drop zone during a save: "+said(one)); waiting.pop().continue_(); page.unroute("**/v1/burble/settings"); comes(lambda:said(one),"Saved."); expect(said(one)=="Saved.","DZVIEW-6 a save that comes back while the keyboard is on a Change button: "+said(one))
        one.get_by_label("Hide it").uncheck(); save(one); comes(lambda:kept()["hiddenDzIds"],[]); pick.select_option(label=was)
        expect(all(w in text(page) for w in ("What you changed","position corrected","always listed")),"DZVIEW-6 what was changed"); page.locator("#bur .tabs").get_by_text("Drop zones").click(); comes(lambda:len(lines(page)),8); expect({"Example Hidden","Example Doubtful","Example Guest"}<={l[0] for l in lines(page)} and "No position is known for it" in " ".join(line(page,"Example Guest")),f"DZVIEW-1 after the changes: {lines(page)}")
        page.set_viewport_size(dict(width=1440,height=900)); expect(len({r["x"] for r in page.locator("#bur .dz").evaluate_all("a=>a.map(n=>({x:n.getBoundingClientRect().x}))")})==1,"DZVIEW-6 one column"); page.set_viewport_size(dict(width=390,height=844))
        row(page,"Example Calm").locator("summary").click(); page.get_by_role("button",name="Change Example Calm").click(); expect(pick.locator("option:checked").inner_text()=="Example Calm" and page.evaluate("document.activeElement.tagName")=="SELECT","DZVIEW-6 from the row to its settings")
        # Atlas not answering, and no home position.
        page.route("**/v1/burble",lambda r:r.abort()); section(page,"Apps","Finance"); section(page,"Apps","Burble"); page.locator("#bur .tabs").get_by_text("Drop zones").click(); page.get_by_text("The settings could not be read again",exact=False).wait_for(); expect(len(lines(page))==8,"DZVIEW-5 Atlas not answering empties the list"); page.unroute("**/v1/burble")
        page.locator("#bur .tabs").get_by_text("Settings").click(); field("Home latitude").fill(""); field("Home longitude").fill(""); save(home); comes(lambda:said(home),"Saved."); field("Wind up to, kt").fill("16"); save(home); comes(lambda:kept()["preferences"]["maximumWindKt"],16); k = kept(); expect((k["homeLat"],k["homeLon"],k["preferences"]["maximumWindKt"])==(None,None,16),f"DZVIEW-6 the home position taken out, and wishes without one: {k} "+said(home)); every(page,"settings-no-home"); page.locator("#bur .tabs").get_by_text("Drop zones").click(); comes(lambda:title(page),"No home position is set"); expect(title(page)=="No home position is set" and set(words(page))=={"Not known"} and len(lines(page))==10 and line(page,"Example Guest"),"DZVIEW-5 no home: "+text(page)); every(page,"no-home")
        page.evaluate("fixedThings().find(x=>x.name==='Status').run()"); page.evaluate("fixedThings().find(x=>x.name==='Burble').run()"); page.locator("#bur .big").wait_for()   # as the search opens it
        # A hostile name is text.
        bring(url,places=[dict(name="<img src=x onerror=alert(1)>",dzId=1,lat=12.4,lon=-30.3)]); section(page,"Apps","Finance"); section(page,"Apps","Burble"); row(page,"<img").wait_for(); expect(not page.locator("#bur img").count(),"a name becomes part of the page")
        # Nothing is kept, and another sign-in has no such page.
        held = page.evaluate("JSON.stringify([location.href,document.title,{...localStorage},{...sessionStorage},document.cookie])"); expect(not any(w in held for w in ("12.34","Example","9000")),"DZVIEW-7 kept in the browser: "+held); page.locator("#bur .tabs").get_by_text("Settings").click(); field("Home latitude").fill("77.7"); page.click("#disconnect"); expect(page.evaluate("bur.parts===null&&bur.data===null&&bur.weather===null&&!burBox.children.length") and "Example" not in page.locator("main").evaluate("n=>n.textContent"),"DZVIEW-7 signing out leaves it")
        sign_in(page,url); section(page,"Apps","Burble"); page.locator("#bur .tabs").get_by_text("Settings").click(); expect(field("Home latitude").input_value()=="12.3456","DZVIEW-7 what was typed outlives the sign-in: "+field("Home latitude").input_value()); page.click("#disconnect")
        token = call(url,"identities",name="phone",scopes=["read"])["token"]; asked = []; page.on("request",lambda r:asked.append(r.url)); sign_in(page,url,token); section(page,"Apps"); page.locator("#apps").wait_for(state="attached"); expect(page.locator("#apps button").all_inner_texts()==["Job Search","GigCheck","Finance"] and not any("burble" in a for a in asked) and not page.evaluate("fixedThings().some(x=>x.name==='Burble')"),"DZVIEW-7 another sign-in"); page.close()

    # ---- The directory of load boards (BURBLE-05), from a made-up page on this computer. No home position is set.
    with fetching(source) as url:
        bring(url,settings=dict(OWN,homeLat=None,homeLon=None)); Weather.seen.clear(); page = fresh(url); section(page,"Apps","Burble"); page.locator("#bur .tabs").get_by_text("Load boards",exact=True).click()
        find = page.locator("#bur .find"); kept = lambda:[x["dzId"] for x in call(url,"burble")["settings"]["boards"]]; get = lambda name:find.get_by_role("button",name=name,exact=True); told = lambda:find.locator("[role=status]").inner_text(); named = lambda:find.locator(".board strong").all_inner_texts()
        find.get_by_text("A public directory lists",exact=False).wait_for(); expect("sees your internet address" in find.inner_text() and not find.locator("input").is_visible() and not Weather.seen,f"DIR-1 and DIR-6 before the press: {find.inner_text()} {Weather.seen}"); every(page,"directory-none")
        Weather.broken = ("/dzlist",); get("Get the directory").click(); find.get_by_text("status 503",exact=False).wait_for(); expect(not find.locator("input").is_visible(),"DIR-4 a failure"); Weather.broken = ()
        call(url,"burble") ; get("Get the directory").click(); find.get_by_text("Wait a minute",exact=False).wait_for(); expect(Weather.seen==["/dzlist.html"],f"DIR-1 asked again at once: {Weather.seen}")
    with fetching(source) as url:
        bring(url,settings=dict(OWN,homeLat=None,homeLon=None)); Weather.seen.clear(); page = fresh(url); section(page,"Apps","Burble"); page.locator("#bur .tabs").get_by_text("Load boards",exact=True).click(); find = page.locator("#bur .find"); get("Get the directory").click(); typed = find.get_by_label("Name of a drop zone"); typed.wait_for()
        seen = find.inner_text(); expect("Atlas read 65 boards on" in seen and "from Dec 31, 2026" in seen and "has not checked it" in seen and find.get_by_role("link",name="Fourway Solutions").get_attribute("href")=="https://www.fourway.org/dzlist.html" and Weather.seen==["/dzlist.html"],f"DIR-6 what is said: {seen} {Weather.seen}")
        typed.fill("field"); expect(told().startswith("The first 20 of 60") and len(named())==20,"DIR-5 many: "+told()); typed.fill("zzz"); expect("No drop zone in the directory" in told() and not named(),"DIR-5 none: "+told()); typed.fill("twice"); expect(named()==["Example Twice Number 6","Example Twice Number 7"],f"DIR-5 twice: {named()}")
        typed.fill("sons EX"); expect(len(named())==1 and "<b> &dz_id=1#" in named()[0] and not find.locator("b").count() and find.locator(".board a").get_attribute("href")=="https://dzm.burblesoft.com/jmp?dz_id=5",f"DIR-3 and DIR-5 accents, and a name is text: {named()}"); every(page,"directory")
        typed.fill("example"); add = find.locator(".board button").nth(0); expect(add.get_attribute("aria-label") is not None or add.evaluate("n=>!!n.ariaLabel"),"DIR-8 a button without a name"); typed.fill("twice"); first = find.locator(".board button").nth(0); first.focus()
        s = call(url,"burble"); call(url,"burble/settings",revision=s["revision"],settings=json.dumps(dict(s["settings"],maxDistanceMi=90))); page.keyboard.press("Enter"); comes(kept,[900003,6]); comes(lambda:first.inner_text(),"Remove")
        expect(kept()==[900003,6] and call(url,"burble")["settings"]["maxDistanceMi"]==90,f"DIR-5 added beside another change: {kept()}"); expect(comes(lambda:page.evaluate("document.activeElement.ariaLabel"),"Remove Example Twice from your boards, number 6")=="Remove Example Twice from your boards, number 6" and find.locator(".board button").nth(1).inner_text()=="Add","DIR-8 the keyboard loses its place: "+str(page.evaluate("document.activeElement.ariaLabel")))
        expect(page.locator("#bur .zones .board strong").all_inner_texts()==["Example Breeze","Example Twice"] and typed.input_value()=="twice","DIR-5 it stands with the boards"); page.keyboard.press("Enter"); comes(kept,[900003]); expect(comes(lambda:first.inner_text(),"Add")=="Add" and kept()==[900003],"DIR-5 taken off")
        # Typed in Settings and not saved, then several boards at once: all are kept, and what was typed can still be saved.
        go = lambda name:page.locator("#bur .tabs").get_by_text(name,exact=True).click(); go("Settings"); wind = page.locator("#bur").get_by_label("Wind up to, kt",exact=True); wind.fill("21"); go("Load boards"); typed.fill("field 0"); page.evaluate("[...document.querySelectorAll('#bur .find .board button')].slice(0,4).forEach(b=>b.click())"); comes(lambda:len(kept()),5); expect(kept()==[900003,1000,1001,1002,1003],f"DIR-5 several at once: {kept()}")
        go("Settings"); home = page.locator("#bur form").nth(0); home.get_by_role("button",name="Save").click(); comes(lambda:home.locator("[role=status]").inner_text(),"Saved."); expect(call(url,"burble")["settings"]["preferences"]["maximumWindKt"]==21 and len(kept())==5,"DIR-5 what was typed in Settings: "+home.locator("[role=status]").inner_text())
        go("Drop zones"); expect(row(page,"Example Field 00").count()==1,"DIR-5 an added one is listed, also without a home position")
        section(page,"Apps","Finance"); section(page,"Apps","Burble"); page.locator("#bur .tabs").get_by_text("Load boards",exact=True).click(); expect("Atlas read 65 boards on" in find.inner_text() and Weather.seen==["/dzlist.html"],"DIR-1 opened again"); page.click("#disconnect"); expect(not page.locator(".find").count(),"the directory outlives the sign-in")

    # ---- With weather.
    with fetching(source,slow=1) as url:
        bring(url); page = fresh(url,clock=True); section(page,"Apps","Burble"); comes(lambda:title(page),"Asking for the weather"); expect(title(page)=="Asking for the weather" and words(page)==["Not known"]*5,"DZVIEW-5 waiting: "+text(page)); comes(lambda:title(page).startswith("Weather from"),True); tomorrow(page)
        got = {l[0].split(" with")[0]:l[1] for l in lines(page)}; expect(got=={"Example Rain":"No-Go","Example Silence":"Not known","Example Gap":"Not known","Example Breeze":"Good · 78","Example Calm":"Excellent · 100"} and [l[1] for l in lines(page)][0]=="No-Go",f"DZVIEW-1 words and scores: {lines(page)}")
        expect([w.split(" · ")[0] for w in words(page)]==["No-Go","Not known","Not known","Good","Excellent"],f"DZVIEW-1 the order: {words(page)}"); expect("Active precipitation forecast." in line(page,"Example Rain") and "The forecast lacks the visibility for some of the hours that count." in line(page,"Example Gap") and "takes off the most" in " ".join(line(page,"Example Breeze")),f"DZVIEW-3 the reasons: {lines(page)}")
        seen = text(page); expect("3 stations gave no position and are left out. A low cloud over one of them goes unseen here." in seen and re.search(r"Fetched\n.+less than a minute old|Fetched\n.+ old",seen) and seen.count("answered")==2,"DZVIEW-4 "+seen[:900])
        row(page,"Example Calm").locator("summary").click(); inside = row(page,"Example Calm").inner_text(); expect(all(w in inside for w in ("100 of 100 points","25 of 25","ZZZA","guessed from the forecast","reported")),"DZVIEW-2 the figures: "+inside); every(page,"weather")
        order = choose(page,"Start with"); order.select_option("best"); expect(words(page)[0]=="Excellent · 100" and words(page)[-1]=="No-Go","DZVIEW-1 the best first"); order.select_option("near"); expect(lines(page)[0][0]=="Example Calm","DZVIEW-1 the nearest first"); order.select_option("first")
        expect(not any(w in p for p in Weather.seen for w in ("12.35","12.34","30.43","Example")),"the home position leaves Atlas"); asked = len(Weather.seen)
        # By keyboard, and it stays where it was while the weather gets old by itself.
        calm = row(page,"Example Calm").locator("summary"); calm.focus(); page.keyboard.press("Enter"); page.wait_for_timeout(100); expect(row(page,"Example Calm").get_attribute("open") is not None,"DZVIEW-8 the keyboard opens a row"); page.clock.fast_forward(21*60*1000); comes(lambda:title(page),"This weather is old")
        expect(title(page)=="This weather is old" and [w for w in words(page) if w!="Not known"]==["No-Go"] and not GOOD.search(text(page).split("What did come")[0]) and "20 minutes old or more" in text(page),"DZVIEW-3 old weather: "+text(page)); expect(page.evaluate("document.activeElement.tagName+document.activeElement.parentElement.dz")=="SUMMARY900001" and row(page,"Example Calm").get_attribute("open") is not None,"DZVIEW-8 a redraw loses the place")
        expect(len(Weather.seen)==asked,"an open page asks by itself"); every(page,"old")
        # Coming back to a page that was hidden looks at the clock at once.
        page.get_by_role("button",name="Ask again").click(); comes(lambda:title(page).startswith("Weather from"),True); page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true})"); page.clock.fast_forward(21*60*1000); page.wait_for_timeout(100)
        back = page.evaluate("(()=>{const title=()=>document.querySelector('#bur .big').textContent,before=title();delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));return [before,title()]})()"); expect(back[0].startswith("Weather from") and back[1]=="This weather is old",f"DZVIEW-3 coming back to the page: {back}")
        # A device clock set back does not keep the weather young.
        page.get_by_role("button",name="Ask again").click(); comes(lambda:title(page).startswith("Weather from"),True); turn = lambda hours:page.clock.set_system_time(datetime.fromtimestamp(page.evaluate("Date.now()")/1000+hours*3600,timezone.utc)); turn(-1); page.clock.fast_forward(21*60*1000); comes(lambda:title(page),"This weather is old"); expect(title(page)=="This weather is old","DZVIEW-3 the clock was set back: "+title(page))
        turn(1)
        # Forecasts of different ages.
        page.get_by_role("button",name="Ask again").click(); comes(lambda:title(page).startswith("Weather from"),True); page.evaluate("bur.weather.got.fetchedAt[900003]-=25*60000;drawBur()"); expect(title(page)=="Part of this weather is old" and line(page,"Example Breeze")[1]=="Not known" and line(page,"Example Calm")[1]=="Excellent · 100" and "nothing" not in text(page),"DZVIEW-4 two ages: "+text(page)); every(page,"partly-old"); page.evaluate("bur.weather.got.fetchedAt[900003]+=25*60000;drawBur()")
        # An open row shows a newer report of the same station.
        row(page,"Example Calm").locator("summary").click(); inside = row(page,"Example Calm").inner_text(); page.evaluate("bur.weather.got.metars.find(m=>m.icaoId==='ZZZA').obsTime+=300;drawBur()"); expect("reported" in inside and row(page,"Example Calm").inner_text()!=inside,"DZVIEW-2 an old report time stays: "+inside)
        page.route("**/v1/burble/weather*",lambda r:r.abort()); page.get_by_role("button",name="Ask again").click(); page.get_by_text("Atlas could not be asked again",exact=False).wait_for(); expect(len(lines(page))==5,"DZVIEW-5 a failed refresh empties the list"); page.unroute("**/v1/burble/weather*"); page.get_by_role("button",name="Ask again").click(); comes(lambda:title(page).startswith("Weather from"),True); comes(lambda:page.evaluate("bur.asking"),False); expect(title(page).startswith("Weather from") and "could not be asked" not in text(page),"asking again: "+title(page))
        # Asked for nothing: Atlas does not give the weather at all.
        page.route("**/v1/burble/weather*",lambda r:r.fulfill(status=503,json=dict(detail="The weather is already being fetched. Try again in half a minute"))); page.evaluate("bur.weather=null;burAsk()"); comes(lambda:title(page),"Atlas did not give the weather"); expect(title(page)=="Atlas did not give the weather" and set(words(page))=={"Not known"} and page.get_by_role("button",name="Try again").is_visible(),"DZVIEW-5 refused: "+text(page))
        # Two days later the chosen day is over, and the list moves on.
        page.unroute("**/v1/burble/weather*"); page.clock.fast_forward(48*3600*1000); days = "[burDay(0),burDay(1)]"; comes(lambda:choose(page,"Day").input_value() in page.evaluate(days),True); expect(choose(page,"Day").input_value() in page.evaluate(days),"DZVIEW-1 the chosen day is over: "+repr(choose(page,"Day").input_value())); page.close()
        # The answer to a request from before a save is not used, and nothing older either.
        page = fresh(url); asked,first = [],[]; page.on("request",lambda r:asked.append(r.url) if "burble/weather" in r.url else None); page.route("**/v1/burble/weather*",lambda r:first.append(r) if not first else r.continue_())
        section(page,"Apps","Burble"); comes(lambda:(page.wait_for_timeout(50),len(first))[1],1); page.locator("#bur .tabs").get_by_text("Settings").click(); one = page.locator("#bur form").nth(1); choose(page,"Drop zone").select_option(label="Example Faraway"); one.get_by_text("Always list it",exact=False).click(); one.get_by_role("button",name="Save").click(); comes(lambda:one.locator("[role=status]").inner_text(),"Saved.")
        expect(len(asked)==1,f"DZVIEW-5 two requests at once: {asked}"); page.locator("#bur .tabs").get_by_text("Drop zones").click(); Weather.slow = 0; early = first[0].fetch(); first[0].fulfill(response=early); comes(lambda:title(page).startswith("Weather from"),True)
        expect(page.evaluate("JSON.stringify(bur.weather.request.boardDzIds)")=="[900003,900006]" and len(asked)==2 and "No forecast came" not in " ".join(line(page,"Example Faraway")),f"DZVIEW-5 an answer for older settings is used: {line(page,'Example Faraway')} {len(asked)}")
        # After a save the old answer is gone before the new one is here.
        held = []; page.unroute("**/v1/burble/weather*"); page.route("**/v1/burble/weather*",lambda r:held.append(r)); page.locator("#bur .tabs").get_by_text("Settings").click(); choose(page,"Drop zone").select_option(label="Example Doubtful"); one.get_by_text("Always list it",exact=False).click(); one.get_by_role("button",name="Save").click(); comes(lambda:one.locator("[role=status]").inner_text(),"Saved."); comes(lambda:(page.wait_for_timeout(50),len(held))[1],1); page.locator("#bur .tabs").get_by_text("Drop zones").click()
        expect(title(page)=="Asking for the weather" and set(words(page))=={"Not known"},"DZVIEW-3 weather from before a save: "+str(lines(page)))
        # That request is still running at the next save, and its answer comes before the settings are read again.
        reads = []; page.route("**/v1/burble",lambda r:reads.append(r)); page.locator("#bur .tabs").get_by_text("Settings").click(); choose(page,"Drop zone").select_option(label="Example Hidden"); one.get_by_text("Hide it").click(); one.get_by_role("button",name="Save").click(); comes(lambda:one.locator("[role=status]").inner_text(),"Saved.")
        page.locator("#bur .tabs").get_by_text("Drop zones").click(); held[0].continue_(); comes(lambda:page.evaluate("bur.asking"),False); late = [title(page),line(page,"Example Hidden")]; expect(late[0]=="No weather yet" and "has not come yet" in text(page),f"DZVIEW-5 a late answer is used: {late}")
        page.unroute("**/v1/burble/weather*"); reads[0].continue_(); comes(lambda:title(page).startswith("Weather from"),True); expect(line(page,"Example Hidden")[1]=="Excellent · 100","DZVIEW-5 the answer after a late one: "+str(line(page,"Example Hidden"))); page.close()
    # Burble opened again and again during one slow fetch.
    with fetching(source,slow=3) as url:
        bring(url); page = fresh(url); asked = []; page.on("request",lambda r:asked.append(r.url) if "burble/weather" in r.url else None)
        for _ in range(4): section(page,"Apps","Burble"); page.wait_for_timeout(200); section(page,"Apps","Finance")
        section(page,"Apps","Burble"); comes(lambda:title(page).startswith("Weather from"),True,20); expect(title(page).startswith("Weather from") and len(asked)==1,f"DZVIEW-5 opened five times during one fetch: {title(page)} {len(asked)}")
        # Coming back to Apps, and Refresh, read the settings again. The weather that is there stays, and nobody is asked for it.
        for how in (lambda:(section(page,"Status"),section(page,"Apps")),lambda:page.click("#connect")):
            with page.expect_response("**/v1/burble"): how()
            page.wait_for_timeout(400); expect(title(page).startswith("Weather from") and len(asked)==1,f"DZVIEW-5 coming back asks for the weather again: {title(page)} {len(asked)}")
        # The same sign-in is entered again while Atlas is being asked. The answer is refused, and the button comes back.
        held = []; page.route("**/v1/burble/weather*",lambda r:held.append(r)); page.get_by_role("button",name="Ask again").click(); comes(lambda:(page.wait_for_timeout(50),len(held))[1],1); page.evaluate("t=>{document.querySelector('#token').value=t;document.querySelector('#connect').onclick()}",TOKEN); held[0].continue_(); page.unroute("**/v1/burble/weather*")
        button = lambda:page.evaluate("[bur.running,bur.asking,bur.parts?.ask.textContent]"); comes(button,[None,False,"Ask again"]); expect(button()==[None,False,"Ask again"],f"DZVIEW-5 the button stays: {button()}"); page.close()
    # One reason for every row: the stations fail on a morning there, and the hours that count are over where the drop zones are. A station counts for today only.
    hour = datetime.now(timezone.utc).hour
    for name,broken,there,want in (("shared-stations",("/data",),8,"The reports of weather stations nearby are missing, so a low cloud could go unseen."),("shared-hours",(),18,"The hours that count, 10:00 to 16:00, are over there.")):
        ahead = (there-hour+11)%24-11; east = 15*ahead-.3; calm = [dict(name=f"Example Calm {n}",dzId=900100+n,lat=12.5+n/10,lon=east) for n in range(3)]
        with fetching(source,broken) as url:
            bring(url,dict(homeLat=12.4,homeLon=east),calm); page = b.new_page(viewport=dict(width=390,height=844),timezone_id=f"Etc/GMT{-ahead:+d}"); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); section(page,"Apps","Burble"); comes(lambda:title(page) not in ("Asking for the weather","No weather yet"),True); choose(page,"Day").select_option(index=0)
            seen = text(page); expect(words(page)==["Not known"]*3 and seen.count(want)==1 and "Not known for every drop zone listed. "+want in seen,f"DZVIEW-3 {name}: {seen}"); row(page,"Example Calm 1").locator("summary").click(); expect(want in row(page,"Example Calm 1").inner_text(),f"DZVIEW-3 {name} in the row: "+row(page,"Example Calm 1").inner_text()); every(page,name); page.close()
    for name,broken,want in (("stations",("/data",),"Part of the weather is missing"),("forecast",("/v1",),"No forecast came"),("both",("/",),"Neither weather service answered")):
        with fetching(source,broken) as url:
            bring(url); page = fresh(url); section(page,"Apps","Burble"); comes(lambda:title(page),want); tomorrow(page); seen = text(page)
            expect(title(page)==want and "refused with status 503" in seen and (name=="stations" or not GOOD.search(seen)) and len(lines(page))==5,f"DZVIEW-5 {name} fails: "+seen); expect(name=="stations" and "Excellent · 100" in words(page) and "a low cloud could go unseen" not in seen or name!="stations" and set(words(page))<={"Not known","No-Go"},f"DZVIEW-3 {name} fails: {words(page)}")      # tomorrow goes by its forecast
            expect(name=="forecast" or "Stations left out\nnot known" in seen,f"DZVIEW-4 {name}: stations left out"); every(page,"failed-"+name); page.close()
    expect(not any(w in m for m in logged for w in ("Example","12.34")),f"DZVIEW-7 the console: {logged}"); expect(not errors,str(errors))
fake.shutdown()
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Burble shows off, waiting, fresh, old, partial and failed weather honestly and saves its settings, at 4 widths in 2 themes")
