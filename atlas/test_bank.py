"""FIN-06, the connection to SimpleFIN, against a pretend one. BANK-1, 2, 3, 5, 6 and 7, and FIN-12, no missing weeks. Everything here
is made up. The merge is a small stand-in here, apart from one test and FIN-12: test_bank_merge.py is where the real one is checked."""
import gzip, asyncio, base64, io, json, logging, os, socket, ssl, stat, tempfile, threading, unittest
from datetime import datetime, timedelta, timezone
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import ApiCase, lasting
import bank, recovery, storage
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
        id = f"simplefin::{a['id']}"; accounts[id] = dict(id=id,name=a["name"],ledger=a["balance"],source="simplefin")
        for t in a["transactions"]:
            added += t["id"] not in moved
            moved[t["id"]] = dict(id=t["id"],accountId=id,amount=t["amount"].removeprefix("-") if t["amount"].startswith("-") else "-"+t["amount"],date="2026-12-28",description=t["description"],source="simplefin")
    data.update(accounts=accounts,transactions=moved)
    return {**files,shape.RECORDS:data},dict(accounts=len(accounts),added=added,changed=0,removed=0,missing=0,unsupported=0,warnings=[str(e) for e in result.get("errlist",[])])
def answer(*amounts):
    return dict(errlist=[],accounts=[dict(id="a1",name="Made up checking",balance="100.00",
        transactions=[dict(id=f"t{n}",amount=a,description="Made up shop") for n,a in enumerate(amounts,1)])])

class Wire(httpx.MockTransport):
    """A pretend service whose answer is still to be read, as one from a real connection is."""
    async def handle_async_request(self,request):
        r = await super().handle_async_request(request)
        return httpx.Response(r.status_code,headers=r.headers,stream=httpx.ByteStream(r.content)) if hasattr(r,"_content") else r

class BankCase(ApiCase):
    def setUp(self):
        super().setUp()
        self.asked,self.claimed,self.given,self.data = [],httpx.Response(200,text=ACCESS),None,answer("-4.50")
        for p in (patch.object(bank,"TRANSPORT",Wire(self.pretend)),patch.object(bank.bank_merge,"merge",stand_in)):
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
        at = datetime(2026,12,30,18,tzinfo=timezone.utc).timestamp()
        self.assertEqual("2026-10-02",bank.since(at)); self.connect(); self.assertEqual("2026-11-16",bank.since(at))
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
        self.given = down; self.failed("no connection could be made")
    def test_which_kind_of_failure_it_was(self):
        """Raised as httpx raises them, with the real cause underneath. None of their words is repeated."""
        def because(what,cause):
            what.__cause__ = cause; return what
        for error,words in ((because(httpx.ConnectError(ACCESS),socket.gaierror(-3,ACCESS)),"address was not found"),(because(httpx.ConnectError(ACCESS),ssl.SSLError(1,ACCESS)),"no secure connection"),
                (httpx.ConnectTimeout(ACCESS),"no connection could be made"),(httpx.ReadTimeout(ACCESS),"took too long to answer"),(httpx.RemoteProtocolError(ACCESS),"broke off"),(httpx.ReadError(ACCESS),"broke off"),(httpx.DecodingError(ACCESS),"could not be read")):
            with self.subTest(words):
                def down(request): raise error
                self.given = down; self.failed(words); why = self.bank()["last_try"]["why"]
                for private in (*SECRETS,"://"): self.assertNotIn(private,why)
        def odd(request): raise ValueError(ACCESS)
        err = io.StringIO(); self.given = odd
        with redirect_stderr(err): self.failed("could not ask")
        self.assertEqual("Bank sync failed: ValueError\n",err.getvalue())
    def test_the_last_tries_are_kept(self):
        self.given = lambda r:httpx.Response(500); self.failed("(500)"); self.given = None; self.sync()
        tries = self.bank()["tries"]; self.assertEqual([(True,None),(False,"SimpleFIN did not give the accounts (500)"),(True,None)],[(t["ok"],t["why"]) for t in tries])
        self.assertTrue(all(t["took"]>=0 for t in tries)); self.assertEqual(tries[0]["at"],self.bank()["last_try"]["at"])
        with patch.object(bank,"TRIES",2): self.sync(); self.assertEqual(2,len(self.bank()["tries"]))
        for damaged in ("x",{"a":1},[1,None]): bank.save({**bank.load(),"tries":damaged}); self.assertEqual([],self.bank()["tries"])
        self.act("disconnect"); self.assertEqual([],self.bank()["tries"])
    def test_a_sync_may_wait_longer_than_connecting(self):
        seen = []; real = httpx.Timeout
        with patch.object(bank.httpx,"Timeout",lambda s,connect:(seen.append(s),real(s,connect=connect))[1]):
            self.sync(); self.act("disconnect"); self.clock += bank.PAUSE; self.connect()
        self.assertEqual([bank.SILENCE,30,bank.SILENCE],seen)
    def test_a_huge_answer(self):
        with patch.object(bank,"MOST",100): self.failed("too large")
    def test_a_slow_answer(self):
        async def slow(request): await asyncio.sleep(30)
        with patch.object(bank,"TRANSPORT",Wire(slow)),patch.object(bank,"LONGEST",.2): self.failed("too long")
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
        self.sql("CREATE TRIGGER stop BEFORE INSERT ON ledger_transactions BEGIN SELECT RAISE(ABORT,'made up'); END")
        with redirect_stderr(io.StringIO()): self.failed("could not store")
        self.sql("DROP TRIGGER stop"); self.assertTrue(self.sync()["last_try"]["ok"]); self.assertEqual(2,len(self.records()[shape.RECORDS]["transactions"]))
    def test_an_answer_that_empties_the_records(self):
        with patch.object(bank.bank_merge,"merge",lambda files,*a:({shape.RECORDS:dict(accounts={},transactions={})},{})): self.failed("would empty")

