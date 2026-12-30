"""CHAT-01, the conversation, against a pretend OpenAI."""
import os, sqlite3, threading, time, unittest
from unittest.mock import patch
from test_chatgpt import ChatCase as Base      # first, as it loads Atlas
import chat, pauses
from pretend_openai import said

class Case(Base):
    def setUp(self): super().setUp(); self.connect()
    def send(self,text="Hello",id=None,last=0,**more): return self.ok("owner","chat/send",**dict(dict(chat=id,text=text,provider="codex",model="gpt-test",last=last),**more))
    def read(self,id): return self.get("owner","chat/"+id)["messages"]
    def until(self,id,right,seconds=8):
        end = time.time()+seconds
        while not right(m := self.read(id)[-1]) and time.time()<end: time.sleep(.01)
        self.assertTrue(right(m),m)
        return m
    def ended(self,id): return self.until(id,lambda m:m["state"]!="writing")

class Access(Case):
    def test_off_refuses_everything(self):
        with patch.dict(os.environ,ATLAS_CHAT=""):
            for path in ("chat","chat/models","chat/0123456789abcdef","chat/chatgpt/callback"): self.get("owner",path,404)
            for path in ("chat/send","chat/x/retry","chat/x/stop","chat/x/delete","chat/chatgpt/sign-in","chat/chatgpt/sign-out"):
                self.refused(404,"owner",path,**(dict(text="a",provider="codex",model="m",last=0) if path=="chat/send" else dict(provider="codex",model="m",last=0) if "retry" in path else {}))
            self.assertFalse(self.http.get("/v1/health").json()["live_providers"])
        self.assertTrue(self.http.get("/v1/health").json()["live_providers"]); self.assertEqual(self.ai.asked,[])
    def test_nobody_but_the_owner(self):
        id = self.send()["chat"]; self.ended(id)
        self.scoped("agent","read","task","memory","home","worker","report")
        for path in ("chat","chat/models","chat/"+id): self.get("agent",path,403)
        turn = dict(provider="codex",model="m",last=2)
        for path,body in (("chat/send",dict(turn,text="a")),(f"chat/{id}/retry",turn),(f"chat/{id}/stop",{}),(f"chat/{id}/delete",{}),("chat/chatgpt/sign-in",{}),("chat/chatgpt/sign-out",{})): self.refused(403,"agent",path,**body)
        self.assertEqual(len(self.ai.asked),1)
    def test_claude_is_off_and_nothing_goes_elsewhere(self):
        self.assertIn("Anthropic",self.refused(409,"owner","chat/send",text="a",provider="claude",model="m",last=0)); self.assertEqual(self.ai.asked,[])
    def test_signed_out_sends_nothing(self):
        self.ok("owner","chat/chatgpt/sign-out"); self.refused(409,"owner","chat/send",text="a",provider="codex",model="m",last=0); self.assertEqual(self.get("owner","chat")["chats"],[])

class Turns(Case):
    def test_a_conversation_is_kept_and_sent_whole(self):
        id = self.send("My cat is Tom")["chat"]; m = self.ended(id)
        self.assertEqual((m["text"],m["state"],m["tokens_in"],m["tokens_out"],m["provider"],m["model"]),("Pretend answer 1","done",7,3,"codex","gpt-test"))
        self.send("Correction: Tim",id,m["seq"],model="gpt-small"); self.ended(id)
        a,b = self.ai.asked
        self.assertEqual((a["store"],a["stream"],b["model"]),(False,True,"gpt-small")); self.assertFalse({"tools","previous_response_id"}&set(b))
        self.assertEqual(b["input"],[dict(role="user",content="My cat is Tom"),dict(role="assistant",content="Pretend answer 1"),dict(role="user",content="Correction: Tim")])
        self.assertEqual(self.get("owner","chat")["chats"][0]["title"],"My cat is Tom")
    def test_one_request_makes_one_turn(self):
        body = dict(text="Hello",provider="codex",model="gpt-test",last=0)
        one,two = self.ok("owner","chat/send",rid="same",**body),self.ok("owner","chat/send",rid="same",**body)
        self.assertEqual(one,two); self.ended(one["chat"]); self.assertEqual((len(self.ai.asked),len(self.read(one["chat"]))),(1,2))
        self.refused(409,"owner","chat/send",rid="same",**dict(body,text="Other"))
    def test_one_answer_at_a_time_and_no_stale_page(self):
        self.ai.go.clear(); id = self.send()["chat"]; self.until(id,lambda m:m["text"])
        for chat_id,last in ((id,2),(None,0)): self.assertIn("still being written",self.refused(409,"owner","chat/send",chat=chat_id,text="b",provider="codex",model="m",last=last))
        self.refused(409,"owner",f"chat/{id}/delete"); self.ai.go.set(); self.ended(id)
        self.assertIn("somewhere else",self.refused(409,"owner","chat/send",chat=id,text="b",provider="codex",model="m",last=1))
    def test_refuses_text_it_should_not_keep_or_send(self):
        def no(text): return self.refused(422,"owner","chat/send",text=text,provider="codex",model="m",last=0)
        no("my password is Hunter2!x"); no("   "); no("x"*40_001)
        with patch.object(chat,"WHOLE",10): self.assertIn("too long",no("x"*11))
        r = self.http.post("/v1/chat/send",headers={"Authorization":"Bearer "+self.tokens["owner"],"Content-Type":"application/json"},content=b'{"request_id":"u","text":"\\ud800","provider":"codex","model":"m","last":0}')
        self.assertEqual(r.status_code,422); self.assertEqual((self.ai.asked,self.get("owner","chat")["chats"]),([],[]))
    def test_message_text_is_only_in_the_conversation(self):
        id = self.send("Purple elephant")["chat"]; self.ended(id)
        for table in ("audit","request_log"): self.assertNotIn("Purple",str(self.sql(f"SELECT * FROM {table}")))
        self.ok("owner",f"chat/{id}/delete"); self.get("owner","chat/"+id,404); self.assertEqual(self.sql("SELECT * FROM chat_messages"),[])

