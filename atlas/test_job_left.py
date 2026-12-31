"""JOB-15: postings that left the older app's copy, and boards that are not read whole. Every record, employer and board is made up."""
import contextlib, io, json, os, sqlite3, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import app, job_fetch, job_search_import as imp, job_store, recovery
import test_job_day as days, test_job_fetch as fetching, test_job_search as shared, test_job_search_import as older
from api_case import OWNER, ApiCase
from test_job_day import fit, id, many
from test_job_fetch import ident, only
from test_job_search import decided, one, own, rated, refusal, T1, T2, T3

def day(n): return f"2026-12-{n}T10:00:00+00:00"      # the clock of these tests stands at 28 December, 12:00
numbers = lambda rows:sorted(int(r["id"],16) for r in rows)

class Copies(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    def bring(self,*held,at=25,then=None,**records):
        """One whole copy of that day, with these postings, each at another employer and rated."""
        self.send(dict(records,postings=many(*held),ratings=[fit(n,90-n) for n in held]),as_of=day(at)); return self.finish(**then or {})
    def find(self,**q): return self.ok("owner","job-search/find",**q)
    def seen(self,**q): return numbers(self.find(**q)["rows"])
    def picks(self): return numbers(self.get("owner",days.TODAY+"&goal=50")["picks"])
    def row(self,n): return self.get("owner","job-search/postings/"+id(n))["shown"]

    def test_one_that_left_is_offered_no_more(self):
        """GONE-1, GONE-2 and GONE-4. Nothing about it is deleted."""
        self.bring(1,2,3,4); before = self.sql("SELECT * FROM job_postings ORDER BY id"); self.assertEqual([1,2,3,4],self.picks())
        self.assertEqual(dict(added=0,changed=0,already=4,only_here=2,left=2),self.bring(1,2,at=26))
        self.assertEqual(([1,2],[1,2],[1,2]),(self.seen(),self.seen(status="none"),self.picks())); d = self.find()
        self.assertEqual((4,2,2,dict(none=2),0),tuple(d[k] for k in ("held","found","left","statuses","missing")))
        self.assertEqual([3,4],self.seen(status="left")); self.assertEqual([3],self.seen(words="garden 3"),"Words look through all")
        self.assertEqual(("left",day(26),1),tuple(self.row(3)[k] for k in ("gone","absent","active"))); self.assertEqual((None,None),tuple(self.row(1)[k] for k in ("gone","absent")))
        self.assertEqual(before,self.sql("SELECT * FROM job_postings ORDER BY id"))
        self.assertEqual(dict(added=0,changed=0,already=4,only_here=2),self.bring(1,2,at=27)); self.assertEqual(day(26),self.row(3)["absent"],"The first copy that lacked it counts")
    def test_closed_is_not_left(self):
        """GONE-1."""
        p = dict(active=1,link_status=None,absent=None); say = lambda **more:job_store.gone({**p,**more})
        self.assertEqual([None,"left","closed","closed","closed","closed"],[say(),say(absent=T1),say(active=0),say(link_status="closed"),say(link_status="broken"),say(active=0,absent=T1)])
    def test_what_the_owner_decided_stays_in_place(self):
        """GONE-4. A decision, an answer, one on another copy of the same job, and a next step that is due."""
        self.bring(1,2,3,4,5,6); self.decide(1,status="applied"); self.decide(2,status="shortlisted",next_action="Call",next_action_at="2026-12-28"); self.decide(3,status="passed",reasons=["pay"]); self.decide(4,employer="hide")
        applied = lambda:self.get("owner",days.TODAY)["applications"]; was,due = applied(),"job-search/due?day=2026-12-28"
        self.assertEqual([None],[d["gone"] for d in self.get("owner",due)["due"] if d["id"]==id(2)])
        self.bring(6,at=26,then=dict(accept_missing=True)); self.assertEqual(([1,2,3,6],[4,5]),(self.seen(),self.seen(status="left"))); self.assertEqual((was,"left"),(applied(),self.row(1)["gone"]))
        self.assertEqual(["left"],[d["gone"] for d in self.get("owner",due)["due"] if d["id"]==id(2)])
        self.assertEqual((1,"applied"),(len(self.about(1)["history"]),self.about(1)["decision"]["status"])); self.decide(1,status="interview"); self.assertEqual([1],self.seen(status="interview"))
        self.decide(5,status="shortlisted"); self.assertEqual([1,2,3,5,6],self.seen(),"It can still be decided about")
    def test_a_decision_on_a_repeat_keeps_the_posting_shown_for_it(self):
        self.send(dict(postings=many(1,3)+[one(2,company="Garden 1",duplicate_of=id(1))],decisions=[decided(2)]),as_of=day(25)); self.finish()
        self.bring(3,at=26); self.assertEqual([1,2,3],self.seen())
    def test_a_later_copy_brings_it_back(self):
        """GONE-5."""
        self.bring(1,2,3); self.decide(3,status="shortlisted"); self.undo(3); self.bring(1,at=26); self.assertEqual([1],self.seen())
        self.assertEqual(dict(added=0,changed=0,already=6,only_here=0,back=2),self.bring(1,2,3,at=27)); self.assertEqual(([1,2,3],[1,2,3]),(self.seen(),self.picks())); self.assertEqual(1,len(self.about(3)["history"]))
    def test_only_a_newer_and_whole_import_marks(self):
        """GONE-2. An older copy, an import that is refused and one that never ended change no mark."""
        self.bring(1,2,3,at=26); self.bring(1,2,at=25); self.assertEqual([1,2,3],self.seen(),"An older copy")
        self.begin([{},{}],as_of=day(27)); self.assertIn("missing",self.finish(409)); self.assertEqual([1,2,3],self.seen(),"One without its parts")
        self.send(dict(postings=[one(1,title="Other",company="Garden 1")]),as_of=day(27)); self.finish(409); self.assertEqual([1,2,3],self.seen(),"One that is refused")
        self.bring(1,2,at=27); self.bring(1,2,3,at=26); self.assertEqual([1,2],self.seen(),"An older copy brings nothing back")
    def test_a_half_empty_copy(self):
        """GONE-6."""
        self.bring(*range(1,13)); said = self.bring(1,2,3,at=26); self.assertEqual((9,None),(said["missing"],said.get("left"))); d = self.find(); self.assertEqual((12,0,9),(d["found"],d["left"],d["missing"]))
        self.assertEqual(9,self.bring(1,2,3,at=26)["missing"],"Once more is no proof"); self.bring(1,at=25); self.assertEqual(9,self.find()["missing"],"An older copy says nothing about it")
        said = self.bring(1,2,3,at=26,then=dict(accept_missing=True)); self.assertEqual((9,None),(said["left"],said.get("missing"))); self.assertEqual(([1,2,3],0),(self.seen(),self.find()["missing"]))
        said = self.bring(*range(1,13),at=27); self.assertEqual(9,said["back"]); self.assertEqual(4,self.bring(*range(1,9),at=28)["left"],"Four of twelve may go")
        self.send({},as_of="2026-12-29T10:00:00+00:00"); self.assertEqual(8,self.finish()["missing"]); self.assertEqual(8,len(self.seen()))
    def test_decided_ones_do_not_hide_a_half_empty_copy(self):
        """GONE-6. The example: 40 are decided and 20 open, and the copy lacks all 20."""
        said = [decided(n,status="passed") for n in range(1,41)]
        def copy(*held,at): self.send(dict(postings=many(*held),ratings=[fit(n) for n in held],decisions=said),as_of=day(at)); return self.finish(update=True)
        copy(*range(1,61),at=25); self.assertEqual(20,copy(*range(1,41),at=26)["missing"]); self.assertEqual(20,len(self.picks()))
        self.assertEqual(8,copy(*range(1,53),at=27)["missing"],"8 of 20 are too many")
        self.assertEqual(6,copy(*range(1,55),at=28)["left"]); self.assertEqual(14,len(self.picks()))
    def test_closed_ones_leave_with_the_copy_and_are_not_counted(self):
        """GONE-4 and GONE-6. Ten were closed by a fetch, so nothing open is lost when the copy lacks them."""
        self.bring(*range(1,13)); self.sql("UPDATE job_postings SET active=0 WHERE id>?",id(2)); self.assertEqual(12,len(self.seen())); self.assertEqual(10,self.bring(1,2,at=26)["left"])
        self.assertEqual([1,2],self.seen()); self.assertEqual(("closed",day(26)),tuple(self.row(3)[k] for k in ("gone","absent"))); self.assertEqual([3],self.seen(words="garden 3"))
    def test_an_empty_copy_of_few(self):
        """GONE-6. A copy without any posting is never believed by itself, however few there were."""
        self.bring(1,2); self.send({},as_of=day(26)); self.assertEqual(2,self.finish()["missing"]); self.assertEqual([1,2],self.seen())
    def test_an_atlas_from_before(self):
        """GONE-9. It opens as it was, and the same copy once more marks what earlier ones had."""
        self.bring(1,2,3); self.sql("INSERT INTO job_postings(id,source,external_id,company,title,first_seen,last_seen,active) VALUES(?,'a','9','Garden 9','Seed Packer',?,?,1)",id(9),T1,T1)
        self.sql("DROP TABLE job_signs"); self.sql("UPDATE job_import SET counts='{\"postings\": 3}'"); os.rename(self.path,self.path+".old"); self.path += ".old"; os.environ["ATLAS_DB"] = self.path
        self.assertEqual([1,2,3,9],self.seen()); self.assertEqual([1,2,3],self.picks()); self.assertEqual((0,0),tuple(self.find()[k] for k in ("left","missing")))
        self.assertEqual(1,self.bring(1,2,3)["left"]); self.assertEqual([9],self.seen(status="left"))
    def test_backups(self):
        """GONE-9. The marks are in a backup, and a backup from before them brings Job Search back without any."""
        self.bring(1,2,3); before = Path(self.path+".before"); recovery.check(self.path,before)
        with contextlib.closing(sqlite3.connect(before)) as c,c: c.execute("DROP TABLE job_signs")
        self.bring(1,2,at=26); after,one_,old = (Path(self.path+end) for end in (".after",".one",".old"))
        recovery.check(self.path,after); recovery.one(self.path,after,"job-search",one_); recovery.one(self.path,before,"job-search",old)
        for path,seen,left in ((after,[1,2],[3]),(one_,[1,2],[3]),(old,[1,2,3],[])):
            with self.subTest(path.suffix): os.environ["ATLAS_DB"] = str(path); self.assertEqual((seen,left),(self.seen(),self.seen(status="left")))
        self.assertEqual(1,self.bring(1,2,at=26)["left"])
    def test_only_the_owner_and_only_counts(self):
        """GONE-2. No log holds which posting it was."""
        self.bring(1,2); self.bring(1,at=26); self.scoped("w","worker","read","task"); self.refused(403,"w","job-search/find",status="left")
        said = json.dumps(self.sql("SELECT payload,result FROM request_log")+self.sql("SELECT action,result FROM audit")); self.assertNotIn(id(2),said); self.assertNotIn("Garden 2",said)

class Command(older.Importing):
    def test_the_command(self):
        """GONE-6 and GONE-9. What it prints, and the two ways to compare."""
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return self.http
            def __exit__(me,*a): pass
        def say(*words,code=0):
            with patch.object(imp.httpx,"Client",Client),patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":OWNER}): return self.command(self.copy,*words,"--url","http://localhost",code=code)
        rows = lambda *held:dict(postings=[one(n) for n in held],ratings=[rated(n,rule_components='{"skills": 1}',rule_verdict="maybe") for n in held],decisions=[decided(1)] if 1 in held else [])
        def copy(*held,at): self.write(rows(*held),end=day(at))
        copy(*range(1,13),at=25); say(); copy(*range(1,12),at=26); said = say(); self.assertIn("1 of them left the older app's copy",said); self.assertNotIn("INCOMPLETE",said)
        copy(1,2,at=27); said = say(); self.assertIn("THE COPY MAY BE INCOMPLETE: it lacks 9 postings",said); self.assertIn("--accept-missing",said); self.assertNotIn("of them left",said)
        everything = lambda:[self.sql(f"SELECT * FROM job_{t} ORDER BY 1") for t in ("signs","postings","import","decisions")]
        was = everything(); self.assertIn("Everything you decided",say("--check")); self.assertEqual(was,everything())
        self.assertIn("9 of them left",say("--accept-missing")); was = everything(); say("--check"); self.assertEqual(was,everything())
        private = self.copy.parent/"mine.json"; private.write_text(json.dumps(own())); self.command(self.copy,"--compare-ratings",private); self.assertEqual(was,everything())
        copy(*range(1,13),at=28); self.assertIn("10 that had left it are back",say())
        self.assertIn("without --check",say("--check","--accept-missing",code=1))
        self.assertIn("goes with a copy and --url",self.command(self.copy,"--accept-missing",code=1))

class Fetched(fetching.Fetching):
    def seen(self,**q): return {p["id"] for p in self.ok("owner","job-search/find",**q)["rows"]}
    def brought(self,*held,at): self.a_copy(*held,end=job_fetch.moment(at)); return self.bring(update=True)
    def other(self): return self.old("0"*11+"9","other:9",source="lever",company="Demo Nursery",title="Bulb Sorter",dedupe_key="demo nursery|bulb sorter|exampleton")
    def test_what_a_fetch_saw_itself_has_not_left(self):
        """GONE-3 and GONE-5. The older app screens out what Atlas still sees listed, day after day. Then its board cannot be read any more."""
        first = ident("greenhouse",1); self.brought(self.old(),self.other(),at=self.clock-86400); self.ready(only("greenhouse"))
        for _ in range(4): self.fetch(43200); self.assertNotIn("left",self.brought(self.other(),at=self.clock+3600)); self.assertIn(first,self.seen())
        self.sites.broken = dict(greenhouse=(500,b"",{})); self.fetch(86400); self.brought(self.other(),at=self.clock); self.assertIn(first,self.seen(),"One failed day")
        self.fetch(2*86400); self.assertEqual(1,self.brought(self.other(),at=self.clock)["left"]); self.assertNotIn(first,self.seen())
        self.sites.broken = {}; self.fetch(); self.assertIn(first,self.seen()); self.assertEqual(set(),self.seen(status="left"))
    def test_the_older_apps_own_day_is_no_sight_of_atlas(self):
        """GONE-3. Only the older app saw it yesterday, although a fetch saw it once, long ago."""
        self.brought(self.old(),self.other(),at=self.clock); self.ready(only("greenhouse")); self.fetch(); self.sites.broken = dict(greenhouse=(500,b"",{})); self.clock += 5*86400
        self.brought(self.old(last_seen=job_fetch.moment(self.clock-3600)),self.other(),at=self.clock); self.clock += 86400
        self.assertEqual(1,self.brought(self.other(),at=self.clock)["left"])
    def test_what_only_atlas_found_never_leaves(self):
        """GONE-3."""
        self.ready(only("greenhouse")); self.fetch(); self.clock += 9*86400; self.assertNotIn("left",self.brought(self.other(),at=self.clock)); self.assertIn(ident("greenhouse",1),self.seen())
    def test_the_same_job_under_another_id_brings_it_back(self):
        """GONE-5. Otherwise the job a fetch has just found would be shown nowhere."""
        theirs = "0"*11+"7"; self.brought(self.old(theirs,"x:1",source="lever"),self.other(),at=self.clock-9*86400); self.assertEqual(1,self.brought(self.other(),at=self.clock-86400)["left"]); self.assertNotIn(theirs,self.seen())
        self.ready(only("greenhouse")); self.assertEqual(0,self.fetch()["added"]); self.assertIn(theirs,self.seen())
        self.assertNotIn("left",self.brought(self.other(),at=self.clock+3600))
    def test_a_fetched_job_that_a_copy_joined(self):
        """GONE-3. The fetch saw it under its own ID, a copy brings it under another, and the next copy lacks it."""
        theirs = "0"*11+"7"; self.ready(only("greenhouse")); self.fetch(); self.brought(self.old(theirs,"x:1",source="lever"),self.other(),at=self.clock+60)
        self.assertNotIn("left",self.brought(self.other(),at=self.clock+120)); self.assertIn(theirs,self.seen())

    def words(self):
        """A board that is searched by words, with two postings of which one is then gone."""
        self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]; self.ready(only("workday")); self.fetch(); self.sites.has["workday"] = [1]
    def active(self,n): return self.postings()[ident("workday",n)]["active"]
    def test_a_board_searched_by_words_has_a_limit(self):
        """GONE-7."""
        self.words()
        for _ in range(job_fetch.ABSENT-1): self.fetch(86400); self.assertEqual(1,self.active(2))
        self.fetch(3600); self.assertEqual(1,self.active(2),"Twice on one day is one day"); self.fetch(86400); self.assertEqual((1,0),(self.active(1),self.active(2)))
        self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]; self.fetch(); self.assertEqual(1,self.active(2),"Listed again")
    def theirs(self,seen,at=None):
        """The older app's daily copy still calls the posting of the board searched by words active, and saw it last then."""
        return self.brought(self.old(ident("workday",2),"sampleville:/job/2",source="workday",company="Sampleville Parks",title="Seed Packer II",dedupe_key="sampleville parks|seed packer ii|exampleton",
            url="https://sampleville.wd5.myworkdayjobs.com/External/job/2",last_seen=job_fetch.moment(seen)),self.other(),at=at or self.clock+60)
    def test_a_copys_older_date_closes_nothing_a_fetch_saw_yesterday(self):
        """GONE-7. The example, on a board searched by words and on a remote one."""
        old = self.clock-5*86400; self.theirs(old,self.clock); self.words(); self.sites.has["workday"] = [1,dict(n=2,title="Seed Packer II")]
        for _ in range(job_fetch.ABSENT+1): self.fetch(86400); self.theirs(old)
        self.sites.has["workday"] = [1]; self.fetch(86400); self.assertEqual(1,self.active(2)); self.assertEqual(job_fetch.moment(old),self.postings()[ident("workday",2)]["last_seen"],"The copy's date is kept as it was given")
        for _ in range(job_fetch.ABSENT-2): self.theirs(old); self.fetch(86400)
        self.assertEqual(1,self.active(2)); self.fetch(86400); self.assertEqual(0,self.active(2))
    def test_the_same_on_a_remote_board(self):
        far = lambda:self.brought(self.old(ident("jobicy",2),"2",source="jobicy",company="Far Nursery",title="Seed Packer II",dedupe_key="x",last_seen=T1),self.other(),at=self.clock+60)
        far(); self.sites.has["jobicy"] = [1,dict(n=2,title="Seed Packer II")]; self.ready(only("jobicy")); self.fetch(40*86400); far()
        self.sites.has["jobicy"] = [1]; self.fetch(86400); self.assertEqual(1,self.postings()[ident("jobicy",2)]["active"]); self.fetch(job_fetch.UNSEEN); self.assertEqual(0,self.postings()[ident("jobicy",2)]["active"])
    def test_what_a_fetch_closed_stays_closed(self):
        """GONE-10. The older app goes on calling it active, day after day, and saw it last before all those readings."""
        old = self.clock; self.words(); self.theirs(old)
        for _ in range(job_fetch.ABSENT): self.fetch(86400)
        self.assertEqual(0,self.active(2))
        for _ in range(3):
            said = self.theirs(old); self.assertEqual((0,0),(self.active(2),said["changed"])); self.bring(); self.fetch(86400); self.assertEqual((0,0),(self.active(2),self.by(self.fetch())["Sampleville Parks (workday)"]["closed"]))
        with contextlib.redirect_stdout(io.StringIO()),contextlib.closing(imp.Copy(self.copy)) as copy: self.assertTrue(imp.check(copy,self.http,OWNER)); self.assertEqual([],imp.differences(copy,lambda path:self.get("owner","job-search/"+path)))
        self.sql("UPDATE job_postings SET title='Other' WHERE id=?",ident("workday",2))
        with contextlib.closing(imp.Copy(self.copy)) as copy: self.assertEqual([f"postings, ID {ident('workday',2)} differs"],imp.differences(copy,lambda path:self.get("owner","job-search/"+path)),"Anything else still counts")
        self.theirs(self.clock-86400); self.assertEqual(1,self.active(2),"The older app saw it after the first of those readings"); self.fetch(86400); self.assertEqual(1,self.active(2),"And so it stays open")
    def test_closed_by_a_board_read_whole(self):
        """GONE-10. Only a sight after that reading opens it, and so does a fetch."""
        first = ident("greenhouse",1); state = lambda:self.postings()[first]["active"]; copy = lambda seen:self.brought(self.old(last_seen=job_fetch.moment(seen)),self.other(),at=self.clock+7200)
        copy(self.clock); self.ready(only("greenhouse")); self.fetch(); self.sites.has["greenhouse"] = [dict(n=9,title="Head Seed Packer")]; self.fetch(); self.assertEqual(0,state()); shut = self.clock
        copy(shut-3600); self.assertEqual(0,state()); copy(shut+3600); self.assertEqual(1,state()); self.fetch(86400); self.assertEqual(0,state())
        self.sites.has["greenhouse"] = [1]; self.fetch(); self.assertEqual(1,state()); copy(shut); self.assertEqual(1,state(),"Found again, so it is no longer held closed")
    def test_only_days_with_a_reading_count(self):
        """GONE-7. A year without a reading closes nothing, nor do failed readings, empty ones and many on one day."""
        self.words(); self.fetch(365*86400); self.assertEqual(1,self.active(2))
        for how in ((500,b"",{}),(200,json.dumps(dict(jobPostings=[],total=0)).encode(),{})):
            self.sites.broken = dict(workday=how)
            for _ in range(job_fetch.ABSENT+2): self.fetch(86400)
            self.assertEqual(1,self.active(2))
        self.sites.broken = {}
        for _ in range(5): self.fetch(3600)
        self.assertEqual(1,self.active(2)); self.assertLess(len(self.stored()["days"]["workday https://sampleville.wd5.myworkdayjobs.com/External/"]),5)
    def test_a_posting_the_fetch_never_found_is_not_judged_by_it(self):
        """GONE-7. It is the older app's, and the copy says when it is gone."""
        self.words(); self.sql("INSERT INTO job_postings(id,source,external_id,company,title,url,first_seen,last_seen,active) VALUES(?,'workday','sampleville:/job/9','Sampleville Parks','Seed Packer IX','https://sampleville.wd5.myworkdayjobs.com/External/job/9',?,?,1)",id(9),T1,T1)
        for _ in range(job_fetch.ABSENT+1): self.fetch(86400)
        self.assertEqual((0,1),(self.active(2),self.postings()[id(9)]["active"]))
    def test_a_board_read_whole_again_starts_afresh(self):
        self.words(); self.fetch(86400); self.assertEqual(1,len(self.stored()["days"])); whole = only("workday"); whole["companies"][0]["search"] = []
        self.ready(whole); self.fetch(86400); self.assertEqual((0,{}),(self.active(2),self.stored()["days"]))
    def test_one_failed_write_does_not_end_the_run(self):
        """GONE-8. The notes of the first source are stored with the second, and those of the last one at the end."""
        self.ready(only("greenhouse","lever","jobicy")); real = job_fetch.keep
        for failing in ((2,),(4,)):      # 1 is before the first source, then one for each source
            calls = []
            def keep(c,data):
                calls.append(1)
                if len(calls)-1 in failing: raise sqlite3.OperationalError("database is locked")
                real(c,data)
            for t in ("postings","ratings","fetched","signs","fetch"): self.sql("DELETE FROM job_"+t)
            with self.subTest(failing),patch.object(job_fetch,"keep",keep),contextlib.redirect_stderr(io.StringIO()): last = self.fetch(job_fetch.DAY)
            self.assertEqual([True]*3,[r["ok"] for r in last["sources"]]); self.assertEqual({ident(s,1) for s in ("greenhouse","lever","jobicy")},set(self.postings()))
            self.assertEqual((3,["jobicy"]),(len(self.stored()["read"]),list(self.stored()["boards"])))
    def test_a_clock_that_was_wrong(self):
        """GONE-8."""
        now = self.clock; data = dict(times=[now-200000,now-5000,now+30,now+61,now+9e7]); self.assertEqual([now-5000,now+30],job_fetch.times(data)); self.assertEqual(now+30+job_fetch.PAUSE,job_fetch.wait(data))
        self.ready(only("greenhouse")); self.clock += 400*86400; self.fetch(); before = len(self.sites.asked); self.clock = now
        job_fetch.tick(); self.ended(); self.assertGreater(len(self.sites.asked),before)

# Only the tests above. Those of the classes they build on run in their own files.
for mine in (Fetched,Command):
    for name in [n for n in dir(mine) if n.startswith("test_") and n not in vars(mine)]: setattr(mine,name,None)
del mine,name      # or the last class would run twice
if __name__=="__main__": unittest.main()
