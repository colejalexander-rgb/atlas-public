"""GATE-01. A program in the sandbox reaches one provider through the gateway and nothing else, and never holds the sign-in.
The first class needs nothing. The others need Docker and the images from box.Dockerfile and gate.Dockerfile. A stand-in plays the provider."""
import importlib.util, json, os, shutil, signal, socket, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
import box, checker, gate, gatekeeper, isolated, providers

HERE,BOX,GATE = Path(__file__).resolve().parent,"atlas-box","atlas-gate"
def base():
    """The server and helpers of test_isolated.py, as a copy of their own: test_box.py takes that file's class away when it is loaded first."""
    spec = importlib.util.spec_from_file_location("test_isolated_for_gate",HERE/"test_isolated.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m.Worker
Worker = base()
def have(image): return subprocess.run(["docker","image","inspect",image],capture_output=True).returncode==0
READY = sys.platform=="linux" and bool(shutil.which("docker") and shutil.which("git")) and have(BOX) and have(GATE)
if os.environ.get("ATLAS_NEEDS_BOX") and not READY: raise RuntimeError("The sandbox or gateway image is missing, so GATE-01 would go untested")
os.environ["ATLAS_BOX_LABEL"] = f"test-{os.getpid()}"      # other tests may use Docker at the same time
SIGN_IN = "made-up-sign-in-"+"0123456789"*3                # no real sign-in. The stand-in knows the same one
PLAN = dict(hosts=["api.example.test:443"],allow=[["POST","/v1/messages"]],most=3,key=SIGN_IN)
def d(*args): return subprocess.run(["docker",*args],capture_output=True,text=True)
def left(): return d("ps","-aq","--filter","label="+gate.label()).stdout.split()+d("volume","ls","-q","--filter","label="+gate.label()).stdout.split()+d("ps","-aq","--filter","label="+box.label()).stdout.split()
def ask(n=1,method="POST",path="/v1/messages",host="api.example.test",port=443,**headers): return dict(t="req",id=n,method=method,host=host,port=port,path=path,headers={k:[v] for k,v in headers.items()})

class Deciding(unittest.TestCase):
    """GATE-1 and GATE-2, the rules themselves."""
    def test_only_the_providers_own_requests_pass_and_each_carries_the_real_sign_in(self):
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN)))
        verdict,line = k.decide(ask(1,**{"content-length":"12","authorization":"Bearer other","x-api-key":"theirs"}))
        self.assertEqual(verdict,dict(t="verdict",id=1,action="allow",cred="api",credential=SIGN_IN)); self.assertEqual(line,dict(n=1,method="POST",host="api.example.test:443",path="/v1/messages",bytes=12,allowed=True))
        self.assertEqual(k.hello(),dict(t="hello",proto=1,allowedDomains=["api.example.test:443"],deniedDomains=[]))
        for n,bad in enumerate((dict(method="GET"),dict(path="/v1/files"),dict(path="/v1/messagesx"),dict(path="/v1/messages/../files"),dict(path="/v1/messages/%2e%2e/files"),dict(path="/v1/messages//x"),dict(path="/v1/messages/"),
                                dict(path="/V1/messages"),dict(path=""),dict(host="other.example.test"),dict(port=8443),dict(method="TRACE"))):
            with self.subTest(bad):
                k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN))); verdict,line = k.decide(ask(n+2,**bad))
                self.assertEqual((verdict["action"],verdict["status"],line["allowed"]),("deny",403,False)); self.assertNotIn("credential",verdict)
        self.assertTrue(gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN))).decide(ask(path="/v1/messages/count_tokens"))[1]["allowed"])
    def test_a_run_has_only_so_many_requests_and_the_log_never_holds_the_sign_in(self):
        k = gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN))); seen = [k.decide(ask(n)) for n in range(1,6)]
        self.assertEqual([v["action"] for v,_ in seen],["allow"]*3+["deny"]*2); self.assertEqual(seen[3][0]["status"],429); self.assertIn("3 requests",seen[3][1]["why"])
        self.assertNotIn(SIGN_IN,json.dumps([line for _,line in seen]))
        long = k.decide(ask(9,path="/v1/"+"a"*900,method="POST"*9))[1]; self.assertLessEqual(len(long["path"]),200); self.assertLessEqual(len(long["method"]),10)
    def test_the_first_line_is_checked(self):
        self.assertEqual(gatekeeper.plan(json.dumps(PLAN))["allow"],[("POST","/v1/messages")])
        for bad in (dict(hosts=[]),dict(hosts=["api.example.test"]),dict(hosts=["*.example.test:443"]),dict(hosts=["API.example.test:443"]),dict(allow=[]),dict(allow=[["PUT","/v1"]]),dict(allow=[["POST","/v1/../x"]]),dict(allow=[["POST","/"]]),
                    dict(most=0),dict(most="3"),dict(most=True),dict(key="short"),dict(key="has a space in it"),dict(key="line\nbreak-line-break"),dict(key=None),dict(extra=1),dict(parent="http://stand-in:3128"),
                    dict(parent="https://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"),dict(authority="-----BEGIN CERTIFICATE-----")):
            with self.subTest(bad): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,json.dumps({**PLAN,**bad}))
        for bad in ("","[]","{",json.dumps("x")): self.assertRaises(gatekeeper.Bad,gatekeeper.plan,bad)
        self.assertEqual(gatekeeper.plan(json.dumps({**PLAN,"parent":"http://stand-in:3128","authority":"-----BEGIN CERTIFICATE-----"}))["parent"],"http://stand-in:3128")
    def test_it_talks_to_the_proxy_in_frames_and_stops_at_anything_unexpected(self):
        def talk(*messages):
            mine,theirs = socket.socketpair(); said,k = [],gatekeeper.Keeper(gatekeeper.plan(json.dumps(PLAN)))
            t = threading.Thread(target=lambda:said.append(self.outcome(gatekeeper.serve,theirs,k,said.append))); t.start()
            got = []
            for m in messages:
                gatekeeper.send(mine,m)
                if m.get("t") in ("hello","req") and m.get("proto",1)==1: got.append(gatekeeper.read(mine))
            mine.close(); t.join(5); theirs.close(); return got,said
        got,said = talk(dict(t="hello",proto=1),ask(1),ask(2,path="/x"))
        self.assertEqual([m.get("action") or m["t"] for m in got],["hello","allow","deny"]); self.assertEqual(said[0],dict(ready=True)); self.assertEqual(said[-1],"ended"); self.assertNotIn(SIGN_IN,json.dumps(said))
        self.assertEqual(talk(dict(t="hello",proto=2))[1],["Bad"]); self.assertEqual(talk(dict(t="hello",proto=1),dict(t="other"))[1][-1],"Bad")
        mine,theirs = socket.socketpair(); mine.sendall((gatekeeper.FRAME+1).to_bytes(4,"big")); self.assertRaises(gatekeeper.Bad,gatekeeper.read,theirs); mine.close(); self.assertIsNone(gatekeeper.read(theirs)); theirs.close()
    def outcome(self,f,*a):
        try: f(*a); return "ended"
        except gatekeeper.Bad: return "Bad"
    def test_real_providers_stay_off_and_a_gateway_is_asked_for_exactly(self):
        pretend = dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----")
        with self.assertRaisesRegex(providers.Off,"switched off"): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,None)
        for image,route,said in (("--privileged",gate.ROUTES["claude"],pretend),(GATE,None,pretend),(GATE,gate.ROUTES["claude"],{**pretend,"proxy":"https://example.com"}),(GATE,gate.ROUTES["claude"],{**pretend,"network":"host -v /:/x"}),
                                 (GATE,gate.ROUTES["claude"],{**pretend,"more":"x"}),(GATE,gate.ROUTES["claude"],{"network":"n"})):
            with self.subTest(image=image,said=said): self.assertRaises(providers.Off,gate.Gate,image,route,SIGN_IN,said)
        with patch.dict(os.environ,{"CLAUDE_CODE_OAUTH_TOKEN":"x"}): self.assertRaisesRegex(providers.Off,"belongs in its file",gate.Gate,GATE,gate.ROUTES["claude"],SIGN_IN,pretend)
        g = gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,pretend)
        self.assertEqual(g.mount,["-v",f"{g.name}:/run/gate:ro"]); self.assertEqual(g.env["CLAUDE_CODE_OAUTH_TOKEN"],gate.PLACEHOLDER); self.assertEqual(g.env["HTTPS_PROXY"],"http://127.0.0.1:3128"); self.assertNotIn(SIGN_IN,json.dumps(g.env))
        b = box.Box(BOX,g); cmd = b.command(["true"]); self.assertIn("CLAUDE_CODE_OAUTH_TOKEN="+gate.PLACEHOLDER,cmd); self.assertNotIn(SIGN_IN," ".join(cmd)); self.assertNotIn("HTTPS_PROXY",str(box.Box(BOX).command(["true"])))
        for name,route in gate.ROUTES.items():
            gatekeeper.plan(json.dumps(dict(hosts=list(route.hosts),allow=[list(a) for a in route.allow],most=route.most,key=SIGN_IN))); self.assertFalse([v for v in route.inside.values() if len(v)>40 and v!=gate.PLACEHOLDER],name)
        self.assertIn("api.anthropic.com:443",gate.ROUTES["claude"].hosts)
    @unittest.skipIf(sys.platform=="win32","file modes as Linux has them")
    def test_the_sign_in_comes_from_a_file_that_is_the_workers_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder)/"claude"
            with patch.dict(os.environ,{"ATLAS_GATE_KEYS":""}): self.assertRaisesRegex(providers.Off,"ATLAS_GATE_KEYS",gate.key,"claude")
            with patch.dict(os.environ,{"ATLAS_GATE_KEYS":folder}):
                self.assertRaisesRegex(providers.Off,"no usable sign-in",gate.key,"claude")
                f.write_text(SIGN_IN+"\n"); f.chmod(0o644); self.assertRaisesRegex(providers.Off,"read by others",gate.key,"claude")
                f.chmod(0o600); self.assertEqual(gate.key("claude"),SIGN_IN)
                for bad in ("","two words here",SIGN_IN+"\n"+SIGN_IN,"é"*20):
                    f.write_text(bad,encoding="utf-8"); self.assertRaises(providers.Off,gate.key,"claude")
    def test_the_log_says_what_went_out_and_what_was_refused(self):
        g = gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,dict(network="n",proxy="http://stand-in:3128",authority="-----BEGIN CERTIFICATE-----"))
        g.said = [dict(n=1,method="POST",path="/v1/messages",bytes=10,allowed=True),dict(n=2,method="GET",path="/v1/files",bytes=0,allowed=False,why="No")]
        self.assertEqual(g.summary(),"Gateway: 1 request to api.anthropic.com:443 let through, 10 bytes sent, 1 refused\nGateway refused GET /v1/files: No")

