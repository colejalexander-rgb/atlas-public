"""CHAT-01, the connection to ChatGPT, against a pretend OpenAI."""
import json, logging, os, sqlite3, stat, threading, time, unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from api_case import ApiCase
import chat, chatgpt
from pretend_openai import FOREIGN, OpenAI

class ChatCase(ApiCase):
    def setUp(self):
        super().setUp()
        self.ai = OpenAI(lambda:self.clock); self.addCleanup(self.ai.server_close); self.addCleanup(self.ai.shutdown); self.addCleanup(self.ai.go.set)
        for p in (patch.dict(os.environ,ATLAS_CHAT="on"),patch.object(chatgpt,"AUTH",self.ai.url),patch.object(chatgpt,"API",self.ai.url+"/v1"),patch.object(chat,"TICK",.02)):
            p.start(); self.addCleanup(p.stop)
        chatgpt._waiting.clear(); self.addCleanup(self.quiet)
    def quiet(self):
        """Nothing is still being written when the database goes."""
        self.ai.go.set(); chat._last and chat._last.result(20)
        with chatgpt._renewing: pass      # Stop ends an answer, not a key renewal under way, which still saves its file
    def leave(self):
        """Sign out while OpenAI is still answering something else. It waits for that, so it needs a thread of its own."""
        self.ai.during = lambda:None; self.left = []; before = chatgpt._outs
        self.leaving = threading.Thread(target=lambda:self.left.append(self.ok("owner","chat/chatgpt/sign-out"))); self.leaving.start()
        end = time.time()+5
        while (chatgpt.load().get("refresh") or chatgpt._outs==before) and time.time()<end: time.sleep(.01)
        time.sleep(.05)
    def begin(self,**body): return self.ok("owner","chat/chatgpt/sign-in",**body)["address"]
    def back(self,status=200,/,**params):
        r = self.http.get("/v1/chat/chatgpt/callback",params=params)
        self.assertEqual(r.status_code,status,r.text)
        return r.text
    def connect(self): return self.back(**self.ai.approve(self.begin()))

class SignIn(ChatCase):
    def test_the_address_asks_for_what_openai_wants(self):
        q = {k:v[0] for k,v in parse_qs(urlsplit(self.begin()).query).items()}
        self.assertEqual((q["client_id"],q["agent_name_hint"],q["response_type"],q["code_challenge_method"],q["resource"]),("dynamic_agent_client","Atlas","code","S256",self.ai.url+"/v1"))
        self.assertEqual(q["redirect_uri"],"http://127.0.0.1:8876/v1/chat/chatgpt/callback")
        self.assertIn("chatgpt.tokens.use.direct",q["scope"].split()); self.assertTrue(q["ext_agent_host_id"].startswith("urn:uuid:"))
    def test_signs_in_and_keeps_the_client_id_and_host(self):
        first = parse_qs(urlsplit(self.begin()).query)["ext_agent_host_id"]
        self.assertIn("ChatGPT is connected",self.connect())
        self.assertEqual(self.get("owner","chat")["ways"][0]["account"]["name"],"someone@example.com")
        again = parse_qs(urlsplit(self.begin()).query)
        self.assertEqual((again["client_id"],again["ext_agent_host_id"]),(["app_test"],first)); self.assertIn("id_token_hint",again); self.assertNotIn("agent_name_hint",again)
    def test_a_state_works_once_and_for_ten_minutes(self):
        got = self.ai.approve(self.begin()); self.back(**got); self.back(400,**got)
        got = self.ai.approve(self.begin()); self.clock += 601; self.back(400,**got)
        got = self.ai.approve(self.begin()); self.back(400,**{**got,"state":"another"}); self.back(400)
    def test_a_refusal_at_openai_asks_for_no_keys(self):
        q = self.ai.approve(self.begin()); self.back(400,state=q["state"],error="access_denied")
        self.assertEqual(self.ai.forms,[]); self.assertIsNone(chatgpt.account())
    def test_refuses_a_false_identity(self):
        at = int(self.clock)
        for claims in ({"iss":"https://else.example"},{"aud":"someone-else"},{"exp":at-60},{"iat":at+600},{"nonce":"another"},{"sub":""},{"azp":"someone-else"}):
            with self.subTest(claims): self.ai.claims = claims; self.back(400,**self.ai.approve(self.begin())); self.assertIsNone(chatgpt.account())
        self.ai.claims,self.ai.signer = {},FOREIGN
        self.back(400,**self.ai.approve(self.begin())); self.assertIsNone(chatgpt.account())
    def test_refuses_without_the_permission_or_a_client_id(self):
        self.ai.scope = "openid"; self.back(400,**self.ai.approve(self.begin()))
        self.ai.scope = None; got = self.ai.approve(self.begin()); del got["client_id"]; self.back(400,**got)
        self.assertIsNone(chatgpt.account())
    def test_refuses_another_account_or_client(self):
        self.connect(); self.back(400,**{**self.ai.approve(self.begin()),"client_id":"app_else"})
        self.ai.claims = {"sub":"person-2"}; self.back(400,**self.ai.approve(self.begin()))
        self.refused(409,"owner","chat/chatgpt/sign-in",other=True)
        self.ok("owner","chat/chatgpt/sign-out"); self.back(**self.ai.approve(self.begin(other=True)))
        self.assertTrue(chatgpt.account())
    def test_only_so_many_wait(self):
        first = self.ai.approve(self.begin())
        for _ in range(chatgpt.WAITING): self.begin()
        self.back(400,**first)