class Endings(Case):
    def retry(self,id,last,**more): return self.ok("owner",f"chat/{id}/retry",provider="codex",model="gpt-test",last=last,**more)
    def test_an_answer_waits_for_a_slow_save(self):
        """Both when it reads the chat and when it asks once more, right before the message leaves."""
        start,go = chat.start,chat.may_go
        def begin(id):
            with self.slow_save(): start(id); time.sleep(.2)
        with patch.object(chat,"start",begin): id = self.send()["chat"]
        self.assertEqual("done",self.ended(id)["state"])
        asked = threading.Event()
        def ask(id):
            try:
                with self.slow_save(): return go(id)
            finally: asked.set()
        with patch.object(chat,"may_go",ask): self.send("More",id,self.read(id)[-1]["seq"]); self.assertTrue(asked.wait(10))
        self.assertEqual("done",self.ended(id)["state"])
    def test_stop_keeps_the_text_and_the_next_message_sends_it(self):
        self.ai.go.clear(); id = self.send()["chat"]; self.until(id,lambda m:m["text"])
        self.assertEqual(self.ok("owner",f"chat/{id}/stop"),{"stopped":1}); time.sleep(.1); self.ai.go.set(); time.sleep(.1)
        m = self.read(id)[-1]; self.assertEqual((m["state"],m["text"]),("stopped","Pretend answer "))
        self.send("Go on",id,m["seq"]); self.ended(id); self.assertEqual(self.ai.asked[-1]["input"][1]["content"],"Pretend answer ")
    def test_stop_keeps_what_came_since_the_last_save(self):
        with patch.object(chat,"TICK",.6):
            self.ai.go.clear(); id = self.send()["chat"]; time.sleep(.3); self.assertEqual(self.read(id)[-1]["text"],"")
            self.ok("owner",f"chat/{id}/stop"); m = self.until(id,lambda m:m["text"]); self.assertEqual((m["state"],m["text"]),("stopped","Pretend answer "))
    def test_the_stop_for_everything_ends_it(self):
        self.ai.go.clear(); id = self.send()["chat"]; self.until(id,lambda m:m["text"]); self.ok("owner","controls/stop")
        self.assertEqual(self.ended(id)["state"],"stopped"); self.refused(409,"owner","chat/send",text="b",provider="codex",model="m",last=0)
    def test_a_restart_marks_it_and_sends_nothing(self):
        self.ai.go.clear(); id = self.send()["chat"]; self.until(id,lambda m:m["text"]); chat.sweep(); time.sleep(.1)
        m = self.read(id)[-1]; self.assertEqual((m["state"],m["text"],m["why"]),("interrupted","Pretend answer ","Atlas restarted")); self.assertEqual(len(self.ai.asked),1)
    def test_only_the_completed_event_counts(self):
        text = said("Half")[:1]
        for events in (text,text+[dict(type="response.incomplete",response={})],text+[dict(type="response.failed",response=dict(error=dict(code="server_error")))],text+[dict(type="error",code="server_error")]):
            with self.subTest(events[1:]):
                self.ai.answers.append(events); id = self.send()["chat"]; m = self.ended(id); self.assertEqual((m["state"],m["text"]),("failed","Half")); self.assertTrue(m["why"])
        self.assertEqual(len(self.ai.asked),4)
    def test_try_again_is_the_owners_and_replaces_the_failed_answer(self):
        self.ai.answers.append((503,{"error":{"code":"subscription_sharing_usage_unavailable"}}))
        id = self.send()["chat"]; m = self.ended(id); self.assertEqual((m["state"],len(self.ai.asked)),("failed",1))
        self.retry(id,m["seq"]); m = self.ended(id); self.assertEqual(m["state"],"done")
        self.assertEqual(self.ai.asked[-1]["input"],[dict(role="user",content="Hello")]); self.refused(409,"owner",f"chat/{id}/retry",provider="codex",model="m",last=m["seq"])
    def test_line_separators_inside_an_answer_stay(self):
        text = "one\u2028two\u2029three\u0085four 🐈"; self.ai.answers.append(said(text)); self.assertEqual(self.ended(self.send()["chat"])["text"],text)
    def test_a_partial_answer_still_counts_after_a_failed_retry(self):
        self.ai.answers += [said("Half")[:1],(503,{})]; id = self.send()["chat"]; m = self.ended(id); self.retry(id,m["seq"]); m = self.ended(id)
        self.assertEqual(self.ai.asked[-1]["input"],[dict(role="user",content="Hello")])
        self.send("Go on",id,m["seq"]); self.ended(id); self.assertEqual([x["content"] for x in self.ai.asked[-1]["input"]],["Hello","Half","Go on"])
    def test_a_slow_answer_ends(self):
        self.ai.go.clear()
        with patch.object(chat,"LONGEST_TURN",.2): m = self.ended(self.send()["chat"])
        self.assertEqual((m["state"],m["why"]),("failed","It took too long"))
    def test_a_fault_in_atlas_does_not_leave_it_open(self):
        with patch.object(chat,"history",side_effect=[[],RuntimeError]): id = self.send()["chat"]; self.assertEqual(self.ended(id)["state"],"failed")
    def test_signing_out_ends_it(self):
        self.ai.go.clear(); id = self.send()["chat"]; self.until(id,lambda m:m["text"]); self.ok("owner","chat/chatgpt/sign-out"); self.assertEqual(self.read(id)[-1]["state"],"stopped")

