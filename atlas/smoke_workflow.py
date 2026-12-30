"""POOL-01, W5 and W6 with real worker processes: A and B write a section each, D is unrelated, C joins what was accepted.

  python smoke_workflow.py
"""
import json, subprocess, sys, tempfile
from smoke_pool import HERE, Stage, until

JOIN = 'touch "$0/$1.up"; n=0; while [ ! -e "$0/$1.go" ]; do sleep .05; n=$((n+1)); [ $n -lt 600 ] || exit 9; done; cat sections/a.md sections/b.md > report.md'
class Flow(Stage):
    def join(self,who,name):
        """C: puts both sections into one report. It never sees the other workers, only what Atlas hands it."""
        return subprocess.Popen([sys.executable,"-B",str(HERE/"isolated.py"),"--base",self.s.base,"--repo",str(self.repo),"--work",json.dumps(["sh","-c",JOIN,str(self.dir),name]),
            "--test",json.dumps(["sh","-c","grep -q a sections/a.md && grep -q b sections/b.md && test $(wc -l < report.md) = 2"]),"--protect","sections","--ttl","6","c",str(self.task("c")["revision"])],
            env=self.env(who),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    def accept(self,id): return self.s.ok(f"tasks/{id}/accept",dict(revision=self.task(id)["revision"]))
    def write(self,who,id,text):
        """One section with this text, or no change at all, which fails."""
        p = subprocess.run([sys.executable,"-B",str(HERE/"isolated.py"),"--base",self.s.base,"--repo",str(self.repo),"--work",json.dumps(["sh","-c",f"mkdir -p sections; {f'echo {text!r} > sections/{id}.md' if text else 'true'}"]),
            "--test",json.dumps(["test","-s",f"sections/{id}.md"]),id,str(self.task(id)["revision"])],env=self.env(who),capture_output=True,text=True,timeout=40)
        assert p.returncode==0,p.stdout+p.stderr; return json.loads(p.stdout)["status"]

def main():
    if sys.platform=="win32": return print("Skipped, so unverified: this needs git and a shell on Linux")
    with tempfile.TemporaryDirectory() as folder:
        g = Flow(folder); s = g.s
        def start(who,name): p = g.start(who,name); g.up(name); return p
        try:
            g.size(4,3)
            for w in "ann ben cat dan".split(): g.worker(w)
            g.new("a","b",workflow="report"); g.new("c",workflow="report",needs=["a","b"]); g.new("d")
            b,d = start("ben","b"),start("dan","d"); assert g.write("ann","a",None)=="failed" and g.look()["pool"]["busy"]==2      # A fails while B and D are at work
            g.go("b"); g.go("d"); assert g.done(b)["status"]==g.done(d)["status"]=="review"; g.accept("b"); g.accept("d")
            code,said = g.end(g.join("cat","early")); assert code and "Waiting for a" in said and g.tries("c")==[],said
            print("A failed. B and D finished, and only C waits:",g.task("c")["blocked_by"])
            assert g.write("ann","a","first a")=="review"; g.accept("a"); s.stop(); s.start()      # what waits for what is read again after a restart
            two = g.join("cat","c1"),g.join("dan","c2"); g.up_any("c1","c2"); g.go("c1"); g.go("c2"); ends = [g.end(p) for p in two]
            assert sorted(bool(code) for code,_ in ends)==[False,True] and g.tries("c")==["passed"],ends
            text = g.text("c",1); assert "+first a" in text and "+written by b" in text and text.count("diff --git")==1,text      # its own change only
            g.accept("c"); print("Two started C and one got it. Its report holds both accepted sections, and its change is only the report")
            seen = s.ok("tasks/a/reopen",dict(revision=g.task("a")["revision"],reason="Wrong figures")); assert seen["again"]==["a","c"]
            code,said = g.end(g.join("cat","early")); assert code and "Waiting for a" in said,said
            assert g.write("ann","a","second a")=="review"; g.accept("a"); p = g.join("cat","c3"); g.up("c3")
            s.ok("tasks/a/reopen",dict(revision=g.task("a")["revision"])); code,said = g.end(p); assert code and "ended this run" in said,said      # opened again while C is at work
            assert g.write("dan","a","third a")=="review"; g.accept("a"); g.go("c4"); assert g.done(g.join("cat","c4"))["status"]=="review"
            text = g.text("c",3); assert "+third a" in text and "second a" not in text and [i["attempt"] for i in g.task("c")["inputs"]]==[4,1],text
            assert {id:g.tries(id) for id in "abcd"}==dict(a=["failed","passed","passed","passed"],b=["passed"],c=["passed","paused","passed"],d=["passed"])
            g.accept("c"); g.new("e",workflow="report",needs=["c"]); p = subprocess.run([sys.executable,"-B",str(HERE/"isolated.py"),"--base",s.base,"--repo",str(g.repo),"--work",json.dumps(["sh","-c","cat sections/a.md report.md > final.md"]),
                "--test",json.dumps(["sh","-c","test $(grep -c 'third a' final.md) = 2 && test $(wc -l < final.md) = 3"]),"e",str(g.task("e")["revision"])],env=g.env("dan"),capture_output=True,text=True,timeout=40)
            assert p.returncode==0 and json.loads(p.stdout)["status"]=="review",p.stdout+p.stderr+str(g.look()["attempts"][-1]); assert g.text("e",1).count("diff --git")==1
            print("E needs only C, and still found the section by A that C was made from")
            print("A was opened again twice. C was made again from the newest A each time, and B and D ran once")
            until(lambda:len(subprocess.run(["git","-C",str(g.repo),"worktree","list"],capture_output=True,text=True).stdout.splitlines())==1); assert g.look()["pool"]["leases"]==[]
        finally: s.stop()
    print("Connected workers smoke passed")
if __name__=="__main__": main()
