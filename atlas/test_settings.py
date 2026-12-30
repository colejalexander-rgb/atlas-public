"""What was saved while the portal was called Relay still works: settings, the database file and notes."""
import os, shutil, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import app, isolated, sample_work
from handoff import stage
from isolation import isolate
from settings import database, setting

OLD,NEW = "older-owner-token-"*2,"newer-owner-token-"*2


class OldNames(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        os.environ["ATLAS_DB"] = str(self.dir/"atlas.db")
    def tasks(self,token):
        r = TestClient(app.app,base_url="http://localhost",headers={"Authorization":"Bearer "+token}).get("/v1/overview")
        return [t["id"] for t in r.json()["tasks"]] if r.status_code==200 else r.status_code
    def add(self,id,token):
        r = TestClient(app.app,base_url="http://localhost",headers={"Authorization":"Bearer "+token}).post("/v1/tasks",json=dict(request_id=id,id=id,title="Sample"))
        self.assertEqual(r.status_code,200,r.text)

    def test_an_older_setting_counts_until_the_new_one_is_set(self):
        os.environ.update(RELAY_OWNER_TOKEN=OLD,ATLAS_OWNER_TOKEN="")   # Compose passes an unset value as empty
        self.assertEqual((self.tasks(OLD),self.tasks(NEW)),([],401))
        os.environ["ATLAS_OWNER_TOKEN"] = NEW
        self.assertEqual((self.tasks(OLD),self.tasks(NEW)),(401,[]))
        self.assertEqual(setting("LIVE_STATUS"),""); os.environ["RELAY_LIVE_STATUS"] = "on"; self.assertEqual(setting("LIVE_STATUS"),"on")
        os.environ["ATLAS_LIVE_STATUS"] = "off"; self.assertEqual(setting("LIVE_STATUS"),"off")

    def test_an_older_database_stays_in_use_with_its_history(self):
        os.environ["ATLAS_OWNER_TOKEN"] = NEW
        os.environ["ATLAS_DB"] = str(self.dir/"relay.db"); self.add("from-relay",NEW)
        os.environ["ATLAS_DB"] = str(self.dir/"atlas.db")
        self.assertEqual(self.tasks(NEW),["from-relay"]); self.add("from-atlas",NEW)
        self.assertEqual({p.name.split("-")[0] for p in self.dir.iterdir()},{"relay.db"},"A second database was started")
        with closing(sqlite3.connect(self.dir/"relay.db")) as c: self.assertEqual(c.execute("SELECT count(*) FROM tasks").fetchone(),(2,))

    def test_a_new_installation_uses_the_new_name(self):
        os.environ["ATLAS_OWNER_TOKEN"] = NEW; self.add("first",NEW)
        self.assertTrue((self.dir/"atlas.db").exists()); self.assertFalse((self.dir/"relay.db").exists())
        (self.dir/"relay.db").write_bytes(b"left over"); self.assertEqual(database(),str(self.dir/"atlas.db"))
    def test_a_database_named_by_hand_is_never_swapped(self):
        (self.dir/"relay.db").touch(); os.environ["ATLAS_DB"] = str(self.dir/"trial.db")
        self.assertEqual(database(),str(self.dir/"trial.db"))
        del os.environ["ATLAS_DB"]; os.environ["RELAY_DB"] = str(self.dir/"mine.db"); self.assertEqual(database(),str(self.dir/"mine.db"))

    def test_without_docker_the_older_folder_is_found(self):
        os.environ["ATLAS_OWNER_TOKEN"] = NEW; older = self.dir/"relay"; older.mkdir(); (self.dir/"atlas").mkdir()
        os.environ["ATLAS_DB"] = str(older/"relay.db"); self.add("from-relay",NEW); del os.environ["ATLAS_DB"]
        here = os.getcwd(); self.addCleanup(os.chdir,here); os.chdir(self.dir/"atlas")
        with patch("settings.HERE",self.dir/"atlas"): self.assertEqual(self.tasks(NEW),["from-relay"])
        self.assertEqual(list((self.dir/"atlas").iterdir()),[])
        os.environ["ATLAS_DB"] = str(self.dir/"atlas"/"atlas.db")
        with patch("settings.HERE",self.dir/"atlas"): self.assertEqual(database(),os.environ["ATLAS_DB"],"A named place is looked for elsewhere")

    def test_an_older_note_can_still_be_staged(self):
        note = "Project: RELAY\nBase: 1\nID: c-1\nEvidence: sample\nNext: verify"
        self.assertEqual([stage(note,1),stage(note,1)],["review","duplicate"])

    @unittest.skipUnless(sys.platform=="linux" and shutil.which("git"),"Needs Linux and Git")
    def test_an_older_worktree_is_still_cleaned_up_and_its_repository_still_accepted(self):
        repo = sample_work.make(self.dir/"repo"); git = lambda *a: subprocess.run(["git","-C",str(repo),*a],check=True,capture_output=True)
        git("config","--unset","atlas.disposable"); self.assertRaises(isolated.Ended,isolated.usable,repo)
        git("config","relay.disposable","true"); isolated.usable(repo)
        dead = subprocess.Popen(["true"]); dead.wait(); home = self.dir/"relay-work-old"; home.mkdir()
        git("worktree","add","-q","-b","relay/a-1",str(home/"tree")); (home/"worker").write_text(f"{dead.pid} 1")
        self.assertEqual(isolated.tidy(repo),["relay/a-1"]); self.assertFalse(home.exists())


if __name__=="__main__": unittest.main()
