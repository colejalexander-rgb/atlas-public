"""ALERT-01, the sender and its routes, against a pretend Apple and a pretend phone. PUSH-1 to PUSH-6. smoke_push.py has the page. No real phone and no real push service."""
import base64, contextlib, io, json, logging, os, stat, threading, time, unittest
from email.utils import formatdate
from pathlib import Path
from unittest.mock import patch
import httpx, jwt
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient
from api_case import ApiCase, lasting
import alerts, app, push, recovery

MIN,HOUR = 60,3600
HOST = "atlas.example.ts.net"
b64,unb64 = push.b64,push.unb64
def number(text): return ec.derive_private_key(int.from_bytes(unb64(text),"big"),ec.SECP256R1())

class Phone:
    """What an iPhone holds and does: its own key pair, and opening a message by RFC 8291."""
    def __init__(self,name):
        self.key,self.auth = ec.generate_private_key(ec.SECP256R1()),os.urandom(16)
        self.point = push.point(self.key); self.endpoint = f"https://web.push.apple.com/SECRET-{name}"
    def keys(self): return dict(endpoint=self.endpoint,p256dh=b64(self.point),auth=b64(self.auth))
    def open(self,body):
        salt,size,length = body[:16],int.from_bytes(body[16:20],"big"),body[20]
        sender,sealed = body[21:21+length],body[21+length:]
        assert length==65 and len(sealed)<=size and len(body)<=4096
        shared = self.key.exchange(ec.ECDH(),ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),sender))
        secret = push.derive(self.auth,shared,b"WebPush: info\0"+self.point+sender,32)
        text = AESGCM(push.derive(salt,secret,b"Content-Encoding: aes128gcm\0",16)).decrypt(push.derive(salt,secret,b"Content-Encoding: nonce\0",12),sealed,None)
        assert text[-1]==2
        return json.loads(text[:-1])

class PushCase(ApiCase):
    def setUp(self):
        super().setUp(); os.environ["ATLAS_TS_HOST"] = HOST
        self.asked,self.answers = [],{}      # answers: what Apple says to one phone, else 201
        for p in (patch.object(push,"TRANSPORT",httpx.MockTransport(self.apple)),patch.object(push,"_unsaved",None),patch.object(push,"_signed",{})): p.start(); self.addCleanup(p.stop)
        with push.store() as c: pass
    def apple(self,request):
        self.asked.append(request); given = self.answers.get(str(request.url),201)
        if isinstance(given,Exception): raise given
        return given if isinstance(given,httpx.Response) else httpx.Response(given)
    def phone(self,name="one"):
        push.public(); p = Phone(name); p.id = push.add(**p.keys()); return p
    def notice(self,*lines,kind="problem",ago=0):
        self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock-ago,kind,json.dumps(lines))
    def pass_(self,seconds=20): self.clock += seconds; before = len(self.asked); push.tick(); return self.asked[before:]
    def got(self,phone,requests=None): return [phone.open(r.content)["notification"] for r in (self.asked if requests is None else requests) if str(r.url)==phone.endpoint]
    def device(self,phone): return next((d for d in push.status()["devices"] if d["id"]==phone.id),None)