class Onward(BankCase):
    """FIN-15. SimpleFIN sends Atlas to its own accounts address again while the data is not ready."""
    WAITING = dict(errlist=[],accounts=[],connections=[],**{"x-api-message":["Response not ready yet."]})
    def setUp(self):
        super().setUp(); self.connect(); self.asked.clear()
        for p in (patch.object(bank,"PAUSES",(0,0,0,0)),): p.start(); self.addCleanup(p.stop)
    def then(self,*locations,after=None):
        left = list(locations)
        self.given = lambda r:httpx.Response(307,headers={"Location":left.pop(0)},json=self.WAITING) if left else after or httpx.Response(200,json=answer("-4.50","-2.00"))
    def went(self,*locations):
        self.asked.clear(); self.then(*locations); return self.sync()["last_try"]
    def test_it_asks_again_until_the_data_is_there(self):
        """ONWARD-1 and ONWARD-2."""
        beta = "beta-bridge.simplefin.org"; path = httpx.URL(ACCESS).path.rstrip("/")+"/accounts"
        for places in ([f"{path}?version=2&pending=1"],[path,"accounts?more=x"],[f"https://{beta}{path}?start-date=1&version=1"],[f"https://other:sign-in@{HOST}{path}/part-2"],[path+"/?end-date=1&account=a1&balances-only=1&Account=a1&end%2Ddate=2&%20account=3&more=x"],[path]*4):
            with self.subTest(places):
                tried = self.went(*places); self.assertTrue(tried["ok"],tried["why"]); self.assertEqual(len(places)+1,len(self.asked))
                first = self.asked[0]
                for r in self.asked:
                    self.assertEqual(first.headers["authorization"],r.headers["authorization"]); self.assertEqual("https",r.url.scheme); self.assertIn(r.url.host,(HOST,beta))
                    self.assertEqual(dict(first.url.params),{k:v for k,v in r.url.params.items() if k!="more"}); self.assertEqual(len(r.url.params.multi_items()),len(r.url.params))
        self.assertEqual(2,len(self.records()["finance-data"]["transactions"]))
    def test_the_sign_in_goes_nowhere_else(self):
        """ONWARD-1 and ONWARD-5."""
        path = httpx.URL(ACCESS).path.rstrip("/")+"/accounts"; before = self.records()
        for place,says in ((f"https://evil.example{path}?k=hush","evil.example/"),(f"//evil.example{path}","evil.example/"),(f"http://{HOST}{path}","without a secure connection"),(f"https://{HOST}:8443{path}",":8443/"),
                ("/",HOST+"/,"),("/login",HOST+"/login"),(path+"/../../login?next=hush",HOST+"/"),(path+"/%2e%2e/x","…"),(path+"x",HOST+"/"),(f"https://{HOST}.evil.example{path}","evil.example"),(f"https://{HOST}@evil.example{path}","evil.example/"),
                (f"https://evil.example\\@{HOST}{path}","sent Atlas on"),("https://[bad","cannot read"),("https://evil.example/Secret0123456789/"+PASSWORD+"/"+USER,"evil.example/…/…/…"),(f"https://{BASIC.lower().strip(chr(61))}.evil.example/{USER.lower()}","to evil.example/…,"),(f"https://{USER.lower()}.evil.example/",""),("ftp://evil.example/x","without a secure")):
            with self.subTest(place):
                tried = self.went(place); self.assertFalse(tried["ok"]); self.assertEqual(1,len(self.asked)); self.assertIn(says,tried["why"]); self.assertIn("(307)",tried["why"])
                for private in (*SECRETS,BASIC.lower().strip("="),USER.lower(),"hush","Secret","?","://"): self.assertNotIn(private,tried["why"])
                bank.save({k:v for k,v in bank.load().items() if k not in ("times","more")})
        self.assertEqual(before,self.records())
    def test_not_for_ever(self):
        """ONWARD-3 and ONWARD-4."""
        path = httpx.URL(ACCESS).path.rstrip("/")+"/accounts"; before = self.records()
        tried = self.went(*[path]*9); self.assertIn("still getting your bank data ready",tried["why"]); self.assertEqual(5,len(self.asked)); self.assertEqual(before,self.records())
        self.asked.clear(); self.then(path)
        with patch.object(bank,"PAUSES",(30,)),patch.object(bank,"TOGETHER",30+bank.WORTH-1): self.assertIn("still getting",self.sync()["last_try"]["why"])
        self.assertEqual(1,len(self.asked))
        for early in (self.WAITING,{**self.WAITING,**answer("-4.50","-9.00")},{**answer("-9.00"),"x-api-message":"Response NOT READY yet"}):
            self.then(after=httpx.Response(200,json=early)); self.assertIn("still getting",self.sync()["last_try"]["why"]); self.assertEqual(before,self.records())
    def test_each_question_counts_for_the_day(self):
        path = httpx.URL(ACCESS).path.rstrip("/")+"/accounts"; held = lambda:tuple(len(bank.times(bank.load(),k)) for k in ("times","more")); n = held()[0]
        self.went(path,path); self.assertEqual((n+1,2),held())      # one sync, which is one try for upkeep.py
        first = self.clock-1000; bank.save({**bank.load(),"times":[first]*(bank.A_DAY-4)})
        self.assertIn("still getting",self.went(path,path)["why"]); self.assertEqual(2,len(self.asked)); self.assertEqual((bank.A_DAY-3,3),held())
        self.assertEqual(bank.iso(first+bank.DAY),self.bank()["sync_from"]); self.sync(429)
        self.act("disconnect"); self.assertEqual((bank.A_DAY-3,3),held()); self.assertIn("20 times",self.connect(429)["detail"])
    def test_a_disconnect_in_the_pause_ends_it(self):
        path = httpx.URL(ACCESS).path.rstrip("/")+"/accounts"; self.then(path,path); before = self.records(); self.clock += bank.PAUSE
        with patch.object(bank.time,"sleep",lambda s:self.http.post("/v1/bank/disconnect",headers={"Authorization":"Bearer "+self.tokens["owner"]},json={})): self.act("sync")
        self.assertEqual(1,len(self.asked)); self.assertEqual((False,None),(self.bank()["connected"],self.bank()["last_try"])); self.assertEqual(before,self.records())
    def test_a_setup_token_goes_nowhere_else(self):
        self.act("disconnect"); self.clock += bank.PAUSE; self.asked.clear()
        for place in (f"https://beta-bridge.simplefin.org/","/simplefin/claim/"+CLAIM.rsplit("/",1)[1]):
            self.claimed = httpx.Response(302,headers={"Location":place}); says = self.connect(422)["detail"]; self.assertIn("setup token does not go there (302)",says); self.assertNotIn(CLAIM.rsplit("/",1)[1],says)
        self.assertEqual(["POST"]*2,[r.method for r in self.asked])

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

