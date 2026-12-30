"""FIN-06, the connection to SimpleFIN, against a pretend one. BANK-1, 2, 3, 5, 6 and 7. Everything here is made up.
The merge is a small stand-in here, apart from one test: test_bank_merge.py is where the real one is checked."""
import asyncio, base64, io, json, logging, os, stat, tempfile, threading, unittest
from datetime import datetime, timezone
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import ApiCase, lasting
import bank, recovery
import ledger_shape as shape

HOST = "bridge.simplefin.org"
CLAIM = f"https://{HOST}/simplefin/claim/CLAIMSECRET77"
USER,PASSWORD = "userSECRET11","pass:SECRET@22"
ACCESS = f"https://{USER}:pass%3ASECRET%4022@{HOST}/simplefin"
BASIC = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
SECRETS = ("CLAIMSECRET77",USER,PASSWORD,"SECRET%4022",BASIC)
def token(address=CLAIM): return base64.b64encode(address.encode()).decode()
REAL = bank.bank_merge.merge
def stand_in(files,result,start_day,now,zone):
    data = dict(files[shape.RECORDS]); accounts,moved = dict(data["accounts"]),dict(data["transactions"]); added = 0
    for a in result["accounts"]:
        accounts[a["id"]] = dict(id=a["id"],name=a["name"],ledger=a["balance"],source="simplefin")
        for t in a["transactions"]:
            added += t["id"] not in moved
            moved[t["id"]] = dict(id=t["id"],accountId=a["id"],amount=t["amount"].removeprefix("-") if t["amount"].startswith("-") else "-"+t["amount"],date="2026-12-28",description=t["description"],source="simplefin")
    data.update(accounts=accounts,transactions=moved)
    return {**files,shape.RECORDS:data},dict(accounts=len(accounts),added=added,changed=0,removed=0,missing=0,unsupported=0,warnings=[str(e) for e in result.get("errlist",[])])
def answer(*amounts):
    return dict(errlist=[],accounts=[dict(id="a1",name="Made up checking",balance="100.00",
        transactions=[dict(id=f"t{n}",amount=a,description="Made up shop") for n,a in enumerate(amounts,1)])])

class BankCase(ApiCase):
    def setUp(self):
        super().setUp()
        self.asked,self.claimed,self.given,self.data = [],httpx.Response(200,text=ACCESS),None,answer("-4.50")
        for p in (patch.object(bank,"TRANSPORT",httpx.MockTransport(self.pretend)),patch.object(bank.bank_merge,"merge",stand_in)):
            p.start(); self.addCleanup(p.stop)
        self.answers = []
        self.addCleanup(self.done)      # runs first: nothing is still being written when the database goes
    def pretend(self,request):
        self.asked.append(request)
        if request.method=="POST": return self.claimed
        return self.given(request) if self.given else httpx.Response(200,json=self.data)
    def done(self):
        if bank._thread: bank._thread.join(20); self.assertFalse(bank._thread.is_alive())
    def bank(self): r = self.get("owner","bank"); self.answers.append(json.dumps(r)); return r
    def act(self,path,code=200,**body):
        r = self.http.post("/v1/bank/"+path,headers={"Authorization":"Bearer "+self.tokens["owner"]},json=body)
        self.answers.append(r.text); self.assertEqual(r.status_code,code,r.text); self.done()
        return r.json()
    def connect(self,code=200,given=None): return self.act("connect",code,token=given or token(),zone="America/New_York")
    def sync(self,code=200): self.clock += bank.PAUSE; self.act("sync",code); return self.bank()
    def records(self): return json.loads(self.get("owner","ledger/records")["records"])