class Secrecy(PushCase):
    def test_the_example_of_rfc_8291(self):
        # Section 5 and appendix A, as printed there.
        text = b"When I grow up, I want to be a watermelon"
        own,phone = number("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"),number("q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94")
        sender = "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8"
        self.assertEqual(sender,b64(push.point(own)))
        self.assertEqual("kyrL1jIIOHEzg3sM2ZWRHDRB62YACZhhSlknJ672kSs",b64(own.exchange(ec.ECDH(),phone.public_key())))
        body = push.encrypt(text,push.point(phone),unb64("BTBZMqHH6r4Tts7J_aSIgg"),own,unb64("DGv6ra1nlYgDCS1FRnbzlw"))
        self.assertEqual(unb64("DGv6ra1nlYgDCS1FRnbzlw")+b"\0\0\x10\0\x41"+unb64(sender)+unb64("8pfeW0KbunFT06SuDKoJH9Ql87S1QUrdirN6GcG7sFz1y1sqLgVi1VhjVkHsUoEsbI_0LpXMuGvnzQ"),body)
        self.assertEqual(144,len(body))
    def test_only_that_phone_can_read_it(self):
        one,two = self.phone(),self.phone("two"); self.notice("pc: web is stopped"); sent = self.pass_(); self.assertEqual(2,len(sent))
        self.assertEqual(dict(title="Atlas: a problem",body="pc: web is stopped",navigate=f"https://{HOST}/",silent=False),self.got(one)[0])
        body = next(r for r in sent if str(r.url)==one.endpoint).content
        with self.assertRaises(InvalidTag): two.open(body)
        outside = b"\n".join(x for r in sent for x in (str(r.url).encode(),str(r.headers).encode(),r.content))
        for word in (b"web is",b"stopped",HOST.encode(),b"atlas.example.ts",b64(one.auth).encode()): self.assertNotIn(word,outside)
    def test_salt_and_key_are_new_each_time(self):
        p = self.phone(); push.trial(p.id); push.trial(p.id); a,b = (r.content for r in self.asked)
        self.assertNotEqual(a[:16],b[:16]); self.assertNotEqual(a[21:86],b[21:86]); self.assertEqual(p.open(a),p.open(b)); self.assertEqual(8030,p.open(a)["web_push"])
    def test_the_signature(self):
        p = self.phone(); self.assertIsNone(push.trial(p.id)); r = self.asked[0]
        kind,t,k = r.headers["authorization"].replace(","," ").split(); self.assertEqual("vapid",kind); k = k.removeprefix("k="); t = t.removeprefix("t=")
        self.assertEqual(push.public(),k); key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),unb64(k))
        self.assertEqual("ES256",jwt.get_unverified_header(t)["alg"])
        self.assertEqual(dict(aud="https://web.push.apple.com",exp=int(self.clock+12*HOUR),sub="mailto:atlas@example.com"),jwt.decode(t,key,algorithms=["ES256"],audience="https://web.push.apple.com",options=dict(verify_exp=False)))
        self.assertEqual(("POST","aes128gcm","86400","high"),(r.method,*(r.headers[h] for h in ("content-encoding","ttl","urgency"))))
    def test_a_signature_is_used_again_but_never_too_long(self):
        p = self.phone(); used = lambda: (push.trial(p.id),self.asked[-1].headers["authorization"])[1]
        first = used(); self.clock += 5*HOUR; self.assertEqual(first,used()); self.clock += HOUR; second = used(); self.assertNotEqual(first,second)
        self.clock -= 3*HOUR; self.assertNotEqual(second,used())      # the clock was put right

class Place(PushCase):
    BAD = ("https://evil.example/x","http://web.push.apple.com/x","https://push.apple.com/x","https://web.push.apple.com.evil.example/x","https://evilpush.apple.com/x","https://web.push.apple.com:8443/x",
           *(f"https://{x}@web.push.apple.com/x" for x in ("u:p","","evil.example\\")),"https://web.push.apple.com/a b","https://web.push.apple.com/x\n","https://evil.example#.push.apple.com","https://evil.example?.push.apple.com","https://.push.apple.com/x","","x"*3000,None)
    def test_another_address_is_not_added(self):
        push.public()
        for bad in self.BAD:
            with self.subTest(bad), self.assertRaisesRegex(push.Trouble,"Apple only"): push.add(**{**Phone("x").keys(),"endpoint":bad})
        self.assertEqual([],push.status()["devices"])
    def test_another_address_is_refused_again_when_sending(self):
        p = self.phone(); data = push.load()
        for bad in self.BAD:
            data["devices"][0]["endpoint"] = bad; push.save(data)
            with self.subTest(bad): self.assertIn("not one of Apple's",push.trial(p.id))
        self.assertEqual([],self.asked)
    def test_no_redirect_is_followed(self):
        p = self.phone(); self.answers[p.endpoint] = httpx.Response(307,headers={"Location":"https://evil.example/x"})
        self.assertIn("(307)",push.trial(p.id)); self.assertEqual(["web.push.apple.com"],[r.url.host for r in self.asked])
    def test_no_proxy_from_the_environment(self):
        real,seen = httpx.AsyncClient,[]
        with patch.object(httpx,"AsyncClient",lambda **k:(seen.append(k),real(**k))[1]): push.trial(self.phone().id)
        self.assertEqual((False,False,10),tuple(seen[0][k] for k in ("trust_env","follow_redirects","timeout")))
    def test_a_key_that_is_none(self):
        push.public(); good = Phone("x").keys()
        for bad in (dict(p256dh="AAAA"),dict(p256dh=b64(b"\4"+b"\1"*64)),dict(p256dh="%%%"),dict(auth="AAAA"),dict(auth=""),dict(auth="é")):
            with self.subTest(bad), self.assertRaisesRegex(push.Trouble,"no usable key"): push.add(**{**good,**bad})
    def test_without_a_private_address_nothing_is_added_or_sent(self):
        p = self.phone(); self.notice("a"); del os.environ["ATLAS_TS_HOST"]; self.assertEqual([],self.pass_())
        with self.assertRaisesRegex(push.Trouble,"https address"): push.add(**Phone("x").keys())