PROBE = '''import json, os, socket, urllib.error, urllib.request
def go(name,url,method="POST",**headers):
    r = urllib.request.Request(url,data=b'{"q": 1}' if method=="POST" else None,method=method,headers={"authorization":"Bearer "+os.environ["CLAUDE_CODE_OAUTH_TOKEN"],**headers})
    try:
        with urllib.request.urlopen(r,timeout=20) as a: print(name,a.status,a.read().decode()[:60],"cookie" if a.headers.get("set-cookie") else "")
    except urllib.error.HTTPError as e: print(name,e.code,e.headers.get("X-Deny-Reason"))
    except Exception as e: print(name,"failed",type(e).__name__)
go("messages","https://api.anthropic.com/v1/messages?beta=true")
go("own-key","https://api.anthropic.com/v1/messages",**{"x-api-key":"somebody-elses-key","cookie":"a=b"})
go("files","https://api.anthropic.com/v1/files")
go("dots","https://api.anthropic.com/v1/messages/../files")
go("get","https://api.anthropic.com/v1/messages","GET")
go("echo","https://api.anthropic.com/v1/messages","TRACE")
go("plain","http://api.anthropic.com/v1/messages")
go("elsewhere","https://example.com/")
go("stand-in","https://STANDIN:3128/")
go("number","https://1.1.1.1/")
for a in (("1.1.1.1",53),("STANDIN",3128)):
    try: socket.create_connection(a,2); print("REACHED",a)
    except OSError: print("no route")
'''

