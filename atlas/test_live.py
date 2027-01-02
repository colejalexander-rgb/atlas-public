"""LIVE-01: what was written is told, only when it was kept, and the computer's own figures are read or unknown, never zero."""
import asyncio, json, os, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("ATLAS_DB",os.path.join(tempfile.mkdtemp(),"live.db"))
import app, core, live, storage
from acceptance import serve
from core import store
from fastapi.testclient import TestClient
from isolation import isolate

TOKEN = "test-live-owner-"*3

class Written(unittest.TestCase):
    def since(self,work):
        with store() as c: pass
        before,_ = storage.written_since(None)
        try: work()
        except RuntimeError: pass
        return storage.written_since(before)[1]
    def test_a_write_is_told_by_its_tables(self):
        def work():
            with store() as c: c.execute("INSERT OR REPLACE INTO project_memory VALUES('a',1,'x')")
        self.assertEqual(self.since(work),["project_memory"])
    def test_nothing_kept_is_not_told(self):
        def rolled_back():
            with store() as c: c.execute("INSERT OR REPLACE INTO project_memory VALUES('b',1,'x')"); raise RuntimeError
        def no_row():
            with store() as c: c.execute("DELETE FROM project_memory WHERE project='nobody'")
        def only_read():
            with store(False) as c: c.execute("SELECT * FROM project_memory").fetchall()
        for work in (rolled_back,no_row,only_read): self.assertEqual(self.since(work),[],work.__name__)

