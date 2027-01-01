"""Rehearse the roadmap's one end-to-end run on sample data, and say what could not be rehearsed.

Every line is "simulated pass", "failed" or "blocked". Nothing here is a live pass: a phone, the
desktop and real providers are not involved. Uses a temporary database and repository.
Exit code 1 if any line failed.
"""
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = "rehearsal-owner-token-"*2
ROWS = []

# A page read that gives up after a quarter of a second makes a check of the page fail by chance on a slow disk.
PATIENT = "import sys,app,storage,uvicorn; storage.READ_WAIT=storage.WRITE_WAIT; uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[1]),access_log=False)"
def serve(folder,env,port=0,patient=False):
    """Start Atlas on this computer and give the program and its port once it answers. Port 0 lets the computer give a free one.
    One that is looked up beforehand can go to another test's server meanwhile, which then answers in Atlas's place."""
    log = Path(folder)/"server.log"; how = ["-c",PATIENT,str(port)] if patient else ["-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--no-access-log"]
    with open(log,"wb") as f: p = subprocess.Popen([sys.executable,"-B",*how],cwd=HERE,env=env,stdout=f,stderr=f)
    end = time.monotonic()+20
    while True:
        over = p.poll() is not None or time.monotonic()>end; said = log.read_text(encoding="utf-8",errors="replace")
        if up := re.search(r"running on http://127\.0\.0\.1:(\d+)",said): return p,int(up[1])
        if over: p.kill(); p.wait(); raise RuntimeError("Atlas did not start: "+said[-600:])
        time.sleep(.05)

class Server:
    def __init__(self,folder): self.folder,self.n,self.p,self.port = Path(folder),0,None,0
    def start(self):
        env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}
        # Started again it keeps its port, as the programs that use it know it by that.
        self.p,self.port = serve(self.folder,{**env,"ATLAS_DB":str(self.folder/"atlas.db"),"ATLAS_OWNER_TOKEN":OWNER},self.port)
        self.base = f"http://127.0.0.1:{self.port}"
    def stop(self):
        if self.p: self.p.terminate(); self.p.wait(timeout=10); self.p = None
    def call(self,path,body=None,token=OWNER,rid=None):
        if body is not None:
            self.n += 1
            body = json.dumps(dict(body,request_id=rid or f"a{self.n}")).encode()
        request = urllib.request.Request(self.base+"/v1/"+path,data=body,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=10) as r: return r.status,json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code,json.loads(e.read() or b"{}")
    def ok(self,path,body=None,**kw):
        code,data = self.call(path,body,**kw)
        for _ in range(20):  # Atlas asks for a retry when a write holds the database. Only a read is safe to repeat here.
            if code!=503 or body is not None: break
            time.sleep(.25); code,data = self.call(path,body,**kw)
        assert code==200,f"{path} answered {code}: {data}"
        return data

def check(group,name,work):
    try: ROWS.append((group,name,"simulated pass",work()))
    except Exception as error: ROWS.append((group,name,"failed",f"{type(error).__name__}: {error}"[:300]))
def blocked(group,name,on): ROWS.append((group,name,"blocked",on))

def now(back=0): return datetime.fromtimestamp(time.time()-back,timezone.utc).isoformat()

def context(s):
    g = "Recover context"
    def health():
        read = now()
        s.ok("status/report",dict(reading=dict(id="sample-computer",kind="host",mode="active",last_attempt="success",last_attempt_at=read,last_success_at=read,
            max_age_minutes=5,payload=dict(condition="up",disk_pct=40,backup=dict(result="success",completed_at=now(3600),restore_verified=True,restore_at=now(3600))))))
        v = s.ok("overview")["status"]
        age = v["sources"][0]["backup"]["age_hours"]
        assert v["overall"]=="ok" and 0.9<age<1.1,v
        return f"Sample host healthy, backup age {age} hours"
    def stale_edit():
        s.ok("memory",dict(revision=1,project="ATLAS",note="first writer"))
        assert s.call("memory",dict(revision=1,project="ATLAS",note="second writer, stale"))[0]==409
        assert s.ok("overview")["memory"][0]["note"]=="first writer"
        return "A stale write was refused and the newer note kept"
    check(g,"Service health and backup age",health)
    check(g,"A stale edit cannot erase a newer one",stale_edit)
    blocked(g,"Open from an iPhone on cellular with the desktop off","iPhone, Tailscale and a computer that is always on")
    blocked(g,"Resume the same revision in a fresh chat with the other provider","a real client on each provider")