class Right(PushCase):
    def test_a_real_problem_and_its_end(self):
        """From a host's report to the phone, with alerts.py deciding as ever."""
        os.environ["ATLAS_LIVE_STATUS"] = "on"; self.scoped("rep","report"); p = self.phone(); iso = lambda: push.iso(self.clock)
        def report(state):
            self.clock += 1
            self.ok("rep","status/report",reading=dict(id="pc",simulated=False,kind="host",mode="active",last_attempt="success",last_attempt_at=iso(),last_success_at=iso(),max_age_minutes=5,
                payload=dict(condition="up",services=[dict(name="web",state=state)],backup=dict(result="success",completed_at=iso(),restore_verified=True,restore_at=iso()))))
            alerts.tick()
        report("running"); self.assertEqual([],self.pass_()); report("stopped"); self.pass_(); report("running"); self.pass_(11*MIN); report("running"); self.pass_()
        self.assertEqual([("Atlas: a problem","pc: web is stopped",False),("Atlas: over","pc: web is running again",True)],[(n["title"],n["body"],n["silent"]) for n in self.got(p)])
    def test_once_to_each_phone_within_a_minute(self):
        self.assertLess(alerts.EVERY+push.LOOK+push.SECONDS,60+1)
        one,two = self.phone(),self.phone("two"); self.notice("a"); self.assertEqual(2,len(self.pass_()))
        for _ in range(5): self.assertEqual([],self.pass_())
        self.assertEqual((1,1),(len(self.got(one)),len(self.got(two)))); self.notice("b"); self.pass_(); self.assertEqual(["a","b"],[n["body"] for n in self.got(one)])
    def test_several_are_one_message_with_problems_first(self):
        p = self.phone(); self.notice("x is running again",kind="recovery"); self.notice("a","b"); self.notice("gone",kind="unchecked"); self.assertEqual(1,len(self.pass_()))
        n = self.got(p)[0]; self.assertEqual(("Atlas: 2 problems","a\nb\nx is running again\ngone",False),(n["title"],n["body"],n["silent"]))
    def test_what_is_over_is_silent(self):
        for kinds,title in ((("recovery",),"over"),(("unchecked",),"no longer checked"),(("recovery","unchecked"),"news")):
            n = json.loads(push.message([(1,0,k,'["x"]') for k in kinds]))["notification"]; self.assertEqual(("Atlas: "+title,True),(n["title"],n["silent"]))
    def test_none_from_before_and_none_that_is_old(self):
        self.notice("before"); p = self.phone(); self.assertEqual([],self.pass_())
        self.notice("old",ago=6*HOUR); self.assertEqual([],self.pass_()); self.notice("late",ago=5*HOUR); self.pass_(); self.assertEqual(["late"],[n["body"] for n in self.got(p)])
    def test_off_and_on_again_sends_nothing_from_between(self):
        p = self.phone(); push.remove(p.id); self.notice("between"); self.pass_(); p.id = push.add(**p.keys()); self.assertEqual([],self.pass_())
    def test_the_same_phone_twice_is_one(self):
        p = self.phone(); self.notice("a"); self.assertEqual(p.id,push.add(**p.keys())); self.assertEqual(1,len(self.pass_())); self.assertEqual(1,len(push.status()["devices"]))
    def test_five_at_most(self):
        for n in range(5): self.phone(str(n))
        with self.assertRaisesRegex(push.Trouble,"5 phones at most"): push.add(**Phone("x").keys())
    def test_a_long_message_fits(self):
        p = self.phone(); self.notice(*("\U0001f600\"\\\x07"*200 for _ in range(40))); self.pass_(); n = self.got(p)[0]
        self.assertTrue(n["body"].endswith("\nand 35 more")); self.assertEqual("Atlas: 40 problems",n["title"]); self.assertEqual(6,len(n["body"].split("\n")))
    def test_a_line_that_is_no_proper_text_stops_nothing(self):
        p = self.phone(); self.sql("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",self.clock,"problem",'["a\\ud800"]'); self.pass_(); self.assertEqual(1,len(self.got(p)))
    def test_many_notices_do_not_lose_the_place(self):
        p = self.phone(); self.notice("a"); self.pass_()
        self.sql("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<300) INSERT INTO notices(at,kind,lines) SELECT ?,'problem','[\"z\"]' FROM n",self.clock-HOUR)      # and the clock was put back
        self.sql("DELETE FROM notices WHERE id<=(SELECT max(id) FROM notices)-200"); self.pass_(); self.assertEqual("Atlas: 200 problems",self.got(p)[-1]["title"]); self.assertEqual([],self.pass_())
    def test_a_database_put_back_from_a_backup(self):
        for n in range(3): self.notice(f"old {n}")
        p = self.phone(); self.notice("known"); self.pass_(); self.clock += HOUR; self.sql("DELETE FROM notices WHERE id>2"); self.assertEqual([],self.pass_())
        self.notice("new"); self.pass_(); self.assertEqual(["known","new"],[n["body"] for n in self.got(p)]); self.assertEqual([],self.pass_())
        # The same number, but another notice: only what is newer than the last one sent counts.
        self.sql("DELETE FROM notices"); self.notice("old",ago=HOUR); self.notice("older too",ago=HOUR); self.sql("UPDATE notices SET id=id+2"); self.assertEqual([],self.pass_())
    def test_a_backup_put_back_when_there_was_no_notice_yet(self):
        p = self.phone(); self.notice("from before",ago=HOUR); self.assertEqual([],self.pass_()); self.notice("new"); self.pass_(); self.assertEqual(["new"],[n["body"] for n in self.got(p)])

