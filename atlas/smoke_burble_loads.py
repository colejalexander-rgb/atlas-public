"""BURBLE-06 in Chromium: load boards drawn inside Atlas. Every drop zone and person is made up and Burble is a server on this computer."""
import base64, json, os, subprocess, sys, tempfile, threading, time, urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#bur button,#bur summary,#bur a')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"
DZ = 900001

class Burble(BaseHTTPRequestHandler):
    seen,code = [],200
    def log_message(self,*a): pass
    def send(self,code,body):
        self.send_response(code); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        Burble.seen.append(self.path); dz = parse_qs(urlsplit(self.path).query)["dz_id"][0]
        config = base64.b64encode(json.dumps(dict(jm_max_columns="6",jm_display_building_time="0")).encode()).decode()
        self.send(Burble.code,f'<script>var js_vars = {{ dz_id : {dz}, config : "{config}" }}</script>'.encode())
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); Burble.seen.append(self.path)
        row = lambda n,status,minutes:dict(id=str(n),name=f"Otter {n}",status=status,time_left=minutes,expected_take_off=1,max_slots=22,reserve_slots=1,slots=dict(public_slots=17),groups=[[dict(name="Made Up <b>Person</b>",jump="Sport")]])
        self.send(Burble.code,json.dumps(dict(success=True,loads=[row(3,"Departed",0),row(4,"On Call",14),row(5,"Building",30),row(6,"On Call",44),row(7,"On Call",60),[]])).encode())

START = "import sys,uvicorn,app,storage,burble_loads as b; b.BOARD=b.DATA=sys.argv[2]; storage.READ_WAIT=storage.WRITE_WAIT; uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[1]),log_level='critical')"
fake = ThreadingHTTPServer(("127.0.0.1",0),Burble); fake.daemon_threads = True; threading.Thread(target=fake.serve_forever,daemon=True).start(); source = f"http://127.0.0.1:{fake.server_port}"
with browser() as b, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    import socket
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-B","-c",START,str(port),source],env={**os.environ,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":TOKEN},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            try: urllib.request.urlopen(url+"/v1/health").close(); break
            except OSError: time.sleep(.1)
        def call(path,**body):
            r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"r{time.time_ns()}")).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
            with urllib.request.urlopen(r,timeout=30) as a: return json.load(a)
        call("burble/import",settings=json.dumps(dict(boards=[dict(dzId=DZ,name="Example Calm with a rather long name on the Eastern Shore")])),places=json.dumps([dict(name="Example Calm",dzId=DZ)]),replace=True)
        errors = []; page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); section(page,"Apps","Burble")
        tab = lambda name:page.locator("#bur .tabs").get_by_text(name,exact=True).click(); bur = page.locator("#bur"); tab("Load boards")
        bur.get_by_role("button",name="Show boards inside Atlas").wait_for(); expect(not Burble.seen,f"LOADS-1 asked while off: {Burble.seen}")
        bur.get_by_role("button",name="Show boards inside Atlas").click(); card = page.locator("#bur .board").first; card.get_by_text("Otter 4").wait_for()
        shown = lambda:card.locator(".load summary").evaluate_all("a=>a.filter(n=>n.checkVisibility()).map(n=>n.innerText.replace(/\\s+/g,' '))")
        expect(shown()==["Otter 4 On Call · 14 min 4 places open"],f"LOADS-4 a phone shows the next load: {shown()}")
        expect("Made Up" not in card.inner_text(),"LOADS-5 names before a load is opened")
        card.locator("summary").first.click(); expect("Made Up <b>Person</b> · Sport" in card.inner_text() and not card.locator("li b").count(),"LOADS-5 names of an opened load, as text: "+card.inner_text())
        expect(card.get_by_role("link",name="Open load board of Example Calm").get_attribute("href").endswith(f"dz_id={DZ}"),"LOADS-4 the way round")
        card.get_by_role("button",name="Later loads").click(); expect(len(shown())==4 and shown()[1]=="Otter 5 Building 4 places open",f"LOADS-4 later loads: {shown()}")
        card.get_by_role("button",name="Later loads").click(); page.set_viewport_size(dict(width=1440,height=900)); expect(len(shown())==3,f"LOADS-4 a wide screen shows three: {shown()}")
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"LOADS-7 {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"LOADS-7 {width}: too small {page.evaluate(SMALL)}"); picture(page,f"burble-loads-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844)); tab("Drop zones"); page.locator("#bur .dz").get_by_text("Next load: Otter 4 · On Call · 14 min").wait_for()
        # Time passes on the page only: the reading goes old and then is not shown.
        tab("Load boards"); n = len(Burble.seen); age = lambda seconds:page.evaluate("s=>{for(const c of bur.loads.values()){c.age=s;c.got=Date.now();c.next=Date.now()+1e7}drawBur()}",seconds)
        age(400); expect("Old: read 6 minutes ago" in card.inner_text() and "14 min" not in card.inner_text() and "Made Up" not in card.inner_text(),"LOADS-6 old: "+card.inner_text())
        age(1900); expect("Burble is not answering" in card.inner_text() and "Otter" not in card.inner_text(),"LOADS-6 too old: "+card.inner_text())
        expect(len(Burble.seen)==n,"LOADS-3 asked again within the minute")
        # Leaving Burble or putting the page away drops the names, and an empty reading that is old says so.
        names = lambda:page.evaluate("[...bur.loads.values()].flatMap(c=>c.loads||[]).flatMap(l=>l.people).length")
        again = lambda:page.evaluate("for(const c of bur.loads.values())c.next=0;burReadBoards()")
        again(); comes(lambda:names()>0,True); expect(names()>0,"LOADS-5 names are there to drop"); section(page,"Apps","Finance"); expect(comes(names,0)==0,f"LOADS-5 names kept after leaving Burble: {names()}")
        section(page,"Apps","Burble"); comes(lambda:names()>0,True); hide = "v=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>v});document.dispatchEvent(new Event('visibilitychange'))}"
        page.evaluate(hide,True); expect(names()==0 and "Made Up" not in page.evaluate("document.querySelector('#bur').textContent"),"LOADS-5 names kept while hidden"); page.evaluate(hide,False); tab("Drop zones")
        page.evaluate("for(const c of bur.loads.values()){Object.assign(c,{state:'failed',loads:[],age:1680,got:Date.now(),next:Date.now()+1e7})}drawBur()")
        said = page.locator("#bur .dz summary").first.inner_text(); expect("No loads on the board." in said and "Old: read 28 minutes ago" in said,"LOADS-6 an old empty row: "+said)
        page.evaluate("for(const c of bur.loads.values())Object.assign(c,{state:'ok',age:0,got:Date.now(),loads:[{name:'Otter 1',status:'Departed',minutes:null,open:0,people:[]}]});drawBur()")
        said = page.locator("#bur .dz summary").first.inner_text(); expect("All loads have left." in said and "Next load" not in said,"LOADS-4 all loads have left: "+said); tab("Load boards")
        page.get_by_role("button",name="Stop showing boards inside Atlas").click(); page.get_by_role("button",name="Show boards inside Atlas").wait_for(); n = len(Burble.seen); page.wait_for_timeout(5500)
        expect(len(Burble.seen)==n and not page.locator("#bur .load").count() and "outside Atlas" in bur.inner_text(),"LOADS-1 off again")
        expect(not errors,f"errors: {errors}")
    finally: p.terminate(); p.wait(timeout=10)
fake.shutdown()
print("\n".join(problems) or "smoke_burble_loads passed"); sys.exit(1 if problems else 0)