class Keys(ChatCase):
    def setUp(self): super().setUp(); self.connect()
    def renewals(self): return sum(f["grant_type"]=="refresh_token" for f in self.ai.forms)
    def test_renewed_once_however_many_ask(self):
        self.assertEqual(chatgpt.key(),"access-1"); self.clock += 3400; got = []
        ts = [threading.Thread(target=lambda:got.append(chatgpt.key())) for _ in range(8)]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual((set(got),len(got),self.renewals()),({"access-2"},8,1))
        form = self.ai.forms[-1]; self.assertEqual((form["client_id"],form["resource"]),("app_test",self.ai.url+"/v1")); self.assertNotIn("scope",form)
    def test_a_refused_key_is_renewed_once(self):
        self.ai.valid = "changed"; self.assertEqual([m["id"] for m in self.get("owner","chat/models")["models"]],["gpt-test","gpt-small"]); self.assertEqual(self.renewals(),1)
    def test_an_ended_sign_in_asks_for_a_new_one(self):
        self.clock += 3600; self.ai.refresh = "changed"
        self.assertIn("Sign in",self.get("owner","chat/models",409)["detail"]); self.assertIsNone(chatgpt.account())
    def test_an_outage_keeps_the_sign_in(self):
        self.clock += 3600; self.ai.token_status = 503; self.get("owner","chat/models",409); self.assertTrue(chatgpt.account())
        self.ai.token_status = 200; self.get("owner","chat/models")
    def test_the_file_is_private_and_nothing_else_holds_a_key(self):
        held = json.loads(chatgpt.file().read_text()); self.assertEqual(stat.S_IMODE(chatgpt.file().stat().st_mode),0o600)
        folder = chatgpt.file().parent; self.assertEqual([p.name for p in folder.glob("chatgpt*")],["chatgpt.json"])
        whole = b"".join(p.read_bytes() for p in folder.glob("t.db*"))
        for name in ("access","refresh","id_token","email"): self.assertNotIn(held[name].encode(),whole)
        shown = json.dumps(self.get("owner","chat")); self.assertNotIn(held["access"],shown); self.assertNotIn(held["refresh"],shown)
    def test_the_server_log_leaves_out_the_code(self):
        log = logging.getLogger("uvicorn.access")
        def shown(path): return bool(log.filter(logging.LogRecord("uvicorn.access",20,"",0,'%s - "%s %s HTTP/%s" %d',("127.0.0.1:1","GET",path,"1.1",200),None)))
        self.assertFalse(shown(chatgpt.BACK+"?code=x")); self.assertTrue(shown("/v1/chat"))
    def test_sign_out_ends_it_there_and_here(self):
        self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":True})
        self.assertEqual((self.ai.revoked[0]["token"],self.ai.revoked[0]["client_id"]),("refresh-1","app_test"))
        self.assertEqual(set(json.loads(chatgpt.file().read_text())),{"host","client","sub"})
    def test_sign_out_says_when_openai_did_not_confirm(self):
        self.ai.revoke_status = 503; self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":False}); self.assertIsNone(chatgpt.account())
    def test_a_damaged_file_means_signed_out(self):
        chatgpt.file().write_text("{"); self.assertIsNone(chatgpt.account()); self.connect(); self.assertTrue(chatgpt.account())
    def test_a_slow_openai_holds_up_nothing_else(self):
        go,seen = threading.Event(),threading.Event()
        def slow(): seen.set(); go.wait(10)
        self.ai.during = slow; self.clock += 3600
        asking = threading.Thread(target=lambda:self.get("owner","chat/models")); asking.start(); self.assertTrue(seen.wait(5))
        try:
            at = time.monotonic(); self.get("owner","chat"); self.ok("owner","tasks",id="one",title="Other work"); self.assertLess(time.monotonic()-at,2)
        finally: go.set(); asking.join()
        go.clear(); seen.clear(); leaving = threading.Thread(target=lambda:self.ok("owner","chat/chatgpt/sign-out")); leaving.start(); self.assertTrue(seen.wait(5))
        try:
            at = time.monotonic(); self.assertEqual(self.get("owner","chat")["ways"][0]["state"],"signed out"); self.ok("owner","tasks",id="two",title="More work"); self.assertLess(time.monotonic()-at,2)
        finally: go.set(); leaving.join()
    def test_signing_out_wins_over_a_sign_in_or_renewal_under_way(self):
        self.clock += 3600; self.ai.during = self.leave; self.get("owner","chat/models",409); self.leaving.join()
        self.assertIsNone(chatgpt.account()); self.assertEqual({r["token"] for r in self.ai.revoked},{"refresh-1","refresh-2"})
        got = self.ai.approve(self.begin()); self.ai.during = self.leave; self.back(400,**got); self.leaving.join()
        self.assertIsNone(chatgpt.account()); self.assertEqual(self.ai.revoked[-1]["token"],"refresh-3")
    def test_signing_in_again_wins_over_a_renewal_under_way(self):
        for status in (200,400):
            with self.subTest(status):
                self.clock += 3600
                def again():
                    self.ai.during = lambda:None; self.ai.token_status = 200; self.connect(); self.held = json.loads(chatgpt.file().read_text()); self.ai.token_status = status
                self.ai.during = again; got = chatgpt.key(); self.ai.token_status = 200
                self.assertEqual(got,self.held["access"]); self.assertEqual(json.loads(chatgpt.file().read_text()),self.held); self.assertEqual(self.ai.revoked,[])
    def test_an_unconfirmed_end_is_not_forgotten(self):
        self.ai.revoke_status = 503
        for _ in range(2): self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":False})
        self.ai.revoke_status = 200; self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":False})
        self.connect(); self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":True})
    def test_an_unconfirmed_end_of_a_renewal_is_told(self):
        self.clock += 3600
        def out():
            self.leave(); end = time.time()+5
            while not self.ai.revoked and time.time()<end: time.sleep(.01)
            time.sleep(.05); self.ai.revoke_status = 503
        self.ai.during = out; self.get("owner","chat/models",409); self.leaving.join(); self.assertEqual(self.left,[{"confirmed":False}])
    def test_signing_out_with_a_busy_database_still_ends_it(self):
        busy = sqlite3.OperationalError("database is locked"); busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
        with patch.object(chat.core,"note",side_effect=busy):      # the page is told, and OpenAI too
            self.assertEqual(self.post("owner","chat/chatgpt/sign-out").status_code,503)
        self.assertEqual(len(self.ai.revoked),1); self.assertEqual(self.ok("owner","chat/chatgpt/sign-out"),{"confirmed":True})
    def test_limits_from_the_key_service_pause_too(self):
        self.clock += 3600
        for status,code,reason in ((429,"subscription_sharing_usage_limit_exceeded","quota"),(403,"user_not_eligible","billing")):
            self.ai.token_status,self.ai.token_error = status,{"error":code}; self.get("owner","chat/models",409); self.assertTrue(chatgpt.account())
            paused,revision = self.sql("SELECT paused,revision FROM providers WHERE name='codex'")[0]; self.assertEqual(paused,reason); self.ok("owner","providers/codex/resume",revision=revision)
    def test_strange_answers_and_files_are_no_crash(self):
        self.clock += 3600
        with patch.object(self.ai,"keys",lambda *a:["odd"]): self.get("owner","chat/models",409)
        for text in ("[]","null","1",'{"refresh":1}','{"refresh":"x","client":"y"}'):
            chatgpt.file().write_text(text); self.assertEqual(self.get("owner","chat")["ways"][0]["state"],"signed out"); self.get("owner","chat/models",409)
        got = self.ai.approve(self.begin()); chatgpt.file().write_text("{"); self.back(**got); self.assertTrue(chatgpt.account())

if __name__=="__main__": unittest.main()