class Leaving(Case):
    """Renewing the key takes time. What changed meanwhile counts."""
    def meanwhile(self,change):
        self.clock += 3600
        def once(): self.ai.during = lambda:None; change()
        self.ai.during = once; id = self.send()["chat"]; m = self.ended(id); time.sleep(.05); self.assertEqual(self.ai.asked,[]); return m
    def test_stop(self): self.assertEqual(self.meanwhile(lambda:self.ok("owner","chat/"+self.get("owner","chat")["chats"][0]["id"]+"/stop"))["state"],"stopped")
    def test_stop_for_everything(self): self.assertEqual(self.meanwhile(lambda:self.ok("owner","controls/stop"))["state"],"stopped")
    def test_sign_out(self): self.assertEqual(self.meanwhile(self.leave)["state"],"stopped"); self.leaving.join()
    def test_an_agents_pause(self):
        self.scoped("agent","worker"); m = self.meanwhile(lambda:self.ok("agent","providers/codex/pause",reason="quota",detail="Used up")); self.assertIn("paused",m["why"])

class Paused(Case):
    def test_a_busy_database_loses_no_pause(self):
        self.ai.answers.append((429,{})); real,n = pauses.pause,[]
        def busy(*a):
            n.append(1)
            if len(n)<3: raise sqlite3.OperationalError("database is locked")
            return real(*a)
        with patch.object(pauses,"pause",busy): self.assertEqual(self.ended(self.send()["chat"])["state"],"failed")
        self.assertEqual((len(n),self.get("owner","chat")["ways"][0]["state"]),(3,"paused"))
    def test_payment_and_limits_pause_chat_and_agents(self):
        used = "subscription_sharing_usage_limit_exceeded"
        for answer,reason in (((429,{"error":{"code":used}}),"quota"),([dict(type="response.failed",response=dict(error=dict(code=used)))],"quota"),
                ((403,{"error":{"code":"user_not_eligible"}}),"billing"),((402,{}),"billing"),((503,{"error":{"code":"insufficient_quota"}}),"billing"),((400,{"error":{"code":"Insufficient_Quota"}}),"billing"),((429,{"error":{"code":"something_new"}}),"billing"),((400,{"error":{"code":"insufficient_credits"}}),"billing")):
            with self.subTest(answer):
                self.ai.answers.append(answer); sent = len(self.ai.asked); id = self.send()["chat"]; self.assertEqual(self.ended(id)["state"],"failed")
                end = time.time()+5
                while not (row := self.sql("SELECT paused,resets_at,revision FROM providers WHERE name='codex'")[0])[0] and time.time()<end: time.sleep(.01)
                self.assertEqual(row[:2],(reason,None)); self.assertEqual(self.get("owner","chat")["ways"][0]["state"],"paused")
                self.clock += 8*86400; self.assertIn("paused",self.refused(409,"owner",f"chat/{id}/retry",provider="codex",model="m",last=self.read(id)[-1]["seq"]))
                self.assertEqual(len(self.ai.asked),sent+1); self.ok("owner","providers/codex/resume",revision=row[2])
    def test_an_ordinary_error_does_not_pause(self):
        self.ai.answers.append((400,{"error":{"code":"unsupported_capability","message":"private words"}})); m = self.ended(self.send()["chat"])
        self.assertIn("unsupported_capability",m["why"]); self.assertNotIn("private",m["why"]); self.assertEqual(self.get("owner","chat")["ways"][0]["state"],"ready")

if __name__=="__main__": unittest.main()
