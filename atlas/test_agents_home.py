"""REAL-5. The loop's home on the owner's computer: it waits, says what is missing, takes the code beside it and ends what it started. Docker is played."""
import http.server, json, os, runpy, shutil, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.request
from pathlib import Path
from unittest.mock import patch
import agents_home as home, isolated, projects_here, sample_work

HERE = Path(__file__).resolve().parent
SAID = dict(loop="l"*40,worker="w"*40,reviewer="r"*40)
def done(code=0,out=b"",err=b""): return subprocess.CompletedProcess([],code,out,err)

@unittest.skipUnless((HERE.parent/".dockerignore").exists(),"needs the whole project, not Atlas's image")
class Files(unittest.TestCase):
    def test_the_loop_is_started_for_claude_alone_with_a_sandbox_and_a_gateway(self):
        cmd = home.Home().command(); at = lambda x:cmd[cmd.index(x)+1]; self.assertEqual((cmd.count("--real"),at("--real"),at("--box"),at("--gate"),at("--checker")),(1,"claude","atlas-box-atlas","atlas-gate","code-reviewer")); self.assertNotIn("--stand-in",cmd); self.assertNotIn("--no-box",cmd)
    def test_everything_an_image_is_made_from_reaches_atlas_own_image(self):
        kept,left = (HERE/"Dockerfile").read_text(),(HERE.parent/".dockerignore").read_text()
        for name in home.IMAGES:
            for f in home.files(name):
                self.assertTrue(f.is_file(),f); rel = f.relative_to(HERE.parent).as_posix()
                self.assertTrue("!"+rel in left.split("\n") or rel.endswith(".py") and "!atlas/*.py" in left,f"{rel} is not handed to the build")
                self.assertTrue(rel in kept or rel.endswith(".py") and "atlas/*.py" in kept or rel.rsplit("/",1)[0]+" ./" in kept,f"{rel} is not in the image")
    def test_only_what_changed_is_built_again_and_so_is_what_stands_on_it(self):
        for changed,built in ((None,set()),("box.Dockerfile",{"atlas-box","atlas-box-claude","atlas-box-atlas"}),("gate.Dockerfile",{"atlas-gate"}),("requirements.txt",{"atlas-box-atlas"})):
            with tempfile.TemporaryDirectory() as d:
                there = Path(d)/"atlas"; shutil.copytree(HERE,there,ignore=shutil.ignore_patterns("__pycache__","page",".env")); marks,seen = {n:home.mark(n) for n in home.IMAGES},[]
                if changed: (there/changed).write_text((there/changed).read_text()+"\n# more\n")
                def docker(kind,*a,**k):
                    if kind=="image": return done(out=f"sha256:old-{a[-1]} {marks[a[-1]]}".encode())
                    if kind=="build": seen.append(a[a.index("-t")+1])
                    if kind=="rmi": self.assertTrue(a[0].startswith("sha256:old-"))
                    return done()
                with patch.object(home,"HERE",there), patch.object(home,"docker",docker): home.build(lambda text:None)
                self.assertEqual(set(seen),built,changed); self.assertEqual(seen,[n for n in home.IMAGES if n in built])
    def test_a_build_that_fails_says_so_and_waits(self):
        with patch.object(home,"docker",lambda kind,*a,**k:done(1,err=b"no space left")), self.assertRaisesRegex(home.Missing,"atlas-box could not be built: no space left") as e: home.build(lambda text:None)
        self.assertEqual(e.exception.later,home.AGAIN)
    def test_the_row_for_atlas_names_what_is_there(self):
        with patch.dict(os.environ,ATLAS_PROJECTS="/nowhere"): p = projects_here.one("atlas",home.ATLAS)
        for x in p.protect: self.assertTrue((HERE.parent/x).exists(),x)
        meant = projects_here.meant(p,HERE.parent) if (HERE.parent/".git").exists() else ("atlas/test_core.py","AGENTS.md")
        self.assertIn("atlas/test_core.py",meant); self.assertIn("AGENTS.md",meant); self.assertNotIn("atlas/index.html",meant)
        # Everything that runs beside Docker's control or handles the sign-in, by what each of them loads.
        import modulefinder; loaded = set()
        for f in ("agents_home","loop","isolated","agents_signin","agents-start"):
            m = modulefinder.ModuleFinder([str(HERE)]); m.run_script(str(HERE/(f+".py"))); loaded |= {Path(x.__file__).name for x in m.modules.values() if x.__file__ and Path(x.__file__).parent==HERE}
        for f in loaded: self.assertIn("atlas/"+f,p.protect)
        # And what decides what may be public (SAFE-06).
        for f in ("deliver","deliveries","advisors","shapes"): self.assertIn(f"atlas/{f}.py",p.protect)
        for name,test in p.tests.items(): self.assertTrue(name=="ticket" and test[-1]=="{file}" or list((HERE).glob(test[-1])),test)