class Failing(PushCase):
    def test_again_after_1_5_and_15_minutes_then_hourly_for_six_hours(self):
        p = self.phone(); self.notice("a"); self.answers[p.endpoint] = 503; start = self.clock; tries = []
        while self.clock<start+9*HOUR:
            if self.pass_(10): tries.append(self.clock-start-10)
        self.assertEqual([0,60,360,1260,4860,8460,12060,15660,19260],tries)
        self.assertIn("(503)",self.device(p)["trouble"]["why"]); self.assertEqual(push.iso(start+10),self.device(p)["trouble"]["since"])
        self.answers.clear(); self.notice("b"); self.pass_(); self.assertEqual("b",self.got(p)[-1]["body"])      # what was too old is not sent
        self.assertIsNone(self.device(p)["trouble"]); self.assertEqual(push.iso(self.clock),self.device(p)["last_good"])
    def test_it_arrives_once_when_apple_is_back(self):
        p = self.phone(); self.notice("a"); self.answers[p.endpoint] = httpx.ConnectError("no network"); self.pass_(); self.assertIn("could not be reached",self.device(p)["trouble"]["why"])
        self.answers.clear(); self.assertEqual([],self.pass_(30)); self.assertEqual(1,len(self.pass_(30))); self.assertEqual([],self.pass_(HOUR))
    def test_a_new_notice_does_not_wait_for_the_next_try(self):
        p = self.phone(); self.notice("a"); self.answers[p.endpoint] = 503
        for wait in (20,60,300): self.pass_(wait)
        self.answers.clear(); self.notice("b"); self.assertEqual(1,len(self.pass_())); self.assertEqual("a\nb",self.got(p)[-1]["body"])
    def test_a_clock_put_back_does_not_stop_the_tries(self):
        p = self.phone(); self.notice("a"); self.answers[p.endpoint] = 503; self.pass_(); self.clock -= 5*HOUR; self.assertEqual(1,len(self.pass_()))
    def test_a_phone_that_hangs_does_not_hold_up_another(self):
        import asyncio
        bad,good = self.phone("bad"),self.phone("good"); there = asyncio.Event()
        async def apple(request):
            if str(request.url)==bad.endpoint: await asyncio.wait_for(there.wait(),5); return httpx.Response(201)      # answered only after the other
            there.set(); return self.apple(request)
        with patch.object(push,"TRANSPORT",httpx.MockTransport(apple)): self.notice("a"); self.pass_()
        self.assertEqual(1,len(self.got(good))); self.assertIsNone(self.device(bad)["trouble"])
    def test_a_damaged_entry_holds_up_no_other_and_repeats_nothing(self):
        for name in sorted(push.FIELDS):
            with self.subTest(name):
                good,bad = self.phone("good"+name),self.phone("bad"+name); data = push.load(); del data["devices"][-1][name]; push.save(data)
                self.notice("a"); self.pass_(); self.pass_(); self.assertEqual(1,len(self.got(good))); self.assertIsNone(self.device(bad)); push.remove(good.id)
    def test_an_error_with_one_phone_does_not_end_the_others(self):
        import asyncio
        bad,good = self.phone("bad"),self.phone("good"); real = push.settle
        async def apple(request): await asyncio.sleep(0 if str(request.url)==bad.endpoint else .1); return self.apple(request)
        def settle(id,why,last=None):
            if id==bad.id: raise OSError("SECRET")
            real(id,why,last)
        with patch.object(push,"TRANSPORT",httpx.MockTransport(apple)), patch.object(push,"settle",settle), contextlib.redirect_stderr(io.StringIO()) as err: self.notice("a"); self.pass_()
        self.assertTrue(self.device(good)["last_good"]); self.assertNotIn("SECRET",err.getvalue())
    def test_taken_counts_even_if_the_answer_breaks_off(self):
        class Broken(httpx.AsyncByteStream):
            async def __aiter__(self): yield b"x"; raise httpx.ReadError("gone")
        p = self.phone(); self.answers[p.endpoint] = httpx.Response(201,stream=Broken()); self.notice("a"); self.pass_()
        self.assertIsNone(self.device(p)["trouble"]); self.assertEqual([],self.pass_(HOUR))
    def test_a_test_message_is_written_down_too(self):
        p = self.phone(); self.answers[p.endpoint] = 500; push.trial(p.id); self.assertIn("(500)",self.device(p)["trouble"]["why"])
        self.answers.clear(); push.trial(p.id); self.assertIsNone(self.device(p)["trouble"]); self.answers[p.endpoint] = 410; self.assertEqual("gone",push.trial(p.id)); self.assertIsNone(self.device(p))
    def test_a_new_notice_starts_the_waits_again(self):
        p = self.phone(); self.notice("a"); self.answers[p.endpoint] = 503
        for wait in (20,60,300): self.pass_(wait)
        self.notice("b"); self.pass_(); self.assertEqual([],self.pass_(50)); self.assertEqual(1,len(self.pass_(10)))
    def test_the_state_is_changed_under_the_lock_only(self):
        p = self.phone(); real,free = push.save,[]
        def look():
            free.append(push._lock.acquire(blocking=False))
            if free[-1]: push._lock.release()
        def save(data): t = threading.Thread(target=look); t.start(); t.join(); real(data)
        with patch.object(push,"save",save):
            self.notice("a"); self.pass_(); push.trial(p.id); push._unsaved = (push.file(),push.load()); self.pass_(); push.remove(p.id)
        self.assertEqual([False]*4,free)
    def test_one_phone_does_not_hold_up_another(self):
        bad,good = self.phone("bad"),self.phone("good"); self.answers[bad.endpoint] = 500; self.notice("a"); self.pass_()
        self.assertEqual(1,len(self.got(good))); self.assertIsNone(self.device(good)["trouble"]); self.assertEqual(1,len(self.pass_(60)))
    def test_a_slow_apple_ends_after_a_while_and_holds_no_lock(self):
        import asyncio
        p,free = self.phone(),[]
        async def slow(request):
            with push.store() as c: c.execute("DELETE FROM planned")      # the database takes a write meanwhile
            free.append(push.status()); await asyncio.sleep(30)
        with patch.object(push,"TRANSPORT",httpx.MockTransport(slow)), patch.object(push,"SECONDS",.2):
            began = time.monotonic(); self.notice("a"); self.pass_(); self.assertLess(time.monotonic()-began,5)
        self.assertEqual(1,len(free)); self.assertIn("too long",self.device(p)["trouble"]["why"])
    def test_a_phone_apple_no_longer_knows_is_taken_off(self):
        for code in (404,410):
            p,other = self.phone(str(code)),self.phone(f"other{code}"); self.answers[p.endpoint] = code; self.notice("a"); self.pass_()
            self.assertIsNone(self.device(p)); self.assertTrue(self.device(other)); self.assertEqual(dict(id=p.id,at=push.iso(self.clock)),push.status()["gone"][-1])
        self.assertNotIn("SECRET-404",push.file().read_text())
    def test_apples_reasons_in_words(self):
        p = self.phone(); at = self.clock
        def said(code,why,date=at): self.answers[p.endpoint] = httpx.Response(code,json=dict(reason=why),headers={"Date":formatdate(date,usegmt=True)}); return push.trial(p.id)
        self.assertIn("wrong by about 3 hours",said(403,"BadJwtToken",at-3*HOUR)); self.assertIn("wrong by about 60 minutes",said(403,"BadJwtToken",at+HOUR)); self.assertIn("Check this computer's clock",said(403,"BadJwtToken"))
        self.assertIn("off and on again",said(400,"VapidPkHashMismatch")); self.assertIn("too many",said(429,"TooManyRequests"))
        self.assertEqual("Apple refused the message (400)",said(400,"<script>words from outside"))
        self.answers[p.endpoint] = httpx.Response(403,content=b"["*9000); self.assertIn("(403)",push.trial(p.id))
    def test_a_full_disk_does_not_repeat_a_message(self):
        p = self.phone(); self.notice("a")
        with patch.object(push,"save",side_effect=OSError("full")), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(1,len(self.pass_()))
            for _ in range(3): self.assertEqual([],self.pass_())
        self.assertNotIn("SECRET",err.getvalue()); self.pass_(); push._unsaved = None; self.assertEqual([],self.pass_(HOUR)); self.assertEqual(1,len(self.got(p)))
    def test_turned_off_while_apple_is_asked(self):
        p = self.phone()
        def off(request): push.remove(p.id); return httpx.Response(503)
        with patch.object(push,"TRANSPORT",httpx.MockTransport(off)): self.notice("a"); self.pass_()
        self.assertEqual(dict(devices=[],gone=[]),push.status())
    def test_the_loop_goes_on_after_a_failure(self):
        import asyncio
        calls = []
        def flaky(): calls.append(1); raise ValueError("SECRET words")
        async def run():
            t = asyncio.create_task(push.forever())
            while len(calls)<3: await asyncio.sleep(.01)
            t.cancel()
        with patch.object(push,"LOOK",.01), patch.object(push,"tick",flaky), contextlib.redirect_stderr(io.StringIO()) as err: asyncio.run(asyncio.wait_for(run(),10))
        self.assertIn("ValueError",err.getvalue()); self.assertNotIn("SECRET",err.getvalue())

