"""A database from PR 1 must open here with nothing lost."""
from datetime import datetime, timedelta, timezone
import json, os, sqlite3, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from isolation import isolate
from old_database import SQL
import app, recovery, storage

OWNER = "upgrade-owner-token-"*2

class Upgrade(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.path = self.dir/"old.db"
        c = sqlite3.connect(self.path)
        c.executescript(SQL)
        c.close()
        os.environ.update(ATLAS_DB=str(self.path),ATLAS_OWNER_TOKEN=OWNER)
        self.http = TestClient(app.app,base_url="http://localhost",headers={"Authorization":"Bearer "+OWNER})

    def rows(self,path=None):
        c = sqlite3.connect(path or self.path)
        try: return {t:c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t,in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        finally: c.close()

    def test_opens_with_everything_kept(self):
        before = self.rows()
        r = self.http.get("/v1/overview")
        self.assertEqual(r.status_code,200)
        data = r.json()
        self.assertEqual({t["id"]:t["status"] for t in data["tasks"]},{"done":"accepted","leased":"running","open":"ready"})
        self.assertEqual(data["accepted"],1)
        after = self.rows()
        for table,count in before.items():
            # SQLite's own counter gains a row when the apps' first statements are written (NOTES-01).
            if table!="sqlite_sequence": self.assertEqual(after[table],count,table)

    def test_new_features_work_on_old_records(self):
        r = self.http.get("/v1/overview").json()
        self.assertTrue(all(c["accepted_in_period"] is None and c["cost_per_feature_cents"] is None for c in r["costs"]))
        self.assertEqual((r["alerts"]["notices"],r["controls"]["stopped"]),([],False))
        def post(path,**b):
            r = self.http.post("/v1/"+path,json=b); self.assertEqual(r.status_code,200,(path,r.text)); return r.json()
        now = datetime.now(timezone.utc); at = lambda days: (now+timedelta(days=days)).isoformat()
        cost = post("costs/reading",request_id="u1",provider="claude",observed_at=at(0),cost_cents=2000,period_start=at(-20),period_end=at(9))
        self.assertIsNone(cost["accepted_in_period"],"The old accepted task has no date, so the count is unknown")
        post("tasks/open/attempt",request_id="u2",revision=1,provider="claude",outcome="passed",evidence="x",command="c",effort="low")
        post("tasks/open/accept",request_id="u3",revision=2)
        post("controls/stop",request_id="u4")
        self.assertEqual({t["id"]:t["status"] for t in self.http.get("/v1/overview").json()["tasks"]}["leased"],"failed")
    def test_replays_an_old_request(self):
        r = self.http.post("/v1/tasks",json=dict(id="open",title="Open task",request_id="5"))
        self.assertEqual((r.status_code,r.json()["revision"]),(200,1))
        # Fields added since then must not make an old request look like a different one.
        for path,body in (("home",dict(request_id="6",revision=1,action="observe-running")),
                          ("tasks/done/attempt",dict(request_id="3",revision=2,provider="claude",outcome="passed",evidence="one row",command="sample"))):
            r = self.http.post("/v1/"+path,json=body)
            self.assertEqual(r.status_code,200,r.text)

    def test_open_alerts_from_before_missing_services_were_tracked_are_kept(self):
        with sqlite3.connect(self.path) as c:
            c.execute("""CREATE TABLE alerts(source TEXT NOT NULL, key TEXT NOT NULL, text TEXT NOT NULL, opened REAL NOT NULL,
                told TEXT, clear_since REAL, times INTEGER NOT NULL DEFAULT 1, held INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(source,key))""")
            c.execute("INSERT INTO alerts VALUES('pc','service:web','pc: web is stopped',1,'problem',NULL,1,0)")
        self.assertEqual([a["text"] for a in self.http.get("/v1/overview").json()["alerts"]["open"]],["pc: web is stopped"])

    def test_opening_twice_changes_nothing(self):
        self.http.get("/v1/overview")
        first = "\n".join(sqlite3.connect(self.path).iterdump())
        storage._initialized = None
        self.http.get("/v1/overview")
        self.assertEqual(first,"\n".join(sqlite3.connect(self.path).iterdump()))

    def test_recovery_copy_of_an_old_database(self):
        recovery.check(self.path,self.dir/"copy.db")
        os.environ["ATLAS_DB"] = str(self.dir/"copy.db")
        self.assertEqual(self.http.get("/v1/overview").status_code,200)