class Connect(BankCase):
    def test_connects_and_brings_the_records(self):
        self.assertEqual((False,False,None,None),tuple(self.bank()[k] for k in ("connected","running","last_try","sync_from")))
        self.assertEqual([],self.asked)      # nothing is asked outside before connecting
        first = self.connect(); self.assertTrue(first["connected"])
        post,get = self.asked
        self.assertEqual(("POST",CLAIM,b""),(post.method,str(post.url),post.content)); self.assertNotIn("authorization",post.headers)
        self.assertEqual(("GET",HOST,"/simplefin/accounts","Basic "+BASIC),(get.method,get.url.host,get.url.path,get.headers["authorization"]))
        self.assertEqual(dict(version="2",pending="1",**{"start-date":str(int((self.clock//86400-89)*86400))}),dict(get.url.params))
        self.assertEqual("",get.url.userinfo.decode())
        now = self.bank(); at = bank.iso(self.clock)
        self.assertEqual((True,at,at,dict(at=at,ok=True,why=None),False,1),(now["connected"],now["since"],now["last_good"],now["last_try"],now["running"],now["summary"]["added"]))
        self.assertEqual(bank.iso(self.clock+bank.PAUSE),now["sync_from"])
        self.assertEqual("4.5",str(float(self.records()[shape.RECORDS]["transactions"]["t1"]["amount"])))
        self.assertEqual(at,self.get("owner","ledger/screen")["imported"])
    def test_with_the_real_merge_from_nothing(self):
        self.data = answer("-4.50","12.00"); self.data["accounts"][0]["transactions"][0]["posted"] = int(self.clock)-86400
        with patch.object(bank.bank_merge,"merge",REAL):
            self.connect(); self.assertEqual((True,None),(self.bank()["last_try"]["ok"],self.bank()["last_try"]["why"]))
            self.assertEqual(2,self.bank()["summary"]["added"])
            self.assertEqual(0,self.sync()["summary"]["added"])      # the same answer adds nothing
        self.assertEqual([-450,1200],sorted(c for c, in self.sql("SELECT cents FROM ledger_transactions")))
    def test_the_beta_bridge_is_allowed(self):
        beta = "beta-bridge.simplefin.org"; self.claimed = httpx.Response(200,text=ACCESS.replace(HOST,beta))
        self.connect(given=token(CLAIM.replace(HOST,beta))); self.assertEqual({beta},{r.url.host for r in self.asked})
    def test_a_used_token(self):
        self.claimed = httpx.Response(403)
        self.assertIn("already used",self.connect(422)["detail"]); self.assertFalse(self.bank()["connected"]); self.assertNotIn("access",bank.load())
        self.claimed = httpx.Response(500); self.assertIn("500",self.connect(422)["detail"])
    def test_only_the_two_hosts_over_https(self):
        for bad in ("https://evil.example/claim/x",f"http://{HOST}/claim/x",f"https://{HOST}.evil.example/claim/x",f"https://u:p@{HOST}/claim/x",f"https://@{HOST}/x",
                    f"https://{HOST}:8443/claim/x",f"https://evil.example\\@{HOST}/x",f"https://{HOST}/a b\n","not an address","",f"ftp://{HOST}/x"):
            with self.subTest(bad): self.assertIn("not a SimpleFIN setup token",self.connect(422,token(bad) or "===="  )["detail"])
        self.connect(422,"%%%"); self.assertEqual([],self.asked)
    def test_an_access_address_elsewhere_is_refused(self):
        for bad in ("https://u:p@evil.example/simplefin",f"http://u:p@{HOST}/simplefin",f"https://{HOST}/simplefin",f"https://u@{HOST}/x",f"https://u:p@{HOST}:81/x","nonsense"):
            with self.subTest(bad):
                self.claimed = httpx.Response(200,text=bad)
                self.assertIn("no usable access",self.connect(422)["detail"]); self.assertFalse(self.bank()["connected"])
        self.assertEqual({"POST"},{r.method for r in self.asked})
    def test_no_redirect_is_followed(self):
        away = httpx.Response(307,headers={"Location":"https://evil.example/x"})
        self.claimed = away; self.connect(422); self.assertEqual(1,len(self.asked))
        self.claimed = httpx.Response(200,text=ACCESS); self.given = lambda r:away
        self.connect(); self.assertEqual({HOST},{r.url.host for r in self.asked}); self.assertEqual(3,len(self.asked))
        self.assertIn("(307)",self.bank()["last_try"]["why"])
    def test_a_zone_it_does_not_know_keeps_the_token(self):
        for zone in ("Nowhere/Here","../etc","America"):
            self.act("connect",422,token=token(),zone=zone)
        self.assertEqual([],self.asked)
    def test_a_file_that_cannot_be_written_keeps_the_token(self):
        with patch.object(bank,"save",side_effect=PermissionError("made up")): self.connect(503)
        self.assertEqual([],self.asked); self.connect(); self.assertTrue(self.bank()["connected"])
    def test_how_far_back(self):
        self.connect()
        for newest,days in (("2026-12-28",44),(None,89)):
            with bank.store() as c: c.execute("UPDATE ledger_transactions SET source='simplefin',day=?",(newest,) if newest else ("2020-01-01",))
            at = datetime(2026,12,30,18,tzinfo=timezone.utc).timestamp()
            self.assertEqual({44:"2026-11-16",89:"2026-10-02"}[days],bank.since(at))
    def test_only_once(self):
        self.connect(); self.assertIn("Disconnect first",self.connect(409)["detail"]); self.assertEqual(2,len(self.asked))
    def test_only_the_owner(self):
        self.scoped("helper","read","task","memory","home","report"); self.scoped("maker","worker"); self.scoped("checker","read","review")
        for who in ("helper","maker","checker"):
            self.get(who,"bank",403)
            for path,body in (("connect",dict(token=token(),zone="UTC")),("sync",{}),("disconnect",{})):
                self.refused(403,who,"bank/"+path,**body)
        for method,path in (("get",""),("post","/connect"),("post","/sync"),("post","/disconnect")):
            more = dict(json=dict(token=token(),zone="UTC") if path=="/connect" else {}) if method=="post" else {}
            self.assertEqual(401,getattr(self.http,method)("/v1/bank"+path,**more).status_code)
        self.assertEqual([],self.asked); self.assertNotIn("access",bank.load())

class Failures(BankCase):
    def setUp(self):
        super().setUp(); self.connect(); self.before,self.good = self.records(),self.bank()
    def failed(self,words):
        now = self.sync()
        self.assertEqual((False,self.good["last_good"],self.good["summary"]),(now["last_try"]["ok"],now["last_good"],now["summary"]))
        self.assertIn(words,now["last_try"]["why"]); self.assertIn("No record was changed",now["last_try"]["why"])
        self.assertEqual(self.before,self.records()); self.assertEqual(self.good["last_good"],self.get("owner","ledger/screen")["imported"])
    def test_what_simplefin_says(self):
        for response,words in ((httpx.Response(402),"subscription"),(httpx.Response(403),"new setup token"),(httpx.Response(500),"(500)"),(httpx.Response(200,text="{broken"),"could not be read"),
                (httpx.Response(200,text="[1]"),"no list of accounts"),(httpx.Response(200,json=dict(accounts={})),"no list of accounts"),(httpx.Response(200,text="["*100000),"could not be read")):
            with self.subTest(words): self.given = lambda r,x=response:x; self.failed(words)
    def test_no_connection(self):
        def down(request): raise httpx.ConnectError(f"cannot reach {ACCESS}")
        self.given = down; self.failed("could not be reached")
    def test_a_huge_answer(self):
        with patch.object(bank,"MOST",100): self.failed("too large")
    def test_a_slow_answer(self):
        async def slow(request): await asyncio.sleep(30)
        with patch.object(bank,"TRANSPORT",httpx.MockTransport(slow)),patch.object(bank,"LONGEST",.2): self.failed("too long")
    def test_a_merge_that_refuses_or_breaks(self):
        def refuse(*a): raise shape.Problem(f"Bank said see {ACCESS} and www.made-up.example/x {PASSWORD}\n"+"x"*500)
        with patch.object(bank.bank_merge,"merge",refuse): self.failed("Bank said see (address)")
        why = self.bank()["last_try"]["why"]; self.assertLess(len(why),250)
        for private in (*SECRETS,"made-up.example","://"): self.assertNotIn(private,why)
        def crash(*a): raise KeyError(ACCESS)
        err = io.StringIO()
        with patch.object(bank.bank_merge,"merge",crash),redirect_stderr(err): self.failed("could not store")
        self.assertEqual("Bank sync failed: KeyError\n",err.getvalue())
    def test_records_that_cannot_be_kept(self):
        self.data = answer("-4.50","-1.005"); self.failed("Number 2 of the transactions")
        self.data = answer("-4.50"); self.data["accounts"][0]["name"] = ACCESS; self.failed("password, token or key")
    def test_a_fault_while_keeping(self):
        self.data = answer("-4.50","-2.00")
        self.sql("CREATE TRIGGER stop BEFORE INSERT ON ledger_kept BEGIN SELECT RAISE(ABORT,'made up'); END")
        with redirect_stderr(io.StringIO()): self.failed("could not store")
        self.sql("DROP TRIGGER stop"); self.assertTrue(self.sync()["last_try"]["ok"]); self.assertEqual(2,len(self.records()[shape.RECORDS]["transactions"]))
    def test_an_answer_that_empties_the_records(self):
        with patch.object(bank.bank_merge,"merge",lambda files,*a:({shape.RECORDS:dict(accounts={},transactions={})},{})): self.failed("would empty")

class Private(BankCase):
    def test_no_secret_anywhere(self):
        """BANK-2."""
        log = io.StringIO(); handler = logging.StreamHandler(log); root = logging.getLogger()
        was = root.level; root.addHandler(handler); root.setLevel(1)
        self.addCleanup(root.setLevel,was); self.addCleanup(root.removeHandler,handler)
        with redirect_stdout(log),redirect_stderr(log):
            self.connect(); self.data["errlist"] = [f"see {ACCESS} {PASSWORD} {USER}"]; self.sync()
            self.given = lambda r:httpx.Response(403,text=ACCESS); self.sync()
        self.assertTrue(bank.file().exists()); self.assertIn(USER,bank.file().read_text())
        if os.name!="nt": self.assertEqual(0o600,stat.S_IMODE(bank.file().stat().st_mode))
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); copy = Path(folder.name)/"copy.db"
        recovery.check(self.path,copy)
        seen = lasting("".join(self.answers)+log.getvalue()+str(self.sql("SELECT * FROM audit"))+str(self.sql("SELECT * FROM request_log"))+json.dumps(self.records()))
        files = Path(self.path).read_bytes()+copy.read_bytes()
        for private in SECRETS:
            self.assertNotIn(private,seen); self.assertNotIn(private.encode(),files)
        self.assertNotIn(token(),seen); self.assertNotIn(token().encode(),files)
        self.assertIn("bank:sync",seen); self.assertEqual([copy.name],[p.name for p in copy.parent.iterdir()])
        self.act("disconnect")
        self.assertEqual(["times"],list(json.loads(bank.file().read_text())))
        self.assertEqual([],list(bank.file().parent.glob("*.new")))
    def test_disconnect_keeps_the_records(self):
        self.connect(); before = self.records(); gone = self.act("disconnect")
        self.assertEqual((False,None,None,None),(gone["connected"],gone["since"],gone["last_good"],gone["summary"]))
        self.assertEqual(before,self.records()); self.act("sync",409)

class Often(BankCase):
    def held(self):
        """A sync that waits for SimpleFIN until let go."""
        self.there,self.go = threading.Event(),threading.Event()
        def wait(request): self.there.set(); self.go.wait(10); return httpx.Response(200,json=answer("-4.50","-2.00"))
        self.given = wait; self.addCleanup(self.go.set)
        self.clock += bank.PAUSE
        r = self.http.post("/v1/bank/sync",headers={"Authorization":"Bearer "+self.tokens["owner"]},json={})
        self.assertTrue(r.json()["running"]); self.assertTrue(self.there.wait(10))
    def post_now(self,path,code):
        r = self.http.post("/v1/bank/"+path,headers={"Authorization":"Bearer "+self.tokens["owner"]},json={})
        self.assertEqual(r.status_code,code,r.text)
    def test_one_at_a_time_and_the_database_stays_free(self):
        self.connect(); self.held(); self.clock += bank.PAUSE
        self.post_now("sync",409); self.assertTrue(self.bank()["running"])
        self.ok("owner","ledger/settings",settings='{"profile":{}}')      # a write while SimpleFIN is being asked
        self.go.set(); self.done(); self.assertFalse(self.bank()["running"]); self.assertEqual(3,len(self.asked))
    def test_a_sync_waits_for_a_slow_save(self):
        """Giving up as soon as a page does would lose the sync, and the next one is hours away."""
        self.connect(); real = bank.since
        def slow(at):
            with self.slow_save(): return real(at)
        self.clock += bank.PAUSE
        with patch.object(bank,"since",slow): self.act("sync"); self.done()
        self.assertEqual((True,None),(self.bank()["last_try"]["ok"],self.bank()["last_try"]["why"]))
    def test_a_disconnect_during_a_sync_wins(self):
        self.connect(); before,last = self.records(),self.get("owner","ledger/screen")["imported"]
        self.held(); self.post_now("disconnect",200); self.go.set(); self.done()
        self.assertEqual((False,False,None),tuple(self.bank()[k] for k in ("connected","running","last_try")))
        self.assertEqual(before,self.records()); self.assertEqual(last,self.get("owner","ledger/screen")["imported"])
        self.assertEqual(["times"],list(json.loads(bank.file().read_text())))
    def test_once_in_five_minutes(self):
        self.connect(); self.act("sync",429); self.clock += bank.PAUSE-1; self.act("sync",429); self.clock += 1; self.act("sync")
    def test_twenty_in_a_day(self):
        self.connect(); first = self.clock
        for _ in range(19): self.sync()
        self.assertEqual(bank.iso(first+bank.DAY),self.bank()["sync_from"]); self.sync(429)
        self.act("disconnect"); n = len(self.asked)
        self.assertIn("20 times",self.connect(429)["detail"]); self.assertEqual(n,len(self.asked))      # the token is not used up
        self.clock = first+bank.DAY; self.connect()
    def test_the_timer(self):
        bank.tick(); self.assertEqual([],self.asked)
        self.connect(); n = len(self.asked)
        self.clock += bank.EVERY-1; bank.tick(); self.done(); self.assertEqual(n,len(self.asked))
        self.clock += 1; bank.tick(); self.done(); self.assertEqual(n+1,len(self.asked)); self.assertEqual(bank.iso(self.clock),self.bank()["last_good"])
        self.given = lambda r:httpx.Response(500); self.clock += bank.EVERY; bank.tick(); self.done()
        self.clock += 60; bank.tick(); self.done(); self.assertEqual(n+2,len(self.asked))      # since the last try, good or not
        self.act("disconnect"); self.clock += bank.EVERY; bank.tick(); self.assertEqual(n+2,len(self.asked))
    def test_the_timer_runs_and_survives_a_fault(self):
        seen = []
        def look(): seen.append(threading.current_thread() is threading.main_thread()); raise OSError("made up")
        async def a_while():
            task = asyncio.create_task(bank.forever()); await asyncio.sleep(.2); task.cancel()
        with patch.object(bank,"LOOK",.01),patch.object(bank,"tick",look),redirect_stderr(io.StringIO()): asyncio.run(a_while())
        self.assertGreater(len(seen),1); self.assertNotIn(True,seen)      # never on the event loop's thread

class AfterTheBank(BankCase):
    """BANK-7."""
    OLD = {shape.RECORDS:dict(accounts={},transactions={"old":dict(id="old",accountId="a0",amount="1.00",date="2026-12-01")})}
    def bring(self,files,code=200,**more):
        r = self.post("owner","ledger/import",records=shape.write(files),**more); self.assertEqual(r.status_code,code,r.text); return r.json()
    def test_an_older_copy_no_longer_replaces_the_records(self):
        self.bring(self.OLD)
        self.given = lambda r:httpx.Response(500); self.connect()
        newer = {shape.RECORDS:dict(accounts={},transactions=dict(self.OLD[shape.RECORDS]["transactions"],two=dict(id="two",accountId="a0",amount="2",date="2026-12-02")))}
        self.bring(newer,replace=True); self.bring(self.OLD,replace=True)      # no sync has succeeded yet
        self.given = None; self.assertTrue(self.sync()["last_try"]["ok"]); held = self.records()
        for more in ({},dict(replace=True)): self.assertIn("from the bank",self.bring(self.OLD,409,**more)["detail"])
        self.assertEqual("same",self.bring(held)["result"]); self.assertEqual(held,self.records())
        self.act("disconnect"); self.bring(self.OLD,409,replace=True)
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); copy = folder.name+"/copy.db"
        recovery.check(self.path,copy); self.path = os.environ["ATLAS_DB"] = copy
        self.assertFalse(self.bank()["connected"]); self.bring(self.OLD,409,replace=True)

if __name__=="__main__": unittest.main()
