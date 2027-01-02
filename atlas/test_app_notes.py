"""NOTES-02, the page of each area and what the owner wrote in Atlas before. Every statement is made up."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import app_notes, core
from api_case import ApiCase

class Notes(ApiCase):
    def setUp(self):
        super().setUp(); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.root = Path(d.name)
        (self.root/"docs/human/areas").mkdir(parents=True); self.page = self.root/"docs/human/areas/Job-Search.md"; self.page.write_text("# Made up\n\nGardens come first.\n",encoding="utf-8")
        self.words = self.root/"words.txt"; self.words.write_text("Zebracorp\n",encoding="utf-8")
        for p in (patch.object(app_notes,"ROOT",self.root),patch.dict(os.environ,ATLAS_PRIVATE_WORDS=str(self.words))): p.start(); self.addCleanup(p.stop)
    def put(self,text,by="owner",part="said",archived=0):
        """A statement as an earlier Atlas stored it."""
        with core.store() as c:
            return c.execute("INSERT INTO app_notes(app,revision,part,text,path,mark,checked,by,locked,archived,added,changed) VALUES('job-search',1,?,?,NULL,NULL,NULL,?,0,?,1,1)",(part,text,by,archived)).lastrowid
    def told(self):
        with core.store(False) as c: return app_notes.told(c,"job-search")
    def see(self): return self.get("owner","app-notes/job-search")
    def rows(self):
        with core.store(False) as c: return c.execute("SELECT * FROM app_notes ORDER BY id").fetchall(),c.execute("SELECT * FROM app_note_history").fetchall()

    def test_the_page_is_handed_on_as_it_stands(self):   # AREA-1, AREA-2
        self.assertEqual("# Made up\n\nGardens come first.",self.see()["text"]); self.assertEqual(self.see()["text"],self.told())
        self.words.unlink(); self.assertEqual(self.see()["text"],self.told(),"the page is public and needs no private list")
        self.page.unlink(); self.assertIsNone(self.see()["text"]); self.assertIsNone(self.told())
    def test_only_the_owners_own_statements_are_shown_and_handed_on(self):   # AREA-2, AREA-3
        self.put("Atlas wrote this at the start.","atlas","map"); self.put("I like short rows."); self.put("Set aside by me.",archived=1); self.put("I applied at Zebracorp"); self.put("password=Hunter2Hunter2")
        with core.store() as c: c.execute("INSERT INTO app_note_history(note,revision,part,text,path,by,at) VALUES(2,1,'said','Earlier words.',NULL,'owner',1)")
        before = self.rows()
        with core.store() as c: app_notes.tables(c)
        self.assertEqual(before,self.rows(),"the update changed what is stored")
        self.assertEqual(["I like short rows.","Set aside by me.","I applied at Zebracorp","password=Hunter2Hunter2"],[n["text"] for n in self.see()["notes"]])
        self.assertEqual("# Made up\n\nGardens come first.\nWhat the owner wrote in Atlas about this area\nWhat you have said about it\n- I like short rows.",self.told())
        self.words.unlink(); self.assertNotIn("short rows",self.told())
        self.assertEqual(3,next(a for a in self.get("owner","app-notes")["apps"] if a["id"]=="job-search")["yours"])
    def test_a_statement_about_a_changed_file_says_so(self):
        (self.root/"atlas").mkdir(); code = self.root/"atlas/garden.py"; code.write_bytes(b"one\n"); id = self.put("It waters daily.",part="rules")
        with core.store() as c: c.execute("UPDATE app_notes SET path='atlas/garden.py',mark=? WHERE id=?",(app_notes.mark("atlas/garden.py"),id))
        self.assertNotIn("unchecked",self.told()); self.assertFalse(self.see()["notes"][0]["stale"])
        code.write_bytes(b"two\n"); self.assertIn("(unchecked: the file changed since)",self.told()); self.assertTrue(self.see()["notes"][0]["stale"])
    def test_setting_aside_keeps_the_words_and_deleting_takes_them_out(self):
        id = self.put("The newest is shown first."); at = f"app-notes/line/{id}"
        self.assertTrue(self.ok("owner",at+"/aside",revision=1)["archived"]); self.assertNotIn("newest",self.told())
        self.ok("owner",at+"/back",revision=2); self.refused(409,"owner",at+"/delete",revision=1); self.ok("owner",at+"/delete",revision=3); self.assertEqual(([],[]),self.rows())
        with core.store(False) as c: logs = str(c.execute("SELECT * FROM request_log").fetchall()+c.execute("SELECT * FROM audit").fetchall())
        self.assertNotIn("newest is shown",logs.lower(),"a log still holds deleted words")
    def test_only_the_owner_reads_statements_and_nothing_is_added_or_rewritten(self):
        id = self.put("x"); self.scoped("r","read"); self.get("r","app-notes")
        for path in ("app-notes/job-search",f"app-notes/line/{id}/history"): self.get("r",path,403)
        self.refused(403,"r",f"app-notes/line/{id}/delete",revision=1); self.get("owner","app-notes/nothing",404)
        for path in ("app-notes/job-search",f"app-notes/line/{id}/change",f"app-notes/line/{id}/check"): self.assertIn(self.post("owner",path,text="x",revision=1,part="rules").status_code,(404,405),path)

class Pages(ApiCase):
    def test_every_app_has_its_page_and_starts_with_no_statement(self):   # AREA-1
        apps = self.get("owner","app-notes")["apps"]; self.assertEqual(list(app_notes.APPS),[a["id"] for a in apps]); self.assertEqual(set(app_notes.APPS),set(app_notes.PAGES))
        for a in apps:
            said = self.get("owner",f"app-notes/{a['id']}"); self.assertEqual((app_notes.ROOT/said["file"]).read_text(encoding="utf-8").strip(),said["text"],a["id"])
            self.assertEqual([],said["notes"]); self.assertLessEqual(len(said["text"]),app_notes.ROOM)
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
