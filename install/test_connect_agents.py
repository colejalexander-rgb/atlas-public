"""REAL-8. The setup for the loop, against a real Atlas of made-up records and a played Docker, browser and Claude. No Windows and no account."""
import contextlib, json, os, pty, re, select, shutil, socket, subprocess, sys, tempfile, time, unittest, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import allowance_reader, connect_agents as c

ATLAS,OWNER,SIGNIN = here.parent/"atlas","made-up-owner-"*4,"sk-ant-oat01-"+"Zq9"*32
class Docker:
    """What the setup asks of Docker, with the loop's home behind it."""
    def __init__(self,case): self.case,self.asked,self.net,self.memory,self.up,self.signins,self.key,self.at,self.slow = case,[],False,4*2**30-2**27,False,None,False,0,2; self.kept = False
    def __call__(self,*a,wait=300,shown=False,inside=False,**kw):
        self.asked.append(a); self.last = kw; line = " ".join(a)
        if a[0]=="info": return str(self.memory)
        if line=="compose config --format json": return '{"name":"atlas"}'
        if a[:2]==("network","inspect"): return "x" if self.net else None
        if a[:2]==("network","create"): self.net = True; return ""
        if a[:2]==("network","rm"): self.net = False; return ""
        if a[:2]==("compose","up"): self.case.assertIn(c.FILE,self.case.it.files()); self.up = True; return ""
        if a[:2]==("compose","rm"): self.up = False; return ""
        if a[:2]==("volume","ls"): self.case.assertEqual(a[-1],"name=^atlas_agents-keys$"); return "atlas_agents-keys" if self.kept else ""
        if a[0]=="run" and "rm" in a:
            self.case.assertFalse(self.up,"the loop ends first"); self.case.assertEqual(a[-4:],("atlas-agents","-f","/keys/claude","/keys/claude.new")); self.key = False; return ""
        if a[0]=="build": return ""
        if a[0]=="run": self.case.assertTrue(shown); self.key = self.case.brings; self.kept = True; return 0
        if "/work/signins.new" in line: self.signins = json.loads(kw["input"]); return ""
        if "--look" in a:
            if not self.up: return None
            self.at += 1; self.slow -= 1
            what,why = ("images","The images are being built") if self.slow>0 else ("signins","The loop has no sign-ins to Atlas yet") if not self.signins else ("key","There is no usable sign-in for claude") if not self.key else (None,"The loop runs")
            return json.dumps(dict(state="waiting" if what else "running",why=why,what=what,built=self.slow<=0,at=self.at))
        raise AssertionError(line)

