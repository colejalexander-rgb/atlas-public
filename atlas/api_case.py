"""Shared setup for API tests: a fresh database, an owner, scoped identities and a clock that only moves when told."""
import os, re, sqlite3, tempfile, threading, unittest
from contextlib import contextmanager
from unittest.mock import patch
from fastapi.testclient import TestClient
from isolation import isolate
import app, core, storage

OWNER = "synthetic-owner-token-"*2
# Request numbers, digests and clock times change with every run, so a short private value can turn up in one by chance.
CHANCE = re.compile(r"\b(?:sha256:[0-9a-f]{64}|[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|\d{4}-\d\d-\d\dt\d\d:\d\d:\d\d(?:\.\d+)?\+00:00)(?![0-9a-z])",re.I)
def lasting(text):
    """The text without what chance put there. Search this for a private value, never the text itself."""
    return CHANCE.sub("(chance)",text)

class ApiCase(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = d.name+"/t.db"
        os.environ.update(ATLAS_DB=self.path,ATLAS_OWNER_TOKEN=OWNER)
        self.clock = 1798459200.0
        p = patch.object(core,"now",lambda:self.clock)
        p.start(); self.addCleanup(p.stop)
        # A page read gives up after a quarter of a second, which a slow disk in a check can take. That is not what these tests ask.
        p = patch.object(storage,"READ_WAIT",storage.WRITE_WAIT)
        p.start(); self.addCleanup(p.stop)
        self.http = TestClient(app.app,base_url="http://localhost")
        self.tokens,self.n = {"owner":OWNER},0
    def scoped(self,name,*scopes):
        self.tokens[name] = self.ok("owner","identities",name=name,scopes=scopes)["token"]
        return name
    def get(self,who,path,code=200):
        r = self.http.get("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens[who]})
        self.assertEqual(r.status_code,code,r.text)
        return r.json()
    def post(self,who,path,rid=None,**body):
        self.n += 1
        return self.http.post("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens[who]},json=dict(body,request_id=rid or f"n{self.n}"))
    def ok(self,who,path,**body):
        r = self.post(who,path,**body)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def refused(self,code,who,path,**body):
        r = self.post(who,path,**body)
        self.assertEqual(r.status_code,code,r.text)
        return r.json()["detail"]
    @contextmanager
    def slow_save(self,seconds=.5):
        """Another save holds the whole database for this long, and a page read gives up at once, sooner than in the program."""
        c = sqlite3.connect(self.path,isolation_level=None,check_same_thread=False); c.execute("BEGIN EXCLUSIVE")
        done = threading.Timer(seconds,lambda:(c.execute("ROLLBACK"),c.close())); done.start()
        try:
            with patch.object(storage,"READ_WAIT",.05): yield
        finally: done.join()
    def sql(self,text,*args):
        c = sqlite3.connect(self.path)
        try:
            with c: return c.execute(text,args).fetchall()
        finally: c.close()
