"""POOL-01, W1 to W4. Several workers at once, each kept to its own lease. Real processes do the same in smoke_pool.py."""
import os, sqlite3, unittest
from concurrent.futures import ThreadPoolExecutor
from old_database import SQL
from api_case import ApiCase
import storage, recovery

DAY = 86400
class Pool(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("phone","read","task")
        for w in ("ann","ben","cat","dan"): self.scoped(w,"worker")
    def size(self,slots,heavy): return self.ok("owner","pool",revision=self.pool()["revision"],slots=slots,heavy=heavy)
    def pool(self): return self.get("phone","overview")["pool"]
    def new(self,id,**kw): return self.ok("phone","tasks",id=id,title="x",**kw)
    def task(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)
    def outcomes(self,id): return [a["outcome"] for a in self.get("phone","overview")["attempts"] if a["task"]==id]
    def claim(self,who,id,adapter="job-followup",**kw): return self.post(who,"workers/claim",task_id=id,revision=self.task(id)["revision"],adapter=adapter,**kw)
    def lease(self,who,id,**kw): r = self.claim(who,id,**kw); self.assertEqual(r.status_code,200,r.text); return r.json()["lease_id"]
    def held(self,why,who,id,**kw): r = self.claim(who,id,**kw); self.assertEqual(r.status_code,409,r.text); self.assertIn(why,r.json()["detail"])
    def finish(self,who,lease,evidence="x"): return self.post(who,"workers/finish",lease_id=lease,outcome="passed",evidence=evidence)
    def together(self,*calls):
        with ThreadPoolExecutor(len(calls)) as pool: return [f.result() for f in [pool.submit(c) for c in calls]]

    # W1
    def test_one_worker_is_the_default_and_more_is_the_owners_choice(self):
        for id in "ab": self.new(id)
        self.lease("ann","a"); self.held("already active","ben","b")
        self.refused(403,"phone","pool",revision=1,slots=3,heavy=2); self.refused(422,"owner","pool",revision=1,slots=1,heavy=2)
        self.size(3,2); self.refused(409,"owner","pool",revision=1,slots=4,heavy=2); self.lease("ben","b")
        self.size(1,1); self.assertEqual(self.pool()["busy"],2,"Fewer slots end nothing that runs")
    def test_overlap_and_finishing_in_reverse_order(self):
        self.size(3,2)
        for id in "abcd": self.new(id)
        a,b,c = (self.lease(w,id) for w,id in (("ann","a"),("ben","b"),("cat","c")))
        self.held("All 3 slots","dan","d"); self.assertEqual((self.outcomes("d"),self.task("d")["revision"]),([],1),"Waiting spends nothing")
        for who,lease,id in (("cat",c,"c"),("ben",b,"b"),("ann",a,"a")): self.assertEqual(self.finish(who,lease,"by "+who).json()["id"],id)
        self.assertEqual({a["task"]:a["evidence"] for a in self.get("phone","overview")["attempts"]},dict(a="by ann",b="by ben",c="by cat")); self.lease("dan","d")
    def test_one_worker_holds_one_lease_and_one_task_has_one_worker(self):
        self.size(3,3)
        for id in "ab": self.new(id)
        self.lease("ann","a"); self.held("already holds","ann","b"); self.held("not ready","ben","a")
        rows = self.together(*(lambda w=w:self.claim(w,"b") for w in ("ben","cat","dan")))
        self.assertEqual(sorted(r.status_code for r in rows),[200,409,409]); self.assertEqual(self.outcomes("b"),["running"])
    def test_a_slot_stays_free_for_light_work(self):
        self.size(3,2)
        for id in "abcd": self.new(id)
        self.lease("ann","a",adapter="isolated"); self.lease("ben","b",adapter="isolated"); self.held("heavy job","cat","c",adapter="isolated"); self.lease("dan","d")

    # W2
    def test_a_worker_reaches_only_its_own_lease(self):
        self.size(3,2)
        for id in "ab": self.new(id)
        a,b = self.lease("ann","a"),self.lease("ben","b")
        self.refused(409,"ann","workers/heartbeat",lease_id=b); self.assertEqual(self.finish("ben",a).status_code,409)
        own = self.get("ann","workers/status"); self.assertEqual(([l["task"] for l in own["leases"]],own["lease"]["lease_id"],own["running"]),(["a"],a,2))
        self.assertEqual(self.get("cat","workers/status")["leases"],[])
        every = self.get("owner","workers/status"); self.assertEqual(([l["task"] for l in every["leases"]],every["lease"]),(["a","b"],None),"No one lease stands for all of them")
        self.assertNotIn("lease_id",str(self.pool()))
    def test_ending_one_leaves_the_other(self):
        self.size(3,2)
        for id in ("keep","revoked","cancelled","late"): self.new(id,**({"max_seconds":20} if id=="late" else {}))
        keep = self.lease("ann","keep",ttl=120)
        gone = self.lease("ben","revoked"); self.ok("owner","identities/ben/revoke"); self.assertEqual(self.ok("owner","workers/sweep")["tasks"],["revoked"])
        self.assertEqual(self.finish("ben",gone).status_code,401)
        x = self.lease("cat","cancelled"); self.ok("phone","tasks/cancelled/cancel",revision=2); self.assertEqual(self.finish("cat",x).status_code,409)
        y = self.lease("cat","late"); self.clock += 21; self.assertEqual(self.finish("cat",y).status_code,409)
        z = self.lease("dan","late"); self.assertEqual(self.finish("cat",y).status_code,409,"It belongs to someone else now")
        self.assertEqual(self.finish("dan",z).status_code,200); self.assertEqual(self.finish("ann",keep).status_code,200)
        why = {a["evidence"] for a in self.get("phone","overview")["attempts"] if a["outcome"]=="interrupted"}; self.assertEqual(why,{"identity revoked","cancelled","time limit reached"})
        self.assertEqual((self.outcomes("late"),self.outcomes("keep")),(["interrupted","passed"],["passed"]))
    def test_one_sweep_ends_every_dead_lease_and_only_those(self):
        self.size(4,2)
        for id in "abc": self.new(id)
        self.lease("ann","a",ttl=5); self.lease("ben","b",ttl=5); self.lease("cat","c",ttl=60); self.clock += 6
        self.assertEqual((self.ok("owner","workers/sweep")["tasks"],self.ok("owner","workers/sweep")["reclaimed"]),(["a","b"],False)); self.assertEqual(self.pool()["busy"],1)
    def test_a_refused_claim_still_records_every_dead_run(self):
        self.size(2,2)
        for id in "abc": self.new(id)
        self.new("d",needs=["c"]); self.lease("ann","a",ttl=5); self.lease("ben","b",ttl=5); self.clock += 6
        self.held("Waiting for c","cat","d"); self.assertEqual((self.outcomes("a"),self.outcomes("b")),(["interrupted"],["interrupted"]))

    def test_the_single_fields_speak_of_the_one_lease_they_show(self):
        self.size(3,2)
        for id in "abc": self.new(id)
        self.lease("ann","a",ttl=5); self.lease("ben","b",ttl=60); self.lease("cat","c",ttl=60); self.clock += 6
        self.assertEqual((self.get("ann","workers/status")["expired"],self.get("ben","workers/status")["expired"],self.get("dan","workers/status")["expired"]),(True,False,False))
        self.ok("owner","identities/ben/revoke"); self.assertEqual([l["expired"] for l in self.get("owner","workers/status")["leases"]],[True,True,False],"A worker without access holds nothing")

    # W3
    def test_the_last_of_an_allowance_goes_to_one(self):
        self.size(3,3); self.ok("owner","providers/claude/switch",revision=1,enabled=True)
        at = lambda s: __import__("datetime").datetime.fromtimestamp(self.clock+s,__import__("datetime").timezone.utc).isoformat()
        self.ok("owner","fuel/claude",revision=1,enabled=True,keep_early=40,keep_middle=20,keep_last=5)
        self.ok("owner","costs/reading",provider="claude",observed_at=at(0),allowance_left_pct=47,resets_at=at(5*DAY)); self.clock += 1
        for id in "ab": self.new(id)
        rows = self.together(lambda:self.claim("ann","a",adapter="claude"),lambda:self.claim("ben","b",adapter="claude"))
        self.assertEqual(sorted(r.status_code for r in rows),[200,409]); self.assertIn("kept for the owner",next(r for r in rows if r.status_code==409).json()["detail"])
        won = next(r for r in rows if r.status_code==200).json(); self.ok("phone",f"tasks/{won['task']}/cancel",revision=2)
        left = next(f for f in self.get("phone","overview")["fuel"] if f["provider"]=="claude"); self.assertEqual((left["jobs_since_reading"],left["may_start"]),(1,False),"What a job may have used is counted once, and not given back")
    def test_two_workers_never_write_to_one_place(self):
        self.size(4,2); self.new("whole",output="docs"); self.new("part",output="Docs/report.md"); self.new("other",output="docs-old"); self.new("free")
        for bad in ("../x","/etc","a//b","a/.","C:\\x","a."): self.refused(422,"phone","tasks",id="z",title="x",output=bad)
        rows = self.together(lambda:self.claim("ann","whole"),lambda:self.claim("ben","part"))
        self.assertEqual(sorted(r.status_code for r in rows),[200,409]); self.assertIn("is writing to",next(r for r in rows if r.status_code==409).json()["detail"])
        self.lease("cat","other"); self.lease("dan","free")
    def test_a_lost_answer_counts_once(self):
        self.size(2,2)
        for id in "ab": self.new(id)
        a = self.lease("ann","a"); self.lease("ben","b"); body = dict(lease_id=a,outcome="passed",evidence="x",usage=dict(fresh_tokens=7))
        first,again = (self.post("ann","workers/finish",rid="same",**body).json() for _ in range(2)); self.assertEqual(first,again)
        o = self.get("phone","overview"); self.assertEqual([x["fresh_tokens"] for x in o["attempts"] if x["task"]=="a"],[7]); self.assertEqual(o["pool"]["busy"],1)
    def test_a_stop_ends_them_all_and_outlives_a_restart(self):
        self.size(3,2)
        for id in "abc": self.new(id)
        a,_ = self.lease("ann","a"),self.lease("ben","b"); self.ok("owner","controls/stop"); self.assertEqual(self.pool_as_owner()["busy"],0)
        self.assertEqual((self.finish("ann",a).status_code,self.post("cat","workers/claim",task_id="c",revision=1).status_code),(403,403))
        storage._initialized = None; self.assertEqual(self.post("cat","workers/claim",task_id="c",revision=1).status_code,403)
        self.ok("owner","controls/resume",revision=2); self.lease("cat","c"); self.assertEqual((self.outcomes("a"),self.outcomes("b")),(["interrupted"],["interrupted"]))
    def pool_as_owner(self): return self.get("owner","overview")["pool"]

    # W4
    def test_a_restored_copy_admits_nobody(self):
        self.size(3,2)
        for id in "ab": self.new(id)
        a,_ = self.lease("ann","a"),self.lease("ben","b"); recovery.check(self.path,self.path+".copy")
        self.assertEqual(self.finish("ann",a).status_code,200,"Taking a copy ends nothing here")
        os.environ["ATLAS_DB"] = self.path+".copy"; self.assertEqual(self.finish("ann",a).status_code,401)
        o = self.get("owner","overview"); self.assertEqual((o["pool"]["slots"],o["pool"]["busy"],{x["outcome"] for x in o["attempts"]}),(3,0,{"interrupted"}))
        self.scoped("new","worker"); self.assertEqual(self.post("new","workers/finish",lease_id=a,outcome="passed",evidence="x").status_code,409)

class Upgrade(ApiCase):
    """A database that an older version left with one worker at work."""
    def old(self,change=""):
        c = sqlite3.connect(self.path); c.executescript(SQL+change); c.close(); self.clock = 1798430580.0
    def dump(self):
        c = sqlite3.connect(self.path)
        try: return "\n".join(c.iterdump())
        finally: c.close()
    def test_the_worker_goes_on_and_others_can_join(self):
        self.old(); before = self.sql("SELECT * FROM worker_leases"),self.sql("SELECT count(*) FROM attempts"),self.sql("SELECT count(*) FROM audit")
        o = self.get("owner","overview"); self.assertEqual(([l["task"] for l in o["pool"]["leases"]],o["pool"]["slots"]),(["leased"],1))
        self.assertEqual(before,(self.sql("SELECT * FROM worker_leases"),self.sql("SELECT count(*) FROM attempts"),self.sql("SELECT count(*) FROM audit")))
        once = self.dump(); storage._initialized = None; self.get("owner","overview"); self.assertEqual(once,self.dump(),"A second start changes nothing")
        self.assertEqual({n for n, in self.sql("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='worker_leases' AND sql IS NOT NULL")},{"one_lease_per_task","one_lease_per_worker","leases_of_task"})
        self.scoped("new","worker"); self.refused(409,"new","workers/claim",task_id="open",revision=1)
        self.ok("owner","pool",revision=1,slots=2,heavy=1); self.ok("new","workers/claim",task_id="open",revision=1)
        self.clock += 30; self.assertEqual(self.ok("owner","workers/sweep")["tasks"],["leased","open"])
    def test_a_lease_that_makes_no_sense_stops_the_upgrade_and_nothing_is_lost(self):
        for change in ("UPDATE tasks SET status='ready' WHERE id='leased';","DELETE FROM attempts WHERE task='leased';"):
            with self.subTest(change):
                if os.path.exists(self.path): os.unlink(self.path)
                storage._initialized = None; self.old(change); before = self.dump()
                with self.assertRaises(RuntimeError), storage.db(): pass
                self.assertEqual(before,self.dump())

if __name__=="__main__": unittest.main()
