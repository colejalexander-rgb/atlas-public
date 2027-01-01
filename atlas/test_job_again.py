"""JOB-17: a job that closed and is listed again under a new ID. Every record, employer and board is made up."""
import json, unittest
import app, core, job_fetch, job_list, job_store
import test_job_day as days, test_job_fetch as fetching, test_job_search as shared
from api_case import ApiCase
from test_job_day import fit, id, many
from test_job_fetch import ident, only
from test_job_search import decided, one, refusal

at = lambda d,month=12:f"2026-{month:02d}-{d:02d}T10:00:00+00:00"      # the clock of these tests stands at 28 December, 12:00
old = lambda n,**more:many(n,**{**dict(active=0,first_seen=at(3,11),last_seen=at(1)),**more})
new = lambda n,of,**more:many(n,**{**dict(duplicate_of=id(of),first_seen=at(20),last_seen=at(27)),**more})
class Again(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def hold(self,*postings,**records): self.send(dict(records,postings=[p for some in postings for p in some])); self.finish()
    def day(self): return self.get("owner",days.TODAY+"&size=50")
    def picks(self): return [int(p["id"],16) for p in self.day()["picks"]]
    def row(self,n): return self.get("owner","job-search/postings/"+id(n))["shown"]
    def test_which_one_is_offered(self):
        """AGAIN-1 and 3. 1 closed and is listed as 2 and 3. 4 closed for good. 5 is open, and so is its repeat. 7 closed, but its repeat was open all along."""
        self.hold(old(1),new(2,1,first_seen=at(22)),new(3,1),old(4),many(5),new(6,5),old(7,last_seen=at(25)),new(8,7,first_seen=at(2)),ratings=[fit(n,90-n) for n in range(1,9)])
        self.assertEqual([3,5,8],self.picks(),"3 was found before 2"); self.assertEqual([at(3,11),None,None,None],[self.row(n)["again"] for n in (3,2,5,8)])
        self.assertEqual([id(3),id(3),None,None,id(8)],[self.row(1)["open_at"],self.row(1)["open_at"],self.row(3)["open_at"],self.row(4)["open_at"],self.row(7)["open_at"]]); self.assertEqual(at(3,11),self.day()["picks"][0]["again"])
    def test_a_rated_one_goes_first(self):
        """AGAIN-1. One that the older app left without a rating cannot be offered."""
        self.hold(old(1),new(2,1),new(3,1,first_seen=at(22)),ratings=[fit(1),fit(3)]); self.assertEqual([3],self.picks())
    def test_closed_again(self):
        self.hold(old(1),new(2,1,active=0),new(3,1,first_seen=at(26),link_status="broken"),ratings=[fit(n) for n in (1,2,3)]); self.assertEqual([],self.picks()); self.assertIsNone(self.row(1)["open_at"])
    def test_what_was_decided_holds(self):
        """AGAIN-2."""
        self.hold(*(old(n) for n in range(1,6)),*(new(n+10,n,) for n in range(1,4)),[one(14,company="Garden 4",duplicate_of=id(4),first_seen=at(20),last_seen=at(27))],new(15,5),ratings=[fit(n) for n in range(11,16)],decisions=[decided(1),decided(2,status="shortlisted")],passes=[refusal(1,job_id=id(3))])
        self.decide(4,employer="hide"); self.assertEqual([15],self.picks()); self.assertEqual("passed",self.row(13)["status"])
        self.decide(15,status="passed",reasons=["pay"]); self.assertEqual([],self.picks()); self.undo(15); self.assertEqual([15],self.picks())
    def test_the_application_leads_to_the_new_one(self):
        """AGAIN-6, also after it closed. One sent to the first posting stays with that."""
        self.hold(old(1),new(2,1,description="New text."),old(3),new(4,3),ratings=[fit(2),fit(4)],decisions=[decided(3)])
        self.decide(2,status="applied",next_action="Call",next_action_at="2026-12-29"); look = lambda:{int(a["id"],16) for a in self.day()["applications"]}
        self.assertEqual({2,3},look()); self.assertIn(id(2),[s["id"] for s in self.day()["steps"]]); self.sql("UPDATE job_postings SET active=0 WHERE id=?",id(2)); self.assertEqual({2,3},look())
        self.assertIn(["applied",1],[[a["status"],len(a["events"])] for a in self.day()["applications"] if a["id"]==id(2)]); d = self.get("owner","job-search/results?day=2026-12-28&since=2026-12-28T06:00:00%2B00:00"+4*"&week=2026-12-01T06:00:00%2B00:00"); self.assertEqual(2,d["sent"])
    def test_applied_to_what_was_saved_before(self):
        """AGAIN-6. Saved on 1, which closed, and applied to 2. And 8 was open all along when 7 closed."""
        self.hold(old(1),new(2,1),old(7,last_seen=at(25)),new(8,7,first_seen=at(2)),ratings=[fit(2),fit(8)],decisions=[decided(1,status="shortlisted",applied_at=None,next_action="Call",next_action_at="2026-12-29")])
        self.assertIn(id(2),[s["id"] for s in self.day()["steps"]]); self.decide(1,status="applied"); self.decide(8,status="applied"); self.assertEqual({id(2),id(8)},{a["id"] for a in self.day()["applications"]})
    def test_the_next_copy_brings_the_same_job(self):
        """AGAIN-1 to 3, with a posting that repeats no other: from another site, or under the ID a fetch had found."""
        key = dict(dedupe_key="garden 1|seed packer|exampleton"); again = lambda n,**more:[dict(one(n,company="Garden 1"),**{**key,**dict(first_seen=at(20),last_seen=at(27)),**more})]
        first = old(1,**key); self.hold(first,again(3,duplicate_of=id(1)),again(7,first_seen=at(26)),ratings=[fit(n) for n in (1,3,7)]); self.assertEqual([7],self.picks(),"Never twice"); self.assertEqual(at(3,11),self.row(7)["again"])
        self.decide(3,status="applied"); self.assertEqual([],self.picks()); self.assertEqual(("applied",1),(self.row(7)["status"],len(self.day()["applications"])))
    def test_a_no_holds_for_every_posting(self):
        """AGAIN-2. 1 and 3 both repeat no other and both closed, 3 was refused, and 4 is stored under 1."""
        key = dict(dedupe_key="garden 1|seed packer|exampleton"); self.hold(old(1,**key),[dict(one(3,company="Garden 1"),active=0,first_seen=at(5),last_seen=at(9),**key)],new(4,1,**key),ratings=[fit(n) for n in (1,3,4)],passes=[refusal(1,job_id=id(3))]); self.assertEqual([],self.picks()); self.assertEqual("passed",self.row(4)["status"])
    def test_a_new_yes_after_an_old_no(self):
        """AGAIN-6. The last decision counts, and the application is not lost."""
        self.hold(old(1),new(2,1),decisions=[decided(1,status="passed",applied_at=None,updated_at=at(5)),decided(2,updated_at=at(28),applied_at=at(28))]); self.assertEqual([id(2)],[a["id"] for a in self.day()["applications"]])
    def test_no_application_is_lost(self):
        """AGAIN-6. Every one that was sent keeps its line, whatever is decided about the same job later, and one still going keeps its next step."""
        key = dict(dedupe_key="garden 1|seed packer|exampleton"); at_1 = lambda n,**more:[dict(one(n,company="Garden 1"),**{**key,**more})]
        self.hold(at_1(1,active=0,first_seen=at(3,5),last_seen=at(1,6)),at_1(3,first_seen=at(3,11),last_seen=at(27)),many(5,6,**dict(dedupe_key="garden 5|seed packer|exampleton")),decisions=[decided(1,status="rejected",applied_at=at(4,5),updated_at=at(20,5)),decided(3,status="passed",applied_at=None,updated_at=at(5)),
            decided(5,status="interview",applied_at=at(4),updated_at=at(5),next_action="Call",next_action_at="2026-12-29"),decided(6,status="passed",applied_at=None,updated_at=at(9))])
        self.assertEqual({id(1),id(5)},{a["id"] for a in self.day()["applications"]}); self.assertEqual([id(5)],[s["id"] for s in self.day()["steps"]])
        self.decide(3,status="applied"); self.assertEqual({id(1),id(3),id(5)},{a["id"] for a in self.day()["applications"]}); self.decide(6,note="Too far"); self.assertIn(id(5),{a["id"] for a in self.day()["applications"]})
    def test_a_posting_that_left_the_copy_hides_no_open_repeat(self):
        """AGAIN-1. 7 repeats nothing and left the older app's copy."""
        key = dict(dedupe_key="garden 1|seed packer|exampleton"); self.hold(old(1,**key),new(3,1,**key),[dict(one(7,company="Garden 1"),**key,)],ratings=[fit(3)]); self.sql("INSERT INTO job_signs(id,absent) VALUES(?,?)",id(7),at(28)); self.assertEqual([3],self.picks())
    def test_without_an_employer_nothing_is_joined(self):
        """AGAIN-1."""
        self.hold([dict(one(n,company=""),dedupe_key="|seed packer|exampleton") for n in (1,2,3)],ratings=[fit(n) for n in (1,2,3)]); self.decide(1,status="passed",reasons=[]); self.assertEqual([2,3],self.picks())
    def test_two_open_ones_count_once(self):
        """AGAIN-1."""
        self.hold(many(3,7,dedupe_key="garden 3|seed packer|exampleton"),ratings=[fit(3),fit(7)]); self.assertEqual((1,[3]),(self.day()["waiting"],self.picks()))
    def test_the_decision_an_open_one_takes(self):
        """AGAIN-2. Refused once, then applied to under another posting: the third says applied, and a stage set there goes to that one."""
        key = dict(dedupe_key="garden 1|seed packer|exampleton"); self.hold(old(1,**key),[dict(one(3,company="Garden 1"),active=0,first_seen=at(3),last_seen=at(9),**key)],new(4,1,**key),decisions=[decided(1,status="passed",applied_at=None,updated_at=at(20)),decided(3,applied_at=at(5),updated_at=at(5))])
        self.assertEqual(("applied",id(3)),(self.row(4)["status"],self.row(4)["decided_on"])); self.decide(4,status="interview"); self.assertEqual([(id(3),"interview")],[(a["id"],a["status"]) for a in self.day()["applications"]])
    def test_a_line_opens_its_own_decision(self):
        """AGAIN-6. 1 has an interview and 3, listed when the owner applied, its own no. 5 was saved and 6 applied to."""
        k = lambda n:dict(dedupe_key=f"garden {n}|seed packer|exampleton"); step = dict(next_action="Call",next_action_at="2026-12-29")
        self.hold(old(1,**k(1)),[dict(one(3,company="Garden 1"),first_seen=at(3),last_seen=at(27),**k(1))],old(5,**k(5)),[dict(one(6,company="Garden 5"),first_seen=at(3),last_seen=at(27),**k(5))],
            decisions=[decided(1,status="interview",applied_at=at(5),**step),decided(3,status="passed",applied_at=None),decided(5,status="shortlisted",applied_at=None,**step),decided(6,applied_at=at(6))])
        d = self.day(); self.assertEqual({(id(1),"interview"),(id(6),"applied")},{(a["id"],a["status"]) for a in d["applications"]}); self.assertEqual([id(1),id(5)],sorted(s["id"] for s in d["steps"] if s["next_action"]=="Call")); self.assertEqual([id(1),id(5)],sorted(s["id"] for s in self.get("owner","job-search/due?day=2026-12-28")["due"]))
    def test_due_leads_there_too(self):
        """AGAIN-6, for the card on Today."""
        self.hold(old(1),new(2,1),decisions=[decided(1,status="shortlisted",applied_at=None,next_action="Call",next_action_at="2026-12-29")]); self.assertEqual([(id(2),None)],[(d["id"],d["gone"]) for d in self.get("owner","job-search/due?day=2026-12-28")["due"]])
    def test_one_posting_reads_as_in_the_list(self):
        """AGAIN-1 to 3. A single posting is read with the others of its job only, and says the same."""
        k = lambda n:dict(dedupe_key=f"garden {n}|seed packer|exampleton"); self.hold(old(1,**k(1)),new(2,1,**k(1)),[dict(one(3,company="Garden 1"),active=0,first_seen=at(3),last_seen=at(9),**k(1))],many(4,dedupe_key="|x|y"),many(5,dedupe_key="|x|y"),new(6,2,**k(1)),new(7,4),old(8),new(9,8),ratings=[fit(n) for n in range(1,10)],decisions=[decided(3),decided(4)])
        with core.store(False) as c: every = job_list.shown(c); self.assertEqual(every,[job_list.listed(c,p["id"]) for p in every])
        self.assertEqual(9,len(every))
    def test_private(self):
        """AGAIN-8."""
        self.scoped("helper","read","task"); self.get("helper",days.TODAY,403); self.get("helper","job-search/postings/"+id(1),403)

class Fetched(fetching.Fetching):
    def rows(self): return {n:p for n in range(1,9) if (p:=self.postings().get(ident("greenhouse",n)))}
    def test_listed_again(self):
        """AGAIN-4 and 5. One board. Job 1 closes and comes back as 3, and then as 4 too."""
        other = dict(n=2,title="Seed Packer II"); self.ready(only("greenhouse")); has = lambda *found:self.sites.has.update(greenhouse=[other,*found])
        has(1); self.fetch(); has(); self.fetch(30*86400); self.assertEqual(0,self.rows()[1]["active"])
        has(3); self.assertEqual(1,self.fetch()["added"]); r = self.rows(); self.assertEqual((ident("greenhouse",1),1,0),(r[3]["duplicate_of"],r[3]["active"],r[1]["active"]))
        shown = self.get("owner","job-search/postings/"+ident("greenhouse",3))["shown"]; self.assertEqual(r[1]["first_seen"],shown["again"]); self.assertIsNotNone(self.sql("SELECT closed FROM job_signs WHERE id=?",ident("greenhouse",1))[0][0],"A copy cannot open it")
        has(3,4); self.assertEqual(0,self.fetch()["added"]); self.assertNotIn(4,self.rows()); has(4); self.assertEqual([0,1,0],[self.fetch()["added"] for _ in range(3)],"3 closes in the first of these, so 4 is new in the next"); self.assertEqual([1,0,0,1],[self.rows()[n]["active"] for n in (2,1,3,4)])
        has(1); self.fetch(); self.assertEqual(1,self.rows()[1]["active"],"Back under its own ID")
    def test_a_link_found_closed_hides_nothing(self):
        """AGAIN-4."""
        self.ready(only("greenhouse")); self.sites.has["greenhouse"] = [1]; self.fetch(); self.sql("UPDATE job_postings SET link_status='closed'"); self.sites.has["greenhouse"] = [1,3]; self.fetch()
        self.assertIn(3,self.rows()); self.assertEqual("closed",self.rows()[1]["link_status"]); n = len(self.rows()); self.fetch(); self.assertEqual(n,len(self.rows()))
    def test_open_under_another_posting(self):
        """AGAIN-4. One posting has a closed link and another that repeats none is open: a third is not stored."""
        self.ready(only("greenhouse")); self.sites.has["greenhouse"] = [1]; self.fetch(); a = ident("greenhouse",1)
        names = ",".join(k for k in job_store.FIELDS["postings"] if k not in ("id","external_id")); self.sql(f"INSERT INTO job_postings(id,external_id,{names}) SELECT 'aaaaaaaaaaaa','x:9',{names} FROM job_postings WHERE id=?",a); self.sql("UPDATE job_postings SET link_status='closed' WHERE id=?",a)
        self.sites.has["greenhouse"] = [1,4]; self.assertEqual(0,self.fetch()["added"]); self.assertNotIn(4,self.rows())
    def test_the_full_text_is_asked_for_once(self):
        """AGAIN-4. A site whose list has no texts."""
        other = dict(n=2,title="Seed Packer II"); self.ready(only("smartrecruiters")); self.sites.has["smartrecruiters"] = [1,other]; self.fetch(); self.sites.has["smartrecruiters"] = [other]; self.fetch(); self.sites.has["smartrecruiters"] = [other,3]; self.fetch()
        self.sites.has["smartrecruiters"] = [other,3,4]; before = len(self.sites.asked); self.fetch(); self.assertFalse([u for u in self.sites.asked[before:] if u.path.endswith("/S4")]); self.assertNotIn(ident("smartrecruiters",4),self.postings())
    def test_added_by_link(self):
        """AGAIN-7."""
        self.ready(only("greenhouse")); self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch(); p = self.rows()[1]
        give = lambda link:self.ok("owner","job-search/add",job=json.dumps(dict(title=p["title"],company=p["company"],location=p["location"],url=link,mode="",pay="",text=""))); self.assertEqual(dict(added=0,id=p["id"]),give("https://fern.example.invalid/1"))
        self.sites.has["greenhouse"] = [dict(n=2,title="Seed Packer II")]; self.fetch(); made = give("https://fern.example.invalid/1"); self.assertEqual(1,made["added"]); shown = self.get("owner","job-search/postings/"+made["id"])["shown"]; self.assertEqual((p["id"],p["first_seen"]),(shown["duplicate_of"],shown["again"]))
        self.assertEqual(dict(added=0,id=made["id"]),give(p["url"]),"The old link leads to where it is listed now")
    def test_added_after_a_no(self):
        """AGAIN-2 and 7. The no stays with the closed one, and the added job is saved."""
        self.ready(only("greenhouse")); self.sites.has["greenhouse"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch(); p = self.rows()[1]; self.sql("INSERT INTO job_decisions(id,status,updated_at) VALUES(?,'passed',?)",p["id"],at(28)); self.sites.has["greenhouse"] = [dict(n=2,title="Seed Packer II")]; self.fetch()
        made = self.ok("owner","job-search/add",job=json.dumps(dict(title=p["title"],company=p["company"],location=p["location"],url="https://fern.example.invalid/1",mode="",pay="",text=""))); shown = self.get("owner","job-search/postings/"+made["id"])["shown"]; self.assertEqual((None,"shortlisted"),(shown["duplicate_of"],shown["status"]))

# The tests of the base class run in their own file.
for name in [n for n in dir(fetching.Fetching) if n.startswith("test_")]: setattr(Fetched,name,None)
if __name__=="__main__": unittest.main()
