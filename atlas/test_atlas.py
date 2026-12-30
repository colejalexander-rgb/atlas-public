import os,tempfile,unittest
from fastapi.testclient import TestClient
from app import app
from isolation import isolate
class Check(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        os.environ["ATLAS_DB"]=d.name+"/test.db"
        self.client=TestClient(app,base_url="http://localhost")
    def send(self,n,key,action="advance"):
        return self.client.post("/event",json=dict(key=key,revision=n,action=action))
    def test_flow(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(self.send(1,'a').json(),self.send(1,'a').json())
        self.assertEqual(self.send(1,'b').status_code,409)
        self.assertEqual(self.send(2,'b').json()['reminders'],1)
        s=self.send(3,'c').json()
        self.assertEqual(len(s['attempts']),2)
        self.assertEqual(s['accepted'],1)
        self.assertEqual(TestClient(app,base_url="http://localhost").get('/state').json(),s)
        self.assertEqual(self.send(4,'d').status_code,409)
    def test_reset(self):
        self.send(1,'a')
        self.assertEqual(self.send(2,'b','reset').json()['step'],0)
        self.assertEqual(self.send(1,'a').json()['step'],0)
        self.assertEqual(self.send(3,'a').status_code,409)
    def test_no_commands(self):
        self.assertEqual(self.send(1,'x','power').status_code,422)
        self.assertEqual(self.client.get('/state',headers={'Host':'external.invalid'}).status_code,400)
    def test_inbox(self):
        from handoff import stage
        note="Project: ATLAS\nBase: 1\nID: c-1\nEvidence: sample\nNext: verify"
        self.assertEqual(stage(note,1),'review')
        self.assertEqual(stage(note,1),'duplicate')
        self.assertEqual(stage(note+' again',1),'conflict')
        self.assertEqual(stage(note.replace('c-1','c-2'),2),'stale')
        with self.assertRaises(ValueError):
            stage(note.replace('ATLAS','other'),1)
