"""POOL-01, G1 to G3. Gaming holds heavy work back and asks what runs to stop. Real processes do the same in smoke_gaming.py."""
import json, os, tempfile, time, types, unittest, urllib.error
from pathlib import Path
from unittest import mock
from test_pool import Pool as Base
import app, storage, isolated, modes, recovery, worker_api

RESULT = dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)
class Modes(Base):
    def setUp(self): super().setUp(); self.size(4,3)
    def mode(self): return self.get("owner","overview")["modes"]
    def set(self,mode): return self.ok("owner","modes",revision=self.mode()["revision"],mode=mode)
    def beat(self,who,lease): return self.ok(who,"workers/heartbeat",lease_id=lease,ttl=60)["drain"]
    def heavy(self,who,id,**kw): self.new(id,**{k:v for k,v in kw.items() if k!="can_yield"}); return self.lease(who,id,adapter="isolated",ttl=60,**{k:v for k,v in kw.items() if k=="can_yield"})
    def end(self,who,lease,outcome="yielded",**kw): return self.post(who,"workers/finish",lease_id=lease,outcome=outcome,evidence="x",**kw)
    def save(self,who,lease,step,state="s",**kw): return self.post(who,"workers/checkpoint",lease_id=lease,step=step,state=state,**kw)

    # G1
    def test_light_work_starts_while_heavy_work_waits(self):
        a,b = self.heavy("ann","a",can_yield=True),self.heavy("ben","b",can_yield=False); self.new("h"); self.new("l"); self.set("gaming")
        self.held("Gaming is on","cat","h",adapter="isolated"); light = self.lease("cat","l"); self.assertEqual((self.outcomes("h"),self.task("h")["revision"]),([],1),"Waiting spends nothing")
        self.assertEqual((self.beat("ann",a),self.beat("ben",b),self.beat("cat",light)),(True,True,False))
        m = self.mode(); self.assertEqual([(d["task"],d["can_yield"]) for d in m["draining"]],[("a",True),("b",False)]); self.assertFalse(m["quiet"])
        self.assertEqual((self.outcomes("a"),self.outcomes("b")),(["running"],["running"]),"Atlas ends nothing by itself")
        self.assertEqual(self.save("ann",a,2).status_code,200); self.assertEqual(self.mode()["draining"][0]["saved_step"],2)
        self.assertEqual(self.end("ann",a,released="yes").status_code,200); self.assertEqual((self.outcomes("a"),[d["task"] for d in self.mode()["draining"]]),(["paused"],["b"]))
        self.assertEqual(self.end("ben",b,"passed",result=RESULT,released="yes").status_code,200); self.assertTrue(self.mode()["quiet"])
        self.held("Gaming is on","ann","a",adapter="isolated"); self.set("normal"); self.lease("ann","a",adapter="isolated")
    def test_nobody_stops_early_unasked(self):
        a = self.heavy("ann","a",can_yield=True); self.assertFalse(self.beat("ann",a)); self.assertEqual(self.end("ann",a).status_code,409); self.set("gaming"); self.assertEqual(self.end("ann",a).status_code,409,"It was not told yet")
        self.assertTrue(self.beat("ann",a)); self.set("normal"); self.assertEqual(self.end("ann",a,released="yes").status_code,200,"It was asked, so it may stop although the mode changed back")
    def test_unclassified_work_does_not_start(self):
        old = modes.LOADS.pop("job-search")
        try: self.new("a"); self.held("not classified","ann","a",adapter="job-search")
        finally: modes.LOADS["job-search"] = old
        self.assertEqual(set(modes.LOADS),set(worker_api.Claim.model_fields["adapter"].annotation.__args__),"Every adapter is classified")
    def test_a_job_can_only_say_that_it_is_heavier(self):
        self.new("a",load="heavy"); self.new("b",load="light"); self.set("gaming"); self.held("Gaming is on","ann","a"); self.held("Gaming is on","ann","b",adapter="isolated"); self.lease("ann","b")

    # G2
    def test_memory_that_nobody_confirmed_free_holds_the_next_graphics_job(self):
        a = self.heavy("ann","a",load="gpu"); self.new("b",load="gpu"); self.new("c"); self.held("uses the graphics card","ben","b",adapter="isolated")
        self.end("ann",a,"passed",result=RESULT); self.assertEqual([(r["task"],r["state"]) for r in self.mode()["not_free"]],[("a","unknown")])
        self.held("not confirmed free","ben","b",adapter="isolated"); self.lease("ben","c",adapter="isolated"); storage._initialized = None; self.held("not confirmed free","cat","b",adapter="isolated")
        self.refused(404,"cat","workers/released",lease_id=a); self.refused(403,"phone",f"modes/free/{a}"); self.ok("ann","workers/released",lease_id=a); b = self.lease("cat","b",adapter="isolated")
        self.end("cat",b,"failed",result=dict(RESULT,exit_code=1),released="no"); self.assertEqual(self.mode()["not_free"][0]["state"],"no"); self.ok("owner",f"modes/free/{b}"); self.assertEqual(self.mode()["not_free"],[])
    def test_a_dead_worker_confirms_nothing(self):
        self.heavy("ann","a",load="gpu"); self.clock += 61; self.ok("owner","workers/sweep"); self.assertEqual((self.outcomes("a"),self.mode()["not_free"][0]["state"]),(["interrupted"],"unknown"))
    def test_gaming_survives_a_restart_and_undoes_no_other_hold(self):
        self.new("a"); self.set("gaming"); storage._initialized = None; self.assertEqual(self.mode()["mode"],"gaming")
        self.ok("owner","controls/heavy",revision=1,paused=True); self.set("normal"); self.held("paused by the owner","ann","a",adapter="isolated")
        self.ok("owner","controls/heavy",revision=2,paused=False); self.ok("owner","controls/stop"); self.set("gaming"); self.set("normal"); self.assertTrue(self.get("owner","overview")["controls"]["stopped"]); self.refused(403,"ann","workers/claim",task_id="a",revision=1,adapter="isolated")
    def test_idle_raises_the_load_slowly(self):
        for id in "abc": self.new(id)
        self.new("l"); self.set("idle"); a = self.lease("ann","a",adapter="isolated",ttl=120); self.held("one a minute","ben","b",adapter="isolated"); self.lease("dan","l"); self.end("ann",a,"passed",result=RESULT); self.held("one a minute","ben","b",adapter="isolated")
        self.clock += 60; self.lease("ben","b",adapter="isolated",ttl=120); self.held("one a minute","ann","c",adapter="isolated"); self.set("normal"); self.lease("ann","c",adapter="isolated")
    def test_maintenance_runs_alone(self):
        self.refused(403,"phone","tasks",id="m",title="x",maintenance=True); self.ok("owner","tasks",id="m",title="x",maintenance=True); self.new("a"); self.held("This is maintenance","ann","m")
        self.set("maintenance"); self.held("Only maintenance","ann","a"); self.lease("ann","m"); self.assertEqual(self.mode()["held"],[dict(why="Only maintenance starts now",tasks=["a"])])

    # G3
    def test_stale_denied_and_repeated_switches(self):
        self.refused(403,"phone","modes",revision=1,mode="gaming"); self.refused(403,"ann","modes",revision=1,mode="gaming"); self.refused(422,"owner","modes",revision=1,mode="party")
        first,twice = (self.post("owner","modes",rid="r",revision=1,mode="gaming").json() for _ in range(2)); self.assertEqual((first,first["revision"]),(twice,2))
        self.refused(409,"owner","modes",revision=1,mode="normal"); self.assertEqual(self.mode()["mode"],"gaming")
    def test_a_job_goes_on_from_its_last_saved_step(self):
        a = self.heavy("ann","a",can_yield=True); self.assertIsNone(self.get("ann",f"workers/leases/{a}/inputs")["checkpoint"]); one,two = (self.save("ann",a,1,"one",rid="s1") for _ in range(2)); self.assertEqual((one.json(),one.status_code),(two.json(),200))
        self.assertEqual(self.save("ann",a,1,"other").status_code,409); self.save("ann",a,2,"two"); self.assertEqual(self.save("ben",a,3).status_code,409); self.assertEqual(self.save("ann",a,3,"password=hunter2hunter2").status_code,422)
        self.clock += 61; self.ok("owner","workers/sweep"); self.assertEqual(self.save("ann",a,3).status_code,409,"Its lease is over")
        b = self.lease("ben","a",adapter="isolated"); kept = self.get("ben",f"workers/leases/{b}/inputs")["checkpoint"]; self.assertEqual((kept["step"],kept["state"]),(2,"two")); self.save("ben",b,3)
        self.end("ben",b,"passed",result=RESULT); self.assertEqual(self.sql("SELECT * FROM checkpoints"),[],"Done, so nothing is left to go on from")
    def test_a_saved_step_from_other_inputs_is_not_used(self):
        self.new("a",workflow="w"); x = self.lease("ann","a",adapter="isolated"); self.end("ann",x,"passed",result=RESULT); self.ok("owner","tasks/a/accept",revision=self.task("a")["revision"])
        self.new("b",workflow="w",needs=["a"]); b = self.lease("ben","b",adapter="isolated",ttl=5); self.save("ben",b,4); self.clock += 6; self.ok("owner","workers/sweep")
        self.ok("owner","tasks/a/reopen",revision=self.task("a")["revision"]); x = self.lease("ann","a",adapter="isolated"); self.end("ann",x,"passed",result=RESULT); self.ok("owner","tasks/a/accept",revision=self.task("a")["revision"])
        b = self.lease("ben","b",adapter="isolated"); self.assertIsNone(self.get("ben",f"workers/leases/{b}/inputs")["checkpoint"])
    def test_a_copy_keeps_the_mode_and_the_saved_steps(self):
        a = self.heavy("ann","a",can_yield=True,load="gpu"); self.save("ann",a,2); self.set("gaming"); recovery.check(self.path,self.path+".copy")
        os.environ["ATLAS_DB"] = self.path = self.path+".copy"; self.assertEqual((self.sql("SELECT mode FROM mode"),self.sql("SELECT step FROM checkpoints")),([("gaming",)],[(2,)]))
        self.assertEqual(self.sql("SELECT task,state FROM releases"),[("a","unknown")],"Nobody can tell from a copy that the graphics card is free")
    def test_quiet_waits_for_checks_and_for_what_was_cut_off(self):
        self.heavy("ann","a"); self.lease("ben",self.new("l")["id"]); self.set("gaming"); self.ok("phone","tasks/a/cancel",revision=self.task("a")["revision"]); self.ok("phone","tasks/l/cancel",revision=self.task("l")["revision"])
        m = self.mode(); self.assertEqual((m["draining"],[(e["task"],e["worker"]) for e in m["ending"]],m["quiet"]),([],[("a","ann")],False)); self.clock += 61; self.assertEqual((self.mode()["ending"],self.mode()["quiet"]),([],True))
        self.sql(f"INSERT INTO task_checks(task,number,agent,provider,reviewer,began,expires) VALUES('a',1,'checker','codex','judge',{self.clock},{self.clock+30})"); m = self.mode(); self.assertEqual((m["checking"],m["quiet"]),([dict(task="a",agent="checker")],False))
        self.clock += 31; self.assertTrue(self.mode()["quiet"])
    def test_work_of_no_known_kind_is_counted_as_held(self):
        self.new("a"); self.assertEqual(self.mode()["held"],[]); self.set("gaming"); self.assertEqual(self.mode()["held"],[dict(why="Not classified, so only a light worker may start it now",tasks=["a"])]); self.assertIsNone(self.task("a")["waits"]); self.lease("ann","a")
    def test_steps_of_an_earlier_round_are_forgotten(self):
        for id,over in (("a",lambda:self.ok("phone","tasks/a/attempt",revision=self.task("a")["revision"],provider="claude",outcome="passed",evidence="x",command="by hand")),("b",lambda:self.ok("phone","tasks/b/cancel",revision=self.task("b")["revision"]))):
            x = self.heavy("ann",id,can_yield=True); self.save("ann",x,3); self.clock += 61; self.ok("owner","workers/sweep"); self.assertEqual(len(self.sql("SELECT 1 FROM checkpoints")),1); over(); self.assertEqual(self.sql("SELECT * FROM checkpoints"),[])
    def test_the_request_log_keeps_no_saved_state(self):
        a = self.heavy("ann","a",can_yield=True); r = self.save("ann",a,1,"a long state",rid="s"); self.assertEqual(self.save("ann",a,1,"a long state",rid="s").json(),r.json()); self.assertEqual(self.save("ann",a,1,"another state",rid="s").status_code,409)
        self.assertEqual(self.sql("SELECT 1 FROM request_log WHERE payload LIKE '%long state%'"),[])
    def test_an_agents_job_is_heavy_and_an_unconfirmed_stop_is_shown(self):
        self.new("a"); self.sql("UPDATE tasks SET agent='builder'"); self.set("gaming"); self.assertEqual(self.task("a")["waits"],"Heavy jobs wait while Gaming is on"); self.set("normal")
        b = self.heavy("ben","b",can_yield=True); self.set("gaming"); self.beat("ben",b); self.end("ben",b); m = self.mode(); self.assertEqual(([(r["task"],r["state"]) for r in m["not_free"]],m["quiet"]),([("b","unknown")],False))