@unittest.skipIf(os.name=="nt","it runs on Linux")
class Turns(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); self.keys = self.d/"keys"; (self.d/"memory").mkdir(); self.keys.mkdir(mode=0o700); self.net,self.code,self.said = 0,200,[]
        for p in (patch.object(home,"WORK",self.d),patch.object(home,"STATE",self.d/"memory"),patch.dict(os.environ,ATLAS_GATE_KEYS=str(self.keys),ATLAS_PROJECTS=str(self.d/"projects.json"),ATLAS_WORKER_TOKEN="old"),patch.object(home,"build",lambda say:None),patch.object(home,"asked",lambda token:self.code),
                  patch.object(home,"docker",lambda *a,**k:done(self.net)),patch.object(home,"projects",lambda:None),patch.object(home.Home,"command",lambda s:[sys.executable,"-c","import json,os,sys,time; open('"+str(self.d)+"/seen','a').write(json.dumps({k:v for k,v in os.environ.items() if k.endswith('_TOKEN')})+chr(10)); time.sleep(60)"])): p.start(); self.addCleanup(p.stop)
        self.home = home.Home(self.said.append); self.addCleanup(self.home.end)
    def why(self): self.home.turn(); self.assertIsNone(self.home.p); s = json.loads((self.d/"memory/status.json").read_text()); self.assertEqual(s["state"],"waiting"); return s["why"]
    def test_a_loop_that_works_is_left_alone_while_atlas_is_away_or_stopped(self):
        self.signins(); self.sign(); self.home.turn(); p = self.home.p; self.code = 0; self.home.turn(); self.assertIs(self.home.p,p); self.assertIsNone(p.poll()); self.assertIn("does not answer for a moment",self.said[-1])
        self.code = 403; self.home.turn(); self.assertIs(self.home.p,p); self.assertIsNone(p.poll()); self.code = 401; self.assertIn("after a restore",self.why()); self.assertIsNotNone(p.poll())
    def test_a_fault_in_the_copies_does_not_keep_the_loop_from_starting(self):
        self.signins(); self.sign(); tries = []
        def bad(): tries.append(1); raise isolated.Refused("git clone failed")
        with patch.object(home,"projects",bad), patch.object(home,"newest",lambda:None): self.home.turn(); self.assertIsNone(self.home.p.poll())
        with patch.object(home,"projects",bad), patch.object(home,"newest",lambda:Path("/tmp")), patch.object(home,"gather",lambda c:None): self.home.fresh = 0; self.home.turn(); self.home.turn()
        self.assertEqual(len(tries),2,"one try an hour once there is a copy")
    def signins(self,**more): (self.d/"signins.json").write_text(json.dumps({**SAID,**more}))
    def sign(self,text="sk-ant-oat01-"+"x"*50): f = self.keys/"claude"; f.write_text(text); f.chmod(0o600)
    def seen(self,n):
        end = time.monotonic()+20
        while time.monotonic()<end and (not (self.d/"seen").exists() or len((self.d/"seen").read_text().splitlines())<n): time.sleep(.02)
        return [json.loads(x) for x in (self.d/"seen").read_text().splitlines()]
    def test_it_says_each_missing_thing_and_then_runs_and_ends(self):
        self.assertIn("no sign-ins to Atlas yet",self.why()); self.signins(loop=""); self.assertIn("no sign-ins",self.why()); self.signins()
        self.code = 401; self.assertIn("as after a restore",self.why()); self.code = 0; self.assertIn("does not answer yet",self.why()); self.code = 200
        self.assertIn("no usable sign-in for claude",self.why()); self.sign("sk-ant-api03-"+"x"*50); self.assertIn("not the kind a subscription gives",self.why()); self.sign(); self.net = 1; self.assertIn("network atlas-gate-out is not",self.why()); self.net = 0
        self.home.turn(); self.assertEqual(json.loads((self.d/"memory/status.json").read_text())["state"],"running"); self.assertEqual(self.seen(1),[{f"ATLAS_{k.upper()}_TOKEN":v for k,v in SAID.items()}])
        p = self.home.p; self.home.turn(); self.assertIs(self.home.p,p,"one loop, not a second"); self.assertNotIn("l"*40,"".join(self.said)); self.assertNotIn("x"*50,"".join(self.said))
        self.signins(worker="n"*40); self.home.turn(); self.assertIsNotNone(p.poll(),"the old loop is ended before the new one begins"); self.assertEqual(self.seen(2)[1]["ATLAS_WORKER_TOKEN"],"n"*40)
        q = self.home.p; (self.keys/"claude").unlink(); self.assertIn("no usable sign-in",self.why()); self.assertIsNotNone(q.poll(),"without the sign-in nothing goes on")
        self.sign(); self.home.turn(); q = self.home.p; q.kill(); q.wait(); self.assertEqual(self.home.turn(),home.AGAIN); self.assertIsNone(self.home.p); self.home.turn(); self.assertIsNotNone(self.home.p)

@unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
class Copies(unittest.TestCase):
    def test_the_row_is_kept_as_this_version_has_it_and_older_copies_go_once_nothing_is_only_there(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder); source = sample_work.make(d/"source"); git = lambda at,*a:subprocess.run(["git","-C",str(at),"-c","user.name=S","-c","user.email=s@example.invalid",*a],check=True,capture_output=True)
            row = {"from":str(source),"branch":"main","folder":str(d/"copies"),"tests":{"unit":["true"]},"named":["test_*"],"protect":["followup.py"]}
            git(source,"branch","-M","main")
            with patch.dict(os.environ,ATLAS_PROJECTS=str(d/"projects.json")), patch.object(home,"ATLAS",row):
                (d/"projects.json").write_text(json.dumps({"mine":{"kept":1},"atlas":{"tests":{"old":["x"]}}})); self.assertIsNone(home.projects()); said = json.loads((d/"projects.json").read_text()); self.assertEqual(said["mine"],{"kept":1}); self.assertEqual({k:v for k,v in said["atlas"].items() if k!="copy"},row)
                first = Path(said["atlas"]["copy"]); git(first,"branch","atlas/a-1"); git(source,"commit","-q","--allow-empty","-m","x"); home.projects(); second = Path(json.loads((d/"projects.json").read_text())["atlas"]["copy"]); self.assertNotEqual(first,second); self.assertTrue(first.exists(),"not old yet")
                old = time.time()-home.OLD-9; os.utime(first,(old,old)); (first/"left.txt").write_text("x"); os.utime(first,(old,old)); home.tidy(second); self.assertTrue(first.exists(),"something in it was never handed in"); (first/"left.txt").unlink()
                git(first,"branch","atlas/b-1"); os.utime(first,(old,old)); home.tidy(second); self.assertTrue(first.exists(),"a result that is nowhere else"); git(first,"branch","-D","atlas/b-1"); os.utime(first,(old,old)); home.tidy(second); self.assertFalse(first.exists()); self.assertTrue(second.exists())
                # A job that began in one copy ends there, after two newer ones were made. Its result still arrives.
                git(source,"commit","-q","--allow-empty","-m","y"); home.projects(); git(source,"commit","-q","--allow-empty","-m","z"); home.projects(); third = home.newest(); self.assertNotEqual(second,third)
                git(second,"branch","atlas/late-1"); self.assertIn("atlas/late-1",(home.gather(third),isolated.git(third,"branch","--list","atlas/late-1"))[1]); home.gather(third)
                # The real order: the branch is there from a job's start, and moves in the old copy when the job ends after a refresh.
                tree = d/"job"; base = isolated.git(third,"rev-parse","HEAD").strip(); git(third,"worktree","add","-q","-B","atlas/runs-1",str(tree),base); git(source,"commit","-q","--allow-empty","-m","w"); home.projects(); fourth = home.newest(); self.assertNotEqual(third,fourth); self.assertEqual(isolated.git(fourth,"rev-parse","atlas/runs-1").strip(),base)
                (tree/"new.txt").write_text("x"); done = isolated.record(third,tree,base,"atlas/runs-1","Done",d)[0]; home.gather(fourth); self.assertEqual(isolated.git(fourth,"rev-parse","atlas/runs-1").strip(),done); home.gather(fourth)
                git(third,"worktree","remove","--force",str(tree))
                for name in ("atlas/gone-1","atlas/good-1"):      # one result that cannot be read does not hold back the next (STICK-2)
                    git(third,"worktree","add","-q","--detach",str(tree),base); (tree/"more.txt").write_text(name); at = isolated.record(third,tree,base,name,"Done",d)[0]; git(third,"worktree","remove","--force",str(tree))
                    if name=="atlas/gone-1": lost = Path(third)/".git/objects"/at[:2]/at[2:]; lost.chmod(0o600); lost.write_bytes(b"")
                home.gather(fourth); self.assertEqual(at,isolated.git(fourth,"rev-parse","atlas/good-1").strip()); self.assertFalse(isolated.git(fourth,"branch","--list","atlas/gone-1"))
                with patch.object(home.projects_here,"bring",side_effect=AssertionError("asked again at once")): home.gather(fourth)
                (fourth.parent/"broken/.git").mkdir(parents=True); home.gather(fourth); self.assertIsNone(home.projects(),"a copy that Git cannot read stops nothing"); shutil.rmtree(fourth.parent/"broken"); third = fourth
                git(second,"worktree","add","-q","--detach",str(d/"lost")); shutil.rmtree(d/"lost"); os.utime(second,(old,old)); home.tidy(third); self.assertFalse(second.exists(),"a power cut leaves Git's note of a folder that is gone")
                source.rename(d/"gone"); self.assertIn("could not be copied",home.projects(),"the copy from before still does")
                (d/"projects.json").unlink()
                with self.assertRaisesRegex(home.Missing,"could not be copied"): home.projects()