def delivery(s,folder):
    g = "Deliver a change"
    def follow_up():
        sys.path.insert(0,str(HERE/"adapters/jobsearch"))
        from jobsearch import Tracker
        t = Tracker(":memory:")
        with closing(t.db):
            key = t.add(dict(company="Sample",title="Analyst"),"2026-12-28")
            first,again = (t.event(key,"apply-1","applied","2026-12-28","sample-v1","2027-01-04") for _ in range(2))
            due = t.summary("2027-01-04")["followups_due"]
        assert (first,again,len(due))==("recorded","duplicate",1)
        return "Saved once; the repeat was a duplicate and one follow-up is due"
    check(g,"Save a follow-up without duplication",follow_up)
    def isolated():
        import sample_work
        repo = sample_work.make(Path(folder)/"repo")
        token = s.ok("identities",dict(name="worker",scopes=["worker"]))["token"]
        s.ok("tasks",dict(id="change",title="One reminder per request"))
        for revision in (1,3):
            subprocess.run([sys.executable,"-B",str(HERE/"isolated.py"),"change",str(revision),"--base",s.base,"--repo",str(repo),
                "--work",json.dumps([sys.executable,"-B",str(HERE/"sample_work.py")]),"--test",json.dumps([sys.executable,"-B","test_followup.py"]),
                "--protect","test_followup.py"],env={**os.environ,"ATLAS_WORKER_TOKEN":token},check=True,capture_output=True,timeout=60)
        runs = [a for a in s.ok("overview")["attempts"] if a["task"]=="change"]
        assert [a["outcome"] for a in runs]==["failed","passed"],runs
        diff = s.ok("tasks/change/attempts/2/result")["diff"]
        assert "if request not in saved" in diff
        return "A failed test, then a passing retry, each with its diff and log"
    if shutil.which("git") and sys.platform!="win32": check(g,"A scoped change in an isolated worktree with a retry",isolated)
    else: blocked(g,"A scoped change in an isolated worktree with a retry","git on Linux")
    def counted():
        current = next(t for t in s.ok("overview")["tasks"] if t["id"]=="change")
        s.ok("tasks/change/accept",dict(revision=current["revision"]))
        d = s.ok("overview")
        assert d["accepted"]==1 and d["actual_paid_spend"]==0 and d["compare"]["combined"]["accepted"]==1
        return "All attempts shown, one accepted feature, no charge"
    check(g,"One accepted feature, every attempt kept, no duplicate charge",counted)
    blocked(g,"Review the diff and result on the phone","iPhone")

def home(s):
    g = "Control the home"
    def revision(): return s.ok("overview")["device"]["revision"]
    def act(action,**more): return s.ok("home",dict(revision=revision(),action=action,**more))
    def say(text): return s.ok("voice",dict(source="rehearsal",heard=text))
    def scene():
        assert say("run the movie scene")["done"] and s.ok("overview")["device"]["light"]
        assert "accepted" in say("what's the project status")["reply"]
        return "Scene and project status answered by the voice path; no lamp or microphone"
    def television():
        sys.path.insert(0,str(HERE.parent/"apps/media"))
        from media import SamplePlayer, play
        got = play(SamplePlayer(["Sample Film"]),"Sample Film")
        assert got["awake"] and got["playing"]=="Sample Film"
        return "A stand-in player woke and played the exact title"
    def restart():
        act("observe-running"); act("restart"); act("observe-running")
        assert s.ok("overview")["device"]["power"]["history"][0]["status"]=="done"
        return "Restart confirmed only by the next running reading"
    def lost_wifi():
        act("plug-on"); act("observe-off"); act("network-down")
        for action in ("start","off-wait-on"):
            code,data = s.call("home",dict(revision=revision(),action=action))
            assert code==409 and "network" in data["detail"],data
        act("network-up")
        return "With the network read as down, both plug actions were refused"
    for name,work in (("Run a scene and ask for project status",scene),("Check the TV responds",television),
                      ("Restart gracefully once reconnected",restart),("Lost Wi-Fi never triggers a power cut",lost_wifi)): check(g,name,work)
    blocked(g,"Start the PC by the independent path with Atlas off","desktop, smart plug and phone")

def recovery(s,folder):
    g = "Prove recovery"
    def revoked():
        token = s.ok("identities",dict(name="phone",scopes=["read"]))["token"]
        s.ok("overview",token=token)
        s.ok("identities/phone/revoke",{})
        assert s.call("overview",token=token)[0]==401
        return "A revoked client was refused"
    def replay():
        body = dict(id="replay",title="Sent twice")
        first,again = (s.ok("tasks",body,rid="same") for _ in range(2))
        assert first==again and sum(t["id"]=="replay" for t in s.ok("overview")["tasks"])==1
        return "The repeat returned the first answer and made nothing new"
    def restart_and_compare():
        before = s.ok("overview")
        s.stop(); s.start()
        after = s.ok("overview")
        for key in ("tasks","attempts","memory","accepted"): assert before[key]==after[key],key
        return "Records matched after the service restarted"
    def restore():
        import recovery as copy
        source,dest = s.folder/"atlas.db",s.folder/"restored.db"
        counts = copy.check(source,dest)["counts"]
        assert counts["tasks"]==2 and counts["attempts"]==2
        return "A restored copy held the same records with every identity signed out"
    check(g,"Reject a revoked client",revoked)
    check(g,"Replay a duplicate request",replay)
    check(g,"Restart a disposable service and compare records",restart_and_compare)
    check(g,"Restore a copy and compare",restore)
    blocked(g,"Reboot the host","desktop")
    blocked(g,"One writer and a working rollback for each moved app","the real apps (none has moved)")

def main():
    with tempfile.TemporaryDirectory() as folder:
        s = Server(folder)
        s.start()
        try:
            context(s); delivery(s,folder); home(s); recovery(s,folder)
        finally: s.stop()
    for group,name,result,evidence in ROWS: print(f"{result:15} {group}: {name}. {evidence}")
    tally = {r:sum(x[2]==r for x in ROWS) for r in ("simulated pass","blocked","failed")}
    print(", ".join(f"{n} {r}" for r,n in tally.items()))
    return 1 if tally["failed"] else 0

if __name__=="__main__": sys.exit(main())
