"""Host reporter against a made-up machine and a real sandbox Atlas."""
import json, os, re, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
TOOL = HERE/"reporter.py"
OWNER = "reporter-owner-token-"*2
AT = "@"      # in a unit's name, and never written whole, or it reads as an address

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Reporter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        cls.base = f"http://127.0.0.1:{port}"
        env = {**os.environ,"ATLAS_DB":d.name+"/r.db","ATLAS_OWNER_TOKEN":OWNER}
        env.pop("ATLAS_LIVE_STATUS",None)
        p = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],
                             cwd=HERE.parent/"atlas",env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.addClassCleanup(lambda:(p.terminate(),p.wait()))
        for _ in range(100):
            try: urllib.request.urlopen(cls.base+"/v1/health").close(); break
            except OSError: time.sleep(.05)
        cls.token = cls.api("identities",dict(request_id="i",name="box-reporter",scopes=["report"]))["token"]

    @classmethod
    def api(cls,path,body=None,token=OWNER):
        r = urllib.request.Request(cls.base+"/v1/"+path,data=body and json.dumps(body).encode(),
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r) as f: return json.load(f)

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.root = self.dir/"root"
        self.put("proc/uptime","900.55 100.0\n")
        self.put("proc/meminfo","MemTotal: 8000000 kB\nMemFree: 100 kB\nMemAvailable: 6000000 kB\n")
        self.put("proc/stat","cpu  100 0 100 800 0 0 0 0 0 0\n")
        self.put("sys/class/hwmon/hwmon0/name","coretemp\n")
        self.put("sys/class/hwmon/hwmon0/temp1_input","51000\n")
        self.put("sys/class/hwmon/hwmon1/name","nvme\n")
        self.put("sys/class/hwmon/hwmon1/temp1_input","70000\n")
        self.secret = self.dir/"token"
        self.secret.write_text(self.token+"\n"); self.secret.chmod(0o600)

    def put(self,path,text):
        p = self.root/path; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(text)
    def run_tool(self,*args,ok=True,base=None):
        r = subprocess.run([sys.executable,str(TOOL),"--id","box","--base",base or self.base,"--token-file",str(self.secret),
            "--root",str(self.root),*map(str,args)],capture_output=True,text=True)
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
        self.assertNotIn(self.token,r.stdout+r.stderr); self.assertNotIn("Traceback",r.stderr)
        return r.stdout+r.stderr
    def show(self,*args): return json.loads(self.run_tool("--print",*args))
    def shown(self): return [s for s in self.api("status")["sources"] if s["id"]=="box"][0]

    def test_reads_the_machine(self):
        p = self.show()["payload"]
        self.assertEqual((p["condition"],p["memory_pct"],p["temp_c"],p["uptime_s"]),("up",25.0,51.0,900))
        self.assertTrue(0<=p["disk_pct"]<=100)
        self.assertIsNone(p["cpu_pct"],"Two identical counters say nothing about load")

    def groups(self):
        """A made-up cgroup tree: one service, one stopped slice, a container and the group of those signed in."""
        self.put("proc/stat","cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 0 0 0\ncpu1 1 0 0 0\n")
        self.put("sys/fs/cgroup/cgroup.controllers","cpu memory\n")
        box = "docker-"+"a"*64+".scope"
        for name,memory in (("system.slice/docker.service",900),("system.slice/system-getty.slice/getty"+AT+"tty1.service",300),("system.slice/"+box,5000),("user.slice",700)):
            at = "sys/fs/cgroup/"+name+"/"
            self.put(at+"cpu.stat","usage_usec 4000\nuser_usec 3000\n")
            self.put(at+"memory.current",f"{memory}\n"); self.put(at+"memory.stat","anon 10\ninactive_file 100\nactive_file 50\n")
        self.put("sys/fs/cgroup/system.slice/"+box+"/cgroup.procs","7\n8\n9\n")
        for pid,held,name in ((7,10,"docker-init"),(8,500,"python3 -m"),(9,20,"sh")):
            self.put(f"proc/{pid}/statm",f"1000 {held} 0\n"); self.put(f"proc/{pid}/comm",name+"\n")
            self.put(f"proc/{pid}/cmdline","SECRET-ARGUMENT")
        return box
    def test_what_each_service_uses(self):
        box = self.groups()
        self.put("sys/fs/cgroup/system.slice/docker.service/memory.stat","inactive_file 100\nactive_file 50\nslab_reclaimable 50\n")
        u = self.show()["payload"]["usage"]
        tick = os.sysconf("SC_CLK_TCK")
        self.assertEqual((900.55,2,200*1_000_000//tick,2000000*1024),(u["at"],u["cores"],u["busy_us"],u["memory_used"]))
        self.assertEqual({box:(4000,4850,"python3_-m"),"docker.service":(4000,700,None),"getty"+AT+".service":(4000,150,None),"user.slice":(4000,550,None)},
            {x["name"]:(x["cpu_us"],x["memory"],x.get("program")) for x in u["units"]})
        self.assertNotIn("SECRET-ARGUMENT",json.dumps(u),"only the program's short name is read")
        # A figure that cannot be read is missing, and the rest of the row stays.
        (self.root/"sys/fs/cgroup/system.slice/docker.service/memory.current").unlink()
        docker = next(x for x in self.show()["payload"]["usage"]["units"] if x["name"]=="docker.service")
        self.assertEqual((4000,None),(docker["cpu_us"],docker["memory"]))
    def test_disk_and_network_per_service(self):
        """FLOW-4. A drive is counted once, and only a container with a network of its own is counted on the network."""
        box = self.groups(); host,broken = "docker-"+"b"*64+".scope","docker-"+"c"*64+".scope"
        link = lambda **links:"head\nhead\n"+"".join(f"{k}: {v[0]} 0 0 0 0 0 0 0 {v[1]} 0 0 0 0 0 0 0\n" for k,v in links.items())
        for name,pid in ((host,21),(broken,22)):
            self.put(f"sys/fs/cgroup/system.slice/{name}/cpu.stat","usage_usec 1\n"); self.put(f"sys/fs/cgroup/system.slice/{name}/cgroup.procs",f"{pid}\n")
        # A drive, its partition and a layer laid over it. Only the drive has a device of its own.
        self.put("proc/diskstats","8 0 sda 1 0 10 0 1 0 20 0 0\n8 1 sda1 1 0 10 0 1 0 20 0 0\n253 0 dm-0 1 0 10 0 1 0 20 0 0\n")
        (self.root/"sys/dev/block/8:0/device").mkdir(parents=True); (self.root/"sys/class/net/enp1/device").mkdir(parents=True)
        self.put("sys/fs/cgroup/system.slice/docker.service/io.stat","8:0 rbytes=100 wbytes=50 rios=1 wios=1\n253:0 rbytes=100 wbytes=50\n")
        self.put(f"sys/fs/cgroup/system.slice/{box}/io.stat","")
        self.put("proc/net/dev",link(lo=(9,9),enp1=(1000,200),veth1=(5,5),docker0=(7,7)))
        self.put("proc/7/net/dev",link(lo=(9,9),eth0=(300,40)))
        self.put("proc/21/net/dev",link(lo=(9,9),enp1=(1000,200),docker0=(7,7)))
        u = self.show()["payload"]["usage"]
        found = {x["name"]:(x.get("disk"),x.get("net")) for x in u["units"]}
        self.assertEqual((512*30,1200),(u["disk_total"],u["net_total"]))
        self.assertEqual((150,None),found["docker.service"],"the layer over the drive is not counted again")
        self.assertEqual((0,340),found[box],"read and did nothing is zero")
        self.assertEqual([(None,None),(None,None),(None,None)],[found[n] for n in (host,broken,"user.slice")],"the computer's network, unread, not counted")
        # A drive with no figures, and an older kernel's names run together.
        for text,want in (("8:0 \n",0),("7:1 7:0 8:0 rbytes=100 wbytes=50\n",150),("8:0 253:0 rbytes=9 wbytes=9\n",0),("253:0 8:0 rbytes=3 wbytes=4 dbytes=9\n",7)):
            self.put("sys/fs/cgroup/system.slice/docker.service/io.stat",text)
            self.assertEqual(want,next(x for x in self.show()["payload"]["usage"]["units"] if x["name"]=="docker.service").get("disk"),text)
        # Behind encryption the drive's writes are nobody's, so no service's disk is said. The computer's still is.
        self.put("sys/block/dm-0/dm/uuid","CRYPT-LUKS2-made-up\n")
        u = self.show()["payload"]["usage"]
        self.assertFalse(any("disk" in x for x in u["units"])); self.assertIn("disk_total",u)
        self.put("sys/block/dm-0/dm/uuid","LVM-made-up\n")
        self.assertTrue(any("disk" in x for x in self.show()["payload"]["usage"]["units"]))
        # Without a list of drives or cards there is nothing to say, and the rest still goes.
        (self.root/"proc/diskstats").unlink(); (self.root/"sys/class/net/enp1/device").rmdir()
        u = self.show()["payload"]["usage"]
        self.assertFalse({"disk_total","net_total"}&set(u)); self.assertFalse(any({"disk","net"}&set(x) for x in u["units"]))

    def test_an_atlas_from_before_disk_and_network_still_gets_the_rest_and_the_last_refusal_is_said(self):
        import reporter
        sent = []
        def send(base,token,body):
            use = body["reading"]["payload"].get("usage"); sent.append(json.loads(json.dumps(use)))
            if use and "disk_total" in use: raise reporter.Refused("Atlas refused the reading: 422")
            if use: raise reporter.Refused("Atlas refused the reading: 409")
        self.groups(); self.put("proc/diskstats","8 0 sda 1 0 10 0 1 0 20 0 0\n"); (self.root/"sys/dev/block/8:0/device").mkdir(parents=True)
        argv = ["reporter","--token-file",str(self.secret),"--root",str(self.root)]
        with patch.object(reporter,"send",send),patch.object(sys,"argv",argv),self.assertRaisesRegex(reporter.Refused,"409"): reporter.main()
        self.assertEqual([True,False],["disk_total" in u for u in sent])

    def test_an_atlas_that_knows_all_but_the_newest_words_still_gets_the_rest(self):
        import reporter
        sent = []
        def send(base,token,body):
            sent.append(json.loads(json.dumps(body["reading"]["payload"])))
            if "usage" in sent[-1]: raise reporter.Refused("Atlas refused the reading: 422")
        self.groups(); self.put("sys/class/power_supply/ADP/type","Mains\n"); self.put("sys/class/power_supply/ADP/online","0\n")
        with patch.object(reporter,"send",send),patch.object(sys,"argv",["reporter","--token-file",str(self.secret),"--root",str(self.root)]): reporter.main()
        self.assertEqual([(True,"battery"),(False,"battery")],[("usage" in p,p.get("power")) for p in sent])
    def test_atlas_takes_the_figures_per_service(self):
        self.groups(); self.run_tool()
        c, = [c for c in self.api("status/units")["computers"] if c["source"]=="box"]
        self.assertEqual("ok",c["state"])
        self.assertIn("Docker",[r["name"] for r in c["rows"]])

    def test_missing_sources_are_unknown_not_zero(self):
        for name in ("proc/uptime","proc/meminfo","proc/stat","sys/class/hwmon/hwmon0/temp1_input","sys/class/hwmon/hwmon1/temp1_input"): (self.root/name).unlink()
        p = self.show()["payload"]
        for k in ("cpu_pct","memory_pct","temp_c","uptime_s","backup"): self.assertIsNone(p[k],k)

    def test_reaches_atlas_with_its_own_identity(self):
        self.run_tool()
        s = self.shown()
        self.assertEqual((s["feed"],s["condition"],s["memory_pct"],s["simulated"]),("healthy","up",25.0,True))
        self.assertIn(dict(name="atlas",state="running"),s["services"])

    def test_this_machine(self):
        self.root = Path("/")
        self.run_tool()
        s = self.shown()
        self.assertGreater(s["uptime_s"],0); self.assertGreater(s["memory_pct"],0); self.assertIsNotNone(s["cpu_pct"])

    def test_backup_record(self):
        now = datetime.now(timezone.utc)
        f = self.dir/"status.json"
        f.write_text(json.dumps(dict(last_attempt="error",last_success_at=(now-timedelta(hours=5)).isoformat(),error="private path",restore=dict(result="success",at=now.isoformat(),counts={}))))
        p = self.show("--backup-status",f)["payload"]["backup"]
        self.assertEqual((p["result"],p["restore_verified"]),("error",True))
        self.assertNotIn("private path",json.dumps(p))
        self.run_tool("--backup-status",f)
        self.assertEqual(self.shown()["backup"]["status"],"error")
        self.assertIsNone(self.show("--backup-status",self.dir/"none.json")["payload"]["backup"])

    def test_live_is_a_choice_and_atlas_must_agree(self):
        self.assertTrue(self.show()["simulated"]); self.assertFalse(self.show("--live")["simulated"])
        self.assertIn("403",self.run_tool("--live",ok=False))

    def test_token_goes_only_to_atlas(self):
        self.assertIn("https",self.run_tool(ok=False,base="http://example.test"))
        seen = []
        class Trap(BaseHTTPRequestHandler):
            def do_POST(s):
                seen.append(s.path)
                s.send_response(302); s.send_header("Location",self.base+"/v1/status/report"); s.end_headers()
            do_GET = do_POST
            def log_message(s,*a): pass
        srv = HTTPServer(("127.0.0.1",0),Trap)
        Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        self.assertIn("302",self.run_tool(ok=False,base=f"http://127.0.0.1:{srv.server_port}"))
        self.assertTrue(seen)

    def test_readable_token_file_is_refused(self):
        self.secret.chmod(0o644)
        self.assertIn("chmod 600",self.run_tool(ok=False))

    def test_atlas_down_fails_plainly(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        self.assertIn("cannot reach Atlas",self.run_tool(ok=False,base=f"http://127.0.0.1:{port}"))

    def test_schedule_is_confined(self):
        self.run_tool("--units",self.dir/"units")
        self.run_tool("--units",self.dir/"plain","--no-backup"); plain = (self.dir/"plain/atlas-reporter.service").read_text()
        self.assertIn("--no-backup",plain); self.assertNotIn("--backup-status",plain)
        text = "".join(p.read_text() for p in (self.dir/"units").iterdir()); self.assertIn("--backup-status",text)
        for need in ("DynamicUser=yes","ProtectSystem=strict","ProtectHome=yes","LoadCredential=token:","OnUnitActiveSec=60"): self.assertIn(need,text)
        self.assertNotIn(self.token,text); self.assertNotIn("--live",text)
        self.run_tool("--units",self.dir/"real","--no-backup","--live")
        self.assertRegex((self.dir/"real/atlas-reporter.service").read_text(),r"(?m)^ExecStart=.* --no-backup .* --live$")

    def test_the_kernel_answers_for_a_service_that_systemd_will_not(self):
        import reporter
        top = self.root/"sys/fs/cgroup"; slice_ = top/"system.slice"
        def said(answer):
            def run(*a,**kw):
                if isinstance(answer,Exception): raise answer
                return subprocess.CompletedProcess(a,0 if answer else 1,answer,"")
            with patch.object(reporter.subprocess,"run",run): return reporter.services(["docker"],self.root)[0]["state"]
        self.assertEqual("unknown",said(""))      # nothing to look at
        slice_.mkdir(parents=True); self.assertEqual("unknown",said(""),"The older layout says nothing by a missing folder")
        (top/"cgroup.controllers").write_text("cpu memory\n")
        self.assertEqual("stopped",said(""),"A stopped service has no group")
        (slice_/"docker.service/cgroup.events").mkdir(parents=True); self.assertEqual("unknown",said(""),"Unreadable")
        (slice_/"docker.service/cgroup.events").rmdir()
        events = slice_/"docker.service/cgroup.events"
        events.write_text("populated 1\nfrozen 0\n"); self.assertEqual("running",said("")); self.assertEqual("running",said(OSError()))
        events.write_text("populated 0\nfrozen 0\n"); self.assertEqual("stopped",said(""))
        events.write_text("populated 1\n")      # what systemd does answer still counts
        self.assertEqual("stopped",said("failed\n")); self.assertEqual("unknown",said("activating\n"))
    def test_an_old_copy_says_so_to_atlas(self):
        same,other = self.dir/"same.py",self.dir/"other.py"; same.write_bytes(TOOL.read_bytes()); other.write_text("newer")
        for path in (same,self.dir/"none.py"): self.assertNotIn("reporter_old",self.show("--compare",path)["payload"])
        self.run_tool("--compare",other); self.assertTrue(self.shown()["reporter_old"])
        self.run_tool("--units",self.dir/"u","--compare",other)
        self.assertRegex((self.dir/"u/atlas-reporter.service").read_text(),rf"(?m)^ExecStart=.* --compare {other.resolve()}$")
    def test_an_older_atlas_still_gets_the_rest(self):
        self.groups()
        import reporter
        sent = []
        def send(base,token,body):
            sent.append(json.loads(json.dumps(body["reading"]["payload"])))
            if "reporter_old" in sent[-1]: raise reporter.Refused("Atlas refused the reading: 422")
        other = self.dir/"other.py"; other.write_text("newer")
        status = self.dir/"status.json"
        status.write_text(json.dumps(dict(last_attempt="success",last_success_at=None,restore=None,sign_in=dict(ends_at=None,ended=True))))
        with patch.object(reporter,"send",send),patch.object(sys,"argv",["reporter","--token-file",str(self.secret),"--root",str(self.root),"--compare",str(other),"--backup-status",str(status)]): reporter.main()
        self.assertEqual([True,True,False],["reporter_old" in p for p in sent])
        self.assertEqual([True,False,False],["usage" in p for p in sent],"an older Atlas gets the rest")
        self.assertNotIn("sign_in_ended",sent[-1]["backup"])
        self.assertIn("not allowed",self.run_tool("--units",self.dir/"bad","--compare",self.dir/"a b.py",ok=False))
    def test_the_drive_and_the_power_are_said_when_known(self):
        self.assertFalse({"drive","power"}&set(self.show()["payload"]))
        self.put("sys/class/power_supply/ADP/type","Mains\n"); self.put("sys/class/power_supply/ADP/online","0\n")
        self.put("run/atlas-drive/drive.json",json.dumps(dict(at=time.time(),healthy=True,temp_c=31,transfer_errors=4,extra="no")))
        p = self.show()["payload"]
        self.assertEqual((p["power"],p["drive"]),("battery",dict(healthy=True,temp_c=31,transfer_errors=4)))
        self.put("run/atlas-drive/drive.json",json.dumps(dict(at=time.time()-3600,healthy=True)))
        self.assertNotIn("drive",self.show()["payload"],"an old reading of the drive says nothing about now")
    def test_reads_only(self):
        source = TOOL.read_text()
        for bad in ("shell=True","docker.sock","os.system","sudo"): self.assertNotIn(bad,source)
        self.assertEqual(re.findall(r'subprocess\.run\(\[(.*?),',source),['"systemctl"'])

if __name__=="__main__": unittest.main()