DOCKER = '''#!{python}
import json, os, shutil, sys
d = {d!r}; a = sys.argv[1:]; now = open(d+"/image").read()
if now=="broken": print("the daemon is away",file=sys.stderr); sys.exit(1)
if a[0]=="ps": assert "label=com.docker.compose.project=atlas-x" in a; print("c1" if now else "")
if a[0]=="inspect": print(now)
if a[0]=="create": print("made-"+a[1])
if a[0]=="cp": shutil.copytree(d+"/"+a[1].split(":")[0][5:].replace(":","_"),a[2]) if os.path.exists(d+"/"+a[1].split(":")[0][5:]) else sys.exit(2)
if a[0]=="rm": open(d+"/removed","a").write(a[1]+"\\n")
'''
@unittest.skipIf(sys.platform=="win32","it runs on Linux")
class Start(unittest.TestCase):
    def test_an_older_starter_is_noticed(self):
        with tempfile.TemporaryDirectory() as d:
            at = Path(d)/"x"; self.assertFalse(home.older(at)); shutil.copy(HERE/"agents-start.py",at); self.assertFalse(home.older(at)); at.write_text("old"); self.assertTrue(home.older(at))
    """agents-start.py itself, with a played Docker and a played Atlas."""
    def test_it_takes_the_code_beside_it_and_the_other_after_a_change(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder); (d/"docker").write_text(DOCKER.format(python=sys.executable,d=folder)); (d/"docker").chmod(0o755); (d/"image").write_text("")
            for n in ("aaaa","bbbb"): (d/n).mkdir(); (d/n/"agents_home.py").write_text(f"import os,signal,sys,time\ndef end(*a): open({folder!r}+'/log','a').write('end {n}\\n'); sys.exit()\nsignal.signal(signal.SIGTERM,end); open({folder!r}+'/log','a').write('start {n}\\n'); time.sleep(60)")
            (d/"cccc").mkdir()
            with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
            p = subprocess.Popen([sys.executable,"-B","-u",str(HERE/"agents-start.py")],env={**os.environ,"PATH":folder+":"+os.environ["PATH"],"ATLAS_AGENTS_WORK":folder+"/work","ATLAS_AGENTS_PROJECT":"atlas-x","ATLAS_AGENTS_LOOK":".1","ATLAS_AGENTS_PORT":str(port)},stdout=subprocess.PIPE,text=True); self.addCleanup(p.kill)
            log = lambda:(d/"log").read_text().split("\n")[:-1] if (d/"log").exists() else []
            def comes(want):
                end = time.monotonic()+20
                while log()!=want and time.monotonic()<end: time.sleep(.05)
                self.assertEqual(log(),want); self.assertIsNone(p.poll())
            self.assertIn("does not run here yet",p.stdout.readline())
            for image,want in (("aaaa",["start aaaa"]),("broken",["start aaaa"]),("",["start aaaa"]),("bbbb",["start aaaa","end aaaa","start bbbb"])): (d/"image").write_text(image); time.sleep(.4); comes(want)
            (d/"image").write_text("cccc"); comes(["start aaaa","end aaaa","start bbbb","end bbbb"]); (d/"image").write_text("aaaa"); comes(["start aaaa","end aaaa","start bbbb","end bbbb","start aaaa"])
            p.terminate(); p.wait(20); self.assertEqual(log()[-1],"end aaaa"); self.assertEqual((d/"removed").read_text().split(),["made-aaaa","made-bbbb","made-cccc","made-aaaa"]); p.stdout.close()
    def test_the_door_leads_to_atlas_and_keeps_the_name(self):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_POST(self): got = self.rfile.read(int(self.headers["content-length"])); self.send_response(200); self.end_headers(); self.wfile.write(self.headers["host"].encode()+b" "+str(len(got)).encode())
        with http.server.ThreadingHTTPServer(("127.0.0.1",0),H) as s:
            threading.Thread(target=s.serve_forever,daemon=True).start()
            with socket.socket() as x: x.bind(("127.0.0.1",0)); port = x.getsockname()[1]
            it = runpy.run_path(str(HERE/"agents-start.py")); it["door"].__globals__.update(HERE=("127.0.0.1",port),THERE=s.server_address); it["door"]()
            for size in (3,300_000):
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/x",data=b"x"*size),timeout=10) as r: self.assertEqual(r.read(),f"127.0.0.1:{port} {size}".encode())
            s.shutdown()

if __name__=="__main__": unittest.main()