class Figures(unittest.TestCase):
    def test_read_from_the_computer(self):
        with tempfile.TemporaryDirectory() as d, patch.object(live,"ROOT",Path(d)):
            root = Path(d); (root/"proc").mkdir(); (root/"sys/class/hwmon/h0").mkdir(parents=True)
            (root/"proc/meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
            (root/"sys/class/hwmon/h0/name").write_text("k10temp\n"); (root/"sys/class/hwmon/h0/temp1_input").write_text("52000\n")
            live._ticks.clear()
            (root/"proc/stat").write_text("cpu 100 0 0 100 0 0 0 0\n"); self.assertIsNone(live.cpu(10))
            (root/"proc/stat").write_text("cpu 175 0 0 125 0 0 0 0\n"); self.assertEqual(live.cpu(11),75)
            self.assertEqual((live.memory(),live.temperature()),(75,52))
    def test_unread_is_unknown(self):
        with tempfile.TemporaryDirectory() as d, patch.object(live,"ROOT",Path(d)), patch.object(live,"_last",None):
            self.assertEqual(live.sample(),dict(cpu=None,memory=None,temp=None,read=None,write=None,received=None,sent=None))

class Held(unittest.TestCase):
    def test_whole_drives_only_and_the_last_hour_in_memory(self):
        with tempfile.TemporaryDirectory() as d, patch.object(live,"ROOT",Path(d)), patch.object(live,"_held",type(live._held)(maxlen=live._held.maxlen)):
            root = Path(d); (root/"proc").mkdir()
            (root/"sys/block/sda/device").mkdir(parents=True); (root/"sys/block/dm-0").mkdir()
            def disks(read,written):
                (root/"proc/diskstats").write_text("".join(f"8 0 {n} 1 0 {read} 0 1 0 {written} 0 0 0 0\n" for n in ("sda","sda1","dm-0","loop0")))
            (root/"proc/meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
            disks(0,0); (root/"proc/stat").write_text("cpu 100 0 0 100 0 0 0 0\n")
            with patch.object(live.time,"monotonic",return_value=100): before = live.hold(None)
            self.assertEqual(len(live._held),0)      # the first has nothing to be an average since
            disks(1000,2000); (root/"proc/stat").write_text("cpu 175 0 0 125 0 0 0 0\n")
            with patch.object(live.time,"monotonic",return_value=105), patch.object(live.core,"now",return_value=1_000_000): before = live.hold(before)
            self.assertEqual(live._held[0][1],(75,75,None,102400,204800,None,None))
            with patch.object(live.time,"monotonic",return_value=900): live.hold(before)      # after a sleep
            self.assertEqual(len(live._held),1)
            with patch.object(live.core,"now",return_value=1_000_060): h = live.recent("10m")
            self.assertEqual((len(h["points"]),h["step"]),(120,5))
            seen = [p for p in h["points"] if p["cpu"] is not None]
            self.assertEqual([(p["cpu"],p["read"],p["write_max"]) for p in seen],[(75,102400,204800)])      # every other step is a gap, not zero
            with patch.object(live.core,"now",return_value=1_000_060): self.assertEqual(len(live.recent("1h")["points"]),360)
            self.assertEqual(live._held.maxlen*live.EVERY,3600)
            # The live figures, over the last half second or more.
            live._disks.clear(); disks(1000,2000)
            self.assertEqual(live.drives(50),(None,None))
            disks(2000,2000); self.assertEqual(live.drives(51),(512000,0))
    def test_read_at_the_middle_of_each_step(self):
        for now in (0,1,2.4,2.5,4.9,1_000_003.7):
            wait = live.pause(now)
            self.assertAlmostEqual((now+wait)%live.EVERY,live.EVERY/2,6)
            self.assertTrue(1<wait<=live.EVERY+1,(now,wait))

class Network(unittest.TestCase):
    """MON-11. What the network program sends."""
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        os.environ.update(ATLAS_DB=d.name+"/n.db",ATLAS_OWNER_TOKEN=TOKEN)
        self.clock,self.tick = 2_000_000_000.0,500.0
        for where,name,value in ((core,"now",lambda:self.clock),(live.time,"monotonic",lambda:self.tick),(live,"booted",lambda:self.clock-1000-self.tick),
                                 (live,"_net",None),(live,"_speed",None),(live,"_last",None)):
            p = patch.object(where,name,value); p.start(); self.addCleanup(p.stop)
        self.http = TestClient(app.app,base_url="http://localhost")
        self.reporter,self.reader = self.issue("box-reporter","report"),self.issue("phone","read")
    def issue(self,name,*scopes):
        return self.http.post("/v1/identities",headers={"Authorization":"Bearer "+TOKEN},json=dict(request_id="i-"+name,name=name,scopes=scopes)).json()["token"]
    def send(self,received,sent,token=None,off=0,card="enp3s0"):
        return self.http.post("/v1/live/network",headers={"Authorization":"Bearer "+(token or self.reporter)},
                              json=dict(uptime_s=1000+self.tick+off,cards={card:[received,sent]})).status_code
    def later(self,seconds): self.tick += seconds; self.clock += seconds
    def now(self): return live.network(self.tick)
    def test_speeds_come_from_two_readings_and_end_when_it_is_quiet(self):
        self.assertEqual((self.send(1000,500),self.now()),(200,(None,None)))
        self.later(1); self.assertEqual((self.send(3000,600),self.now()),(200,(2000,100)))
        self.assertEqual((self.send(3000,600),self.now()),(200,(2000,100)),"the same one sent again changes nothing")
        self.later(live.STALE+1); self.assertEqual(self.now(),(None,None))
        self.assertEqual((self.send(9000,900),self.now()),(200,(None,None)),"a pause is not averaged over")
        self.later(1); self.send(10,10); self.assertEqual(self.now(),(None,None),"a count that started over")
        self.later(1); self.send(20,20,card="eth9"); self.assertEqual(self.now(),(None,None),"another card")
    def test_only_a_report_sign_in_of_this_computer_is_taken(self):
        self.assertEqual(self.send(1,1,token="wrong"*8),401)
        self.assertEqual(self.send(1,1,token=self.reader),403)
        self.assertEqual(self.send(1,1,off=live.SAME_BOOT+5),409)
        with patch.object(live,"booted",return_value=None): self.assertEqual(self.send(1,1),409)
        self.assertIsNone(live._net)
        self.assertEqual(self.send(1,1,token=TOKEN),200)
    def test_nothing_is_written_and_an_update_is_not_held_back(self):
        import follow
        with store() as c: pass
        before,_ = storage.written_since(None)
        with patch.object(follow,"_page",None):
            for n in range(3): self.assertEqual(self.send(n,n),200); self.later(1)
            self.assertIsNone(follow._page)
        self.assertEqual(storage.written_since(before)[1],[])
    def test_the_short_graphs_average_between_the_programs_own_readings(self):
        with patch.object(live,"_held",live.deque()), patch.object(live,"ticks",lambda:(0,0)), patch.object(live,"counters",lambda:None):
            self.send(0,0); before = live.hold(None)
            self.later(1); self.send(100,10); self.later(live.EVERY-1); self.send(5000,500)
            live.hold(before)
            self.assertEqual(live._held[-1][1][-2:],(1000,100))
            self.later(live.EVERY); live.hold((self.tick-live.EVERY,None,None,live._net))
            self.assertEqual(live._held[-1][1][-2:],(None,None),"the program went quiet")

class Stream(unittest.TestCase):
    def test_served_to_a_signed_in_page_only_and_freed_when_it_closes(self):
        with tempfile.TemporaryDirectory() as d:
            p,port = serve(d,{**os.environ,"ATLAS_DB":d+"/t.db","ATLAS_OWNER_TOKEN":TOKEN},patient=True)
            def ask(token=TOKEN):
                return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/live",headers={"Authorization":"Bearer "+token}),timeout=20)
            try:
                with self.assertRaises(urllib.error.HTTPError) as no: ask("wrong"*8)
                self.assertEqual(no.exception.code,401)
                for _ in range(live.MOST+3):      # more than may be open at once, one after the other
                    with ask() as r:
                        self.assertEqual(r.headers["content-type"].split(";")[0],"text/event-stream")
                        self.assertIsNone(r.headers["content-encoding"])
                        self.assertEqual(r.readline(),b"event: now\n")
                        self.assertEqual(set(json.loads(r.readline()[6:])),{"cpu","memory","temp","read","write","received","sent"})
            finally: p.terminate(); p.wait(timeout=10)
    def test_a_stop_does_not_wait_for_open_pages(self):
        with tempfile.TemporaryDirectory() as d, socket.socket() as free:
            free.bind(("127.0.0.1",0)); port = free.getsockname()[1]; free.close()
            command = [sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)]      # with no limit on the wait, as the Dockerfile starts it
            p = subprocess.Popen(command,cwd=Path(live.__file__).parent,env={**os.environ,"ATLAS_DB":d+"/t.db","ATLAS_OWNER_TOKEN":TOKEN},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                for _ in range(200):
                    try: r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/live",headers={"Authorization":"Bearer "+TOKEN}),timeout=20); break
                    except urllib.error.URLError: time.sleep(.1)
                with r:
                    r.readline(); p.terminate(); p.wait(timeout=8)
            finally: p.kill(); p.wait()
    def test_the_places_cannot_all_be_taken_at_once_and_only_the_owner_hears_of_writes(self):
        async def run():
            with patch.object(live,"who",return_value="phone"):
                got = await asyncio.gather(*(live.live("Bearer x") for _ in range(30)),return_exceptions=True)
            held = [r for r in got if isinstance(r,live.Placed)]
            with patch.object(live,"who",return_value="owner"): mine = await live.live("Bearer x")
            for r in [*held,mine]: live.leave(r.owner)
            with patch.object(live,"TICK",0):
                other = live.stream("Bearer x",False); await anext(other)
                with store() as c: c.execute("INSERT OR REPLACE INTO project_memory VALUES('c',1,'x')")
                told = [await anext(other) for _ in range(3)]; await other.aclose()
            return len(held),told
        held,told = asyncio.run(run())
        self.assertEqual((held,live._open,live._others),(live.OTHERS,0,0))
        self.assertFalse([x for x in told if "project_memory" in x])
    def test_ends_with_the_sign_in(self):
        async def run():
            with patch.object(live,"CHECK",0), patch.object(live,"TICK",0), patch.object(live,"still",side_effect=[True,False]):
                return [x async for x in live.stream("Bearer x",True)]
        said = asyncio.run(run())
        self.assertEqual(len(said),1)

if __name__=="__main__": unittest.main()
