"""UPDATE-01, Atlas's side: who may ask for an update, when one may start by itself, and what a trial finds. Nothing is updated here."""
import json, re, shutil, sqlite3, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import alerts, app, auctions, bank, follow, job_fetch, recovery, trial
A,B = "a"*40,"b"*40

class Updates(ApiCase):
    def setUp(self):
        super().setUp()
        for name,value in (("_started",self.clock-3600),("_page",None),("_sent",None)):
            p = patch.object(follow,name,value); p.start(); self.addCleanup(p.stop)
        self.scoped("updater-1","report")
    def tell(self,who="updater-1",code=200,**more):
        body = dict(observed_at=alerts.iso(self.clock),installed=A,newest=B,behind=1,news=["Tidy the page"],checks="passed",holds=[],step="idle",trouble=None,last=None,answered=None)
        r = self.http.post("/v1/updates/report",headers={"Authorization":"Bearer "+self.tokens[who]},json={**body,**more})
        self.assertEqual(code,r.status_code,r.text); return r.json()
    def page(self,path="overview",**more): return self.http.get("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens["owner"],"sec-fetch-site":"same-origin",**more})
    def on(self): self.ok("owner","updates/auto",revision=self.get("owner","updates")["revision"],auto=True)
    def may(self): return self.tell()["may"]
    def waits(self): return self.get("owner","updates")["waits"]

    def test_it_is_off_until_the_owner_turns_it_on(self):
        self.assertFalse(self.may()); self.on(); self.assertTrue(self.may())
        self.scoped("phone","read","task")
        for path,body in (("updates/auto",dict(revision=2,auto=True)),("updates/pull",{}),("updates/cancel",{})):
            for who in ("phone","updater-1"): self.refused(403,who,path,**body)
        self.get("phone","updates",403)
    def test_only_the_updaters_own_sign_in_may_report(self):
        self.scoped("dns-reader","report"); self.scoped("phone","read")
        self.tell("dns-reader",403); self.tell("phone",403); self.assertIsNone(self.get("owner","updates")["report"])
        self.tell(code=422,installed="main"); self.tell(code=422,step="rm"); self.tell(code=422,observed_at=alerts.iso(self.clock+600))
    def test_a_page_in_use_holds_it_back_for_five_minutes(self):
        self.on(); self.page(); self.assertFalse(self.may()); self.assertEqual(["page"],self.waits())
        self.clock += follow.QUIET-1; self.assertFalse(self.may())
        self.clock += 1; self.assertTrue(self.may())
        self.get("owner","overview"); self.assertTrue(self.may(),"a program is no page")
        self.page("health",**{"sec-fetch-site":"cross-site"}); self.assertTrue(self.may(),"another website is no page of Atlas")
        self.page(Authorization="Bearer wrong"); self.assertTrue(self.may(),"a page that is not signed in is not in use")
    def test_a_page_that_only_watches_does_not_hold_an_update(self):
        self.on(); self.page(**{"x-atlas-watching":"1"}); self.assertTrue(self.may())
        self.page(); self.assertEqual(["page"],self.waits())
    def test_only_a_request_that_signed_in_counts(self):
        """HARD-13. A route that answers without a sign-in is no sign of a page, whatever it was sent with."""
        self.on(); own = {"sec-fetch-site":"same-origin"}
        for path in follow.OPEN:
            (self.http.post if path.endswith("start") else self.http.get)(path,headers=own); self.assertTrue(self.may(),path)
        answered,tried = [],0
        for name,ways in app.app.openapi()["paths"].items():
            if not name.startswith("/v1/"): continue
            path = re.sub(r"\{[^}]*\}","1",name)
            for method in ways:
                tried += 1
                if self.http.request(method.upper(),path,headers=own,**({"json":{}} if method=="post" else {})).status_code<300: answered.append(path)
        self.assertGreater(tried,250)
        self.assertFalse(set(answered)-set(follow.OPEN),"a route answers without a sign-in and is not listed in follow.OPEN")
    def test_a_redirect_is_not_a_page(self):
        """HARD-13."""
        self.on(); self.http.get("/v1/overview/",headers={"sec-fetch-site":"same-origin"},follow_redirects=False); self.assertTrue(self.may())
    def test_after_a_start_an_open_page_gets_time_to_be_heard(self):
        self.on()
        with patch.object(follow,"_started",self.clock): self.assertFalse(self.may()); self.assertEqual(["started"],self.waits())
    def test_what_runs_holds_back_both_ways(self):
        self.on(); self.tell(); self.ok("owner","updates/pull")
        def held(word):
            said = self.tell(); self.assertEqual((False,False),(said["free"],said["may"]),word); self.assertIn(word,self.waits())
        self.sql("INSERT INTO worker_leases VALUES('l','t','w','job-followup',1,?,'active',1,1)",self.clock+60); held("agent"); self.sql("DELETE FROM worker_leases")
        self.sql("INSERT INTO chat_messages(id,chat,role,text,provider,model,state,at) VALUES('m','c','assistant','','p','m','writing',1)"); held("chat"); self.sql("DELETE FROM chat_messages")
        with patch.object(bank,"_running",bank._ends): held("bank")
        with patch.object(job_fetch,"_running",True): held("jobs")
        with patch.object(auctions,"_running",True): held("auctions")
        follow.heard("/v1/ledger/import",False,("/v1/ledger/import",)); held("import"); self.clock += follow.SENDING
        self.assertTrue(self.tell()["free"])
    def test_a_game_and_stop_hold_back_only_what_nobody_asked_for(self):
        self.on(); self.ok("owner","modes",revision=1,mode="gaming")
        said = self.tell(); self.assertEqual((True,False),(said["free"],said["may"])); self.ok("owner","modes",revision=2,mode="normal"); self.assertTrue(self.may())
        self.sql("UPDATE controls SET stopped=1"); said = self.tell(); self.assertEqual((True,False),(said["free"],said["may"]))
    def test_a_press_counts_once_and_lapses(self):
        self.refused(409,"owner","updates/pull"); self.tell()      # nobody is there to hear it
        self.ok("owner","updates/pull"); asked = self.tell()["pull"]; self.assertEqual(dict(commit=None,accept=[],asked=self.clock),asked)
        self.tell(answered=1.5); self.assertTrue(self.tell()["pull"],"another press was answered")
        self.assertIsNone(self.tell(answered=asked["asked"])["pull"]); self.assertIsNone(self.tell()["pull"])
        self.ok("owner","updates/pull"); self.clock += follow.ASKED; self.assertIsNone(self.tell()["pull"])
        self.ok("owner","updates/pull"); self.ok("owner","updates/cancel"); self.assertIsNone(self.tell()["pull"])
    def test_a_long_build_is_not_silence(self):
        self.tell(step="preparing"); self.clock += 30*60; self.assertTrue(self.get("owner","updates")["listening"]); self.ok("owner","updates/pull")
        self.tell(); self.clock += 11*60; self.assertFalse(self.get("owner","updates")["listening"]); self.refused(409,"owner","updates/pull")
    def test_what_is_accepted_counts_for_the_commit_that_was_shown(self):
        self.tell(holds=["data"]); self.refused(409,"owner","updates/pull",accept=["data"]); self.refused(409,"owner","updates/pull",commit=A,accept=["data"])
        self.ok("owner","updates/pull",commit=B,accept=["data"]); self.assertEqual((B,["data"]),(self.tell()["pull"]["commit"],self.tell()["pull"]["accept"]))
    def test_going_back_is_told_once_and_a_good_update_ends_it(self):
        last = dict(outcome="went-back",commit=B,why="check",at=alerts.iso(self.clock)); self.tell(last=last); self.tell(last=last); alerts.tick(); alerts.tick()
        told = [n for n in self.get("owner","overview")["alerts"]["notices"]]; self.assertEqual([[follow.WORDS["went-back"]]],[n["lines"] for n in told])
        self.assertEqual(1,len(self.sql("SELECT 1 FROM audit WHERE action='update:went-back'")))
        self.tell(last=dict(last,outcome="updated",why=None)); alerts.tick(); self.clock += alerts.SETTLE; alerts.tick()
        self.assertEqual(["The problem with the update is settled"],self.get("owner","overview")["alerts"]["notices"][0]["lines"])
    def test_a_press_that_needs_another_yes_is_told_once(self):
        again = lambda:self.get("owner","updates")["report"]["again"]
        lines = lambda:[n["lines"] for n in self.get("owner","overview")["alerts"]["notices"]]
        def press(**more): self.ok("owner","updates/pull",**more); return self.tell(holds=["programs"])["pull"]["asked"]
        self.tell(holds=["programs"]); self.assertFalse(again(),"nobody asked")
        self.tell(holds=["programs","settings"],answered=press(commit=B,accept=["programs"])); self.assertTrue(again()); self.assertIsNone(self.get("owner","updates")["pull"])
        self.tell(holds=["settings"]); alerts.tick(); alerts.tick(); self.assertEqual([[follow.AGAIN]],lines())
        self.tell(newest="c"*40); self.assertTrue(again(),"a newer version does not answer it"); self.clock += 7200; self.tell(newest="c"*40); alerts.tick(); self.assertEqual(1,len(lines()))
        self.tell(newest="c"*40); self.ok("owner","updates/pull"); asked = self.tell(newest="c"*40)["pull"]["asked"]; self.tell(newest="c"*40,holds=["settings"],answered=asked); alerts.tick(); alerts.tick()
        self.assertEqual([[follow.AGAIN]]*2,lines(),"a second press that installs nothing rings again"); self.assertEqual(asked,again())
        self.tell(newest=B,installed=B,behind=0); self.assertFalse(again()); alerts.tick(); self.clock += alerts.SETTLE; alerts.tick(); self.assertEqual([follow.over(None,"updates","yes")],lines()[0])
    def test_an_updater_that_goes_quiet_is_told_once(self):
        """HEALTH-3."""
        lines = lambda:[n["lines"] for n in self.get("owner","overview")["alerts"]["notices"]]
        def wait(minutes):
            for _ in range(minutes): self.clock += 60; alerts.tick()
        alerts.started = self.clock-alerts.QUIET
        wait(60); self.assertEqual([],lines(),"there never was one")
        self.tell(); wait(9); self.assertEqual([],lines())
        wait(60); self.assertEqual([[follow.QUIET_UPDATER]],lines())
        self.tell(); alerts.tick(); self.clock += alerts.SETTLE; self.tell(); alerts.tick()
        self.assertEqual(["The updater is reporting again"],lines()[0])
    def test_an_updater_whose_sign_in_was_revoked_raises_nothing(self):
        """HEALTH-6."""
        lines = lambda:[n["lines"] for n in self.get("owner","overview")["alerts"]["notices"]]
        self.tell(); self.sql("UPDATE identities SET revoked=1 WHERE name GLOB 'updater-*'")
        alerts.started = self.clock-alerts.QUIET
        for _ in range(30): self.clock += 60; alerts.tick()
        self.assertEqual([],lines())
    def test_a_press_that_ended_otherwise_asks_for_no_yes(self):
        again = lambda:self.get("owner","updates")["report"]["again"]
        def press(**more): self.ok("owner","updates/pull",**more); return self.tell(holds=["settings"])["pull"]["asked"]
        self.tell(holds=["settings"]); self.tell(holds=["settings"],answered=press(commit=B,accept=["settings"])); self.assertFalse(again(),"all of it was accepted")
        self.tell(holds=["settings"],checks="failed",answered=press()); self.assertFalse(again())
        self.tell(holds=["settings"],trouble="changed",answered=press()); self.assertFalse(again())
        self.tell(holds=["settings"],answered=press()); self.assertTrue(again())
        self.tell(holds=["settings"],last=dict(outcome="failed",commit=B,why="trial",at=alerts.iso(self.clock))); self.assertFalse(again(),"it was tried, and the page says how that went")
    def test_a_press_that_lapsed_while_it_was_built_is_told_too(self):
        again = lambda:self.get("owner","updates")["report"].get("again")
        self.tell(); self.ok("owner","updates/pull"); asked = self.tell(step="preparing")["pull"]["asked"]; self.clock += follow.ASKED+60
        self.tell(holds=["settings"],answered=asked); self.assertEqual(asked,again())
        self.ok("owner","updates/pull",commit=B,accept=["settings"]); self.tell(holds=["settings"]); self.ok("owner","updates/cancel"); self.assertIsNone(again(),"taken back"); self.tell(holds=["settings"]); self.assertIsNone(again())
    def test_a_late_answer_after_an_update_that_worked_is_no_missing_yes(self):
        self.tell(); self.ok("owner","updates/pull"); asked = self.tell()["pull"]["asked"]; self.clock += 60
        self.tell(installed=B,newest="c"*40,holds=["programs"],answered=asked,last=dict(outcome="updated",commit=B,why=None,at=alerts.iso(self.clock)))
        self.assertIsNone(self.get("owner","updates")["report"]["again"])
    def test_an_automatic_try_that_fails_does_not_use_up_a_press(self):
        self.tell(); self.ok("owner","updates/pull"); asked = self.tell()["pull"]["asked"]; self.clock += 60; last = dict(outcome="failed",commit=B,why="build",at=alerts.iso(self.clock))
        self.tell(last=last); self.tell(last=last,holds=["settings"],answered=asked); self.assertEqual(asked,self.get("owner","updates")["report"]["again"])
    def test_a_press_that_failed_after_a_yes_to_a_removal_asks_for_no_other(self):
        self.tell(holds=["data"]); self.ok("owner","updates/pull",commit=B,accept=["data"]); asked = self.tell(holds=["data"])["pull"]["asked"]; self.clock += 60
        self.tell(holds=["data"],answered=asked,last=dict(outcome="failed",commit=B,why="backup",at=alerts.iso(self.clock))); self.assertIsNone(self.get("owner","updates")["report"]["again"])
    def test_a_press_that_finds_a_removal_asks_for_a_yes(self):
        self.tell(); self.ok("owner","updates/pull"); asked = self.tell()["pull"]["asked"]; self.tell(holds=["data"],answered=asked); self.assertEqual(asked,self.get("owner","updates")["report"]["again"])
    def test_what_an_update_changed_is_kept_as_names_only(self):
        last = dict(outcome="updated",commit=B,why=None,at=alerts.iso(self.clock)); self.tell(last=last); self.assertIsNone(self.get("owner","updates")["report"]["last"]["changed"])
        self.tell(last=dict(last,changed=["task_returns"])); self.assertEqual(["task_returns"],self.get("owner","updates")["report"]["last"]["changed"])
        for wrong in (["a b"],["<img>"],["x"*81],["x"]*51): self.tell(code=422,last=dict(last,changed=wrong))
    def test_words_from_outside_are_cleaned(self):
        self.tell(news=["Two\nlines\x1b[31m","","password = hunter2hunter2hunter2"]); self.assertEqual(["Two lines [31m"],self.get("owner","updates")["report"]["news"])

class Trial(ApiCase):
    def copy(self):
        self.get("owner","overview"); to = Path(self.path+".copy"); shutil.copy(self.path,to); return to
    def start(self,path):
        import storage
        with patch.object(storage,"_initialized",None), patch.dict("os.environ"): return trial.start(path)
    def test_a_start_of_the_same_version_changes_nothing(self):
        self.ok("owner","tasks",id="t",title="Sample"); self.assertEqual(dict(shape=False,tables=[],removed=[]),self.start(self.copy()))
    def test_a_saved_sign_in_is_no_change_while_passkeys_are_on(self):
        self.get("owner","overview"); self.sql("INSERT INTO passkey_sessions VALUES('made-up','made-up',?)",self.clock+3600)
        self.assertEqual(dict(shape=False,tables=["passkey_sessions"],removed=[]),self.start(self.copy()),"switched off, the start ends them, which loses no record")
        with patch.dict("os.environ",ATLAS_PASSKEYS="on",ATLAS_TS_HOST="made-up.example.ts.net"):
            self.assertEqual(dict(shape=False,tables=[],removed=[]),self.start(self.copy()))
            import gig; real = gig.tables
            with patch.object(gig,"tables",lambda c:(real(c),c.execute("UPDATE gig_settings SET revision=revision+1"),c.execute("DELETE FROM passkey_sessions"))):
                self.assertEqual(["gig_settings","passkey_sessions"],self.start(self.copy())["tables"],"a real change is still one")
    def test_a_changed_table_and_a_changed_row_are_found(self):
        import gig
        def more(c): c.execute("CREATE TABLE IF NOT EXISTS made_up(x)")
        def row(c): c.execute("UPDATE gig_settings SET revision=revision+1")
        for change,expected in ((more,dict(shape=True,tables=["made_up"],removed=[])),(row,dict(shape=False,tables=["gig_settings"],removed=[]))):
            copy = self.copy(); real = gig.tables
            with patch.object(gig,"tables",lambda c:(real(c),change(c))): self.assertEqual(expected,self.start(copy))
    def test_a_change_made_only_by_the_server_s_start_is_found(self):
        import chat
        self.ok("owner","tasks",id="t",title="Sample"); copy = self.copy()
        with patch.object(chat,"sweep",lambda:sqlite3.connect(copy,isolation_level=None).execute("UPDATE tasks SET title='x'")): self.assertEqual(dict(shape=False,tables=["tasks"],removed=[]),self.start(copy))
    def test_what_a_start_removes_is_named(self):
        import gig
        self.ok("owner","tasks",id="t",title="Sample"); real = gig.tables
        for change in ("DELETE FROM tasks","DROP TABLE tasks","ALTER TABLE tasks DROP COLUMN title"):
            copy = self.copy()
            with closing(sqlite3.connect(copy)) as c, c:      # a column with an index on it cannot be dropped
                for name, in c.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='tasks' AND sql IS NOT NULL").fetchall(): c.execute(f"DROP INDEX {name}")
            with patch.object(gig,"tables",lambda c,change=change:(real(c),c.execute(change))):
                try: self.assertEqual(["tasks"],self.start(copy)["removed"],change)
                except sqlite3.OperationalError as e: self.fail(f"{change}: {e}")
    def test_look_counts_records_and_names_none(self):
        found = trial.look(self.copy()); self.assertTrue(found["whole"]); self.assertEqual(0,found["counts"]["gig_shifts"]); self.assertNotIn("job_staged",found["counts"]); self.assertNotIn("identities",found["counts"])
        with closing(sqlite3.connect(self.path+".copy")) as c, c: c.execute("DROP TABLE tasks")
        self.assertFalse(trial.look(self.path+".copy")["whole"])
    def test_a_restored_copy_never_updates_by_itself(self):
        self.ok("owner","updates/auto",revision=1,auto=True); recovery.check(self.path,self.path+".back")
        with closing(sqlite3.connect(self.path+".back")) as c: self.assertEqual((0,None,None),c.execute("SELECT auto,pull,report FROM updates").fetchone())

if __name__=="__main__": unittest.main()