class Kept(PushCase):
    def test_a_restored_copy_sends_nothing(self):
        p = self.phone(); self.notice("a"); copy = str(Path(self.path).parent/"elsewhere"/"t.db"); recovery.check(self.path,copy)
        os.environ["ATLAS_DB"] = copy; self.assertEqual([],self.pass_()); self.assertFalse(push.file().exists()); self.assertEqual([],push.status()["devices"])
        os.environ["ATLAS_DB"] = self.path; self.assertEqual(1,len(self.pass_())); self.assertEqual(1,len(self.got(p)))
    def test_without_the_file_nothing_is_read_or_made(self):
        self.notice("a")
        with patch.object(push,"store",side_effect=AssertionError("not needed")): self.assertEqual([],self.pass_())
        self.assertFalse(push.file().exists()); push.public(); self.assertEqual([],self.pass_())
    def test_the_file_is_private_and_nothing_else_holds_a_secret(self):
        records = []; handler = logging.Handler(); handler.emit = lambda r: records.append(r.getMessage())
        root = logging.getLogger(); level = root.level; root.addHandler(handler); root.setLevel(logging.DEBUG); self.addCleanup(root.setLevel,level); self.addCleanup(root.removeHandler,handler)
        p = self.phone(); self.answers[p.endpoint] = 503; self.notice("a"); out = io.StringIO()
        with contextlib.redirect_stderr(out), contextlib.redirect_stdout(out): self.pass_(); push.trial(p.id)
        self.assertEqual(0o600,stat.S_IMODE(push.file().stat().st_mode)); folder = push.file().parent; self.assertEqual(["push.json"],[x.name for x in folder.glob("push*")])
        whole = b"".join(x.read_bytes() for x in folder.glob("t.db*")); shown = lasting(json.dumps(push.status()))+out.getvalue()+"\n".join(records)
        for secret in ("SECRET-one",b64(p.auth),b64(p.point),push.load()["key"],"PRIVATE KEY"): self.assertNotIn(secret.encode(),whole); self.assertNotIn(secret,shown)
    def test_the_key_stays_the_same(self):
        first = push.public(); self.phone(); self.assertEqual(first,push.public()); self.assertEqual(65,len(unb64(first)))
    def test_a_damaged_file_means_off(self):
        for name in ("devices","gone","sent"): self.phone(); push.file().write_text(json.dumps({**push.load(),name:5})); self.assertEqual([],push.load()[name])
        for name,value in (("trouble",5),("last",[2**70,1]),("next","x")):
            self.phone(); data = push.load(); data["devices"][0][name] = value; push.save(data); self.assertEqual([],push.status()["devices"])
        p = self.phone(); push.file().write_text("{"); self.notice("a"); self.assertEqual([],self.pass_())
        with self.assertRaisesRegex(push.Trouble,"key has changed"): push.add(**p.keys())
        push.public(); push.add(**p.keys()); self.assertEqual(1,len(push.status()["devices"]))
        push.file().write_text(json.dumps({**push.load(),"key":"damaged"})); self.assertEqual([],push.status()["devices"]); self.assertEqual(65,len(unb64(push.public())))
    def test_adding_fails_openly_when_the_disk_is_full(self):
        push.public()
        with patch.object(push.os,"replace",side_effect=OSError("full")), self.assertRaises(OSError): push.add(**Phone("x").keys())
        self.assertEqual([],push.status()["devices"]); self.assertEqual(1,len(list(push.file().parent.glob("push*"))))
    def test_only_the_id_removes(self):
        p = self.phone(); self.assertFalse(push.remove("x")); self.assertTrue(push.remove(p.id)); self.assertFalse(push.remove(p.id))
        with self.assertRaises(KeyError): push.trial(p.id)
    def test_the_running_server_sends_by_itself(self):
        p = self.phone(); self.notice("a")
        with patch.object(push,"LOOK",.02), TestClient(app.app,base_url="http://localhost"):
            end = time.time()+5
            while not self.device(p)["last_good"] and time.time()<end: time.sleep(.01)
        self.assertEqual(["a"],[n["body"] for n in self.got(p)]); n = len(self.asked); self.notice("b"); time.sleep(.1); self.assertEqual(n,len(self.asked),"It ends with the server")

