import hashlib,logging,os,sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app import app
from isolation import isolate
from worker import JobFollowup,base_url
class Worker(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        os.environ["ATLAS_DB"]=str(Path(d.name)/"test.db")
        os.environ["ATLAS_OWNER_TOKEN"]="test-worker-owner-"*3
        self.c=TestClient(app,base_url="http://localhost")
        self.owner={"Authorization":"Bearer "+os.environ["ATLAS_OWNER_TOKEN"]}
        self.a=self.issue("a",["worker"])
        self.b=self.issue("b",["worker"])
        self.create("j")
        self.create("k")
    def issue(self,name,scopes):
        token=self.post("identities",dict(name=name,request_id="i-"+name,scopes=scopes)).json()["token"]
        return {"Authorization":"Bearer "+token}
    def post(self,path,data,h=None):
        return self.c.post("/v1/"+path,json=data,headers=self.owner if h is None else h)
    def get(self,path,h=None):
        return self.c.get("/v1/"+path,headers=self.owner if h is None else h)
    def create(self,id):
        self.assertEqual(self.post("tasks",dict(id=id,title="fixture",request_id=id)).status_code,200)
    def claim(self,id,rev,key,h=None,ttl=30):
        return self.post("workers/claim",dict(task_id=id,revision=rev,request_id=key,ttl=ttl),h or self.a)
    def finish(self,l,key,outcome="passed",h=None):
        return self.post("workers/finish",dict(lease_id=l,request_id=key,outcome=outcome,evidence="fixture"),h or self.a)
    def test_durable_retry_and_owner_review(self):
        a=self.claim("j",1,"a").json(); self.assertEqual(a["attempt"],1)
        self.assertEqual(self.claim("j",1,"a").json(),a)
        self.assertEqual(self.get("workers/status",self.a).json()["lease"],a)
        self.assertEqual(TestClient(app,base_url="http://localhost").get("/v1/workers/status",headers=self.a).json()["lease"],a)
        self.assertIsNone(self.get("workers/status",self.b).json()["lease"])
        self.assertEqual(self.claim("k",1,"busy",self.b).status_code,409)
        self.assertEqual(self.finish(a["lease_id"],"steal",h=self.b).status_code,409)
        result=JobFollowup().run(a["attempt"]);self.assertEqual(result.outcome,"failed")
        self.assertEqual(self.finish(a["lease_id"],"finish",result.outcome).json()["status"],"failed")
        self.assertEqual(self.finish(a["lease_id"],"finish",result.outcome).json()["revision"],3)
        b=self.claim("j",3,"b").json();self.assertEqual(b["attempt"],2)
        result=JobFollowup().run(b["attempt"]); self.assertEqual(result.outcome,"passed")
        self.assertEqual(self.finish(b["lease_id"],"pass",result.outcome).json()["revision"],5)
        self.assertEqual(self.post("tasks/j/accept",dict(request_id="accept",revision=5),self.a).status_code,403)
        self.assertEqual(self.post("tasks/j/accept",dict(request_id="accept",revision=5)).json()["status"],"accepted")
        o=self.get("overview").json();self.assertEqual([a["outcome"] for a in o["attempts"]],["failed","passed"])
        self.assertEqual((o["accepted"],o["actual_paid_spend"]),(1,0))
    def test_expiry_fence_and_recovery(self):
        with patch("worker_api.now",return_value=1000):
            lease=self.claim("j",1,"a",ttl=1).json()
        with patch("worker_api.now",return_value=1002):
            self.assertEqual(self.finish(lease["lease_id"],"late").status_code,409)
            self.assertTrue(self.get("workers/status",self.a).json()["expired"])
            self.assertTrue(self.post("workers/sweep",dict(request_id="sweep")).json()["reclaimed"])
            self.assertFalse(self.post("workers/sweep",dict(request_id="sweep2")).json()["reclaimed"])
            replacement=self.claim("j",3,"retry",self.b).json()
            self.assertEqual(self.finish(lease["lease_id"],"fenced").status_code,409)
            self.assertEqual(self.finish(replacement["lease_id"],"done",h=self.b).json()["status"],"review")
        self.assertEqual([x["outcome"] for x in self.get("overview").json()["attempts"]],["interrupted","passed"])
    def test_revocation_and_heartbeat(self):
        with patch("worker_api.now",return_value=1000):
            x=self.claim("j",1,"a",ttl=2).json()
        with patch("worker_api.now",return_value=1001):
            hb=self.post("workers/heartbeat",dict(request_id="hb",lease_id=x["lease_id"],ttl=10),self.a)
            self.assertEqual(hb.json()["expires_epoch"],1011)
            self.assertEqual(self.post("identities/a/revoke",dict(request_id="revoke")).status_code,200)
            self.assertEqual(self.finish(x["lease_id"],"revoked").status_code,401)
            self.assertTrue(self.post("workers/sweep",dict(request_id="sweep")).json()["reclaimed"])
            self.assertEqual(self.claim("k",1,"use",self.b).status_code,200)
    def test_a_beat_that_brings_little_writes_nothing(self):
        """STICK-01. The end moves by a third of its length at least, and to the last second the job has."""
        kept = lambda:(lambda b:(hashlib.sha256(b).hexdigest()))(Path(os.environ["ATLAS_DB"]).read_bytes()); at = lambda t:patch("worker_api.now",return_value=t)
        with at(1000): x = self.claim("j",1,"a",ttl=60).json()
        def beat(t,ttl=60):
            with at(t): r = self.post("workers/heartbeat",dict(request_id="hb",lease_id=x["lease_id"],ttl=ttl),self.a); return r.json()["expires_epoch"] if r.status_code==200 else r.status_code
        was = kept(); self.assertEqual([1060,1060],[beat(1005),beat(1019)]); self.assertEqual(was,kept()); self.assertEqual(1080,beat(1020)); self.assertNotEqual(was,kept())
        self.assertEqual(1031,beat(1021,10),"a shorter one is taken as it is"); self.assertEqual(409,beat(1031))
        with closing(sqlite3.connect(os.environ["ATLAS_DB"])) as c: c.execute("UPDATE tasks SET max_seconds=100 WHERE id='j'"); c.execute("UPDATE worker_leases SET expires=1095"); c.commit()
        self.assertEqual(1100,beat(1050),"the last seconds are never lost"); was = kept(); self.assertEqual(1100,beat(1060)); self.assertEqual(was,kept())
    def test_only_good_answers_to_the_standing_questions_stay_out_of_the_log(self):
        """STICK-01."""
        log = logging.getLogger("uvicorn.access"); shown = lambda how,path,code:bool(log.filter(logging.LogRecord("uvicorn.access",20,"",0,'%s - "%s %s HTTP/%s" %d',("127.0.0.1:1",how,path,"1.1",code),None)))
        for how,path in (("GET","/v1/health"),("GET","/v1/overview"),("GET","/v1/workers/status"),("POST","/v1/workers/heartbeat"),("GET","/v1/advisors/next"),("GET","/v1/owners/next"),("GET","/v1/job-search/drafts/next"),("POST","/v1/live/network")):
            self.assertFalse(shown(how,path,200)); self.assertTrue(shown(how,path,401)); self.assertTrue(shown(how,path,500))
        for how,path in (("POST","/v1/overview"),("GET","/v1/overview?x=1"),("GET","/v1/identities"),("POST","/v1/workers/claim")): self.assertTrue(shown(how,path,200),path)
    def test_heartbeats_leave_no_trace_in_the_history(self):
        x=self.claim("j",1,"a").json(); before=[self.get(f"audit?kind={k}").json() for k in ("all","events")]
        for n in range(120): self.assertEqual(self.post("workers/heartbeat",dict(request_id=f"hb{n}",lease_id=x["lease_id"],ttl=30),self.a).status_code,200)
        self.assertEqual([self.get(f"audit?kind={k}").json() for k in ("all","events")],before)
        with closing(sqlite3.connect(os.environ["ATLAS_DB"])) as c: self.assertEqual(c.execute("SELECT count(*) FROM request_log WHERE request_id LIKE 'hb%'").fetchone()[0],0)
    def test_single_active_race_and_private_status(self):
        self.assertEqual(self.get("workers/status",{}).status_code,401)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(self.claim,"j",1,"a",self.a)
            b=pool.submit(self.claim,"k",1,"b",self.b)
            self.assertEqual(sorted([a.result().status_code,b.result().status_code]),[200,409])
        self.assertEqual(self.get("overview",self.a).status_code,403)
        self.assertEqual(self.post("home",dict(revision=1,request_id="power",action="start"),self.a).status_code,403)
    def test_fixed_local_adapter(self):
        for url in ("https://example.com","http://localhost.evil.invalid","http://a@localhost","http://127.0.0.1/x"):
            with self.assertRaises(ValueError):base_url(url)
        self.assertEqual(JobFollowup().run(1).outcome,"failed")
        self.assertEqual(JobFollowup().run(2).outcome,"passed")

    def test_job_search_adapter(self):
        from worker import JobSearch
        self.assertEqual(JobSearch().run(1).outcome,"failed")
        result=JobSearch().run(2)
        self.assertEqual(result.outcome,"passed")
        self.assertIn("applications=1, due=1",result.evidence)
