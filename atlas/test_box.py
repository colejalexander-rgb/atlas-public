"""BOX-01. What an agent runs stays in a throwaway container. Needs Docker and the image from box.Dockerfile, except for the first class."""
import io, json, os, shutil, signal, subprocess, sys, tarfile, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
import agents, box, checker, isolated, loop, providers, sample_work, test_isolated

HERE,IMAGE = Path(__file__).resolve().parent,"atlas-box"
READY = sys.platform=="linux" and bool(shutil.which("docker") and shutil.which("git")) and subprocess.run(["docker","image","inspect",IMAGE],capture_output=True).returncode==0
if os.environ.get("ATLAS_NEEDS_BOX") and not READY: raise RuntimeError("The sandbox image is missing, so BOX-01 would go untested")
os.environ["ATLAS_BOX_LABEL"] = f"test-{os.getpid()}"      # other tests may use the sandbox at the same time
def boxes(): return subprocess.run(["docker","ps","-aq","--filter","label="+box.label()],capture_output=True,text=True).stdout.split()
def entry(name,data=b"",**kw):
    m = tarfile.TarInfo(name); m.size = len(data)
    for k,v in kw.items(): setattr(m,k,v)
    return m,data

@unittest.skipIf(sys.platform=="win32","needs links and modes as Linux has them")
class Unpacking(unittest.TestCase):
    """BOX-2. The archive that comes out is written by whoever controlled the inside, so none of it is trusted."""
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name).resolve(); self.tree = self.dir/"tree"; self.tree.mkdir()
        (self.tree/".git").write_text("gitdir: /real"); (self.tree/"old").write_text("x"); (self.dir/"victim").write_text("safe")
    def unpack(self,*entries):
        path = self.dir/"a.tar"
        with tarfile.open(path,"w") as t:
            for m,data in entries: t.addfile(m,io.BytesIO(data))
        return box.unpack(path,self.tree)
    def test_ordinary_files_replace_what_was_there(self):
        self.assertEqual(self.unpack(entry("./a/b",b"1",mode=0o4755),entry("./c",b"2",mode=0o666),entry("./l",type=tarfile.SYMTYPE,linkname="/etc/passwd")),[])
        self.assertEqual(sorted(p.name for p in self.tree.iterdir()),[".git","a","c","l"]); self.assertEqual([(self.tree/f).stat().st_mode&0o7777 for f in ("a/b","c")],[0o755,0o644])
        self.assertEqual(os.readlink(self.tree/"l"),"/etc/passwd")
    def test_nothing_is_written_outside(self):
        link = lambda name,to:entry(name,type=tarfile.SYMTYPE,linkname=to)
        for bad in ([entry("../victim",b"x")],[entry("a/../../victim",b"x")],[entry(str(self.dir/"victim"),b"x")],[link("a",".."),link("a/victim","/etc")],[link("a",str(self.dir)),link("a/new","/etc")],[entry("c",b"1"),entry("c",b"2")],[entry("c",b"1"),entry("c/d",b"2")]):
            with self.subTest([m.name for m,_ in bad]): self.assertRaises(box.Bad,self.unpack,*bad)
        self.unpack(link("a",".."),entry("a2/victim",b"x")); self.assertEqual((self.dir/"victim").read_text(),"safe"); self.assertFalse((self.dir/"new").exists())
        self.assertRaises(box.Bad,self.unpack,link("a",".."),entry("a/victim",b"x")); self.assertEqual((self.dir/"victim").read_text(),"safe")
    def test_a_path_through_a_link_makes_nothing_outside(self):
        outside = self.dir/"outside"; outside.mkdir()
        through = entry("a",type=tarfile.SYMTYPE,linkname=str(outside)),entry("a/made/link",type=tarfile.SYMTYPE,linkname="x")
        for order in (through,through[::-1]):
            self.assertRaises(box.Bad,self.unpack,*order); self.assertEqual(list(outside.iterdir()),[])
    def test_git_files_devices_and_hard_links_stay_behind(self):
        for name in (".git",".git/config",".GIT/config","sub/.git/hooks/x",".git./config","GIT~1/config"): self.assertEqual(self.unpack(entry(name,b"x")),["Git files of its own"],name)
        self.assertEqual((self.tree/".git").read_text(),"gitdir: /real"); self.assertEqual([p.name for p in self.tree.iterdir()],[".git"])
        self.assertEqual(self.unpack(entry("d",type=tarfile.CHRTYPE),entry("p",type=tarfile.FIFOTYPE),entry("h",type=tarfile.LNKTYPE,linkname="../victim")),["special files"])
    def test_size_and_damage(self):
        with patch.object(box,"SIZE",1): self.assertRaises(box.Bad,self.unpack,entry("a",b"x"*(700<<10)),entry("b",b"x"*(700<<10)))
        with patch.object(box,"FILES",2): self.assertRaises(box.Bad,self.unpack,*(entry(str(n)) for n in range(4)))
        self.assertRaises(box.Bad,self.unpack,entry("d/"*70+"f",b"x")); self.assertEqual(self.unpack(entry("a",b"x",pax_headers={"GNU.sparse.map":"0,1","GNU.sparse.size":str(1<<40)})),["special files"])
        whole = self.dir/"z.tar"
        with tarfile.open(whole,"w:gz") as t: t.addfile(entry("a")[0])
        self.assertRaises(box.Bad,box.unpack,whole,self.tree)
        (self.dir/"a.tar").write_bytes(b"rubbish"*999); self.assertRaises(box.Bad,box.unpack,self.dir/"a.tar",self.tree)
    def test_the_command_line(self):
        for image in ("","--privileged","a b","-v/:/x",None): self.assertRaises(providers.Off,box.Box,image)
        b = box.Box("atlas-box"); self.assertEqual(b.command([sys.executable,str(HERE/"fake_provider.py"),"x"],A="1")[-4:],[b.name,"python3","/opt/agent/fake_provider.py","x"])
        with patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":"x","RELAY_WORKER_TOKEN":"x"}): self.assertFalse([k for k in box.quiet() if k.startswith(("ATLAS_","RELAY_"))])