@unittest.skipIf(os.name=="nt","the made-up computer is a Unix one")
class Sitting(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); (self.d/"root/atlas").mkdir(parents=True); (self.d/"root/install").mkdir()
        for f in (c.FILE,c.MEMORY,"agents_signin.py"): shutil.copy(ATLAS/f,self.d/"root/atlas"/f)
        shutil.copytree(here/"agents",self.d/"root/install/agents"); self.env = self.d/"root/atlas/.env"; self.env.write_bytes(f"COMPOSE_FILE=compose.yaml:compose.desktop.yaml\r\nATLAS_OWNER_TOKEN={OWNER}\r\nATLAS_CHAT=\r\n".encode()); self.env.chmod(0o600)
        with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}; self.base = f"http://127.0.0.1:{port}"
        server = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--log-level","critical"],cwd=ATLAS,env={**env,"ATLAS_DB":str(self.d/"a.db"),"ATLAS_OWNER_TOKEN":OWNER,"PYTHONDONTWRITEBYTECODE":"1"}); self.addCleanup(lambda:(server.kill(),server.wait()))
        for _ in range(400):
            with contextlib.suppress(OSError): urllib.request.urlopen(self.base+"/v1/health",timeout=5).close(); break
            time.sleep(.05)
        self.said,self.asks,self.answers,self.brings,self.left = [],[],["yes"],True,71.5
        def ask(q): self.asks.append(q); return self.answers.pop(0) if self.answers else ""
        self.it = c.Setup(self.d/"root",self.base,ask,self.said.append,self.d/"home"); (self.d/"home").mkdir(); self.it.pause = 0; self.it.docker = self.docker = Docker(self)
        def read(name):
            if isinstance(self.left,str): raise allowance_reader.Unread(self.left)
            t = lambda s:(datetime.now(timezone.utc)+timedelta(seconds=s)).isoformat(); return dict(observed_at=t(0),left_pct=self.left,resets_at=t(5*86400))
        for p in (patch.object(allowance_reader,"read",read),patch.object(allowance_reader,"found",lambda n:"/usr/bin/true")): p.start(); self.addCleanup(p.stop)
    def see(self): d = self.it.atlas("overview"); return dict(claude=next(p["enabled"] for p in d["providers"] if p["name"]=="claude"),codex=next(p["enabled"] for p in d["providers"] if p["name"]=="codex"),gauge=next(f["enabled"] for f in d["fuel"] if f["provider"]=="claude"),crew={a["id"]:a["enabled"] for a in d["crew"]},tasks=[t["id"] for t in d["tasks"]])
    def names(self): return sorted(i["name"] for i in self.it.atlas("identities") if not i["revoked"])
    def test_one_sitting_and_again(self):
        self.it.run(); s = self.see(); self.assertEqual((s["claude"],s["codex"],s["gauge"],s["crew"],s["tasks"]),(True,False,True,{"software-developer":True,"code-reviewer":True},[c.FIRST["id"]]))
        self.assertEqual(self.names(),["agents-loop-1","agents-reviewer-1","agents-worker-1","allowance-reader-1"]); self.assertEqual({i["name"]:sorted(i["scopes"]) for i in self.it.atlas("identities")},{"agents-loop-1":["read"],"agents-worker-1":["worker"],"agents-reviewer-1":["read","review"],"allowance-reader-1":["report"]})
        self.assertEqual(self.env.read_bytes().decode(),f"COMPOSE_FILE=compose.yaml:compose.desktop.yaml:{c.FILE}:{c.MEMORY}\r\nATLAS_OWNER_TOKEN={OWNER}\r\nATLAS_CHAT=\r\n"); self.assertEqual(self.env.stat().st_mode&0o777,0o600); self.assertEqual((self.d/"home/AtlasAllowance/token").stat().st_mode&0o777,0o600)
        t, = self.it.atlas("overview")["tasks"]; self.assertEqual((t["agent"],t["project"],t["test"],t["needs_review"]),("software-developer","atlas","jobs",True)); self.assertEqual({a["model"] for id in c.CREW for a in self.it.atlas(f"crew/{id}/versions")["versions"]},{"sonnet","opus"})
        # Nothing it said, asked or gave Docker on a command line holds a token.
        told = "\n".join(self.said+self.asks+[" ".join(a) for a in self.docker.asked]); secrets = [OWNER,*self.docker.signins.values(),(self.d/"home/AtlasAllowance/token").read_text()]
        for x in secrets: self.assertGreater(len(x),20); self.assertNotIn(x,told)
        runs = [a for a in self.docker.asked if a[0]=="run"]; self.assertEqual(len(runs),1); self.assertIn("atlas_agents-keys:/keys",runs[0]); self.assertIn("ALL",runs[0]); self.assertNotIn("docker.sock"," ".join(runs[0]))
        env,ids = self.env.read_bytes(),self.it.atlas("identities"); self.docker.asked.clear(); self.asks.clear(); self.it.run()
        self.assertEqual((self.env.read_bytes(),self.it.atlas("identities"),self.see(),self.asks),(env,ids,s,[])); self.assertFalse([a for a in self.docker.asked if a[0]=="run" or a[:2]==("network","create")]); self.assertIn("switched on already",self.said[-1])
        # A restore signs them out: they get new names and the old ones stay out.
        self.docker.signins = None; self.answers = ["yes"]; self.it.run(); self.assertTrue(self.see()["claude"]); self.assertEqual(self.names(),["agents-loop-2","agents-reviewer-2","agents-worker-2","allowance-reader-1"])
        self.said.clear(); self.it.look(); self.assertIn("running",self.said[0]); self.assertIn("nothing",self.said[0])
        self.it.off(); s = self.see(); self.assertFalse(s["claude"] or any(s["crew"].values())); self.assertEqual(self.names(),["allowance-reader-1"]); self.assertEqual(self.it.files(),["compose.yaml","compose.desktop.yaml"]); self.assertEqual((self.docker.up,self.docker.key,self.docker.net),(False,False,False)); self.it.off()
    def test_on_windows_the_folders_of_jobs_stay_on_its_disk(self):
        self.it.spare = False; self.it.run(); self.assertEqual(self.it.files(),["compose.yaml","compose.desktop.yaml",c.FILE]); self.it.spare = True; self.it.run(); self.assertEqual(self.it.files()[2:],[c.FILE,c.MEMORY]); self.it.off(); self.assertEqual(self.it.files(),["compose.yaml","compose.desktop.yaml"])
    def test_nothing_is_on_before_the_last_yes(self):
        off = dict(claude=False,codex=False,gauge=False,tasks=[]); real = self.it.atlas
        def watch(path,body=None):
            if body is not None and (path.endswith("/switch") or path in ("tasks","fuel/claude")): self.fail(path)
            return real(path,body)
        for answer in ("","y","no"):
            self.answers = [answer]
            with patch.object(self.it,"atlas",watch): self.it.run()
            s = self.see(); self.assertEqual({k:s[k] for k in off},off); self.assertFalse(any(s["crew"].values())); self.assertEqual(len(self.asks),1); self.asks.clear(); self.assertIn("Nothing was switched on",self.said[-1])
        self.assertIn("nothing real runs","".join(self.said)); self.said.clear(); self.it.look(); self.assertIn("Still switched off in Atlas: fuel/claude, crew/software-developer, crew/code-reviewer, providers/claude",self.said[0])
    def test_with_claude_on_already_nothing_real_starts_before_the_yes_and_the_question_names_all(self):
        it = self.it; it.atlas("crew",dict(id="builder",name="Old Builder",duty="x",part="staff",provider="claude")); it.atlas("crew/builder/switch",dict(revision=1,enabled=True)); it.atlas("providers/claude/switch",dict(revision=1,enabled=True)); it.atlas("advisors/fable/switch",dict(revision=1,enabled=True,zone="UTC",agree=True))
        real,seen = self.docker.__call__,[]
        def watch(*a,**kw):
            if a[0]=="run" or "signins.new" in " ".join(a): seen.append(self.see()["claude"])
            return real(*a,**kw)
        it.docker = watch; self.answers = [""]; it.run(); self.assertEqual(seen,[False,False]); self.assertFalse(self.see()["claude"]); self.assertIn("the Software Developer, the Code Reviewer, Old Builder and the advisor Fable",self.asks[0])
        it.atlas("providers/claude/switch",dict(revision=next(p["revision"] for p in it.atlas("overview")["providers"] if p["name"]=="claude"),enabled=True)); self.answers = [""]; self.said.clear(); it.run(); self.assertNotIn("nothing real runs","".join(self.said),"the owner had switched it on")
    def test_off_takes_the_sign_in_away_even_when_atlas_is_away(self):
        self.it.run(); base,self.it.base = self.it.base,"http://127.0.0.1:1"
        with self.assertRaisesRegex(c.Stop,"Atlas does not answer"): self.it.off()
        self.assertEqual((self.docker.up,self.docker.key),(False,False)); self.assertNotIn(c.FILE,self.it.files()); self.it.base = base; self.it.off(); self.assertFalse(self.see()["claude"]); self.assertEqual(self.names(),["allowance-reader-1"])
    def test_a_new_sign_in_when_the_old_one_no_longer_works(self):
        with self.assertRaisesRegex(c.Stop,"not set up"): self.it.again()
        self.it.run(); p = lambda:next(p for p in self.it.atlas("overview")["providers"] if p["name"]=="claude"); self.it.atlas("providers/claude/pause",dict(reason="billing",detail="Claude did not take the sign-in")); self.answers = ["yes"]; self.docker.asked.clear(); self.it.again(); self.assertEqual(len([a for a in self.docker.asked if a[0]=="run"]),1); self.assertIsNone(p()["paused"]); self.assertTrue(p()["enabled"])
    def test_each_missing_thing_stops_it_in_plain_words(self):
        def no(why):
            with self.assertRaisesRegex(c.Stop,why): self.it.run()
            s = self.see(); self.assertFalse(s["claude"] or s["gauge"] or s["tasks"]); self.assertEqual(self.asks,[])
        self.docker.memory = 2*2**30; no("2.0 GB of memory and needs 4"); self.assertNotIn(c.FILE,self.it.files()); self.assertFalse(self.docker.net); self.docker.memory = 4*2**30
        (self.d/"root/atlas"/c.FILE).rename(self.d/"away"); no("Update Atlas first"); (self.d/"away").rename(self.d/"root/atlas"/c.FILE)
        self.brings = False; no("no usable sign-in for claude"); self.brings = True; self.left = "its program did not answer in time"; no("allowance could not be read"); self.left = "Claude Code gave no plan figures. Is it signed in with the subscription?"; no("Is it signed in"); self.left = 50.0
        self.env.write_text(f"ATLAS_OWNER_TOKEN={OWNER}\n"); self.docker.up = False; no("no line COMPOSE_FILE"); self.env.write_text(f"COMPOSE_FILE=a\nATLAS_OWNER_TOKEN=wrong\n")
        with self.assertRaisesRegex(c.Stop,"Atlas said no"): self.it.run()
        self.env.unlink()
        with self.assertRaisesRegex(c.Stop,"cannot be read"): self.it.run()

