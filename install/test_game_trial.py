"""POOL-01 D3: the report on a gaming trial never turns a missing, noisy or mixed reading into a pass. All recordings are made up."""
import json, random, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import game_trial as g

GOOD = dict(cpu_pct=1,core_mb=300,total_mb=900,portal_p95_ms=120,ai_compute_pct=0,ai_vram_mb=0,lost=0,duplicates=0,jobs_per_hour=10)
class Trial(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.lines = {}
    def record(self,run,ms=10,slow=20,hitches=0,column="MsBetweenPresents",app="Secret Game.exe",count=2000):
        """2,000 frames, 2% of them slow, and a few long hitches."""
        times = [slow]*(count//50)+[ms]*(count-count//50-hitches)+[ms*5]*hitches
        (self.dir/f"{run}.csv").write_text(f"Application,ProcessID,{column},Run\n"+"".join(f"{app},7,{t},{run}\n" for t in times),encoding="utf-8")
    def trial(self,**changed):
        for w in "ABC":
            for n in (1,2,3): self.record(f"{w}-{n}",**changed.get(w,{})); self.lines[f"{w}-{n}"] = dict(GOOD)
        self.measures()
    def measures(self): (self.dir/"measures.csv").write_text("run,"+",".join(g.MEASURES)+"\n"+"".join(r+","+",".join(str(v.get(k,"")) for k in g.MEASURES)+"\n" for r,v in self.lines.items()),encoding="utf-8")
    def report(self): return g.report(g.load(self.dir))
    def result(self,which,check): return next(c["result"] for c in self.report()["checks"][which] if c["check"]==check)
    def unusable(self,text):
        with self.assertRaisesRegex(g.Unusable,text): self.report()
    def test_numbers_of_one_run(self):
        self.record("A-1",hitches=20); r = g.frames(self.dir/"A-1.csv")
        self.assertAlmostEqual(r["fps"],1000/((40*20+1940*10+20*50)/2000)); self.assertAlmostEqual(r["low"],20); self.assertEqual((r["p99"],r["stutters"]),(20,20))
    def test_no_difference_meets_every_target(self):
        self.trial(); r = self.report(); self.assertTrue(r["met"]); self.assertEqual({c["result"] for w in r["checks"].values() for c in w},{"met"})
    def test_each_target_can_be_missed(self):
        self.trial(C=dict(ms=10.3)); self.assertEqual((self.result("C","average FPS"),self.result("B","average FPS")),("missed","met"))
        self.trial(B=dict(slow=21.5)); self.assertEqual([self.result("B",g.NAMES[k]) for k in ("fps","low","p99")],["met","missed","missed"]); self.assertFalse(self.report()["met"])
        self.trial(C=dict(hitches=3)); self.assertEqual(self.result("C","no new repeated stutter"),"missed")
        self.trial(); self.record("C-2",hitches=2); self.assertEqual(self.result("C","no new repeated stutter"),"met")
        for name,value in (("cpu_pct",2),("ai_compute_pct",1),("core_mb",1500),("portal_p95_ms",501),("ai_vram_mb",1)):
            self.trial()
            for n in (1,2,3): self.lines[f"C-{n}"][name] = value
            self.measures(); self.assertEqual((self.result("C",name),self.report()["met"]),("missed",False),name)
        self.trial(); self.lines["C-3"]["lost"] = 1; self.measures(); self.assertEqual(self.result("C","lost"),"missed")
    def test_a_faster_run_is_no_loss(self):
        self.trial(B=dict(ms=9.8,slow=19)); self.assertTrue(self.report()["met"])
    def test_noise_and_gaps_never_pass(self):
        self.trial(); self.record("A-2",ms=10.5); self.assertEqual((self.result("C","average FPS"),self.report()["met"]),("too noisy, repeat",False))
        self.trial(); self.record("C-2",ms=15,count=1350); self.assertEqual((self.result("C","average FPS"),self.report()["met"]),("too noisy, repeat",False))
        self.trial(C=dict(hitches=18,count=20000),**{w:dict(count=20000) for w in "AB"}); self.record("A-3",hitches=20,count=20000); self.assertEqual(self.result("C","no new repeated stutter"),"missed")
        self.assertEqual(self.result("B","no new repeated stutter"),"too noisy, repeat")
        self.trial()
        for n,ms in ((1,12.5),(2,13),(3,14)): self.record(f"C-{n}",ms=ms,count=int(20000//ms))
        self.assertEqual(self.result("C","average FPS"),"missed","worse in every round is no noise")
        self.trial(); del self.lines["C-2"]["portal_p95_ms"]; self.measures(); self.assertEqual((self.result("C","portal_p95_ms"),self.report()["met"]),("not measured",False))
        (self.dir/"measures.csv").unlink(); self.assertEqual((self.result("B","lost"),self.report()["met"]),("not measured",False))
    def test_both_names_of_the_column_and_missing_frames(self):
        self.trial(B=dict(column="FrameTime"),C=dict(column="msBetweenPresents")); p = self.dir/"C-1.csv"; p.write_text(p.read_text()+"Secret Game.exe,7,NA,\n"); self.assertTrue(self.report()["met"])
    def test_files_that_cannot_be_used(self):
        self.trial(); (self.dir/"C-3.csv").unlink(); (self.dir/"measures.csv").unlink(); self.unusable("C has 2 runs")
        self.trial(); self.record("B-4"); self.unusable("B and A need the same rounds")
        for change,text in ((dict(count=900),"900 frames"),(dict(count=3000),"differ in length"),(dict(column="Other"),"no column")): self.trial(); (self.dir/"B-4.csv").unlink(missing_ok=True); self.record("A-1",**change); self.unusable(text)
        self.trial(); p = self.dir/"A-1.csv"; p.write_text(p.read_text()+"Other.exe,8,10,\n"); self.unusable("more than one program")
        for bad in ("nan","inf","-1","x"): self.trial(); p.write_text(p.read_text()+f"Secret Game.exe,7,{bad},\n"); self.unusable("number")
        self.trial(C=dict(app="Other Secret.exe")); self.unusable("^The recordings are not all of the same program$")
        self.trial(); p.write_text(p.read_text().replace("Secret Game.exe","")); self.unusable("does not say which program")
        self.trial(); p.write_text(p.read_text()+"Secret Game.exe,7,NA,\n"*50); self.unusable("lacks more than 1%")
        self.trial(); p.write_text(p.read_text()+"Secret Game.exe,7,0,\n"*50); self.unusable("lacks more than 1%")
        self.trial(); q = p.read_text().splitlines(); p.write_text(q[0]+",SwapChainAddress\n"+"".join(f"{l},{i%2}\n" for i,l in enumerate(q[1:]))); self.unusable("more than one program or window")
        self.trial(); m = self.dir/"measures.csv"; m.write_text(m.read_text().replace("\n",",\n")); self.assertTrue(self.report()["met"]); m.write_text(m.read_text().replace("retries","ai_gpu",1)); self.unusable("^measures.csv has a column this does not know")
        self.trial(); (self.dir/"C-2.csv").write_bytes((self.dir/"C-1.csv").read_bytes()); self.unusable("C-2.csv is the same recording as C-1.csv")
        self.trial(); self.lines["E-9"] = GOOD; self.measures(); self.unusable("without a recording")
        self.lines.pop("E-9"); self.trial(); (self.dir/"Secret Game.csv").write_text("x"); self.unusable("^A file has a name this cannot place")
    def test_stutters_that_differ_by_chance_are_no_finding(self):
        chance = random.Random(1); count = lambda often:sum(chance.random()<often/200 for _ in range(200)); base = dict(fps=100,low=50,p99=20)
        for often in (1,10,30):
            for rounds in (3,6):
                seen = []
                for _ in range(300):
                    runs = {(w,n):dict(base,stutters=count(often)) for w in "AB" for n in range(rounds)}; seen.append(next(c["result"] for c in g.judge(runs,"B") if c["check"]=="no new repeated stutter"))
                self.assertLess(seen.count("missed"),18,(often,rounds)); self.assertLess(seen.count("too noisy, repeat"),18,(often,rounds))
                runs = {(w,n):dict(base,stutters=often+(w=="B")*(3+often)) for w in "AB" for n in range(rounds)}; self.assertEqual(next(c["result"] for c in g.judge(runs,"B") if c["check"]=="no new repeated stutter"),"missed")
        runs = {(w,n):dict(base,stutters=(30,30,0,0)[n]*(w=="B")) for w in "AB" for n in range(4)}; self.assertEqual(next(c["result"] for c in g.judge(runs,"B") if c["check"]=="no new repeated stutter"),"too noisy, repeat")
    def test_one_worker_and_several(self):
        self.trial(); self.assertNotIn("one_worker_and_several",self.report())
        for w,ms,jobs in (("D",10.5,10),("E",11,25)):
            for n in (1,2,3): self.record(f"{w}-{n}",ms=ms); self.lines[f"{w}-{n}"] = dict(GOOD,jobs_per_hour=jobs)
        self.measures(); r = self.report(); x = r["one_worker_and_several"]; self.assertEqual((x["D"]["jobs_per_hour"],x["E"]["jobs_per_hour"],r["met"]),(10,25,True)); self.assertGreater(x["E"]["fps_worse_pct"],x["D"]["fps_worse_pct"])
    def test_the_command_names_no_game_or_folder(self):
        def run(): r = subprocess.run([sys.executable,"-B",str(HERE/"game_trial.py"),str(self.dir)],capture_output=True,text=True,timeout=60); self.assertNotIn("Secret",r.stdout+r.stderr); self.assertNotIn(self.dir.name,r.stdout+r.stderr); return r.returncode,json.loads(r.stdout)["met"]
        self.assertEqual(run(),(1,False)); r = subprocess.run([sys.executable,"-B",str(HERE/"game_trial.py"),"C:/Secret","Game"],capture_output=True,text=True,timeout=60); self.assertEqual(r.returncode,1); self.assertNotIn("Secret",r.stdout+r.stderr); self.assertNotIn("Game",r.stdout+r.stderr); self.trial(); self.assertEqual(run(),(0,True)); self.record("A-2",ms=10.5); self.assertEqual(run(),(10,False))

if __name__=="__main__": unittest.main()
