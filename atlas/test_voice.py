"""Spoken requests run through the same checks as the portal, under the microphone's own identity."""
import unittest
from api_case import ApiCase
import voice

class Voice(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("room","read","home","task"); self.scoped("display","read")
    def say(self,text,who="room",code=200,rid=None):
        r = self.post(who,"voice",rid=rid,source="kitchen",heard=text)
        self.assertEqual(r.status_code,code,(text,r.text))
        return r.json()
    def see(self,action):
        rev = self.get("owner","overview")["device"]["revision"]
        self.ok("owner","home",revision=rev,action=action)
    def test_phrases(self):
        for text,intent in (("Atlas, how is everything?","status"),("how old is the last backup","backup"),("what's the project status","progress"),
                            ("turn off the lights","light-off"),("Lights on.","light-on"),("run the movie scene","scene"),("coming home mode","scene"),
                            ("play Sample Film","play"),("start the computer","start"),("restart the PC","restart"),("shut down the desktop","shutdown"),
                            ("add fix the lamp to the backlog","backlog"),("force the computer off","refused"),("turn off the plug","refused"),
                            ("make me a sandwich","unknown")):
            self.assertEqual(voice.understand(text)[0],intent,text)
    def test_status_and_unknown_pc_state(self):
        self.assertIn("unknown",self.say("status")["reply"])
        self.assertIn("reading that Windows is running",self.say("restart the computer",code=409)["detail"])
        self.say("start the computer",code=409)
    def test_restart_needs_approval_in_the_portal_and_an_expired_one_is_refused(self):
        self.see("observe-running")
        first = self.say("restart the computer")
        self.assertEqual((first["done"],self.get("owner","overview")["device"]["state"]),(False,"running"))
        self.assertIn("waiting",self.say("restart the computer")["reply"])
        [a] = self.get("owner","approvals")
        self.ok("owner",f"approvals/{a['id']}/approve",minutes=1)
        self.clock += 61; self.see("observe-running")
        self.assertFalse(self.say("restart the computer")["done"],"expired, so it asks again")
        b = self.get("owner","approvals")[0]
        self.ok("owner",f"approvals/{b['id']}/approve")
        self.assertTrue(self.say("restart the computer")["done"])
        self.assertEqual(self.get("owner","overview")["device"]["state"],"starting")
    def test_a_repeated_command_acts_once(self):
        self.see("observe-off")
        a = self.say("start the computer",rid="same")
        self.assertEqual(self.say("start the computer",rid="same"),a)
        self.assertEqual(len(self.get("owner","overview")["device"]["power"]["history"]),1)
    def test_scopes_apply_and_shut_down_is_not_for_a_microphone(self):
        self.see("observe-running")
        self.say("lights on","display",403)
        self.assertIn("portal",self.say("shut down the computer",code=403)["detail"])
        self.assertTrue(self.say("shut down the computer","owner")["done"])
    def test_backlog_record_keeps_the_source_but_not_the_words(self):
        self.say("please add buy a bulb to the backlog")
        self.say("my secret sentence nobody should keep")
        self.assertEqual([t["title"] for t in self.get("owner","overview")["tasks"]],["buy a bulb"])
        kept = str(self.sql("SELECT payload,result FROM request_log"))+str(self.sql("SELECT result FROM audit"))
        self.assertIn("kitchen",kept); self.assertNotIn("secret sentence",kept); self.assertNotIn("please add",kept)
    def test_a_taken_backlog_id_is_skipped(self):
        self.ok("owner","tasks",id="voice-1",title="made by hand")
        self.assertIn("voice-2",self.say("add another to the backlog")["reply"])
    def test_stop_silences_the_microphone(self):
        self.ok("owner","controls/stop")
        self.say("lights on",code=403)
    def test_unmatched_titles_do_not_play(self):
        self.assertFalse(self.say("play Sample")["done"])

if __name__=="__main__": unittest.main()
