"""Usage is logged by task, typed entries stay apart from simulated attempts, and unknown stays unknown."""
from datetime import datetime, timezone
import os, sys, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase

class Usage(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("phone","read","task")
        self.ok("owner","tasks",id="t",title="synthetic")
    def now(self,back=0): return datetime.fromtimestamp(self.clock-back,timezone.utc).isoformat()
    def log(self,**over):
        return self.ok("owner","usage",**{**dict(task_id="t",provider="claude",observed_at=self.now()),**over})
    def view(self): return self.get("owner","overview")["usage_log"]

    def test_a_missing_figure_makes_the_total_unknown(self):
        self.log(fresh_tokens=10,output_tokens=0,outcome="failed")
        self.log(fresh_tokens=5,outcome="passed")
        [g] = self.view()["typed"]
        self.assertEqual((g["attempts"],g["passed"],g["failed"],g["fresh_tokens"],g["output_tokens"],g["cached_tokens"],g["accepted"]),
                         (2,1,1,15,None,None,False))

    def test_typed_entries_never_join_the_simulated_ledger(self):
        self.log(fresh_tokens=1000)
        self.ok("owner","tasks/t/attempt",revision=1,provider="claude",outcome="passed",evidence="x",command="c",fresh_tokens=7)
        self.ok("owner","tasks/t/accept",revision=2)
        v = self.view()
        self.assertEqual([g["fresh_tokens"] for g in v["typed"]],[1000])
        self.assertEqual([(g["fresh_tokens"],g["accepted"]) for g in v["ledger"]],[(7,True)])
        attempts = self.get("owner","overview")["attempts"]
        self.assertEqual([a["recorded_at"] for a in attempts],[self.clock])

    def test_a_failed_run_a_retry_and_a_handoff_count_one_feature(self):
        for rev,provider,outcome in ((1,"codex","failed"),(2,"claude","passed")):
            self.ok("owner","tasks/t/attempt",revision=rev,provider=provider,outcome=outcome,evidence="x",command="c")
        self.ok("owner","tasks/t/accept",revision=3)
        data = self.get("owner","overview")
        self.assertEqual((data["accepted"],len(data["attempts"])),(1,2))
        self.assertEqual(sorted((g["provider"],g["passed"],g["failed"]) for g in data["usage_log"]["ledger"]),[("claude",1,0),("codex",0,1)])

    def test_an_unknown_task_has_unknown_acceptance(self):
        self.log(task_id="outside-atlas")
        self.assertIsNone(self.view()["typed"][0]["accepted"])

    def test_owner_only_replay_safe_and_removable(self):
        body = dict(task_id="t",provider="codex",observed_at=self.now())
        self.refused(403,"phone","usage",**body)
        a = self.post("owner","usage",rid="one",**body).json()
        self.assertEqual(self.post("owner","usage",rid="one",**body).json(),a)
        self.assertEqual(self.view()["total_entries"],1)
        self.refused(403,"phone",f"usage/{a['id']}/remove")
        self.ok("owner",f"usage/{a['id']}/remove")
        self.assertEqual((self.view()["total_entries"],self.sql("SELECT count(*) FROM usage_log")),(0,[(1,)]))
        self.refused(404,"owner",f"usage/{a['id']}/remove")

    def test_bad_entries_are_refused(self):
        for over in (dict(observed_at=self.now(-3600)),dict(fresh_tokens=-1),dict(fresh_tokens=10**30),dict(provider="other"),dict(task_id="a b"),dict(prompt="no free text")):
            self.refused(422,"owner","usage",**{**dict(task_id="t",provider="claude",observed_at=self.now()),**over})

class Lines(ApiCase):
    """LOC-01: the count the reader sends from main."""
    COUNT = dict(revision="a"*12,at=4_000_000_000,read=1,trend=[[0,0],[1,7]],days=[["2026-12-31",7]],rows=[["Claude Opus 5.6",7,0,7]])
    def setUp(self):
        super().setUp()
        import usage
        usage.followed = None; self.addCleanup(setattr,usage,"followed",None)
        self.live = patch.dict(os.environ,{"ATLAS_LIVE_STATUS":"on"}); self.live.start(); self.addCleanup(self.live.stop)
        self.scoped("reader","report"); self.scoped("maker","task")
        self.clock = 4_000_000_100
    def send(self,who="reader",code=200,**change):
        """As the reader posts it: the numbers alone, with no request number. A later count simply replaces it."""
        r = self.http.post("/v1/usage/code",headers={"Authorization":"Bearer "+self.tokens[who]},json=dict(self.COUNT,**change))
        self.assertEqual(r.status_code,code,r.text)
    def code(self): return self.get("owner","overview")["usage_log"]["code"]
    def test_the_newer_count_is_shown(self):
        built = self.code()
        self.send()
        shown = self.code()
        self.assertEqual((shown["revision"],shown["trend"],shown["checked"]),("a"*12,[[0,0],[1,7]],4_000_000_100))
        self.assertEqual(shown["built"],None if built.get("recorded") else built["revision"])
        # A count of an older main than this copy was built from does not replace it.
        self.send(at=1)
        self.assertEqual(self.code(),built)
    def test_the_models_and_merges_fit_the_trend(self):
        good = dict(models=["Claude Opus 5.6"],held=[[],[7]],merges=[[0,"",0],[3,"A change",1]])
        self.send(**good)
        self.assertEqual(self.code()["merges"][1],[3,"A change",1])
        for change in (dict(merges=None),dict(held=[[7]]),dict(held=[[],[7,1]]),dict(merges=[[0,"x"*101,1],[0,"",0]])):
            self.send(code=422,**dict(good,**change))

    def test_the_work_by_model_arrives_only_in_its_shape(self):
        good = dict(week=[["2026-12-28",2,[["Claude Opus 5.6",2,10,8,3,1]]]],month=[])
        self.send(work=good)
        self.assertEqual(self.code()["work"],good)
        for bad in (dict(week=[]),dict(week=[["soon",1,[]]],month=[]),dict(week=[["2026-12-28",1,[["<b>",1,1,1,1,1]]]],month=[]),
                    dict(good,month=[["2026-12-01",1,[["A",1,1,1,1]]]]),dict(good,extra=[])):
            self.send(code=422,work=bad)

    @unittest.skipUnless((Path(__file__).resolve().parent.parent/"tools"/"loc.py").is_file(),"needs the counter, which the image leaves out")
    def test_what_the_counter_makes_is_taken_and_a_newer_build_wins(self):
        import usage
        sys.path.append(str(Path(__file__).resolve().parent.parent/"tools"))
        import loc
        made = loc.report([("#3","Claude Opus 5.6","a"*40,[("tool.py","@@ -0,0 +1,2 @@\n+one\n+two")],1_798_000_000)])
        self.send(**dict(made,read=1))
        with patch.object(usage,"built_snapshot",return_value=None): self.assertEqual(self.code()["rows"],[["Claude Opus 5.6",2,0,2]])
        built = dict(made,revision="b"*12,read=2)
        with patch.object(usage,"built_snapshot",return_value=built):
            self.assertEqual((self.code()["revision"],self.code()["built"]),(made["revision"],"b"*12))
        with patch.object(usage,"built_snapshot",return_value=dict(built,at=made["at"]+1)): self.assertEqual(self.code()["revision"],"b"*12)
    def test_the_areas_arrive_only_when_they_fit_the_trend(self):
        self.send(areas=["Tests","Atlas core"],split=[[0,0],[3,4]])
        self.assertEqual((self.code()["areas"],self.code()["split"]),(["Tests","Atlas core"],[[0,0],[3,4]]))
        for bad in (dict(areas=["Tests"]),dict(split=[[0],[1]]),dict(areas=["Tests"],split=[[1]]),dict(areas=["Tests"],split=[[1,2],[1,2]]),
                    dict(areas=["<b>"],split=[[0],[1]]),dict(areas=["Tests"],split=[[0],["7"]]),dict(areas=["Tests"]*21,split=[[0]*21]*2)):
            self.send(code=422,**bad)
    def test_only_a_reader_with_live_readings_on_and_only_numbers(self):
        self.send("maker",403)
        for bad in (dict(revision="main"),dict(trend=[]),dict(trend=[[0,"7"]]),dict(trend=[[0,1]]*201),dict(rows=[["<b>",1,1,1]]),dict(at=5_000_000_000),dict(extra=1),dict(days=[["9999-99-99",1]])):
            self.send(code=422,**bad)
        with patch.dict(os.environ,{"ATLAS_LIVE_STATUS":""}): self.send(code=403)
        self.assertNotIn("checked",self.code())

class Backup(ApiCase):
    def report(self,**backup):
        self.clock += 1
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        self.ok("owner","status/report",reading=dict(id="pc",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,
            max_age_minutes=5,payload=dict(condition="up",backup=backup)))
        return [a["text"] for a in self.get("owner","status")["alerts"] if a["key"]=="backup"]
    def old(self,hours): return datetime.fromtimestamp(self.clock-hours*3600,timezone.utc).isoformat()

    def test_older_than_48_hours_is_flagged_whatever_the_reporter_asks(self):
        self.assertEqual(self.report(result="success",completed_at=self.old(47),target_hours=1000,restore_verified=True),[])
        self.assertEqual(self.report(result="success",completed_at=self.old(60),target_hours=1000,restore_verified=True),["pc: backup is 60 hours old"])

    def test_a_failed_run_still_shows_how_old_the_good_copy_is(self):
        self.assertEqual(self.report(result="error",completed_at=self.old(10)),["pc: the last backup failed"])
        self.assertEqual(self.report(result="error",completed_at=self.old(72)),["pc: the last backup failed and the newest good copy is 72 hours old"])

if __name__=="__main__": unittest.main()