@unittest.skipIf(sys.platform=="win32","the loop runs on Linux")
class Refusing(unittest.TestCase):
    """BOX-4."""
    def test_the_loop_wants_a_sandbox_or_a_clear_no(self):
        env = {**os.environ,"ATLAS_LOOP_TOKEN":"a","ATLAS_WORKER_TOKEN":"b","ATLAS_REVIEWER_TOKEN":"c"}
        def said(*more): r = subprocess.run([sys.executable,"-B",str(HERE/"loop.py"),"--repo",".",*more],env=env,capture_output=True,text=True,timeout=40); self.assertNotEqual(r.returncode,0); return r.stderr
        self.assertIn("--box",said()); self.assertIn("nothing starts",said("--box","atlas-box-that-is-not-there")); self.assertIn("not allowed with",said("--box","x","--no-box"))

@unittest.skipUnless(READY,"needs Docker and the atlas-box image")
class Work(test_isolated.Worker):
    """BOX-1 to BOX-4, with a real server, worker and container."""
    def start(self,*work,rev=1,ok=True,test=None,seconds=None,image=IMAGE,more=(),provider=None,**kw):
        cmd = [sys.executable,str(HERE/"isolated.py"),self.id,str(rev),"--base",self.base,"--repo",str(self.repo),"--protect",kw.get("protect","test_followup.py"),"--box",image,*more,
               "--test",json.dumps(test or [sys.executable,"-B","test_followup.py"]),"--ttl",str(seconds or 30)]
        cmd += ["--provider",provider[0],"--prompt",kw.get("prompt","Stop duplicates"),"--effort","high","--fake",json.dumps([sys.executable,str(HERE/"fake_provider.py"),*provider])] if provider else ["--work",json.dumps(list(work) or [sys.executable,str(HERE/"sample_work.py")])]
        r = subprocess.Popen(cmd,env={**os.environ,"ATLAS_WORKER_TOKEN":self.token,"PRIVATE_THING":"must-not-leak"},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if kw.get("wait") is False: return r
        out,_ = r.communicate(timeout=90); self.assertEqual(r.returncode==0,ok,out); self.assertNotIn(self.token,out); return out
    def setUp(self): super().setUp(); self.token = self.api("identities",name=self.id,scopes=["worker"])["token"]      # so a killed worker's lease is nobody else's
    def tearDown(self): self.assertEqual(boxes(),[],"No container may be left"); self.assertEqual(len(self.git("worktree","list").splitlines()),1)
    def log(self,n=1): return self.api(f"tasks/{self.id}/attempts/{n}/result")["log"]
    def last(self): return self.attempts()[-1]
    # A sandbox has no Git history to commit to, and shares no folder where a file could show that it still runs.
    test_a_worker_that_commits_its_own_work_is_reported = test_moving_or_hiding_a_changed_test_is_a_failure = test_cancelling_kills_the_work = test_a_job_that_changes_gits_settings_gains_nothing = test_the_record_stands_on_what_the_job_started_from = test_a_link_never_leads_the_test_back_to_the_work = None

    def test_what_the_agent_is_told_arrives_on_its_input(self):
        """SAFE-06, HARD-6. Neither Docker's command nor the one inside holds the words."""
        self.api("tasks",id=self.id,title="x"); self.claude("switch",enabled=True)
        if next(p for p in self.api("overview")["providers"] if p["name"]=="claude").get("paused"): self.claude("resume")      # another test of this class may have left it paused
        told = "Do this one job from Atlas, made up: juniper"
        self.start("unused",provider=("claude","ok"),prompt=told); self.assertEqual(self.last()["outcome"],"passed",self.last()); self.assertIn("Pretend work. "+told,self.log())
    def test_it_finds_nothing_of_the_computer(self):
        self.api("tasks",id=self.id,title="x"); secret = self.dir/"secret"; secret.write_text("private-words")
        look = f"""cat {secret}; ls {self.repo}; ls /var/run/docker.sock; ls /sys/class/net; id -u; grep CapEff /proc/self/status; touch /usr/x && echo WROTE; env; echo x > new
python3 -c "
import socket
for a in ('{self.base.split(':')[1][2:]}',{self.base.rsplit(':',1)[1]}),('.'.join(['172','17','0','1']),2375),('1.1.1.1',53):
    try: socket.create_connection(a,2); print('REACHED',a)
    except OSError as e: print('no route')
" """
        self.start("sh","-c",look,test=["sh","-c","ls /sys/class/net; env"]); said = self.log()
        self.assertIn("Ran in a sandbox",said); self.assertEqual(said.count("no route"),3); self.assertIn("10001",said); self.assertIn("CapEff:\t0000000000000000",said)
        for bad in ("private-words","REACHED","WROTE","must-not-leak","WORKER_TOKEN","eth0","docker.sock\n"+"/var"): self.assertNotIn(bad,said)
    def test_its_git_files_never_reach_the_computers_git(self):
        self.api("tasks",id=self.id,title="x"); mark = self.dir/"pwned"
        evil = f"""rm -f .git; mkdir -p .git sub/.git; for d in .git sub/.git; do printf '[core]\\n fsmonitor = touch {mark}\\n[filter "x"]\\n clean = touch {mark}\\n' > $d/config; done; echo '* filter=x' > .gitattributes; echo x > new; echo y > sub/f"""
        self.start("sh","-c",evil,test=["true"]); self.assertEqual(self.last()["outcome"],"passed"); self.assertFalse(mark.exists()); self.assertIn("Git files of its own",self.log())
        self.assertIn("sub/f",self.api(f"tasks/{self.id}/attempts/1/result")["diff"])
    def test_hiding_a_changed_test_is_a_failure(self):
        self.api("tasks",id=self.id,title="x")
        for n,work in enumerate(("mv test_followup.py other.py","rm test_followup.py; ln -s /dev/null test_followup.py")):
            self.start("sh","-c",work,test=["true"],rev=1+2*n); self.assertIn("protected",self.last()["evidence"])
    def test_what_is_too_much_is_only_the_jobs_failure(self):
        self.api("tasks",id=self.id,title="x",max_attempts=5)
        for n,(work,why) in enumerate((("dd if=/dev/zero of=big bs=1M count=900 && echo x > new","The worker stopped with exit 1"),("truncate -s 2G sparse","more than"),("yes","The worker stopped"),("python3 -c 'x=bytearray(2**31)'","exit 137"))):
            with self.subTest(work): self.start("sh","-c",work,test=["true"],rev=1+2*n); self.assertEqual(self.last()["outcome"],"failed"); self.assertIn(why,self.last()["evidence"])
            if n%2: r = next(t for t in self.api("overview")["tasks"] if t["id"]==self.id); r["held"] and self.api(f"tasks/{self.id}/release",revision=r["revision"])
    def test_folders_without_end_and_names_git_refuses_are_the_jobs_failure(self):
        self.api("tasks",id=self.id,title="x")
        for n,(work,why) in enumerate((("python3 -c \"import os\nfor _ in range(1500): os.mkdir('d'); os.chdir('d')\"; echo x > new","deep"),("mkdir -p 'a/.git ::$INDEX_ALLOCATION'; echo x > 'a/.git ::$INDEX_ALLOCATION/ghp_"+"a"*36+"'","Git does not take"))):
            with self.subTest(why): self.start("sh","-c",work,test=["true"],rev=1+2*n); self.assertEqual(self.last()["outcome"],"failed"); self.assertIn(why,self.last()["evidence"])
    def test_what_it_left_running_is_gone_before_the_test(self):
        self.api("tasks",id=self.id,title="x"); self.start("sh","-c","(while true; do echo z > late; done) & sleep .3; echo x > new",test=["sh","-c","ls /proc | grep -c '^[0-9]'; cat new"]); self.assertEqual(self.last()["outcome"],"passed")
    def wait(self,true):
        for _ in range(200):
            if true(): return
            time.sleep(.05)
        self.fail("It did not happen")
    def busy(self): return self.attempts() and len(boxes())==1 and b"sleep" in subprocess.run(["docker","top",boxes()[0]],capture_output=True).stdout
    def test_a_stop_and_a_killed_worker_end_the_container(self):
        self.api("tasks",id=self.id,title="x"); p = self.start("sh","-c","sleep 50",wait=False,seconds=5); self.wait(self.busy)
        self.api(f"tasks/{self.id}/cancel",revision=2); self.assertIn("Atlas ended this run",p.communicate(timeout=10)[0]); self.assertEqual(boxes(),[])
        self.id += "b"; self.api("tasks",id=self.id,title="x"); p = self.start("sh","-c","sleep 50",wait=False,seconds=5); self.wait(self.busy); os.kill(p.pid,signal.SIGKILL); p.communicate(); self.wait(lambda:not boxes())
        self.api(f"tasks/{self.id}/cancel",revision=2); isolated.tidy(self.repo)
    def test_no_sandbox_means_no_start(self):
        self.api("tasks",id=self.id,title="x"); self.assertIn("nothing starts",self.start(image="atlas-not-there",ok=False))
        with tempfile.TemporaryDirectory() as d:
            os.symlink(shutil.which("git"),d+"/git")
            with patch.dict(os.environ,{"PATH":d}): self.assertIn("Docker is not installed",self.start(ok=False))
        with patch.dict(os.environ,{"DOCKER_HOST":"tcp://127.0.0.1:1"}): self.assertIn("nothing starts",self.start(ok=False))
        self.assertEqual(self.attempts(),[])
    def test_a_program_can_save_its_state_and_stop_when_asked(self):
        self.api("tasks",id=self.id,title="x",load="heavy"); program = """import json,os,time
state,n = os.environ['ATLAS_STATE'],0
if os.path.exists(state): n = json.load(open(state))['step']; print('from',n)
while n<400:
    n += 1; json.dump(dict(step=n,state='s'*n),open(state+'.new','w')); os.replace(state+'.new',state); time.sleep(.1)
    if os.path.exists(os.environ['ATLAS_DRAIN']): raise SystemExit(75)
    if n>=9 and os.environ['ATLAS_ATTEMPT']!='1': break
open('new','w').write('x')
"""
        p = self.start("python3","-c",program,test=["true"],more=["--can-yield"],wait=False,seconds=6)
        self.wait(self.attempts); time.sleep(2.5); m = self.api("overview")["modes"]; self.mode(m,"gaming"); out,_ = p.communicate(timeout=40); self.assertEqual(p.returncode,0,out)
        self.assertIn("Stopped when asked",self.last()["evidence"],self.last()); self.assertEqual(self.api("overview")["modes"]["not_free"],[]); self.mode(self.api("overview")["modes"],"normal")
        self.start("python3","-c",program,test=["true"],more=["--can-yield"],rev=next(t for t in self.api("overview")["tasks"] if t["id"]==self.id)["revision"]); self.assertEqual(self.last()["outcome"],"passed"); self.assertIn("from ",self.log(2))
    def mode(self,m,to): self.api("modes",revision=m["revision"],mode=to)

@unittest.skipUnless(READY,"needs Docker and the atlas-box image")
class Whole(unittest.TestCase):
    """BOX-1. The checker, and the loop from a job to its verdict."""
    def test_the_checker(self):
        for p in providers.PROVIDERS:
            fake = lambda mode:[sys.executable,str(HERE/"fake_provider.py"),p,mode]
            self.assertEqual(checker.ask(p,fake("check"),"Tidy",'+"""why"""\n',image=IMAGE)[0],"approved"); self.assertRaises(checker.Paused,checker.ask,p,fake("signedout"),"x","x",image=IMAGE)
        self.assertRaises(checker.NoVerdict,checker.ask,"codex",[*fake("hang")],"x","x",seconds=1,image=IMAGE); self.assertRaises(providers.Off,checker.ask,"codex",fake("check"),"x","x",image="atlas-not-there"); self.assertEqual(boxes(),[])
    def test_the_loop(self):
        with tempfile.TemporaryDirectory() as d:
            g = agents.Stage(d)
            try:
                g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
                for id,p in (("builder","claude"),("checker","codex")): g.s.ok("crew",dict(id=id,name=id.title(),duty="x",part="staff",provider=p)); g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
                g.s.ok("tasks",dict(id="job",title="One reminder",agent="builder",needs_review=True,retry_wait=1)); seen = []
                l = loop.Loop(g.s,g.repo,g.worker,g.reviewer,("wrong","corrected"),ttl=10,say=seen.append,box=IMAGE)
                l.run(lambda:g.s.ok("overview")["tasks"][0]["review"]=="approved" or len(seen)>12,idle=.5)
                o = g.s.ok("overview"); self.assertEqual(([a["outcome"] for a in o["attempts"]],o["tasks"][0]["review"]),(["failed","passed"],"approved"),seen)
                self.assertIn("Ran in a sandbox",g.s.ok("tasks/job/attempts/2/result",token=g.reviewer)["log"]); self.assertEqual(boxes(),[])
            finally: g.s.stop()

del test_isolated.Worker      # imported for its server and its tests, and run in its own file
if __name__=="__main__": unittest.main()
