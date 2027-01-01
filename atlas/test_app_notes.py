"""NOTES-01, what a Product Owner knows about its app. Every statement is made up."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import app_notes, core
from api_case import ApiCase

class Notes(ApiCase):
    def setUp(self):
        empty = patch.object(app_notes,"FIRST",{}); empty.start(); self.addCleanup(empty.stop); super().setUp(); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.root = Path(d.name)/"srv"; (self.root/"atlas").mkdir(parents=True)
        self.file = self.root/"atlas"/"garden.py"; self.file.write_bytes(b"one\n"); (Path(d.name)/"outside").write_text("x")
        self.words = Path(d.name)/"words.txt"; self.words.write_text("Zebracorp\n",encoding="utf-8")
        for p in (patch.object(app_notes,"ROOT",self.root),patch.dict(os.environ,ATLAS_PRIVATE_WORDS=str(self.words))): p.start(); self.addCleanup(p.stop)
    def add(self,text="The list shows the newest first.",part="rules",**more): return self.ok("owner","app-notes/job-search",part=part,text=text,**more)
    def told(self):
        with core.store(False) as c: return app_notes.told(c,"job-search")
    def see(self): return self.get("owner","app-notes/job-search")["notes"]

    def test_a_changed_file_marks_the_statement_until_someone_looks_again(self):
        n = self.add(file="atlas/garden.py"); self.assertEqual(("checked","owner"),(n["state"],n["by"]))
        self.file.write_bytes(b"one\r\n"); self.assertEqual("checked",self.see()[0]["state"],"Windows line ends are no change")
        self.file.write_bytes(b"two\n"); self.assertEqual("unchecked",self.see()[0]["state"]); self.assertIn("unchecked",self.told()); self.assertEqual(1,self.get("owner","app-notes")["apps"][0]["unchecked"])
        self.assertEqual("checked",self.ok("owner",f"app-notes/line/{n['id']}/check",revision=n["revision"])["state"]); self.assertNotIn("unchecked",self.told())
        self.file.unlink(); self.assertEqual("unchecked",self.see()[0]["state"])
    def test_only_a_file_of_atlas_can_be_a_source(self):
        for file in ("../outside","/etc/hostname","atlas/../../outside","atlas\\garden.py","atlas/none.py","atlas/\0garden.py"): self.refused(422,"owner","app-notes/job-search",part="map",text="x",file=file)
        self.assertEqual([],self.see())
    def test_private_words_and_secrets_are_refused_and_never_handed_on(self):
        self.refused(422,"owner","app-notes/job-search",part="said",text="I applied at Zebracorp")
        self.refused(422,"owner","app-notes/job-search",part="said",text="password=Hunter2Hunter2")
        self.add("I like short rows.","said"); self.add("Gardens come first.","purpose")
        self.assertEqual("What it is for\n- Gardens come first.\nWhat you have said about it\n- I like short rows.",self.told())
        self.words.write_text("Zebracorp\ngardens\n",encoding="utf-8"); self.assertNotIn("Gardens",self.told())
        self.words.unlink(); self.assertIsNone(self.told()); self.add("Saved without a list.")
    def test_the_room_is_limited_and_setting_aside_makes_room(self):
        with patch.object(app_notes,"ROOM",20):
            n = self.add("Twelve chars"); self.assertIn("full",self.refused(409,"owner","app-notes/job-search",part="open",text="Nine more chars"))
            n = self.ok("owner",f"app-notes/line/{n['id']}/aside",revision=1); self.add("Nine more chars","open"); self.assertNotIn("Twelve",self.told())
            self.refused(409,"owner",f"app-notes/line/{n['id']}/back",revision=n["revision"])
    def test_a_change_keeps_the_earlier_words_and_a_stale_page_may_not_write(self):
        n = self.add(); at = f"app-notes/line/{n['id']}"
        new = self.ok("owner",at+"/change",revision=1,part="rules",text="Newest first, then by name.",locked=True)
        self.assertEqual((2,True),(new["revision"],new["locked"])); self.assertEqual(["The list shows the newest first."],[x["text"] for x in self.get("owner",at+"/history")["earlier"]])
        self.refused(409,"owner",at+"/change",revision=1,part="rules",text="old page"); self.refused(409,"owner",at+"/delete",revision=1)
        self.ok("owner",at+"/delete",revision=2); self.assertEqual([],self.see()); self.assertEqual(0,len(self.sql_rows()))
        with core.store(False) as c: logs = str(c.execute("SELECT * FROM request_log").fetchall()+c.execute("SELECT * FROM audit").fetchall())
        for words in ("newest first","then by name"): self.assertNotIn(words,logs.lower(),"a log still holds deleted words")
    def sql_rows(self):
        with core.store(False) as c: return c.execute("SELECT * FROM app_note_history").fetchall()
    def test_only_the_owner_writes(self):
        n = self.add(); self.scoped("r","read"); self.get("r","app-notes")
        for path in ("app-notes/job-search",f"app-notes/line/{n['id']}/history"): self.get("r",path,403)
        self.refused(403,"r","app-notes/job-search",part="map",text="x"); self.refused(404,"owner","app-notes/nothing",part="map",text="x")

class First(ApiCase):
    def test_every_app_starts_with_statements_and_they_come_once(self):   # NOTE-8
        apps = self.get("owner","app-notes")["apps"]; self.assertEqual(set(app_notes.APPS),set(app_notes.FIRST))
        for a in apps:
            rows = self.get("owner",f"app-notes/{a['id']}")["notes"]; self.assertTrue(rows,a["id"]); self.assertLessEqual(a["used"],app_notes.ROOM); self.assertEqual(0,a["unchecked"])
            for n in rows:
                self.assertEqual("checked" if n["file"] else "plain",n["state"],n); self.assertNotEqual("said",n["part"]); app_notes.line(n["text"]); self.assertLessEqual(len(n["text"]),600)
        with core.store() as c:
            c.execute("DELETE FROM app_notes"); app_notes.tables(c); self.assertEqual(0,c.execute("SELECT COUNT(*) FROM app_notes").fetchone()[0],"deleted statements came back")
    def test_a_ticket_that_read_too_much_is_said(self):   # NOTE-9
        say = lambda id,fresh,text="Done.": core.over_reading(id,fresh,text)
        for id,fresh in (("ticket-1",60_000),("job-1",900_000),("ticket-1",None)): self.assertEqual("Done.",say(id,fresh))
        self.assertIn("over the 40,000",say("ticket-1-design",40_001)); self.assertIn("read 63,000",say("ticket-1",63_000))
        long = say("ticket-1",63_000,"x"*199+"\nQuestion for an advisor:"+"y"*170)
        self.assertLessEqual(len(long),400); self.assertTrue(long.endswith("\nQuestion for an advisor:"+"y"*170)); self.assertIn("read 63,000",long)
        # The same through a worker, which is how an agent's job ends.
        self.ok("owner","tasks",id="ticket-2",title="synthetic"); self.scoped("w","worker"); r = self.ok("w","workers/claim",task_id="ticket-2",revision=1)
        self.ok("w","workers/finish",lease_id=r["lease_id"],outcome="failed",evidence="no",usage=dict(fresh_tokens=63_000))
        self.assertIn("read 63,000",self.sql("SELECT evidence FROM attempts WHERE task='ticket-2'")[0][0])

if __name__=="__main__": unittest.main()
