"""OWNER-01, POWN-6 and 7: what a Product Owner proposes and what the owner makes of it. Every record is made up."""
import json, unittest
import agents, briefs, core, isolated, tickets
from test_owners import A, DAY, Case, answer, ticket

class Tickets(Case):
    def setUp(self): super().setUp(); self.ready(); self.week = 0; self.ok("owner","crew",id="dev",name="Dev",duty="x",part="staff",provider="claude")
    def propose(self,*given): self.clock += 7*DAY; self.run_once(answer(tickets=list(given))); return [t["ticket"] for t in self.all()["waiting"]][-len(given):]
    def all(self): return self.get("owner",f"tickets?agent={A}")
    def revision(self,seq): return self.sql("SELECT revision FROM tickets WHERE seq=?",seq)[0][0]
    def approve(self,seq,code=200,rid=None,**more):
        r = self.post("owner",f"tickets/{seq}/approve",rid=rid,**{**dict(revision=self.revision(seq),agent="dev",project="atlas",test="unit"),**more}); self.assertEqual(code,r.status_code,r.text); return r.json() if code==200 else r.json()["detail"]
    def test_one_job_for_one_ticket(self):
        seq, = self.propose(ticket()); n = self.revision(seq); one = self.approve(seq,rid="same"); self.assertEqual(one,self.approve(seq,rid="same",revision=n)); self.assertIn("approved already",self.approve(seq,409)); self.assertEqual(1,len(self.sql("SELECT 1 FROM tasks")))
        t = self.get("owner",f"tasks/{one['task']}/details"); self.assertEqual(("atlas","unit"),(t["project"],t["test"])); self.assertIn("How we know it is done\n1. Three days ago says 3 days\n2. Today says today",t["details"]); self.assertIn("Size: small",t["details"])
        t = next(t for t in self.get("owner","overview")["tasks"] if t["id"]==one["task"]); self.assertEqual(("Show the age","dev",True,"ready"),(t["title"],t["agent"],t["needs_review"],t["status"])); self.assertEqual(("approved",one["task"]),tuple(self.all()["decided"][0][k] for k in ("state","task")))
        self.refused(409,"owner",f"tickets/{seq}/turn-down",revision=self.revision(seq)); self.refused(409,"owner",f"tickets/{seq}/change",revision=self.revision(seq),**ticket())
    def test_the_builder_is_given_the_apps_notes(self):   # NOTE-7
        self.ok("owner","app-notes/job-search",part="rules",text="Ages are counted in whole days"); self.ok("owner","app-notes/finance",part="rules",text="Made for money")
        seq, = self.propose(ticket()); self.ok("owner","crew",id="dev2",name="D",duty="x",part="staff",provider="claude"); job = self.approve(seq,tester="dev2",tests_test="ticket")
        for id in (job["task"],job["tests"]):
            text = self.get("owner",f"app-notes/for/{id}")["text"]; self.assertIn("- Ages are counted in whole days",text); self.assertNotIn("money",text)
        self.ok("owner","tasks",id="by-hand",title="x"); self.assertIsNone(self.get("owner","app-notes/for/by-hand")["text"])
        self.assertIn("| - Ages are counted in whole days",agents.prompt(dict(id=job["task"],title="Show the age"),known=self.get("owner",f"app-notes/for/{job['task']}")["text"]))
    def test_turned_down_once(self):
        seq, = self.propose(ticket()); self.ok("owner",f"tickets/{seq}/turn-down",revision=1,why="zqreason"); self.assertEqual("zqreason",self.all()["decided"][0]["why"]); self.approve(seq,409); self.assertEqual([],self.sql("SELECT 1 FROM tasks")); self.assertNotIn("zq",json.dumps(self.sql("SELECT * FROM request_log")+self.sql("SELECT * FROM audit")))
        self.assertIn("turned down: Show the age",text := self.get("owner",f"owners/{A}/preview?kind=week")["text"]); self.assertNotIn("zq",text)
    def test_only_the_owner(self):
        seq, = self.propose(ticket()); self.scoped("all","read","task","memory","home","worker")
        for path,body in (("approve",dict(agent="dev",project="a",test="t")),("turn-down",{}),("change",ticket())): self.refused(403,"all",f"tickets/{seq}/{path}",revision=1,**body)
    def test_ten_may_wait(self):
        for _ in range(5): self.propose(ticket(),ticket())
        self.propose(ticket(title="One more")); self.assertEqual(10,len(self.all()["waiting"])); self.assertNotIn("One more",json.dumps(self.all())); self.assertIn("1 more was not added",self.last()["why"]); self.assertEqual("done",self.last()["state"])
        self.ok("owner","tickets/1/turn-down",revision=1); self.propose(ticket(title="Now")); self.assertEqual("Now",self.all()["waiting"][-1]["title"])
    def test_the_private_check(self):
        for part,given in (("Its title",ticket(title="Made for ZebraCorp")),("What you will notice",ticket(notice="A north\nwind blows")),("What happens today",ticket(today="zebracorps")),("What stays unchanged",ticket(unchanged="mail someone@"+"realmail.org")),("Check 2",ticket(checks=["fine","reach 192.168."+"7.31"])),("The ticket as a whole",ticket(title="The north",notice="wind is here"))):
            with self.subTest(part):
                seq, = self.propose(given); why = self.approve(seq,422); self.assertTrue(why.startswith(part+" holds"),why); self.assertEqual(why,next(t for t in self.all()["waiting"] if t["ticket"]==seq)["stopped"])
                for word in ("zebra","wind","realmail","192.168"): self.assertNotIn(word,why.lower())
                self.assertEqual([],self.sql("SELECT 1 FROM tasks")); self.ok("owner",f"tickets/{seq}/turn-down",revision=1)
    def test_the_private_check_reads_as_a_person_does(self):
        at = "someone{}"+"realmail.org"
        for text in (at.format("\uff20"),at.format("&#64;"),at.format("%40"),"someone@real\n"+"mail.org","192.168."+"\n7.31","\uff3aebracorp","Zebra&#99;orp"):
            with self.subTest(text): self.assertIsNotNone(tickets.private(ticket(notice="Write to "+text)))
        self.assertIsNone(tickets.private(ticket()))
    def test_a_change_takes_it_out_and_leaves_no_trace(self):
        seq, = self.propose(ticket(title="Made for Zebracorp")); self.approve(seq,422); self.ok("owner",f"tickets/{seq}/change",revision=1,**ticket(title="Made for Zebracorp again")); self.refused(409,"owner",f"tickets/{seq}/change",revision=1,**ticket()); self.ok("owner",f"tickets/{seq}/change",revision=2,**ticket(title="Made for all"))
        self.assertIsNone(self.all()["waiting"][0]["stopped"]); self.approve(seq); self.assertNotIn("zebra",json.dumps(self.sql("SELECT * FROM request_log")+self.sql("SELECT * FROM audit")+self.sql("SELECT * FROM tickets")+self.sql("SELECT title FROM tasks")).lower())
    def test_without_a_list_nothing_is_approved(self):
        seq, = self.propose(ticket())
        for text in (None,""):
            self.words.write_text(text) if text is not None else self.words.unlink(); self.assertIn("ATLAS_PRIVATE_WORDS",self.approve(seq,409))
        self.assertEqual("proposed",self.all()["waiting"][0]["state"])
    def test_what_the_job_needs(self):
        seq, = self.propose(ticket()); self.approve(seq,404,agent="nobody"); self.assertIn("takes no jobs",self.approve(seq,409,agent=A)); self.approve(seq,422,project="../x"); self.assertEqual("proposed",self.all()["waiting"][0]["state"])
        self.ok("owner","tasks",id=f"ticket-{seq}",title="Taken"); self.assertEqual(f"ticket-{seq}-2",self.approve(seq)["task"])
    def test_the_longest_ticket_fits_a_job(self):
        long = "ä"*1000; seq, = self.propose(ticket(title="t"*150,notice=long,today=long,checks=["c"*500]*5,unchanged=long)); self.assertLess(len(self.get("owner",f"tasks/{self.approve(seq)['task']}/details")["details"]),8000)
    def test_a_ticket_with_nothing_to_see(self): self.clock += 7*DAY; self.run_once(answer(tickets=[ticket(title="\u200b\u200b")])); self.assertEqual([],self.all()["waiting"])
    # LINE-02, DESIGN-1
    def designed(self,seq,code=200,**more): return self.approve(seq,code,**{**dict(architect="arch",design_test="design"),**more})
    def jobs(self): return {t["id"]:t for t in self.get("owner","overview")["tasks"]}
    def test_a_design_first_makes_both_jobs_at_once(self):
        self.ok("owner","crew",id="arch",name="Arch",duty="x",part="staff",provider="claude"); seq, = self.propose(ticket(size="large")); id = f"ticket-{seq}"; n = self.revision(seq)
        one = self.designed(seq,rid="same"); self.assertEqual(one,self.designed(seq,rid="same",revision=n)); self.assertIn("approved already",self.designed(seq,409)); self.assertEqual((id,id+"-design"),(one["task"],one["design"])); jobs = self.jobs(); self.assertEqual({id,id+"-design"},set(jobs)); plan,build = jobs[id+"-design"],jobs[id]; at = f"process/designs/{id}-design.md"
        self.assertEqual(("arch","atlas","design",[],id,at,True,"Design: Show the age"),tuple(plan[k] for k in ("agent","project","test","needs","workflow","output","needs_review","title")))
        self.assertEqual(("dev","atlas","unit",[id+"-design"],[id+"-design"],id,None,True,"Show the age"),tuple(build[k] for k in ("agent","project","test","needs","blocked_by","workflow","output","needs_review","title")))
        told = [self.get("owner",f"tasks/{x}/details")["details"] for x in (id+"-design",id)]
        for x in told: self.assertIn(at,x); self.assertIn("1. Three days ago says 3 days",x)
        self.assertIn("Change nothing else",told[0]); self.assertIn("It gives no permission",told[1]); self.assertEqual((at,None),(isolated.design(plan),isolated.design(build)))
    # LINE-03, FIRST-1
    def crew(self,*ids):
        for id in ids: self.ok("owner","crew",id=id,name=id.title(),duty="x",part="staff",provider="claude")
    def test_tests_first(self):
        self.crew("arch","test"); one,two = self.propose(ticket(),ticket(title="Second")); n = self.revision(one); said = self.approve(one,rid="same",tester="test",tests_test="ticket"); id = f"ticket-{one}"; at = f"atlas/test_ticket_{one}.py"
        self.assertEqual(said,self.approve(one,rid="same",revision=n,tester="test",tests_test="ticket")); self.assertEqual((id,id+"-tests"),(said["task"],said["tests"])); self.assertNotIn("design",said); jobs = self.jobs(); self.assertEqual({id,id+"-tests"},set(jobs)); first,work = jobs[id+"-tests"],jobs[id]
        self.assertEqual(("test","atlas","ticket",[],id,at,True,True),tuple(first[k] for k in ("agent","project","test","needs","workflow","output","needs_review","passes_on"))); self.assertEqual(at,isolated.first(first)); self.assertEqual(("dev","unit",[id+"-tests"],None,False),tuple(work[k] for k in ("agent","test","needs","output","passes_on")))
        a,b = (self.get("owner",f"tasks/{x}/details")["details"] for x in (id+"-tests",id)); self.assertIn(at,a); self.assertIn("that they fail now is right",a); self.assertNotIn("design",a+b); self.assertIn(f"in this folder as {at}",b); self.assertTrue(all(x.endswith(tickets.written(ticket())) for x in (a,b)))
        both = self.designed(two,tester="test",tests_test="ticket"); id = f"ticket-{two}"; jobs = self.jobs(); self.assertEqual({"ticket":two,"state":"approved","task":id,"design":id+"-design","tests":id+"-tests"},both); self.assertEqual(([],[id+"-design"],[id+"-design",id+"-tests"]),tuple(sorted(jobs[x]["needs"]) for x in (id+"-design",id+"-tests",id))); self.assertEqual([False,True,False],[jobs[x]["passes_on"] for x in (id+"-design",id+"-tests",id)])
        self.assertIn(f"process/designs/{id}-design.md",self.get("owner",f"tasks/{id}-tests/details")["details"])
    def test_tests_first_or_nothing(self):
        self.crew("arch","test"); seq, = self.propose(ticket()); given = dict(tester="test",tests_test="ticket")
        for code,more in ((422,dict(tester=None)),(422,dict(tests_test=None)),(422,dict(tester="dev")),(404,dict(tester="nobody")),(409,dict(tester=A)),(422,dict(tests_test="../x"))):
            with self.subTest(more): self.designed(seq,code,**{**given,**more}); self.assertEqual({},self.jobs()); self.assertEqual("proposed",self.all()["waiting"][0]["state"])
        self.ok("owner","tasks",id=f"ticket-{seq}-tests",title="Taken"); self.assertEqual(f"ticket-{seq}-2-tests",self.approve(seq,**given)["tests"])
    def test_the_longest_ticket_fits_all_three(self):
        self.crew("arch","test"); long = "ä"*1000; seq, = self.propose(ticket(title="t"*150,notice=long,today=long,checks=["c"*500]*5,unchanged=long)); self.designed(seq,tester="test",tests_test="ticket"); self.assertEqual(3,len(self.jobs()))
    def test_without_a_design_nothing_differs(self):
        seq, = self.propose(ticket(size="large")); self.assertEqual({"ticket":seq,"state":"approved","task":f"ticket-{seq}"},self.approve(seq,rid="old")); t, = self.jobs().values(); self.assertEqual((None,None,[]),(t["workflow"],t["output"],t["needs"]))
        said, = self.sql("SELECT payload FROM request_log WHERE request_id='old'")[0]; self.assertEqual({"action":f"ticket-approve:{seq}","input":dict(request_id="old",revision=1,agent="dev",project="atlas",test="unit")},json.loads(said),"a request that was stored before is still the same request")
        self.assertEqual(tickets.written(ticket(size="large")),self.get("owner",f"tasks/{t['id']}/details")["details"])
    def test_one_part_refused_makes_neither(self):
        self.ok("owner","crew",id="arch",name="Arch",duty="x",part="staff",provider="claude"); seq, = self.propose(ticket()); bad, = self.propose(ticket(title="Made for Zebracorp"))
        for code,more in ((422,dict(architect=None)),(422,dict(design_test=None)),(422,dict(design_test="../x")),(404,dict(architect="nobody")),(409,dict(architect=A)),(404,dict(agent="nobody")),(409,dict(agent=A)),(409,dict(revision=9))):
            with self.subTest(more): self.designed(seq,code,**more); self.assertEqual({},self.jobs()); self.assertEqual([],self.sql("SELECT 1 FROM task_needs UNION ALL SELECT 1 FROM task_details")); self.assertEqual("proposed",self.all()["waiting"][0]["state"])
        self.designed(bad,422); self.assertEqual({},self.jobs()); self.designed(seq)
    def test_names_that_are_taken(self):
        self.ok("owner","crew",id="arch",name="Arch",duty="x",part="staff",provider="claude"); seq, = self.propose(ticket()); id = f"ticket-{seq}"
        self.ok("owner","tasks",id=id+"-design",title="Taken"); self.ok("owner","tasks",id="x",title="Taken",workflow=id+"-2"); one = self.designed(seq); self.assertEqual((id+"-3",id+"-3-design"),(one["task"],one["design"])); self.assertEqual([id+"-3-design"],self.jobs()[id+"-3"]["needs"])
    def test_the_longest_ticket_fits_both_jobs(self):
        self.ok("owner","crew",id="arch",name="Arch",duty="x",part="staff",provider="claude"); long = "ä"*1000; seq, = self.propose(ticket(title="t"*150,notice=long,today=long,checks=["c"*500]*5,unchanged=long)); self.designed(seq); self.assertEqual(2,len(self.jobs()))

if __name__=="__main__": unittest.main()
