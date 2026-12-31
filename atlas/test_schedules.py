"""POOL-01, G3. A schedule adds one job for the latest time it missed, and says when a backup is late."""
import unittest
from datetime import datetime, timezone
from test_pool import Pool as Base
import app, storage, recovery

DAY = 86400
class Schedules(Base):
    def iso(self,at): return datetime.fromtimestamp(at,timezone.utc).isoformat()
    def put(self,id="nightly",revision=0,first=None,code=200,**kw):
        r = self.post("owner",f"schedules/{id}",revision=revision,title="Copy the sample data",first=self.iso(self.clock+3600 if first is None else first),every=DAY,**kw); self.assertEqual(r.status_code,code,r.text); return r.json()
    def run_due(self,**kw): return self.ok("phone","schedules/run",**kw)
    def one(self,id="nightly"): return next(s for s in self.get("phone","overview")["schedules"] if s["id"]==id)
    def done(self,id): lease = self.lease("ann",id); self.finish("ann",lease)
    def jobs(self): return [t["id"] for t in self.get("phone","overview")["tasks"]]

    def test_each_time_gets_one_job_however_often_it_is_asked(self):
        self.put(); self.assertEqual(self.run_due(),dict(added=[],held=[])); self.clock += 3600; a, = self.run_due()["added"]; self.assertEqual(self.run_due()["added"],[]); self.done(a)
        storage._initialized = None; self.assertEqual(self.run_due()["added"],[]); self.clock += DAY; rows = self.together(*(lambda:self.post("phone","schedules/run") for _ in range(3)))
        self.assertEqual(sum(len(r.json()["added"]) for r in rows),1); self.assertEqual((len(self.jobs()),self.one()["missed"]),(2,0))
    def test_after_a_gap_only_the_latest_is_made_up_for(self):
        self.put(); self.clock += 3600; self.done(self.run_due()["added"][0]); self.clock += 5*DAY+60; added = self.run_due()["added"]; self.assertEqual((len(added),self.one()["missed"]),(1,4))
        self.assertEqual(self.one()["last"]["due_epoch"],self.clock-60); self.assertEqual(self.one()["next_epoch"],self.clock-60+DAY)
    def test_nothing_is_piled_on_a_job_that_is_still_open(self):
        self.put(); self.clock += 3600; a, = self.run_due()["added"]; self.clock += 3*DAY; self.assertEqual(self.run_due(),dict(added=[],held=[dict(schedule="nightly",waits_for=a)])); self.assertIsNotNone(self.one()["waiting_since_epoch"])
        self.ok("owner",f"tasks/{a}/cancel",revision=1); self.assertEqual(len(self.run_due()["added"]),1); self.assertEqual(self.one()["missed"],2)
    def test_a_late_backup_is_flagged_until_one_passes(self):
        self.put(backup=True,load="heavy",grace=600); self.clock += 3600; a, = self.run_due()["added"]; self.assertEqual((self.task(a)["priority"],self.one()["overdue"]),(1,False)); self.ok("owner","modes",revision=1,mode="gaming"); self.held("Gaming is on","ann",a)
        self.clock += 601; self.assertTrue(self.one()["overdue"],"Waiting for a game is still late"); self.ok("owner","modes",revision=2,mode="normal"); self.done(a); self.assertFalse(self.one()["overdue"]); self.clock += DAY+1; self.assertTrue(self.one()["overdue"])
    def test_a_stop_adds_nothing(self):
        self.put(); self.clock += 3600; self.ok("owner","controls/stop"); self.assertEqual(self.post("phone","schedules/run").status_code,403); self.assertEqual(self.get("owner","overview")["tasks"],[])
    def test_only_the_owner_changes_one_and_old_times_are_left(self):
        self.refused(403,"phone","schedules/x",revision=0,title="x",first=self.iso(self.clock),every=DAY); self.put(first=self.clock-10*DAY); self.assertEqual((self.run_due()["added"],self.one()["overdue"]),([],False)); self.put(code=409); self.put("run",code=422);
        self.put(revision=1,enabled=False,first=self.clock-10*DAY); self.clock += 5*DAY; self.assertEqual((self.run_due()["added"],self.one()["overdue"],self.one()["next_epoch"]),([],False,None)); self.put(revision=2,first=self.clock-15*DAY); self.assertEqual(self.run_due()["added"],[]); self.clock += DAY; self.assertEqual(len(self.run_due()["added"]),1)
    def test_maintenance_waits_for_its_mode_and_a_taken_name_is_no_trouble(self):
        self.put(maintenance=True); at = datetime.fromtimestamp(self.clock+3600,timezone.utc); self.new(f"nightly.{at:%Y%m%d-%H%M%S}"); self.clock += 3600; a, = self.run_due()["added"]; self.assertTrue(a.endswith(".2")); self.held("This is maintenance","ann",a)
    def edit(self,id="nightly",**kw):
        """Change only what is named."""
        s = self.one(id); now = dict(first=s["first_epoch"],every=s["every"],grace=s["grace"],backup=s["backup"],enabled=s["enabled"]); now.update(kw)
        return self.ok("owner",f"schedules/{s['id']}",revision=s["revision"],title=now.pop("title",s["title"]),first=self.iso(now.pop("first")),**now)
    def task_now(self,id): return next(t for t in self.get("phone","overview")["tasks"] if t["id"]==id)
    def result(self,id,outcome="passed"): self.ok("phone",f"tasks/{id}/attempt",revision=self.task_now(id)["revision"],provider="script",model="x",outcome=outcome,evidence="x",**({"command":"x"} if outcome=="passed" else {}))

    def test_no_edit_hides_a_backup_that_is_late(self):
        first = self.clock+3600; self.put(backup=True); self.clock = first+10*DAY; by = first+3600; self.assertEqual(self.one()["should_have_passed_by_epoch"],by)
        for change in (dict(first=first+60),dict(title="Copy it"),dict(every=7*DAY),dict(every=300),dict(grace=31*DAY),dict(first=self.clock+20*DAY),dict(first=first)):
            with self.subTest(change): self.edit(**change); s = self.one(); self.assertEqual((s["overdue"],s["should_have_passed_by_epoch"]),(True,by))
        self.edit(every=DAY,grace=600); self.clock += DAY; self.done(self.run_due()["added"][0]); s = self.one(); self.assertFalse(s["overdue"]); self.assertEqual(s["should_have_passed_by_epoch"],s["next_epoch"]+600)
    def test_a_late_backup_that_passed_before_stays_late_when_the_interval_grows(self):
        self.put(backup=True); self.clock += 3600; at = self.clock; self.done(self.run_due()["added"][0]); self.clock += 3*DAY; self.edit(every=30*DAY); s = self.one(); self.assertEqual((s["overdue"],s["should_have_passed_by_epoch"]),(True,at+DAY+3600))
    def test_off_and_on_keeps_what_was_owed_and_asks_nothing_for_the_time_between(self):
        self.put(backup=True); self.clock += 2*DAY; by = self.one()["should_have_passed_by_epoch"]; self.edit(enabled=False); s = self.one(); self.assertEqual((s["overdue"],s["owed_when_off"]),(False,True)); self.clock += DAY; self.edit(title="Still off"); self.edit(enabled=True)
        s = self.one(); self.assertEqual((s["overdue"],s["should_have_passed_by_epoch"]),(True,by)); self.clock += DAY; self.done(self.run_due()["added"][0]); self.assertFalse(self.one()["overdue"])
        self.edit(enabled=False); self.assertFalse(self.one()["owed_when_off"]); self.clock += 9*DAY; self.edit(enabled=True); self.assertEqual((self.one()["overdue"],self.run_due()["added"]),(False,[]))
        self.clock = self.one()["next_epoch"]+60; self.edit(enabled=False); self.clock += DAY; self.edit(enabled=True); self.assertTrue(self.one()["overdue"],"It was owed before it was switched off")
    def test_a_new_interval_counts_from_its_own_next_time(self):
        self.put(backup=True); self.clock += 3600; at = self.clock; self.done(self.run_due()["added"][0]); self.clock += 60; self.edit(first=at+2*DAY,every=7*DAY); self.assertEqual(self.one()["should_have_passed_by_epoch"],at+2*DAY+3600)
    def test_a_job_that_failed_is_no_backup(self):
        self.put(backup=True); self.clock += 3600; a, = self.run_due()["added"]; self.result(a,"failed"); self.assertIsNone(self.one()["passed_epoch"]); self.clock += 3601; self.assertTrue(self.one()["overdue"]); self.result(a); self.assertFalse(self.one()["overdue"])

    def test_a_clock_that_was_ahead_silences_nothing(self):
        for before in (False,True):
            with self.subTest(before=before):
                id = f"n{before}"; self.put(id,backup=True); self.clock += 3600
                if before: self.done(self.run_due()["added"][0])
                real = self.clock; self.clock += 400*DAY; a, = self.run_due()["added"]; self.done(a); self.clock = real+60; s = self.one(id); self.assertEqual((s["missed"],s["passed_epoch"]),(0,real if before else None)); self.clock = real+30*DAY; s = self.one(id)
                self.assertEqual((s["waiting_since_epoch"],s["overdue"]),(self.clock,True)); a, = self.run_due()["added"]; self.done(a); s = self.one(id); self.assertEqual((s["overdue"],s["missed"],s["last"]["task"]),(False,29 if before else 30,a)); self.assertEqual(self.run_due()["added"],[])
                self.clock = real+400*DAY; s = self.one(id); self.assertEqual((s["passed_epoch"],s["overdue"]),(real+30*DAY,True),"The time that once was wrong has come"); a, = self.run_due()["added"]; self.done(a); s = self.one(id); self.assertEqual((s["overdue"],s["missed"]),(False,398 if before else 399)); self.edit(id,enabled=False)
    def test_an_edit_while_the_clock_is_ahead_silences_nothing(self):
        self.put(backup=True); self.clock += 3600; real = self.clock; self.done(self.run_due()["added"][0]); self.edit(enabled=False); self.clock += 400*DAY; self.edit(enabled=True); self.clock = real+30*DAY; s = self.one(); self.assertEqual((s["overdue"],s["waiting_since_epoch"]),(True,self.clock)); self.done(self.run_due()["added"][0]); self.assertFalse(self.one()["overdue"])
        self.clock += 400*DAY; self.put("late",first=real); self.clock = real+31*DAY; self.assertTrue(self.one("late")["overdue"]); self.assertEqual(len(self.run_due()["added"]),2); self.assertEqual(self.one("late")["missed"],0)
    def test_a_job_from_a_wrong_clock_still_holds_the_next(self):
        self.put(); real = self.clock+3600; self.clock += 400*DAY; a, = self.run_due()["added"]; self.clock = real; self.assertEqual(self.run_due()["held"],[dict(schedule="nightly",waits_for=a)])
    def test_a_clock_set_back_a_little_or_a_lot_adds_nothing_twice(self):
        self.put(); self.clock += 3600; at = self.clock; self.done(self.run_due()["added"][0]); self.clock -= 60; self.assertEqual(self.run_due()["added"],[]); self.edit(enabled=False); self.edit(enabled=True); self.clock = at+5; self.assertEqual(self.run_due()["added"],[])
        self.clock = at+DAY; self.done(self.run_due()["added"][0]); self.clock = at-40*DAY; self.assertEqual(self.run_due()["added"],[]); self.clock = at+DAY+5; self.assertEqual((self.run_due()["added"],self.one()["overdue"],self.one()["missed"]),([],False,0))

    def test_times_missed_before_the_first_job_count(self):
        self.put(); self.clock += 3600+5*DAY; self.assertEqual(len(self.run_due()["added"]),1); self.assertEqual(self.one()["missed"],5)
    def test_an_older_job_that_was_opened_again_holds_the_next(self):
        self.put(); self.clock += 3600; a, = self.run_due()["added"]; self.result(a); self.ok("owner",f"tasks/{a}/accept",revision=2); self.clock += DAY; b, = self.run_due()["added"]; self.result(b); self.ok("owner",f"tasks/{a}/reopen",revision=3)
        self.clock += DAY; self.assertEqual(self.run_due(),dict(added=[],held=[dict(schedule="nightly",waits_for=a)])); self.result(a); self.assertEqual(len(self.run_due()["added"]),1)
    def test_a_pass_that_is_taken_back_after_an_edit_is_owed_again(self):
        for id,change in (("a",dict(every=7*DAY)),("b",None)):
            self.put(id,backup=True,grace=600); self.clock += 3600; t, = self.run_due()["added"]; self.done(t)
            if change: self.edit(id,**change)
            else: self.edit(id,enabled=False); self.edit(id,enabled=True)
            self.clock += 700; self.assertFalse(self.one(id)["overdue"]); self.ok("owner",f"tasks/{t}/cancel",revision=self.task_now(t)["revision"]); self.assertTrue(self.one(id)["overdue"],"The backup was bad")
            self.edit(id,title="Another name"); self.assertTrue(self.one(id)["overdue"]); self.edit(id,enabled=False)
    def test_a_pass_taken_back_while_switched_off_is_owed_when_on_again(self):
        self.put(backup=True,grace=600); self.clock += 3600; self.done(self.run_due()["added"][0]); self.clock += DAY; t, = self.run_due()["added"]; self.done(t)
        self.edit(enabled=False); self.ok("owner",f"tasks/{t}/cancel",revision=self.task_now(t)["revision"]); self.clock += 700; self.edit(enabled=True); self.assertTrue(self.one()["overdue"])
    def test_a_second_job_for_one_time_leaves_the_first_known(self):
        self.put(); self.clock += 3600; self.done(self.run_due()["added"][0]); self.clock += 10*DAY; a, = self.run_due()["added"]; self.done(a)
        self.clock -= 5*DAY; self.done(self.run_due()["added"][0]); self.clock += 5*DAY; b, = self.run_due()["added"]; self.done(b); self.assertNotEqual(a,b)
        for what in ("accept","reopen"): self.ok("owner",f"tasks/{a}/{what}",revision=self.task_now(a)["revision"])
        self.clock += DAY; self.assertEqual(self.run_due(),dict(added=[],held=[dict(schedule="nightly",waits_for=a)]))
    def test_a_copy_keeps_them(self): self.put(); self.clock += 3600; self.run_due(); recovery.check(self.path,self.path+".copy")

for n in [n for n in dir(Base) if n.startswith("test_")]: setattr(Schedules,n,None)      # the pool's own tests run in test_pool.py
del Base
if __name__=="__main__": unittest.main()