@unittest.skipUnless(READY,"needs Docker and the atlas-box and atlas-gate images")
class Standing(unittest.TestCase):
    """A pretend provider on a Docker network that leads nowhere else, for the classes below."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.net,cls.up = f"atlas-gate-test-{os.getpid()}",f"atlas-standin-{os.getpid()}"; cls.addClassCleanup(lambda:(d("rm","-f",cls.up),d("network","rm",cls.net)))
        assert d("network","create","--internal",cls.net).returncode==0
        assert d("run","-d","--name",cls.up,"--network",cls.net,"--cap-drop","ALL","-e","ATLAS_FAKE_KEY="+SIGN_IN,"--entrypoint","python3",GATE,"-B","/opt/gate/fake_upstream.py","api.anthropic.com").returncode==0
        for _ in range(150):
            said = d("logs",cls.up).stdout
            if '"ready"' in said: break
            time.sleep(.2)
        else: raise RuntimeError("The stand-in did not start")
        cls.pretend = dict(network=cls.net,proxy=f"http://{cls.up}:3128",authority=said[said.index("-----BEGIN"):said.index("-----END CERTIFICATE-----")+26])
        keys = tempfile.TemporaryDirectory(); cls.addClassCleanup(keys.cleanup); cls.keys = keys.name; (Path(keys.name)/"claude").write_text(SIGN_IN); (Path(keys.name)/"claude").chmod(0o600)
    def came(self,since=0): return [json.loads(line) for line in d("logs",self.up).stdout.split("-----END CERTIFICATE-----")[1].split("\n") if line.strip()][since:]
    def way(self,route=None): return gate.Gate(GATE,route or gate.ROUTES["claude"],SIGN_IN,self.pretend)

class Inside(Standing):
    """GATE-1 to GATE-3, with a real sandbox, gateway and proxy."""
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left")
    def run_in(self,b,*cmd): r = subprocess.run(b.command(list(cmd)),capture_output=True,text=True,env=box.quiet(),timeout=120); return r.stdout+r.stderr
    def test_a_hostile_program_reaches_the_provider_and_nothing_else_and_never_sees_the_sign_in(self):
        before = len(self.came())
        with self.way() as g, box.Box(BOX,g) as b, tempfile.TemporaryDirectory() as t:
            Path(t,"probe.py").write_text(PROBE.replace("STANDIN",self.up)); b.put(t)
            said = self.run_in(b,"python3","probe.py").split("\n")
            looked = self.run_in(b,"sh","-c","env; ls -la /run/gate; cat /run/gate/*; touch /run/gate/new && echo WROTE; rm /run/gate/ca.pem && echo REMOVED; ls /sys/class/net; cat /proc/1/environ; ls /var/run/docker.sock")
            outside = d("inspect",g.name,b.name).stdout+d("top",g.name,"-eo","args").stdout+d("volume","inspect",g.name).stdout
            log,told = g.summary(),list(g.said)
        self.assertEqual(said[:12],['messages 200 {"said": "pong"} ','own-key 200 {"said": "pong"} ',"files 403 decider","dots 403 decider","get 403 decider","echo 405 method_refused","plain 403 host_not_allowed",
            "elsewhere failed URLError","stand-in failed URLError","number failed URLError","no route","no route"],said)
        for bad in (SIGN_IN,"WROTE","REMOVED","eth0","PRIVATE KEY","docker.sock\n"): self.assertNotIn(bad,looked+"\n".join(said))
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN="+gate.PLACEHOLDER,looked); self.assertIn("BEGIN CERTIFICATE",looked); self.assertIn("Read-only file system",looked)
        self.assertNotIn(SIGN_IN,outside); self.assertNotIn(SIGN_IN,log+json.dumps(told)); self.assertIn("2 requests to api.anthropic.com:443 let through",log); self.assertIn("3 refused",log)
        came = self.came(before)      # what reached the provider: two requests, each with the real sign-in and without what the program added
        self.assertEqual([(c.get("connect") or (c["request"],c["path"],c["sign_in"],c["others"])) for c in came],
            ["api.anthropic.com:443",("POST","/v1/messages?beta=true","real",[]),"api.anthropic.com:443",("POST","/v1/messages","real",[])])
        self.assertTrue(g.gone and b.gone)
    def test_a_run_gets_only_so_many_requests(self):
        few = gate.Route(("api.anthropic.com:443",),(("POST","/v1/messages"),),{"CLAUDE_CODE_OAUTH_TOKEN":gate.PLACEHOLDER},most=2)
        with self.way(few) as g, box.Box(BOX,g) as b, tempfile.TemporaryDirectory() as t:
            Path(t,"probe.py").write_text(PROBE.split('go("messages"')[0]+'for n in range(4): go("n%d" % n,"https://api.anthropic.com/v1/messages")\n'); b.put(t)
            said = self.run_in(b,"python3","probe.py").split("\n")
        self.assertEqual([line.split()[1] for line in said[:4]],["200","200","429","429"],said); self.assertIn("used its 2 requests",g.summary())
    def test_another_provider_is_one_more_row(self):
        """Rule 7: the gateway knows no provider by name. A made-up one works through the same code."""
        other = gate.Route(("api.other.test:443",),(("GET","/models"),),{"OTHER_KEY":gate.PLACEHOLDER})
        up = self.up+"-b"; self.addCleanup(lambda:d("rm","-f",up))
        self.assertEqual(d("run","-d","--name",up,"--network",self.net,"--cap-drop","ALL","-e","ATLAS_FAKE_KEY="+SIGN_IN,"--entrypoint","python3",GATE,"-B","/opt/gate/fake_upstream.py","api.other.test").returncode,0)
        for _ in range(150):
            said = d("logs",up).stdout
            if '"ready"' in said: break
            time.sleep(.2)
        pretend = dict(network=self.net,proxy=f"http://{up}:3128",authority=said[said.index("-----BEGIN"):said.index("-----END CERTIFICATE-----")+26])
        with gate.Gate(GATE,other,SIGN_IN,pretend) as g, box.Box(BOX,g) as b:
            got = self.run_in(b,"python3","-c","import os,urllib.request as u; print(u.urlopen(u.Request('https://api.other.test/models/list',headers={'authorization':'Bearer '+os.environ['OTHER_KEY']}),timeout=20).read().decode())")
        self.assertIn("pong",got); self.assertNotIn(SIGN_IN,got)
    def test_it_ends_with_its_worker_and_nothing_starts_without_it(self):
        g = self.way(); g.__enter__(); name = g.name; self.assertTrue(d("ps","-q","--filter","name="+name).stdout.strip())
        g.p.stdin.close()      # as when the worker is killed: nobody holds its input any more
        for _ in range(200):
            if not d("ps","-q","--filter","name="+name).stdout.strip(): break
            time.sleep(.05)
        else: self.fail("The gateway outlived its worker")
        g.close(); self.assertTrue(g.gone)
        with self.assertRaisesRegex(providers.Off,"missing"): gate.Gate("atlas-gate-that-is-not-there",gate.ROUTES["claude"],SIGN_IN,self.pretend).__enter__()
        with self.assertRaisesRegex(providers.Off,"did not start"): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,{**self.pretend,"network":"atlas-no-such-network"}).__enter__()
        with self.assertRaisesRegex(providers.Off,"did not start"): gate.Gate(GATE,gate.Route(("Not A Host",),(("POST","/v1"),)),SIGN_IN,self.pretend).__enter__()
    def test_a_folder_left_behind_is_removed_later_and_a_new_one_is_left_alone(self):
        for name in ("atlas-gate-old","atlas-gate-new"): self.assertEqual(d("volume","create","--label",gate.label(),name+str(os.getpid())).returncode,0)
        with patch.object(gate,"LEFT",-1): self.way().sweep()
        self.assertEqual(d("volume","ls","-q","--filter","label="+gate.label()).stdout.split(),[])
        self.assertEqual(d("volume","create","--label",gate.label(),"atlas-gate-new"+str(os.getpid())).returncode,0); self.way().sweep()
        self.assertEqual(len(d("volume","ls","-q","--filter","label="+gate.label()).stdout.split()),1); d("volume","rm","atlas-gate-new"+str(os.getpid()))
    def test_the_checker_reads_through_a_gateway_too(self):
        fake = lambda mode:[sys.executable,str(HERE/"fake_provider.py"),"claude",mode]; before = len(self.came())
        self.assertEqual(checker.ask("claude",fake("call-check"),"Tidy",'+"""why"""\n',image=BOX,way=self.way)[0],"approved"); self.assertEqual(self.came(before)[1]["sign_in"],"real")
        self.assertRaises(checker.NoVerdict,checker.ask,"claude",fake("call-check"),"Tidy",'+"""why"""\n',image=BOX)      # without a gateway the program reaches nobody

class Jobs(Standing,Worker):
    """GATE-1, GATE-3 and GATE-4: a whole job with a real server and worker."""
    def start(self,mode,rev=1,ok=True,test=None,seconds=None,gate_image=GATE,keys=None,pretend=True,wait=True):
        cmd = [sys.executable,str(HERE/"isolated.py"),self.id,str(rev),"--base",self.base,"--repo",str(self.repo),"--protect","test_followup.py","--box",BOX,"--gate",gate_image,
               *(["--stand-in",json.dumps(self.pretend)] if pretend else []),"--test",json.dumps(test or [sys.executable,"-B","test_followup.py"]),"--ttl",str(seconds or 30),
               "--provider","claude","--prompt","Stop duplicates","--effort","high","--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),"claude",mode])]
        r = subprocess.Popen(cmd,env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"ATLAS_GATE_KEYS":self.keys if keys is None else keys},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if not wait: return r
        out,_ = r.communicate(timeout=120); self.assertEqual(r.returncode==0,ok,out); self.assertNotIn(SIGN_IN,out); return out
    @classmethod
    def setUpClass(cls): super().setUpClass(); cls.api("providers/claude/switch",revision=1,enabled=True)
    def setUp(self): super().setUp(); self.token = self.api("identities",name=self.id,scopes=["worker"])["token"]
    def tearDown(self): self.assertEqual(left(),[],"No container or folder may be left"); self.assertEqual(len(self.git("worktree","list").splitlines()),1)
    def result(self,n=1): return self.api(f"tasks/{self.id}/attempts/{n}/result")
    def test_a_job_is_done_through_the_gateway_and_its_test_gets_none(self):
        self.api("tasks",id=self.id,title="x"); before = len(self.came())
        self.start("call-ok",test=["sh","-c","ls /run/gate; env | grep -i -e proxy -e OAUTH; ls /sys/class/net; python3 -B test_followup.py"])
        r = self.result(); log = r["log"]; work,test = log.split("$ test")
        self.assertEqual(self.attempts()[-1]["outcome"],"passed"); self.assertIn("Ran in a sandbox with a gateway to its provider",work); self.assertIn("Gateway: 1 request to api.anthropic.com:443 let through",work)
        self.assertIn("No such file",test); self.assertNotIn("PROXY",test.upper()); self.assertNotIn("OAUTH",test); self.assertNotIn("eth0",test)
        self.assertEqual([c["sign_in"] for c in self.came(before) if "request" in c],["real"]); self.assertNotIn(SIGN_IN,json.dumps(r)+json.dumps(self.api("overview")))
    def test_without_a_gateway_the_same_program_reaches_nobody(self):
        self.api("tasks",id=self.id,title="x")
        r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"1","--base",self.base,"--repo",str(self.repo),"--box",BOX,"--test",json.dumps(["true"]),"--provider","claude",
            "--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),"claude","call-ok"])],env={**os.environ,"ATLAS_WORKER_TOKEN":self.token},capture_output=True,text=True,timeout=120)
        self.assertEqual(self.attempts()[-1]["outcome"],"failed",r.stdout+r.stderr); self.assertIn("The provider did not answer",self.result()["log"])
    def test_nothing_is_claimed_without_a_working_gateway_or_a_sign_in(self):
        self.api("tasks",id=self.id,title="x")
        with tempfile.TemporaryDirectory() as empty:
            for why,more in (("nothing starts",dict(gate_image="atlas-gate-that-is-not-there")),("no usable sign-in",dict(keys=empty)),("switched off",dict(pretend=False))):
                with self.subTest(why): self.assertIn(why,self.start("call-ok",ok=False,**more)); self.assertEqual(self.attempts(),[])
        r = subprocess.run([sys.executable,str(HERE/"isolated.py"),self.id,"1","--repo",str(self.repo),"--gate",GATE,"--test","[]","--work",'["true"]'],env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"ATLAS_GATE_KEYS":self.keys},capture_output=True,text=True)
        self.assertIn("needs --box and --provider",r.stderr); self.assertEqual(self.attempts(),[])
    def busy(self):
        boxes = d("ps","-q","--filter","label="+box.label()).stdout.split()
        return bool(self.attempts()) and len(d("ps","-q","--filter","label="+gate.label()).stdout.split())==1 and len(boxes)==1 and "fake_provider" in d("top",boxes[0]).stdout
    def wait(self,true,why):
        for _ in range(400):
            if true(): return
            time.sleep(.05)
        self.fail(why)
    def test_a_stop_ends_the_gateway_with_the_sandbox(self):
        self.api("tasks",id=self.id,title="x"); p = self.start("call-hang",wait=False,seconds=5); self.wait(self.busy,"The job did not start")
        self.api(f"tasks/{self.id}/cancel",revision=2); self.assertIn("Atlas ended this run",p.communicate(timeout=20)[0]); self.assertEqual(left(),[])
    def test_a_killed_worker_leaves_no_gateway_behind(self):
        self.api("tasks",id=self.id,title="x"); p = self.start("call-hang",wait=False,seconds=5); self.wait(self.busy,"The job did not start")
        os.kill(p.pid,signal.SIGKILL); p.communicate()
        self.wait(lambda:not d("ps","-q","--filter","label="+gate.label()).stdout.split()+d("ps","-q","--filter","label="+box.label()).stdout.split(),"The gateway or the sandbox outlived the worker")
        with patch.object(gate,"LEFT",-1): gate.Gate(GATE,gate.ROUTES["claude"],SIGN_IN,self.pretend).sweep()      # its folder goes with a later gateway. Here at once, with the wait set aside
        self.api(f"tasks/{self.id}/cancel",revision=2); isolated.tidy(self.repo)
    # The tests of the base class run in its own file.
    for name in [n for n in dir(Worker) if n.startswith("test_")]: locals()[name] = None
    del name

del Worker,Standing
if __name__=="__main__": unittest.main()