class Routes(PushCase):
    def on(self,phone,code=200,**more):
        r = self.post("owner","push/devices",**phone.keys(),**more); self.assertEqual(code,r.status_code,r.text); return r.json()
    def test_on_test_and_off(self):
        first = self.get("owner","push"); self.assertEqual((True,[],[],5),tuple(first[k] for k in ("ready","devices","gone","most"))); self.assertEqual(65,len(unb64(first["key"])))
        p = Phone("one"); p.id = self.on(p)["id"]; self.assertEqual([p.id],[d["id"] for d in self.get("owner","push")["devices"]])
        self.assertEqual(dict(sent=True,why=None),self.ok("owner","push/test",id=p.id)); self.assertEqual("Atlas: test",self.got(p)[0]["title"])
        self.answers[p.endpoint] = 503; self.assertIn("(503)",self.ok("owner","push/test",id=p.id)["why"])
        self.answers[p.endpoint] = 410; self.assertIn("taken off",self.ok("owner","push/test",id=p.id)["why"]); self.refused(404,"owner","push/test",id=p.id)
        now = self.get("owner","push"); self.assertEqual(([],[p.id]),(now["devices"],[g["id"] for g in now["gone"]]))
        self.on(p); self.assertEqual([],self.get("owner","push")["gone"])
        for known in (True,False): self.assertEqual(known,self.ok("owner",f"push/devices/{p.id}/remove")["removed"])
        self.assertEqual(["push:off","push:on","push:on"],[a["action"] for a in self.get("owner","audit?kind=events") if a["action"].startswith("push")])
    def test_only_the_owner(self):
        self.scoped("helper","read","task","memory","home","report"); self.scoped("maker","worker"); p = self.phone(); before = push.file().read_text()
        for who in ("helper","maker"):
            self.get(who,"push",403); self.refused(403,who,"push/devices",**Phone("x").keys()); self.refused(403,who,"push/test",id=p.id); self.refused(403,who,f"push/devices/{p.id}/remove")
        self.assertEqual(401,self.http.get("/v1/push").status_code); self.assertEqual(before,push.file().read_text()); self.assertEqual([],self.asked)
    def test_no_answer_holds_a_secret(self):
        p = Phone("one"); said = json.dumps([self.get("owner","push"),self.on(p),self.get("owner","push"),self.ok("owner","push/test",id=push.name(p.endpoint)),self.get("owner","audit?kind=events"),self.get("owner","overview")])
        bad = self.refused(422,"owner","push/devices",**{**p.keys(),"endpoint":"https://evil.example/SECRET-one"})
        for secret in ("SECRET-one",p.keys()["auth"],p.keys()["p256dh"],"PRIVATE"): self.assertNotIn(secret,said+bad)
        self.assertNotIn(b"SECRET-one",b"".join(x.read_bytes() for x in push.file().parent.glob("t.db*")))
    def test_a_new_address_takes_the_place_of_the_old_one(self):
        old,new = Phone("old"),Phone("new"); self.get("owner","push")
        for n in range(4): self.on(Phone(str(n)))
        id = self.on(old)["id"]; self.assertIn("5 phones",self.on(new,422)["detail"]); made = self.on(new,instead=id)["id"]
        now = [d["id"] for d in push.status()["devices"]]; self.assertEqual((5,True,False),(len(now),made in now,id in now)); self.assertEqual(made,self.on(new,instead=made)["id"]); self.assertEqual(5,len(push.status()["devices"]))
    def test_the_disk_is_full(self):
        p = self.phone()
        with patch.object(push,"save",side_effect=OSError("full")):
            for path,body in ((f"push/devices/{p.id}/remove",{}),("push/devices",Phone("x").keys())): self.assertIn("nothing was changed",self.refused(503,"owner",path,**body))
        self.assertEqual([p.id],[d["id"] for d in push.status()["devices"]]); push.file().unlink()
        with patch.object(push,"save",side_effect=OSError("full")): self.get("owner","push",503)
    def test_an_atlas_without_a_private_address_makes_nothing(self):
        del os.environ["ATLAS_TS_HOST"]; now = self.get("owner","push"); self.assertEqual((False,None),(now["ready"],now["key"])); self.assertFalse(push.file().exists())
    def test_the_notices_say_where_they_went(self):
        said = lambda: (lambda a:(a["delivery"],[(n["delivery"],n["phones"]) for n in a["notices"]]))(self.get("owner","overview")["alerts"])
        self.notice("a"); self.assertEqual(("page",[("page",0)]),said()); one = self.phone(); self.phone("two"); self.assertEqual(("phone",[("page",0)]),said())
        self.answers[one.endpoint] = 503; self.notice("b"); self.pass_(); self.assertEqual(("phone",[("phone",1),("page",0)]),said())
        self.answers.clear(); self.pass_(60); self.assertEqual(("phone",[("phone",2),("page",0)]),said())
        os.environ["ATLAS_PRACTICE"] = "off"; self.assertEqual(("phone",[("phone",2),("page",0)]),said())
        self.sql("UPDATE notices SET at=at-1"); self.assertEqual(("phone",[("page",0),("page",0)]),said())      # the same numbers in another database
    def test_the_overview_answers_whatever_push_json_is(self):
        said = lambda: (lambda a:(a["delivery"],[n["phones"] for n in a["notices"]]))(self.get("owner","overview")["alerts"])
        p = self.phone(); self.notice("a"); self.pass_(); self.assertEqual(("phone",[1]),said()); held = push.load()
        for odd in ([[1,2]],[5],[["a","b","c"]],"x",[None]):
            push.save({**held,"sent":odd,"gone":odd}); self.assertEqual(("phone",[0]),said()); self.assertEqual([],self.get("owner","push")["gone"])
            self.notice("b"); self.assertEqual(1,len(self.pass_())); self.assertEqual([],self.pass_()); self.sql("DELETE FROM notices WHERE id>1"); self.clock += 1      # it rings once
        for text in ("{","[]","\xff"): push.file().write_bytes(text.encode("latin-1")); self.assertEqual(("page",[0]),said())
        for odd in (5,[1],["a","b"]): push.save({**held,"devices":[{**held["devices"][0],"tried":odd}]}); self.assertEqual([],self.get("owner","push")["devices"])
        push.file().unlink(); push.file().mkdir()      # there, but no program can read it as a file
        self.assertEqual(("page",[0]),said()); self.assertIn("list of phones",self.get("owner","push",503)["detail"])
    def test_what_waits_is_said(self):
        p = self.phone(); waits = lambda:self.device(p)["waiting"]; self.answers[p.endpoint] = 503; push.trial(p.id); self.assertFalse(waits())      # a test is not tried again
        self.notice("a"); self.pass_(); self.assertTrue(waits()); self.clock += 7*HOUR; self.assertFalse(waits()); self.assertTrue(self.device(p)["trouble"])
    def test_a_test_needs_the_private_address_too(self):
        p = self.phone(); del os.environ["ATLAS_TS_HOST"]; self.assertIn("no private https address",self.ok("owner","push/test",id=p.id)["why"]); self.assertEqual([],self.asked)
    def test_a_real_one_rings_even_if_a_sample_has_its_name(self):
        self.sql("INSERT INTO services(id,revision,name,simulated,added,kind) VALUES('pc',1,'pc',0,0,'web')")
        self.sql("INSERT INTO resolvers(name,actor,at,simulated,answering,api_ok,blocking) VALUES('pc','x',0,1,1,1,'on')")
        p = self.phone(); self.notice("pc is down"); self.pass_(); self.assertEqual(["pc is down"],[n["body"] for n in self.got(p)])
    def test_a_sample_never_rings(self):
        p = self.phone(); self.notice("sample-computer: web is stopped"); self.assertEqual([],self.pass_()); self.notice("sample-computer is down","pc is down"); self.pass_()
        self.assertEqual(["pc is down"],[n["body"] for n in self.got(p)]); self.assertEqual([],self.pass_())
    def test_the_manifest(self):
        r = self.http.get("/manifest.webmanifest"); self.assertEqual((200,"application/manifest+json"),(r.status_code,r.headers["content-type"])); self.assertEqual(("Atlas","standalone","/"),tuple(r.json()[k] for k in ("name","display","start_url")))

if __name__=="__main__": unittest.main()