PLAY = '''#!{python}
import os,sys,time
print("\\x1b[2JWelcome\\r\\nVisit https://claude.ai/oauth/authorize?code=true&state=ab~c\\r\\nPaste code here if prompted > ",end="",flush=True)
got = ""
while not got.endswith(("\\r","\\n")): got += sys.stdin.read(1)
print(got)
wide,signin = os.get_terminal_size(0).columns if "broken" not in got else 80,"{signin}"
print("Your token:\\r\\n\\x1b[33m"+"\\r\\n".join(signin[i:i+wide] for i in range(0,len(signin),wide))+"\\x1b[0m\\r\\n"+("" if "bare" in got else "Store it") if "good-code" in got else "Invalid code "+"q"*60)
'''
@unittest.skipIf(os.name=="nt","it runs in a container")
class SignIn(unittest.TestCase):
    def go(self,*codes):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"claude"; p.write_text(PLAY.format(python=sys.executable,signin=SIGNIN)); p.chmod(0o755); keys = Path(d)/"keys"; keys.mkdir()
            pid,fd = pty.fork()
            if pid==0: os.environ.update(PATH=d+":"+os.environ["PATH"],KEYS=str(keys)); os.execv(sys.executable,[sys.executable,"-B","-c",(ATLAS/"agents_signin.py").read_text()])
            out,codes,end = "",list(codes),time.monotonic()+60
            while time.monotonic()<end:
                if select.select([fd],[],[],.2)[0]:
                    try: data = os.read(fd,4096).decode(errors="replace")
                    except OSError: break
                    if not data: break
                    out += data
                    if out.count("stays hidden: ")>getattr(self,"n",0) and codes: self.n = out.count("stays hidden: "); time.sleep(.2); os.write(fd,(codes.pop(0)+"\n").encode())
            code = os.waitstatus_to_exitcode(os.waitpid(pid,0)[1]); os.close(fd); f = keys/"claude"; self.n = 0
            return code,out,f.read_text() if f.exists() else None,f.stat().st_mode&0o777 if f.exists() else None
    def test_the_owner_brings_the_code_and_nobody_sees_the_sign_in(self):
        code,out,key,mode = self.go("two words","good-code-12345#x"); self.assertEqual((code,key,mode),(0,SIGNIN,0o600),out); self.assertIn("https://claude.ai/oauth/authorize?code=true&state=ab~c",out); self.assertNotIn(SIGNIN,out); self.assertNotIn("good-code",out); self.assertIn("not the whole code",out)
    def test_a_sign_in_broken_over_two_lines_is_never_half_kept(self):
        self.assertGreater(len(SIGNIN),80)
        for code in ("good-code-broken-1","good-code-broken-bare"): ended,out,key,_ = self.go(code); self.assertEqual((ended,key),(1,None),out); self.assertIn("broken over two lines",out); self.assertNotIn(SIGNIN[:30],out)
    def test_a_wrong_code_leaves_nothing(self):
        code,out,key,_ = self.go("other-code-12345"); self.assertEqual((code,key),(1,None)); self.assertIn("gave no sign-in for a subscription",out); self.assertNotIn("other-code",out); self.assertNotIn("q"*30,out)

if __name__=="__main__": unittest.main()
