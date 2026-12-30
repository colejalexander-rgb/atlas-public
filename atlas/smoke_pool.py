"""POOL-01, W1 to W4 with real worker processes, a real server and one shared sample repository. Nothing live.

  python smoke_pool.py

A barrier proves the overlap: each worker says it is at work, then waits for a file that is written only once all of them have.
"""
import json, os, signal, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sample_work
from acceptance import Server

HERE = Path(__file__).resolve().parent
WORK = 'touch "$0/$1.up"; n=0; while [ ! -e "$0/$1.go" ]; do sleep .05; n=$((n+1)); [ $n -lt 600 ] || exit 9; done; mkdir -p sections; echo "written by $1" > "sections/$1.md"'
# Waits for a common start, then claims. Prints the status code, so that two of these can race for one thing.
CLAIM = """import json,os,sys,time,urllib.error
from pathlib import Path
import worker
base,task,revision,adapter,start = sys.argv[1:]
Path(start+'.'+str(os.getpid())).touch()
while not Path(start).exists(): time.sleep(.002)
try: print(200,worker.post(base,os.environ['ATLAS_WORKER_TOKEN'],'claim',dict(task_id=task,revision=int(revision),adapter=adapter,ttl=60))['lease_id'])
except urllib.error.HTTPError as e: print(e.code,json.load(e)['detail'])
"""

def until(what,seconds=20):
    end = time.monotonic()+seconds
    while not what():
        assert time.monotonic()<end,"This did not happen in time"
        time.sleep(.05)

