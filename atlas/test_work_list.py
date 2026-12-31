"""With years of closed jobs the page still gets every open one, the newest closed ones and right totals, and can read the rest. SPEED-01."""
import json, unittest
from api_case import ApiCase
import core, storage, work_list
from work_list import NEWEST

class WorkList(ApiCase):
    def fill(self,closed,start=0):
        """Closed jobs with one attempt each, straight into the tables, because a claim for each would take minutes."""
        with storage.db() as c:
            for i in range(start,start+closed):
                state = "cancelled" if i%5==0 else "accepted"
                c.execute("INSERT INTO tasks(id,title,status,accepted_at) VALUES(?,?,?,?)",(f"old-{i}",f"Old job {i}",state,self.clock+i if state=="accepted" else None))
                c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence,fresh_tokens,simulated,agent,recorded_at) VALUES(?,1,'script','passed','It went well',4,1,?,?)",(f"old-{i}","rare" if i==0 else None,self.clock+i))
                c.execute("INSERT INTO results VALUES(?,1,'b','c',?,'log','cmd',0)",(f"old-{i}","x"*5000))
                c.execute("INSERT INTO task_reviews(task,number,reviewer,verdict,evidence,at,epoch) VALUES(?,1,'r','approved','Read','2026-12-31',?)",(f"old-{i}",self.clock+i))
    def ids(self,answer): return [t["id"] for t in answer["tasks"]]
    def test_every_open_job_is_sent_and_only_the_newest_closed_ones(self):
        self.ok("owner","tasks",id="first",title="Open for years"); self.fill(200); self.ok("owner","tasks",id="last",title="New")
        seen = self.get("owner","overview"); ids = self.ids(seen)
        self.assertEqual((ids[0],ids[-1]),("first","last"),"in the order they were made")
        for i in range(200-NEWEST,200): self.assertIn(f"old-{i}",ids)
        self.assertIn("old-0",ids,"the last job of an agent that works seldom"); self.assertNotIn("old-6",ids)
        self.assertEqual((seen["accepted"],seen["task_count"],seen["attempt_count"],seen["older_tasks"]),(160,202,200,202-len(ids)))
        self.assertEqual({a["task"] for a in seen["attempts"]}|{"first","last"},set(ids)); self.assertEqual({r["task"] for r in seen["reviews"]}|{"first","last"},set(ids))
        self.assertTrue(all(a["has_result"] and a["cut"] is False for a in seen["attempts"]))
        self.assertEqual([(u["attempts"],u["fresh_tokens"],u["output_tokens"]) for u in seen["usage"]],[(200,800,None)],"the totals hold the older ones too")
    def test_a_job_accepted_today_is_sent_however_old_it_is(self):
        self.fill(200); self.sql("UPDATE tasks SET accepted_at=? WHERE id='old-7'",self.clock+10**6)
        self.assertIn("old-7",self.ids(self.get("owner","overview")))
    def test_what_an_open_job_waits_for_is_sent(self):
        self.fill(200); self.sql("INSERT INTO tasks(id,title) VALUES('waits','Waits')"); self.sql("INSERT INTO task_needs VALUES('waits','old-5')")
        seen = {t["id"]:t for t in self.get("owner","overview")["tasks"]}
        self.assertEqual((seen["old-5"]["status"],seen["waits"]["blocked_by"]),("cancelled",["old-5"]))
    def test_a_job_open_for_years_is_still_sent_when_it_is_cancelled(self):
        t = self.ok("owner","tasks",id="first",title="Open for years"); self.fill(200); self.ok("owner","tasks/first/cancel",revision=t["revision"])
        self.assertIn("first",self.ids(self.get("owner","overview")))
        self.sql("INSERT INTO audit(seq,at,actor,action,result) VALUES((SELECT max(seq) FROM audit)+?,'','a','b','{}')",work_list.LOOK+1); self.assertNotIn("first",self.ids(self.get("owner","overview")))
    def test_the_last_checks_of_an_agent_that_works_seldom_are_sent(self):
        self.fill(200); self.sql("UPDATE task_reviews SET agent='checker' WHERE task IN (SELECT id FROM tasks WHERE rowid<=7)"); sent = self.ids(self.get("owner","overview"))
        self.assertEqual([i for i in range(10) if f"old-{i}" in sent],[0,2,3,4,5,6])
    def test_an_absurd_count_of_tokens_does_not_stop_the_page(self):
        self.fill(3); self.sql("UPDATE attempts SET fresh_tokens=?,cached_tokens=?",2**63-1,2**40+5)
        [u] = self.get("owner","overview")["usage"]; self.assertEqual((u["fresh_tokens"],u["cached_tokens"],u["output_tokens"]),(3*(2**63-1),3*(2**40+5),None))
    def test_every_closed_job_can_be_read_once_also_while_the_overview_changes(self):
        self.ok("owner","tasks",id="open",title="Open"); self.fill(230); found,before,pages = [],None,0
        while True:
            page = self.get("owner","tasks"+(f"?before={before}" if before else "")); found += self.ids(page); pages += 1
            self.assertEqual({a["task"] for a in page["attempts"]},set(self.ids(page))); before = page["before"]
            if pages==1: self.fill(60,230); self.sql("UPDATE tasks SET accepted_at=? WHERE id='old-9'",self.clock+10**6)      # others close and one is accepted anew between two answers
            if not before: break
        self.assertEqual(found,[f"old-{i}" for i in reversed(range(230))]); self.assertEqual(pages,5)
    def test_reading_them_needs_the_same_sign_in_as_the_overview(self):
        self.scoped("reader","read"); self.scoped("w","worker"); self.get("reader","tasks"); self.get("w","tasks",403)
        self.assertEqual(self.http.get("/v1/tasks").status_code,401); self.get("owner","tasks?before=x",422)
    def test_the_answer_and_its_work_do_not_grow_with_the_years(self):
        def cost():
            n,given = 0,json.dumps(self.get("owner","overview"))
            with storage.db(False) as c:
                def one(_): nonlocal n; n += 1
                c.set_trace_callback(one); work_list.jobs(c,work_list.current(c)); c.set_trace_callback(None)
            return len(given),n
        self.fill(150); size,questions = cost(); self.fill(1350,150); later,more = cost()
        self.assertLess(later,size*1.1); self.assertLess(more,questions*1.1)
    def test_the_newest_reading_is_found_without_reading_them_all(self):
        import costs
        with storage.db() as c:
            for column in ("allowance_left_pct","cost_cents","short_left_pct"):
                plan = " ".join(r[3] for r in c.execute(f"EXPLAIN QUERY PLAN SELECT {column},observed FROM cost_readings WHERE provider=? AND {column} IS NOT NULL ORDER BY observed DESC, seq DESC LIMIT 1",("claude",)))
                self.assertIn("USING INDEX cost_readings_",plan); self.assertNotIn("TEMP B-TREE",plan)
                if column!="allowance_left_pct": self.assertIn(column,plan)
            self.assertIn("leases_of_task"," ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN SELECT 1 FROM worker_leases WHERE task=? AND attempt=?",("a",1))))
    def test_a_feature_brings_the_jobs_that_the_overview_leaves_out(self):
        self.ok("owner","features/sample"); self.sql("UPDATE tasks SET status='cancelled'")
        [f] = self.get("owner","features")["features"]; self.assertEqual(f["jobs"]["tasks"],[])
        self.fill(NEWEST*2); self.sql("UPDATE attempts SET agent=NULL")
        [f] = self.get("owner","features")["features"]; self.assertEqual([t["id"] for t in f["jobs"]["tasks"]],f["tasks"]); self.assertEqual({a["task"] for a in f["jobs"]["attempts"]},set(f["tasks"]))
        self.sql("INSERT INTO task_needs VALUES(?,'old-6')",f["tasks"][0]); [f] = self.get("owner","features")["features"]; self.assertIn("old-6",[t["id"] for t in f["jobs"]["tasks"]],"what a job of the feature waited for")
    def test_a_long_answer_is_packed_and_a_short_one_is_not(self):
        auth = dict(Authorization="Bearer "+self.tokens["owner"]); self.fill(60)
        plain,packed = (self.http.get("/v1/overview",headers={**auth,"Accept-Encoding":e}) for e in ("identity","gzip"))
        self.assertNotIn("content-encoding",plain.headers); self.assertEqual((packed.headers["content-encoding"],packed.headers["cache-control"]),("gzip","no-store")); self.assertEqual(plain.json()["tasks"],packed.json()["tasks"])
        self.assertNotIn("content-encoding",self.http.get("/v1/health",headers={"Accept-Encoding":"gzip"}).headers)

if __name__=="__main__": unittest.main()
