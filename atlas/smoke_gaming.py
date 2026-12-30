"""POOL-01, G1 to G3 with real worker processes: two heavy jobs run, Gaming goes on, one saves its place and stops, one cannot.

  python smoke_gaming.py
"""
import json, os, signal, sqlite3, subprocess, sys, tempfile, time
from smoke_pool import HERE, Stage, until

# Five steps, each written to a log outside the worktree, so that a step done twice would show.
STEPS = '''import json,os,sys,time
from pathlib import Path
log,gate = map(Path,sys.argv[1:]); state,drain = Path(os.environ["ATLAS_STATE"]),Path(os.environ["ATLAS_DRAIN"])
step = json.loads(state.read_text())["step"] if state.exists() else 0
while step<5:
    if drain.exists(): sys.exit(75)
    while step==2 and not gate.exists() and not drain.exists(): time.sleep(.02)
    if drain.exists(): continue
    step += 1
    with log.open("a") as f: f.write(f"{step}\\n")
    new = state.with_suffix(".new"); new.write_text(json.dumps(dict(step=step,state="up to "+str(step)))); os.replace(new,state)
Path("sections").mkdir(exist_ok=True); Path("sections/a.md").write_text("five steps\\n")
'''
class Game(Stage):
    def steps(self,who,id="a"):
        return subprocess.Popen([sys.executable,"-B",str(HERE/"isolated.py"),"--base",self.s.base,"--repo",str(self.repo),"--can-yield","--work",json.dumps([sys.executable,"-c",STEPS,str(self.dir/"log"),str(self.dir/"gate")]),
            "--test",json.dumps(["test","-s","sections/a.md"]),"--ttl","6",id,str(self.task(id)["revision"])],env=self.env(who),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def mode(self,name): return self.s.ok("modes",dict(revision=self.look()["modes"]["revision"],mode=name))
    def log(self): return (self.dir/"log").read_text().split() if (self.dir/"log").exists() else []
    def sql(self,q):
        c = sqlite3.connect(self.dir/"atlas.db")
        try: return c.execute(q).fetchall()
        finally: c.close()

def main():
    if sys.platform=="win32": return print("Skipped, so unverified: this needs git and a shell on Linux")
    with tempfile.TemporaryDirectory() as folder:
        g = Game(folder); s = g.s
        try:
            g.size(4,3)
            for w in "ann ben cat".split(): g.worker(w)
            g.new("a","b","l","h"); a,b = g.steps("ann"),g.start("ben","b"); g.up("b"); until(lambda:g.log()==["1","2"])
            g.mode("gaming"); assert {d["task"]:d["can_yield"] for d in g.look()["modes"]["draining"]}==dict(a=True,b=False)
            won,_ = g.race(("cat","l")); assert won and g.finish("cat",won[0][2])[0]==200; _,lost = g.race(("cat","h"),adapter="isolated"); assert "Gaming is on" in lost[0],lost
            assert g.done(a)["status"]=="ready" and g.log()==["1","2"] and g.tries("a")==["paused"]
            m = g.look()["modes"]; assert [d["task"] for d in m["draining"]]==["b"] and not m["quiet"] and b.poll() is None,m      # it cannot stop early, so it is shown and left alone
            print("Gaming went on. Light work ran and heavy work waited. One job saved step 2 and stopped, and the one that cannot is still shown")
            s.stop(); s.start(); assert g.look()["modes"]["mode"]=="gaming"; g.go("b"); assert g.done(b)["status"]=="review"; until(lambda:g.look()["modes"]["quiet"])
            print("Atlas restarted and Gaming was still on. The last heavy job ended by itself, and only then was it quiet")
            g.mode("normal"); a = g.steps("cat"); until(lambda:g.tries("a")==["paused","running"]); (g.dir/"gate").touch(); assert g.done(a)["status"]=="review" and g.log()==list("12345"),g.log()
            print("Gaming went off. The job went on from step 3, and every step ran once")
            (g.dir/"log").unlink(); (g.dir/"gate").unlink(); s.ok("tasks",dict(id="a2",title="Section a again"))
            a = g.steps("ann","a2"); until(lambda:g.sql("SELECT step FROM checkpoints WHERE task='a2'")==[(2,)])
            os.kill(a.pid,signal.SIGKILL); a.wait(); s.stop(); s.start()      # the worker dies right after its step is saved, and Atlas restarts
            until(lambda:s.ok("workers/status").get("expired")); s.ok("workers/sweep",{}); assert g.tries("a2")==["interrupted"]
            until(lambda:g.task("a2")["retry_at"] is None or g.task("a2")["retry_at"]<time.time(),60); (g.dir/"gate").touch(); assert g.done(g.steps("cat","a2"))["status"]=="review" and g.log()==list("12345"),g.log()
            print("A worker was killed after saving step 2. The next one went on from there, and no step ran twice")
        finally: s.stop()
    print("Gaming mode smoke passed")
if __name__=="__main__": main()