class Packed(BankCase):
    """HARD-12."""
    def packed(self,data,how="gzip"): return lambda r:httpx.Response(200,headers={"Content-Encoding":how},stream=httpx.ByteStream(data))
    def test_asked_for_as_it_is_and_unpacked_no_further_than_the_limit(self):
        self.connect(); self.assertEqual({"identity"},{r.headers["accept-encoding"] for r in self.asked})
        whole = gzip.compress(json.dumps(answer("-4.50","-2.00")).encode()); self.given = self.packed(whole); self.assertTrue(self.sync()["last_try"]["ok"])
        with patch.object(bank,"MOST",1000):
            self.given = self.packed(gzip.compress(b" "*10_000_000)); self.assertIn("too large",self.sync()["last_try"]["why"])
        for data,how,words in ((gzip.compress(whole),"gzip, gzip","could not be read"),(b"not packed","gzip","could not be read"),(whole,"br","could not be read"),(whole[:-9],"gzip","broke off")):
            with self.subTest(how=how,words=words): self.given = self.packed(data,how); self.assertIn(words,self.sync()["last_try"]["why"])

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

A,B = "simplefin:c1:a1","simplefin:c2:b1"
class Gaps(BankCase):
    """FIN-12: two made-up banks with one purchase a day each, and the real merge."""
    def setUp(self):
        super().setUp()
        p = patch.object(bank.bank_merge,"merge",REAL); p.start(); self.addCleanup(p.stop)
        self.first,self.out,self.broken,self.quiet,self.extra,self.errors,self.short = self.clock-20*bank.DAY,set(),set(),{},[],[],None
        self.given = self.serve
    def account(self,id,bank_id,name,start):
        rows,t = [],self.first
        while t<=min(self.clock,self.quiet.get(id,self.clock)):
            if t>=start: rows.append(dict(id=f"{id}-{int(t)//bank.DAY}",amount=f"-{int(t)//bank.DAY%11+1}.00",posted=int(t),description="Made up shop"))
            t += bank.DAY
        return dict(id=id,conn_id=bank_id,name=name,balance="100.00",transactions=rows,**{"balance-date":int(self.clock)})
    def serve(self,request):
        start = int(request.url.params["start-date"]); days = round(self.clock/bank.DAY-start/bank.DAY)
        if self.short and days>50:
            if isinstance(self.short,Exception): raise self.short
            return self.short(start) if callable(self.short) else self.short
        return httpx.Response(200,json=self.said(start))
    def said(self,start):
        known = [("a1","c1","First checking"),("b1","c2","Second checking"),*self.extra]
        return dict(accounts=[self.account(*k,start) for k in known if k[0] not in self.out and k[1] not in self.out],
            connections=[dict(conn_id=c,name=c) for c in ("c1","c2")],
            errlist=[*self.errors,*(dict(code="con.auth",conn_id=c,msg="Sign in again") for c in self.broken)])
    def after(self,days):
        """That many days, with a sync every fourth day and on the last."""
        while days: step = min(4,days); days -= step; self.clock += step*bank.DAY; self.act("sync")
    def leap(self,days): self.clock += (days-1)*bank.DAY; self.after(1)
    def days(self):
        """How many days back each request of the last sync asked."""
        return [round((self.clock//bank.DAY*bank.DAY-int(r.url.params["start-date"]))/bank.DAY) for r in self.asked if r.method=="GET"]
    def last(self): self.asked.clear(); self.sync(); return self.days()
    def held(self,id): return {r["date"] for r in self.records()[shape.RECORDS]["transactions"].values() if r["accountId"]==id}
    def lost(self,id): return len({datetime.fromtimestamp(self.first+n*bank.DAY,timezone.utc).date().isoformat() for n in range(int((self.clock-self.first)//bank.DAY)+1)}-{d for d in self.held(id)})
    def warnings(self): return self.bank()["summary"]["warnings"]
    def reads(self): return json.loads(self.sql("SELECT reads FROM ledger_about")[0][0])
    def day(self,back=0): return datetime.fromtimestamp(self.clock-back*bank.DAY,timezone.utc).date().isoformat()

    def test_a_bank_that_was_left_out_for_eight_weeks_catches_up(self):
        """GAP-2."""
        self.connect(); self.out = {"c2"}; self.after(56); self.assertEqual([44],self.last())      # nothing more is asked for while it is away
        self.out = set(); self.assertEqual([44,63],self.last()); self.assertEqual((0,0),(self.lost(A),self.lost(B)))
        self.assertEqual([],self.warnings()); self.assertEqual([44],self.last())
    def test_a_bank_that_answered_with_an_error_catches_up(self):
        """GAP-1: the account comes back each time, with old rows and a sign-in problem."""
        self.connect(); self.quiet,self.broken = {"b1":self.clock},{"c2"}; since = self.day(); self.after(56)
        self.assertEqual((since,self.day()),(self.reads()[B]["read"],self.reads()[A]["read"]))
        self.quiet,self.broken = {},set(); self.assertEqual([44,63],self.last()); self.assertEqual(0,self.lost(B))
    def test_a_bank_that_sends_nothing_and_reports_nothing(self):
        """GAP-1."""
        self.connect(); self.quiet = {"b1":0}; since = self.day(); self.after(50); self.assertEqual(since,self.reads()[B]["read"])
        self.quiet = {}; self.clock += bank.DAY; self.last(); self.assertEqual(0,self.lost(B))
    def test_a_short_break_needs_one_request(self):
        self.connect(); self.out = {"c2"}; self.after(36); self.out = set(); self.assertEqual([44],self.last()); self.assertEqual(0,self.lost(B))
    def test_a_computer_that_was_off(self):
        self.connect(); self.asked.clear(); self.leap(60); self.assertEqual([44,67],self.days()); self.assertEqual((0,0),(self.lost(A),self.lost(B)))
    def test_a_quiet_account_is_not_behind(self):
        """GAP-1: no purchase for months, and the bank answers for it each time."""
        self.quiet = {"b1":self.clock}; self.connect()
        for _ in range(12): self.leap(10); self.assertEqual([44],self.last()); self.assertEqual([],self.warnings())
        self.quiet = {}; self.first = self.clock; self.after(1); self.assertEqual({self.day()},{max(self.held(B))})
    def test_a_break_longer_than_can_be_asked_for_is_said(self):
        """GAP-5."""
        self.connect(); since = self.clock; self.out = {"c2"}; self.leap(80); self.assertEqual([],self.warnings()); self.leap(20)
        [away] = self.warnings(); self.assertIn("Second checking: not read in full since Dec 28, 2026. Atlas can ask for 89 days only",away)
        self.out = set(); self.assertEqual([44,89],self.last()); [gap] = self.warnings()
        self.assertEqual("Second checking: transactions from Dec 28, 2026 to Jan 8, 2027 may be missing. Atlas can no longer get them from the bank",gap)
        self.assertEqual([44],self.last()); self.assertEqual([gap],self.warnings())       # still said after the next sync
        self.after(29); self.assertEqual([gap],self.warnings()); self.after(1); self.assertEqual([],self.warnings())
        self.assertNotIn("Second checking",str(self.sql("SELECT * FROM audit")))          # GAP-9
    def test_a_closed_account(self):
        """GAP-2 and 5: its bank answers for the others and no longer lists it."""
        self.extra = [("b2","c2","Old savings")]; self.connect(); self.out = {"b2"}; self.leap(60); self.leap(40)
        self.assertEqual([44],self.last()); self.assertEqual([],self.warnings()); self.assertEqual(1,self.bank()["summary"]["missing"])
    def test_an_account_the_owner_left_out(self):
        """GAP-1 and 5."""
        self.connect(); self.choose(B,"ignore"); self.leap(60); self.assertEqual([44],self.last()); self.leap(40); self.assertEqual([44],self.last()); self.assertEqual([],self.warnings())
        self.choose(B,"checking"); self.clock += bank.DAY; self.assertEqual([44,89],self.last()); self.assertIn("Second checking: transactions from",self.warnings()[0])
    def choose(self,id,type):
        version = self.get("owner","ledger/screen")["edit"]["version"]
        self.ok("owner","ledger/edit/change",version=version,change=json.dumps(dict(op="account",id=id,type=type)))
    def test_an_account_atlas_does_not_know_asks_nothing_more(self):
        self.extra = [("x1","c1","Thing")]; self.connect(); self.assertEqual([44],self.last()); self.assertNotIn("simplefin:c1:x1",self.reads())
        self.choose("simplefin:c1:x1","savings"); self.assertEqual([44,89],self.last()); self.assertEqual(0,self.lost("simplefin:c1:x1"))
    def test_a_new_account_brings_all_it_can(self):
        self.connect(); self.leap(70); self.extra = [("n1","c1","New savings")]; self.first = self.clock-80*bank.DAY; self.clock += bank.DAY
        self.assertEqual([44,89],self.last()); self.assertEqual(0,self.lost("simplefin:c1:n1")); self.assertEqual([],self.warnings())
    def test_an_older_database_asks_far_once(self):
        """GAP-3: the column is not there yet, B failed weeks ago and nobody noticed, and an account of the older app never came."""
        self.connect(); self.out = {"c2"}; self.after(50); self.out = set()
        with bank.store() as c:
            files = bank.ledger.held(c); files[shape.RECORDS]["accounts"]["simplefin:c9:o1"] = dict(id="simplefin:c9:o1",name="Older app's",source="simplefin",connectionId="c9",type="depository",subtype="checking",ledger="1",updatedAt="2025-01-01T00:00:00.000Z",syncMissing=True)
            bank.ledger.keep(c,*shape.lay(files)); c.execute("ALTER TABLE ledger_about DROP COLUMN reads")
        storage._initialized = None      # as at the first start of the new version
        self.assertEqual([44,89],self.last()); self.assertEqual((0,0,[]),(self.lost(A),self.lost(B),self.warnings())); self.assertEqual([44],self.last()); self.assertEqual({A,B},set(self.reads()))
    def test_a_bank_that_already_failed_at_the_update(self):
        """GAP-3 and 5: Atlas never saw it answer in full, so its newest row says how far it goes."""
        self.connect(); self.quiet,self.broken = {"b1":self.clock},{"c2"}; self.sql("UPDATE ledger_about SET reads=NULL")
        self.leap(20); self.assertEqual({"seen":self.day(20)},self.reads()[B]); self.assertEqual(1,len(self.warnings()))
        self.leap(75); self.assertIn("not read in full since Dec 28, 2026",self.warnings()[0])
        self.quiet,self.broken = {},set(); self.clock += bank.DAY; self.assertEqual([44,89],self.last()); self.assertIn("transactions from Dec 28, 2026 to",self.warnings()[0]); self.assertNotIn("seen",self.reads()[B])
    def test_damaged_days_are_as_none(self):
        self.connect()
        for bad in ("{broken","[]","7",'{"simplefin:c1:a1":3}','{"simplefin:c1:a1":{"read":"soon","gap":[1]}}','{"simplefin:c1:a1":{"left":[1],"double":{"x":[1]}}}','{"simplefin:c1:a1":{"left":{"x":["2026-01-01","5","2026-01-01","2027-01-01"]}}}'):
            self.sql("UPDATE ledger_about SET reads=?",bad); self.clock += bank.DAY; self.assertEqual([44,89],self.last(),bad); self.assertEqual([44],self.last())
    def test_a_second_request_that_fails_loses_nothing(self):
        """GAP-4."""
        self.connect(); self.out = {"c2"}; self.after(56); self.out = set()
        for short,words in ((httpx.Response(500),"(500)"),(httpx.ConnectError("made up"),"could not be reached"),(httpx.Response(200,text="{broken"),"could not be read"),
                (lambda start:httpx.Response(200,json=dict(accounts=[dict(id=7)])),"text ID")):
            self.short = short; self.clock += bank.DAY; asked = self.last(); self.assertEqual(2,len(asked))
            self.assertTrue(self.bank()["last_try"]["ok"]); self.assertIn(self.day(),self.held(B))
            ask,why = self.warnings(); self.assertIn("Second checking: transactions from before",ask); self.assertIn("once a day",ask); self.assertIn("further back did not work",why); self.assertIn(words,why)
            self.assertEqual([44],self.last()); self.assertEqual([ask],self.warnings())       # not again on the same day, and still said
        self.short = None; self.clock += bank.DAY; self.assertEqual(2,len(self.last())); self.assertEqual((0,[]),(self.lost(B),self.warnings()))
    def older_app(self,off,synced=False):
        """What the older app had: rows of the feed until 3 days ago, and before them an export, off by some days."""
        self.first = self.clock-120*bank.DAY; one = self.account("a1","c1","First checking",0)
        account = dict(id=A,remoteAccountId="a1",connectionId="c1",institution="c1",name="First checking",type="depository",subtype="checking",currency="USD",ledger="100.00",source="simplefin",updatedAt=self.day(8)+"T00:00:00.000Z")
        rows = {}
        for n,t in enumerate(one["transactions"][:-3]):
            fed = n>=74; id = f"{A}:{t['id']}" if fed else f"csv-{n}"
            rows[id] = dict(id=id,accountId=A,amount=t["amount"][1:].removesuffix(".00"),date=datetime.fromtimestamp(t["posted"]+(0 if fed else off*bank.DAY),timezone.utc).date().isoformat(),description="Made up shop",status="posted",source="simplefin" if fed else "history-csv")
        self.ok("owner","ledger/import",records=json.dumps({shape.RECORDS:dict(accounts={A:account},transactions=rows)})); self.out = {"c2"}
        if synced: self.sql("UPDATE ledger_about SET synced=?",bank.iso(self.clock))
        return len(rows)
    def test_the_first_connection_over_older_records(self):
        """GAP-2 and 6: 44 days first, then the longer look, and no purchase twice."""
        for off in (0,-1,1):
            for synced in (False,True):
                with self.subTest(off=off,synced=synced):
                    had = self.older_app(off,synced); self.asked.clear(); self.connect()
                    self.assertEqual((True,[44,89]),(self.bank()["last_try"]["ok"],self.days())); self.assertEqual(had+3,len(self.held_rows(A))); self.assertEqual([],self.warnings()); self.assertTrue(self.left()[0]["say"].startswith("First checking: 43 bank transactions left out, as they seem to be here already."))
                    self.clock += bank.DAY; self.assertEqual([44],self.last()); self.assertEqual([],self.warnings()); self.assertEqual(had+4,len(self.held_rows(A)))
                self.act("disconnect"); self.clock += 2*bank.DAY
                for table in ("ledger_accounts","ledger_transactions","ledger_kept"): self.sql(f"DELETE FROM {table}")
                self.sql("UPDATE ledger_about SET synced=NULL,reads=NULL")
    def left(self): return self.bank()["summary"]["left"]
    def test_what_was_left_out_is_listed_for_a_month(self):
        """GAP-6: with the amount, its day and the day of the row it was taken for, also behind many messages of the bank."""
        self.older_app(1,True); self.errors = [dict(code="con.auth",conn_id=f"z{n}",msg=f"Sign in {n}") for n in range(12)]; self.connect(); [one] = self.left()
        self.assertEqual((43,"Nov 11, 2026: $1.00 out. Here already on Nov 12, 2026"),(len(one["rows"]),one["rows"][0])); self.assertEqual(10,len(self.warnings()))
        self.assertNotIn("First checking",str(self.sql("SELECT * FROM audit"))); self.assertNotIn("left",self.sql("SELECT result FROM audit WHERE action='bank:sync'")[0][0])
        self.after(10); reads = self.reads(); del reads[A]["read"]; self.sql("UPDATE ledger_about SET reads=?",json.dumps(reads)); self.clock += bank.DAY
        self.assertEqual([44,89],self.last()); self.assertEqual([one],self.left())      # found again, and still said first 11 days ago
        self.after(18); self.assertEqual([one],self.left()); self.after(1); self.assertEqual([],self.left())
    def test_one_row_left_out(self):
        self.assertEqual(dict(say="Savings: 1 bank transaction left out, as it seems to be here already. If one is missing from your records, it is in this list",rows=["Oct 3, 2026: $1,234.05 in. Here already on Sep 30, 2026"]),
            bank.bank_reads.left_out("Savings",[["2026-10-03",-123405,"2026-09-30","2026-12-01"]]))
    def test_history_in_a_statement_account(self):
        """GAP-6: both stay, and the page says so for a month."""
        n = self.older_app(0,True)
        with bank.store() as c:
            files = bank.ledger.held(c); data = files[shape.RECORDS]; data["accounts"]["statements:x"] = dict(id="statements:x",name="Old checking",type="depository",subtype="checking",source="statements",currency="USD",ledger="0")
            for r in data["transactions"].values(): r["accountId"] = "statements:x" if r["source"]=="history-csv" else r["accountId"]
            bank.ledger.keep(c,*shape.lay(files))
        self.connect(); said = ["43 transactions from Sep 30, 2026 to Nov 11, 2026 are in both First checking and the statement account Old checking, so they may count twice. Nothing was removed"]
        self.assertEqual((said,[],n+3+43),(self.warnings(),self.left(),len(self.records()[shape.RECORDS]["transactions"]))); self.after(29); self.assertEqual(said,self.warnings()); self.after(1); self.assertEqual([],self.warnings())
    def test_long_account_names_leave_the_warning_whole(self):
        both = {shape.RECORDS:dict(accounts={A:dict(id=A,name="N"*200,source="simplefin"),"s":dict(id="s",name="S"*200,source="statements")},transactions={})}
        today = datetime(2026,12,31).date(); kept,said,_ = bank.bank_reads.settle(both,both,dict(accounts=[]),set(),self.day(44),today,{},self.day(44),double=[[A,"s",12345,"2026-09-30","2026-11-11"]])
        self.assertTrue(bank.clean(said[0]).count("so they may count twice"),said)
    def held_rows(self,id): return [r for r in self.records()[shape.RECORDS]["transactions"].values() if r["accountId"]==id]
    def test_history_without_rows_of_the_feed_asks_44_days_first(self):
        self.older_app(0); self.sql("DELETE FROM ledger_transactions WHERE source='simplefin'"); self.assertEqual(self.day(44),bank.since(self.clock))
    def test_a_second_answer_that_gives_less_is_not_used(self):
        """GAP-4."""
        self.connect(); self.out = {"c2"}; self.after(56); self.out = set()
        def cut(change):
            def give(start): r = self.said(start); change(r); return httpx.Response(200,json=r)
            return give
        for change in (lambda r:r["accounts"].pop(0),lambda r:r["errlist"].append(dict(code="con.auth",conn_id="c1",msg="Made up")),lambda r:r["accounts"][0].update(transactions=[]),lambda r:r["accounts"][1]["transactions"].pop(),
                lambda r:r["errlist"].append(dict(code="act.failed",account_id="b1",msg="Made up"))):
            self.short = cut(change); self.clock += bank.DAY; self.assertEqual(2,len(self.last())); self.assertEqual(0,self.bank()["summary"]["missing"])
            self.assertEqual((0,self.day()),(self.lost(A),self.reads()[A]["read"])); self.assertIn("lacked something",self.warnings()[1]); self.assertGreater(self.lost(B),0)
        self.short = None; self.clock += bank.DAY; self.last(); self.assertEqual(0,self.lost(B))
    def test_an_old_row_of_another_account_does_not_hold_up_the_second_answer(self):
        """GAP-4: a quiet account whose bank gives only 50 days."""
        self.extra = [("q1","c1","Quiet savings")]; self.quiet = {"q1":self.clock}; self.connect(); self.out = {"c2"}; self.after(56); self.out = {"q1x"}
        def give(start):
            r = self.said(start); q = r["accounts"][2]; q["transactions"] = [t for t in q["transactions"] if t["posted"]>self.clock-50*bank.DAY]; return httpx.Response(200,json=r)
        self.short = give; self.assertEqual(2,len(self.last())); self.assertEqual((0,[]),(self.lost(B),self.warnings())); self.assertIn("q1-"+str(int(self.first)//bank.DAY),str(self.records()))
    def test_a_dropped_hold_on_a_quiet_card(self):
        """GAP-1: only a pending row is held, and it goes without a purchase."""
        self.quiet = {"b1":0}; hold = [dict(id="h",amount="-9.00",transacted_at=int(self.clock),pending=True,description="Made up hold")]; real = self.said
        self.said = lambda start:(lambda r:(r["accounts"][1].update(transactions=hold),r)[1])(real(start))
        self.connect(); hold.clear()
        for _ in range(43): self.after(1); self.assertEqual(self.day(),self.reads()[B]["read"])
        self.assertEqual([44],self.last())
    def test_a_shortened_answer_is_not_a_full_one(self):
        """GAP-1: the bank says that it capped the longer request, at 60 days."""
        self.connect(); self.out = {"c2"}; since = self.day(); self.after(81); self.out = set()
        def capped(start): return httpx.Response(200,json={**self.said(int(self.clock-60*bank.DAY)),"errlist":[dict(code="gen.api",msg="The range was capped")]})
        self.short = capped; self.assertEqual([44,88],self.last()); self.assertEqual((since,self.day()),(self.reads()[B]["read"],self.reads()[A]["read"])); self.assertIn("Second checking: transactions from before",self.warnings()[0])
        self.assertGreater(self.lost(B),0); self.assertIn(self.day(59),self.held(B))
        self.after(9); self.assertEqual(self.day(),self.reads()[B]["read"]); self.assertIn("Second checking: transactions from Dec 28, 2026 to",self.warnings()[0]); self.assertEqual([44],self.last())      # it can bring no more, so Atlas stops
    def test_a_shortened_answer_that_does_not_say_so(self):
        """GAP-1: as above, without a notice."""
        self.connect(); self.out = {"c2"}; since = self.day(); self.after(81); self.out = set()
        self.short = lambda start:httpx.Response(200,json=self.said(int(self.clock-60*bank.DAY)))
        self.assertEqual([44,88],self.last()); self.assertEqual(since,self.reads()[B]["read"]); self.assertIn("Second checking: transactions from before",self.warnings()[0])
        self.short = None; self.after(1); self.assertEqual((self.day(),0,[]),(self.reads()[B]["read"],self.lost(B),self.warnings()))      # the next day brings the rest
    def test_an_account_of_an_unknown_kind_does_not_decide(self):
        """GAP-1: neither an impossible date nor a very old row there hides that the others were shortened."""
        self.connect(); self.out = {"c2"}; since = self.day(); self.after(81); self.out = set()
        for posted in (10**15,int(self.clock-88*bank.DAY)):
            with self.subTest(posted):
                other = dict(id="z1",conn_id="c1",name="Made up fund",balance="1.00",transactions=[dict(id="z",amount="1.00",posted=posted,description="Made up")])
                def short(start): said = self.said(int(self.clock-60*bank.DAY)); said["accounts"].append(other); return httpx.Response(200,json=said)
                self.short = short; bank.save({**bank.load(),"wide":0}); self.assertEqual([44,88],self.last())
                self.assertEqual(since,self.reads()[B]["read"]); self.assertEqual(1,len(self.warnings())); self.assertIn("Second checking: transactions from before",self.warnings()[0])
    def late(self,days,quiet=()):
        """A longer answer in which the second bank gives this many days only, after a break of 70. quiet: days back without a row."""
        self.connect(); self.out = {"c2"}; self.after(70); self.out = set(); real = self.account
        def account(id,*more): a = real(id,*more); a["transactions"] = [r for r in a["transactions"] if id!="b1" or not any(x*bank.DAY<=self.clock-r["posted"]<(x+1)*bank.DAY for x in quiet)]; return a
        self.account = account
        def short(start):
            said = self.said(start); b = said["accounts"][1]
            b["transactions"] = [r for r in b["transactions"] if r["posted"]>=self.clock-days*bank.DAY]
            return httpx.Response(200,json=said)
        self.short = short; self.assertEqual([44,77],self.last())
    def test_one_account_with_fewer_days_than_the_others(self):
        """GAP-5."""
        self.late(55); said = self.warnings(); self.assertEqual(1,len(said)); self.assertIn("Second checking: transactions from ",said[0]); self.assertIn("Atlas can no longer get them",said[0])
        gap = self.reads()[B]["gap"]; self.assertEqual((self.day(70),self.day(54)),tuple(gap[:2])); self.assertEqual([44],self.last()); self.assertEqual(said,self.warnings())
        self.after(31); self.assertEqual([],self.warnings()); self.assertNotIn("gap",self.reads()[B])
    def test_a_long_break_and_fewer_days(self):
        """GAP-5: away for longer than can be asked for, and then with 55 days only."""
        self.connect(); self.out = {"c2"}; since = self.day(); self.after(96); self.out = set()
        def short(start): said = self.said(start); b = said["accounts"][1]; b["transactions"] = [r for r in b["transactions"] if r["posted"]>=self.clock-55*bank.DAY]; return httpx.Response(200,json=said)
        self.short = short; self.out = {"c2"}; bank.save({**bank.load(),"wide":0}); self.last(); self.out = set()
        self.sql("UPDATE ledger_about SET reads=json_remove(reads,'$.\"simplefin:c1:a1\"')"); self.assertEqual([44,89],self.last())
        first = min(d for d in self.held(B) if d>since); self.assertEqual([since,first],self.reads()[B]["gap"][:2])
    def test_a_row_that_came_with_a_problem_does_not_end_the_gap(self):
        """GAP-5: the bank reports a problem and still sends its rows of the first day, and is then away for long."""
        self.connect(); since = self.day(); self.quiet,self.broken = {"b1":self.clock+bank.DAY},{"c2"}; self.after(120); self.quiet,self.broken = {},set(); self.last()
        self.assertEqual(since,self.day(120)); first,end = self.reads()[B]["gap"][:2]; self.assertEqual(self.day(119),first); self.assertEqual(self.day(89),end)
        self.assertEqual(set(),{d for d in self.held(B) if first<d<end})
    def test_quiet_accounts_are_not_a_shortened_answer(self):
        """GAP-1: nothing was bought for weeks, and the answer lacks no row that is held."""
        self.quiet = {"a1":0,"b1":0}; real = self.account; at = self.clock-20*bank.DAY
        def account(id,bank_id,name,start): return {**real(id,bank_id,name,start),"transactions":[dict(id=f"{id}-{n}",amount="-3.00",posted=int(t),description="Made up shop") for n,t in enumerate((at,at+32*bank.DAY)) if start<=t<=self.clock]}
        self.account = account; self.connect(); self.asked.clear(); self.leap(40)
        self.assertEqual([44,47],self.days()); self.assertEqual((self.day(),[]),(self.reads()[B]["read"],self.warnings())); self.assertEqual([44],self.last())
    def test_what_counts_as_a_hole(self):
        feed = lambda days,sent:[(f"2026-{d}","simplefin",sent) for d in days]
        old,new = feed(("08-01","08-04","08-09"),False),feed(("10-05","10-10","10-17"),True)
        self.assertEqual(("2026-08-09","2026-10-05"),bank.bank_reads.hole(old+new)); self.assertIsNone(bank.bank_reads.hole(old[:1]+new)); self.assertIsNone(bank.bank_reads.hole(old)); self.assertIsNone(bank.bank_reads.hole([]))
        self.assertIsNone(bank.bank_reads.hole(feed(("05-01",),False)+old+new)); self.assertIsNotNone(bank.bank_reads.hole([("2026-05-01","history-csv",False)]+old+new))
    def test_a_pause_that_is_not_unusual_is_not_named(self):
        self.late(62); self.assertEqual([],self.warnings())
    def test_an_account_that_often_pauses_is_not_named(self):
        self.late(55,range(20,38)); self.assertEqual([],self.warnings())
    def test_a_new_connection_does_not_ask_far_again_the_same_day(self):
        """GAP-2."""
        self.connect(); self.out = {"c2"}; self.after(56); self.out = set(); self.short = httpx.Response(500); self.assertEqual(2,len(self.last()))
        self.act("disconnect"); self.assertEqual({"times","wide"},set(json.loads(bank.file().read_text()))); self.asked.clear(); self.clock += bank.PAUSE; self.connect(); self.assertEqual([44],self.days())
        self.act("disconnect"); self.clock += bank.DAY; self.short = None; self.asked.clear(); self.connect(); self.assertEqual(2,len(self.days())); self.assertEqual(0,self.lost(B))
    def test_a_notice_about_the_length_does_not_ask_for_ever(self):
        """GAP-1: a problem of the whole answer counts, unless only the longer request brings it."""
        notice = dict(code="gen.api",msg="A long range")
        self.connect(); self.out = {"c2"}; self.after(50); self.out = set()
        self.short = lambda start:httpx.Response(200,json={**self.said(start),"errlist":[notice]})
        self.assertEqual([44,57],self.last()); self.assertEqual(self.day(),self.reads()[B]["read"]); self.assertEqual([44],self.last()); self.assertEqual(0,self.lost(B))
        self.errors = [notice]; self.after(2); self.assertEqual(self.day(2),self.reads()[B]["read"])
    def test_a_disconnect_between_the_two(self):
        self.connect(); self.out = {"c2"}; self.after(50); self.out = set(); before = self.records(); real = bank.further
        def ends(*a): bank._ends += 1; return real(*a)
        with patch.object(bank,"further",ends): self.assertEqual([44],self.last())
        self.assertEqual(before,self.records())
    def test_a_clock_that_ran_ahead(self):
        """GAP-8."""
        self.connect(); self.clock += 400*bank.DAY; self.act("sync"); self.clock -= 400*bank.DAY-bank.PAUSE
        self.assertIsNone(self.bank()["sync_from"]); self.assertEqual([],bank.times(bank.load())); self.out = {"c2"}
        n = len(self.asked); bank.tick(); self.done(); self.assertEqual(n+1,len(self.asked)); self.assertEqual(self.day(),self.reads()[B]["read"])
        self.act("sync",429)                                  # the pause counts again
        self.after(56); self.out = set(); self.last(); self.assertGreaterEqual(1,self.lost(B)); self.assertTrue({self.day(n) for n in range(56)}<=self.held(B))
    def test_a_minute_ahead_still_counts(self):
        for ahead,held in ((59,1),(60,1),(61,0),(86400,0)):
            self.assertEqual(held,len(bank.times(dict(times=[self.clock+ahead]))),ahead)
        self.assertEqual(self.clock+30+bank.PAUSE,bank.wait(dict(times=[self.clock+30])))
    def test_a_copy_and_a_disconnect_keep_the_days(self):
        """GAP-9."""
        self.connect(); self.out = {"c2"}; self.after(50); self.act("disconnect"); kept = self.reads(); self.assertEqual({A,B},set(kept)); self.assertNotEqual(kept[A],kept[B])
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        recovery.check(self.path,folder.name+"/copy.db"); self.sql("UPDATE ledger_about SET reads=NULL"); recovery.one(self.path,folder.name+"/copy.db","finance",folder.name+"/one.db")
        self.path = os.environ["ATLAS_DB"] = folder.name+"/one.db"; self.assertEqual(kept,self.reads())
        self.out = set(); self.asked.clear(); self.clock += bank.DAY; self.connect(); self.assertEqual([44,58],self.days()); self.assertEqual(0,self.lost(B))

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
