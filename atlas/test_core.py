import os,tempfile,unittest,sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from app import app
from recovery import check
from isolation import isolate
class Core(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir=Path(d.name)
        os.environ["ATLAS_DB"]=str(self.dir/"test.db")
        os.environ["ATLAS_OWNER_TOKEN"]="test-secret-"*4
        self.c=TestClient(app,base_url="http://localhost")
        self.owner={"Authorization":"Bearer "+os.environ["ATLAS_OWNER_TOKEN"]}
    def post(self,path,data,headers=None):
        return self.c.post("/v1/"+path,json=data,headers=self.owner if headers is None else headers)
    def overview(self):
        return self.c.get("/v1/overview",headers=self.owner).json()
    def issue(self,name,scope):
        r=self.post("identities",dict(name=name,request_id="issue-"+name,scopes=scope))
        self.assertEqual(r.status_code,200,r.text)
        return {"Authorization":"Bearer "+r.json()["token"]}
    def test_task_flow_and_usage(self):
        agent=self.issue("codex",["read","task"])
        t=dict(id="J01",title="Synthetic sample",request_id="create")
        self.assertEqual(self.post("tasks",t,agent).status_code,200)
        self.assertEqual(self.post("tasks",t,agent).json()["revision"],1)
        self.assertEqual(self.post("tasks",{**t,"title":"changed"},agent).status_code,409)
        a=dict(request_id="a",revision=1,provider="codex",outcome="failed",evidence="test failed")
        self.assertEqual(self.post("tasks/J01/attempt",a,agent).json()["status"],"failed")
        self.assertEqual(self.post("tasks/J01/accept",dict(request_id="no",revision=2)).status_code,409)
        self.assertEqual(self.post("tasks/J01/attempt",{**a,"request_id":"stale"},agent).status_code,409)
        b=dict(request_id="b",revision=2,provider="claude",outcome="passed",evidence="test passes",command="python verify.py",fresh_tokens=100)
        self.assertEqual(self.post("tasks/J01/attempt",b,agent).json()["status"],"review")
        self.assertEqual(self.post("tasks/J01/accept",dict(request_id="accept",revision=3),agent).status_code,403)
        accepted=self.post("tasks/J01/accept",dict(request_id="accept",revision=3))
        self.assertEqual(accepted.json()["status"],"accepted")
        self.assertEqual(self.post("tasks/J01/accept",dict(request_id="accept",revision=3)).json(),accepted.json())
        self.assertEqual(self.post("tasks/J01/attempt",a,agent).json()["status"],"failed")
        o=self.overview()
        self.assertEqual((len(o["attempts"]),o["accepted"],o["actual_paid_spend"]),(2,1,0))
        self.assertIsNone(o["attempts"][0]["fresh_tokens"])
        self.assertEqual(o["attempts"][1]["fresh_tokens"],100)
        self.assertEqual(TestClient(app,base_url="http://localhost").get("/v1/overview",headers=self.owner).json(),o)
    def test_scope_revoke_and_no_token_storage(self):
        self.assertEqual(self.c.get("/v1/overview").status_code,401)
        reader=self.issue("reader",["read"])
        self.assertEqual(self.c.get("/v1/overview",headers=reader).status_code,200)
        self.assertEqual(self.post("tasks",dict(id="x",title="x",request_id="x"),reader).status_code,403)
        self.assertTrue(self.post("identities/reader/revoke",dict(request_id="rev")).json()["revoked"])
        self.assertEqual(self.c.get("/v1/overview",headers=reader).status_code,401)
        self.assertNotIn(reader["Authorization"][7:].encode(),(self.dir/"test.db").read_bytes())
    def test_memory_revision(self):
        m=dict(request_id="m",revision=1,project="ATLAS",note="new")
        self.assertEqual(self.post("memory",m).json()["revision"],2)
        self.assertEqual(self.post("memory",{**m,"request_id":"m2","note":"stale"}).status_code,409)
        self.assertEqual(self.overview()["memory"][0]["note"],"new")
    def test_home_unknown_never_cycles(self):
        helper=self.issue("home",["home"])
        action=lambda key,rev,a,h=None:self.post("home",dict(request_id=key,revision=rev,action=a),h)
        self.assertEqual(action("a",1,"cycle").status_code,403)
        self.assertEqual(action("b",1,"start").status_code,409)
        self.assertEqual(action("c",1,"observe-off",helper).status_code,403)
        self.assertEqual(action("d",1,"observe-off").json()["state"],"off")
        self.assertEqual(action("e",2,"start",helper).json()["state"],"starting")
        self.assertEqual(action("e",2,"start",helper).json()["revision"],3)
        self.assertEqual(action("f",3,"observe-unknown").json()["state"],"unknown")
        self.assertEqual(action("g",4,"cycle").status_code,403)
    def test_restore(self):
        self.post("tasks",dict(id="restore",title="Sample",request_id="create"))
        before=self.overview()
        result=check(self.dir/"test.db",self.dir/"copy.db")
        self.assertEqual(result["counts"]["tasks"],1)
        with self.assertRaises(ValueError): check(self.dir/"test.db",self.dir/"copy.db")
        os.environ["ATLAS_DB"]=str(self.dir/"copy.db")
        # Only the recovery itself is added to the copy's audit log.
        self.assertEqual(self.overview(),{**before,'audit_count':before['audit_count']+1})

class Integration(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)/"sandbox.db"
        self.token = "only-for-offline-testing-"*2
        os.environ.update(ATLAS_DB=str(self.path), ATLAS_OWNER_TOKEN=self.token)
        self.client = TestClient(app, base_url="http://localhost", headers={"Authorization":"Bearer "+self.token})

    def test_workflows(self):
        self.assertEqual(TestClient(app,base_url="http://localhost").get("/v1/samples").status_code,401)
        data = self.client.get("/v1/samples").json()
        self.assertEqual((data["shifts"],data["replay_added"],data["bank_entries"]),(4,0,0))
        self.assertEqual(data["totals"]["spendableCents"],9271)
        self.assertEqual(data["job"]["outcome"],"passed")

    def test_restore_and_replay(self):
        payload = dict(request_id="once", id="backup", title="Restore trial")
        original = self.client.post("/v1/tasks",json=payload)
        self.assertEqual(original.status_code,200)
        snapshot = self.path.with_suffix(".snapshot")
        restored = self.path.with_suffix(".restored")
        check(self.path,snapshot)
        check(snapshot,restored)
        os.environ["ATLAS_DB"] = str(restored)
        self.assertEqual(self.client.post("/v1/tasks",json=payload).json(),original.json())
        self.assertEqual(len(self.client.get("/v1/overview").json()["tasks"]),1)
        with self.assertRaises(ValueError):
            check(snapshot,self.path)

    def test_usage(self):
        from insights import usage
        import core
        with core.store() as c:
            for n,(outcome,out,simulated) in enumerate((("passed",None,1),("failed",2,1),("passed",1,0)),1):
                c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence,fresh_tokens,cached_tokens,output_tokens,duration_ms,simulated) VALUES('t',?,'script',?,'e',4,0,?,50,?)",(n,outcome,out,simulated))
            real,result = usage(c)
        self.assertEqual((real["simulated"],real["attempts"],result["simulated"]),(False,1,True))
        self.assertEqual((result["attempts"],result["passed"],result["fresh_tokens"]),(2,1,8))
        self.assertIsNone(result["output_tokens"])
        self.assertEqual(result["cached_tokens"],0)
