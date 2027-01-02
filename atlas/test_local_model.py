"""LOCAL-01, the model on the desktop, against a pretend model server on loopback."""
import json, os, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from test_chatgpt import ChatCase      # first, as it loads Atlas
import local_model, recovery

KEY = "made-up-model-key-"+"k"*32
def said(*pieces,finish="stop"):
    events = [dict(choices=[dict(delta=dict(content=p))]) for p in pieces]+[dict(choices=[dict(delta={},finish_reason=finish)]),dict(choices=[],usage=dict(prompt_tokens=5,completion_tokens=2))]
    return "".join(f"data: {json.dumps(e)}\n\n" for e in events)+"data: [DONE]\n\n"

class Model(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self):
        super().__init__(("127.0.0.1",0),Handler); self.asked,self.answers = [],[]
        threading.Thread(target=self.serve_forever,args=(.02,),daemon=True).start()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.asked.append((self.path,self.headers.get("Authorization"),body))
        what = (self.server.answers.pop(0) if self.server.answers else said("From ","home")).encode()
        self.send_response(200); self.send_header("Content-Type","text/event-stream"); self.send_header("Content-Length",str(len(what))); self.end_headers(); self.wfile.write(what)

class Case(ChatCase):
    def setUp(self):
        super().setUp()
        self.model = Model(); self.addCleanup(self.model.server_close); self.addCleanup(self.model.shutdown)
        p = patch.dict(os.environ,ATLAS_MODEL_URL=f"http://127.0.0.1:{self.model.server_port}",ATLAS_MODEL_KEY=KEY,ATLAS_CHAT=""); p.start(); self.addCleanup(p.stop)
        self.scoped("helper","report")
    def switch(self,enabled=True): return self.ok("owner","local",revision=self.get("owner","local")["revision"],enabled=enabled)
    def report(self,state="ready"): return self.ok("helper","local/report",state=state,model="made-up-model")
    def up(self): self.switch(); self.report()
    def send(self,text="Hello",id=None,last=0,provider="local"): return self.ok("owner","chat/send",chat=id,text=text,provider=provider,model="made-up-model",last=last)
    def refuse(self,id=None,last=0,provider="local"): return self.refused(409,"owner","chat/send",chat=id,text="Again",provider=provider,model="made-up-model",last=last)
    def read(self,id): return self.get("owner","chat/"+id)["messages"]
    def ended(self,id):
        chat_last = __import__("chat")._last; chat_last.result(10)
        return self.read(id)[-1]

class Switch(Case):
    def test_off_at_first_and_nothing_is_sent(self):
        v = self.get("owner","local")
        self.assertEqual((v["configured"],v["enabled"],v["state"]),(True,False,"off"))
        self.assertEqual(self.report(),{"wanted":False})
        self.assertIn("switched off",self.refuse()); self.assertEqual(self.model.asked,[])
    def test_the_helper_hears_whether_it_is_wanted(self):
        self.switch(); self.assertEqual(self.report("starting"),{"wanted":True})
        self.ok("owner","controls/stop")
        self.assertEqual(self.report(),{"wanted":False})
    def test_only_a_tailscale_address_with_a_long_key_counts(self):
        for url,right in (("http://100.100.0.0:8878",True),("http://[fd7a:115c:a1e0::2]:8878",True),("http://203.0.113.5:8878",False),("http://8.8.8.8:80",False),
                          ("http://desktop:8878",False),("https://100.100.0.0:8878",False),("http://100.100.0.0",False),("http://x@100.100.0.0:8878",False),("http://100.100.0.0:8878/v1",False)):
            with self.subTest(url=url), patch.dict(os.environ,ATLAS_MODEL_URL=url): self.assertEqual(local_model.configured(),right)
        with patch.dict(os.environ,ATLAS_MODEL_KEY="short"): self.assertFalse(local_model.configured()); self.refused(409,"owner","local",revision=1,enabled=True)
    def test_only_the_owner_switches_and_only_the_helper_reports(self):
        self.scoped("agent","read","task")
        self.get("agent","local",403); self.refused(403,"agent","local",revision=1,enabled=True); self.refused(403,"agent","local/report",state="ready")
        self.refused(403,"helper","local",revision=1,enabled=True); self.get("helper","local",403)
    def test_a_silent_desktop_reads_away(self):
        self.up(); self.clock += local_model.FRESH+1
        self.assertEqual(self.get("owner","local")["state"],"away"); self.assertIn("asleep",self.refuse())
    def test_a_restored_copy_has_it_off(self):
        self.up(); recovery.check(self.path,self.path+".copy"); self.path += ".copy"
        self.assertEqual(self.sql("SELECT enabled,state FROM local_model"),[(0,None)])

class Chat(Case):
    def test_answers_from_the_desktop_with_its_key(self):
        self.up(); id = self.send("My cat is Tom")["chat"]; m = self.ended(id)
        self.assertEqual((m["text"],m["state"],m["provider"],m["tokens_in"],m["tokens_out"]),("From home","done","local",5,2))
        path,key,body = self.model.asked[0]
        self.assertEqual((path,key,body["messages"][1:]),("/v1/chat/completions","Bearer "+KEY,[dict(role="user",content="My cat is Tom")]))
        self.assertEqual(self.ai.asked,[])
    def test_what_was_written_for_home_never_goes_elsewhere(self):
        self.up(); id = self.send()["chat"]; m = self.ended(id)
        with patch.dict(os.environ,ATLAS_CHAT="on"):
            self.connect(); self.assertIn("Start a new chat",self.refuse(id,m["seq"],"codex")); self.assertEqual(self.ai.asked,[])
    def test_a_long_chat_is_refused_before_it_is_sent(self):
        self.up()
        with patch.object(__import__("chat"),"LOCAL_WHOLE",4): self.assertIn("too long",self.refused(422,"owner","chat/send",chat=None,text="Hello",provider="local",model="made-up-model",last=0))
        self.assertEqual(self.model.asked,[])
    def test_chatgpt_stays_off_without_its_own_switch(self):
        self.up(); self.assertIn("ATLAS_CHAT",self.refuse(provider="codex"))
        self.get("owner","chat/models",404); self.refused(404,"owner","chat/chatgpt/sign-in")
        self.assertEqual([(w["name"],w["state"]) for w in self.get("owner","chat")["ways"]],[("codex","off"),("claude","off"),("local","ready")])
    def test_a_half_answer_is_not_shown_as_done(self):
        self.up()
        for what,why in (("data: {\"choices\":[{\"delta\":{\"content\":\"Half\"}}]}\n\n","cut off"),(said("Half",finish="length"),"room"),("data: nonsense\n\n","understand")):
            self.model.answers = [what]; m = self.ended(self.send()["chat"])
            self.assertEqual(m["state"],"failed"); self.assertIn(why,m["why"])
    def test_a_game_between_send_and_leaving_keeps_the_text_here(self):
        self.up(); real = local_model.answer
        async def late(*a):
            self.report("game")
            async for piece in real(*a): yield piece
        with patch.object(local_model,"answer",late): m = self.ended(self.send()["chat"])
        self.assertEqual((m["state"],self.model.asked),("failed",[])); self.assertIn("game",m["why"])

if __name__=="__main__": unittest.main()