class Client(unittest.TestCase):
    """The worker's side, without a process."""
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.sent = []; self.answer = lambda path,body:{}
        def post(base,token,path,body,patience=0): self.sent.append((path,body)); return self.answer(path,body)
        p = mock.patch.object(isolated,"post",post); p.start(); self.addCleanup(p.stop)
        self.lease = types.SimpleNamespace(drain=False,base="",token="",claim=dict(lease_id="x"),left=lambda:9)
    def test_an_ask_that_is_taken_back_still_counts(self):
        asks = iter([True]+[False]*99); self.answer = lambda path,body:dict(expires_epoch=60,drain=next(asks)); lease = isolated.Lease("","",dict(lease_id="x",expires_epoch=60,started_epoch=0),1)
        try:
            end = time.monotonic()+5
            while len(self.sent)<3 and time.monotonic()<end: time.sleep(.05)
            self.assertTrue(len(self.sent)>=3 and lease.drain)
        finally: lease.done.set()
    def test_a_bad_state_file_costs_only_that_step(self):
        p = isolated.Progress(self.lease,self.dir,None); write = lambda t:p.state.write_text(t if isinstance(t,str) else json.dumps(t)); steps = lambda:[b["step"] for _,b in self.sent]
        for bad in ("{","[]","3",dict(state="s"),dict(step="2",state="s"),dict(step=1),dict(step=True,state="s")): write(bad); p.look()
        self.assertEqual(self.sent,[]); write(dict(step=1,state="s",released=False)); p.look(); self.assertEqual((steps(),p.step,p.free),([1],1,False))
        def no(path,body): raise urllib.error.HTTPError("",422,"",None,None)
        self.answer = no; write(dict(step=2,state="s")); p.look(); p.look(); self.assertEqual((steps(),p.step,p.refused),([1,2],1,(2,422)))
        def gone(path,body): raise urllib.error.URLError("x")
        self.answer = gone; write(dict(step=3,state="s")); p.look(); self.assertEqual(p.step,1); self.answer = lambda path,body:{}; p.look(); self.assertEqual((steps(),p.step),([1,2,3,3],3)); ids = [b["request_id"] for _,b in self.sent]; self.assertEqual((ids[2]==ids[3],len(set(ids))),(True,3),"One step is one request, so a lost answer is no refusal")

for n in [n for n in dir(Base) if n.startswith("test_")]: setattr(Modes,n,None)      # the pool's own tests run in test_pool.py
del Base
if __name__=="__main__": unittest.main()