class Stage:
    def __init__(self,folder):
        self.dir = Path(folder); self.s = Server(folder); self.s.start(); self.repo = sample_work.make(self.dir/"repo"); self.keys,self.n = {},0
        self.size(3,2)
    def size(self,slots,heavy): self.s.ok("pool",dict(revision=self.look()["pool"]["revision"],slots=slots,heavy=heavy))
    def look(self): return self.s.ok("overview")
    def task(self,id): return next(t for t in self.look()["tasks"] if t["id"]==id)
    def tries(self,id): return [a["outcome"] for a in self.look()["attempts"] if a["task"]==id]
    def worker(self,name): self.keys[name] = self.s.ok("identities",dict(name=name,scopes=["worker"]))["token"]; return name
    def new(self,*ids,**kw):
        for id in ids: self.s.ok("tasks",dict(id=id,title="Section "+id,**kw))
    def env(self,who): return {**{k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))},"ATLAS_WORKER_TOKEN":self.keys[who]}
    def start(self,who,id,ttl=6,name=None):
        """A real worker with its own worktree. It writes one section when it is let go."""
        name = name or id
        return subprocess.Popen([sys.executable,"-B",str(HERE/"isolated.py"),"--base",self.s.base,"--repo",str(self.repo),"--work",json.dumps(["sh","-c",WORK,str(self.dir),name]),
            "--test",json.dumps(["test","-s",f"sections/{name}.md"]),"--ttl",str(ttl),id,str(self.task(id)["revision"])],env=self.env(who),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def up(self,*names): until(lambda:all((self.dir/(n+".up")).exists() for n in names))
    def up_any(self,*names): until(lambda:any((self.dir/(n+".up")).exists() for n in names))
    def go(self,name): (self.dir/(name+".go")).touch()
    def end(self,p): said,_ = p.communicate(timeout=30); return p.returncode,said
    def done(self,p): code,said = self.end(p); assert code==0,said; return json.loads(said)
    def text(self,id,number): return self.s.ok(f"tasks/{id}/attempts/{number}/result")["diff"]
    def race(self,*claims,adapter="job-followup"):
        """Two or more processes claim at one moment. Returns the winners and what the others were told."""
        self.n += 1; start = self.dir/f"race{self.n}"
        ps = [subprocess.Popen([sys.executable,"-B","-c",CLAIM,self.s.base,id,str(self.task(id)["revision"]),adapter,str(start)],cwd=HERE,env=self.env(who),stdout=subprocess.PIPE,text=True) for who,id in claims]
        until(lambda:len(list(self.dir.glob(start.name+".*")))==len(ps)); start.touch()
        said = [self.end(p)[1].strip().partition(" ") for p in ps]
        return [(who,id,text) for (who,id),(code,_,text) in zip(claims,said) if code=="200"],[text for code,_,text in said if code!="200"]
    def finish(self,who,lease): return self.s.call("workers/finish",dict(lease_id=lease,outcome="passed",evidence="x"),token=self.keys[who])

def overlap(g):
    for w in "ann ben cat dan".split(): g.worker(w)
    g.new("a","b","d","e"); g.size(1,1); a = g.start("ann","a"); g.up("a")
    code,said = g.end(g.start("ben","b")); assert code and "already active" in said,said      # what one slot did before, and still does
    g.size(3,2); b = g.start("ben","b"); g.up("a","b")
    assert g.look()["pool"]["busy"]==2 and (g.tries("a"),g.tries("b"))==(["running"],["running"])      # the barrier: both are at work and neither has ended
    (won,),lost = g.race(("cat","d"),("dan","e")); assert "All 3 slots" in lost[0] and g.look()["pool"]["busy"]==3,lost
    assert g.finish(won[0],won[2])[0]==200; waits = "e" if won[1]=="d" else "d"; assert g.tries(waits)==[]
    g.go("b"); assert g.done(b)["status"]=="review" and g.tries("a")==["running"]; g.go("a"); assert g.done(a)["status"]=="review"
    for id in "ab": text = g.text(id,1); assert f"+written by {id}" in text and text.count("diff --git")==1,text
    return "b finished before a, each with only its own section. A fourth job waited without spending an attempt"
def one_winner(g):
    g.new("one"); won,lost = g.race(("ann","one"),("ben","one"),("cat","one")); assert len(won)==1 and len(lost)==2 and g.tries("one")==["running"],(won,lost)
    assert g.finish(won[0][0],won[0][2])[0]==200
    g.new("whole",output="report"); g.new("part",output="report/a.md"); won,lost = g.race(("ann","whole"),("ben","part")); assert len(won)==1 and "is writing to" in lost[0],(won,lost)
    assert g.finish(won[0][0],won[0][2])[0]==200
    return "Three claims for one task and two for one folder each had one winner"
def allowance(g):
    at = lambda s: (datetime.now(timezone.utc)+timedelta(seconds=s)).isoformat()
    g.s.ok("providers/claude/switch",dict(revision=1,enabled=True)); g.s.ok("fuel/claude",dict(revision=1,enabled=True,keep_early=40,keep_middle=20,keep_last=5))
    g.s.ok("costs/reading",dict(provider="claude",observed_at=at(0),allowance_left_pct=47,resets_at=at(5*86400))); g.new("f1","f2")
    won,lost = g.race(("ann","f1"),("ben","f2"),adapter="claude"); assert len(won)==1 and "kept for the owner" in lost[0],(won,lost)
    g.s.ok(f"tasks/{won[0][1]}/cancel",dict(revision=2)); return lost[0]
def crash(g):
    g.new("k","s"); k,s = g.start("ann","k",ttl=2),g.start("ben","s"); g.up("k","s"); k.send_signal(signal.SIGKILL); k.communicate()
    until(lambda:any(l["task"]=="k" and l["expired"] for l in g.look()["pool"]["leases"])); assert g.s.ok("workers/sweep",{})["tasks"]==["k"] and g.tries("s")==["running"]
    g.go("k"); assert g.done(g.start("cat","k"))["status"]=="review" and g.tries("s")==["running"]; g.go("s"); assert g.done(s)["status"]=="review"
    assert (g.tries("k"),g.tries("s"))==(["interrupted","passed"],["passed"])
    return "One worker was killed and its job went to another, while the second worker went on"
def access(g):
    g.new("r","c","keep"); g.worker("eve"); r,c,keep = g.start("eve","r"),None,g.start("ann","keep"); g.up("r","keep")
    g.s.ok("identities/eve/revoke",{}); code,_ = g.end(r); assert code; assert g.s.ok("workers/sweep",{})["tasks"]==["r"]
    c = g.start("ben","c"); g.up("c"); g.s.ok("tasks/c/cancel",dict(revision=2)); code,said = g.end(c); assert code and "ended this run" in said,said
    g.go("keep"); assert g.done(keep)["status"]=="review" and (g.tries("r"),g.tries("c"))==(["interrupted"],["interrupted"])
    return "One lost its access and one was cancelled, while the third went on"
def restart(g):
    g.new("m","o"); m,o = g.start("ann","m",ttl=30),g.start("ben","o",ttl=2); g.up("m","o"); g.s.stop()
    code,said = g.end(o); assert code and ("out of time" in said or "Could not run" in said),said      # cut off for longer than its lease
    g.s.start(); pool = g.look()["pool"]; assert {l["task"]:l["expired"] for l in pool["leases"]}==dict(m=False,o=True),pool
    g.go("m"); assert g.done(m)["status"]=="review"; g.go("o"); assert g.done(g.start("ben","o"))["status"]=="review"
    assert (g.tries("m"),g.tries("o"))==(["passed"],["interrupted","passed"])
    return "Atlas restarted. One worker went on, the one cut off for too long stopped itself and its job ran again once"
def stopped(g):
    g.new("x","y","z"); x,y = g.start("ann","x"),g.start("ben","y"); g.up("x","y"); g.s.ok("controls/stop",{}); assert all(g.end(p)[0] for p in (x,y))
    g.s.stop(); g.s.start(); won,lost = g.race(("cat","z")); assert not won and "stopped" in lost[0],(won,lost)
    g.s.ok("controls/resume",dict(revision=g.look()["controls"]["revision"])); won,_ = g.race(("cat","z")); assert won and g.finish("cat",won[0][2])[0]==200
    assert (g.tries("x"),g.tries("y"))==(["interrupted"],["interrupted"]); return "A stop ended both and held after a restart, until the owner resumed"

def main():
    if sys.platform=="win32": return print("Skipped, so unverified: this needs git and a shell on Linux")
    with tempfile.TemporaryDirectory() as folder:
        g = Stage(folder)
        try:
            for scene in (overlap,one_winner,allowance,crash,access,restart,stopped): print(scene.__name__,"-",scene(g),flush=True)
            until(lambda:len(subprocess.run(["git","-C",str(g.repo),"worktree","list"],capture_output=True,text=True).stdout.splitlines())==1)
            d = g.look(); assert d["actual_paid_spend"]==0 and d["pool"]["leases"]==[]
        finally: g.s.stop()
    print("Concurrent workers smoke passed")
if __name__=="__main__": main()
