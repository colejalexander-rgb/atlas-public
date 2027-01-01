"""Codex and Claude Code adapters against fake programs. No real provider is ever started."""
import io, json, os, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import core, fake_provider, pauses, providers

HERE = Path(__file__).resolve().parent
def fake(name,mode): return [sys.executable,str(HERE/"fake_provider.py"),name,mode]
def read(name,mode):
    r = subprocess.run([*fake(name,mode),"-p","x"],capture_output=True,text=True,cwd=os.environ.get("TMPDIR","/tmp"))
    return providers.PROVIDERS[name].read(r.returncode,r.stdout+r.stderr)

class Adapters(unittest.TestCase):
    def test_both_report_the_same_shape(self):
        c,x = read("claude","ok"),read("codex","ok")
        self.assertEqual((c.state,c.fresh_tokens,c.cached_tokens,c.output_tokens,c.model),("ok",120,300,50,"fake-model"))
        self.assertEqual((x.state,x.fresh_tokens,x.cached_tokens,x.output_tokens,x.model),("ok",100,300,50,None))
    def test_quota_is_recognised(self):
        self.assertEqual((read("claude","quota").state,read("claude","quota").resets_at),("quota",fake_provider.RESET))
        self.assertEqual((read("codex","quota").state,read("codex","quota").resets_at),("quota",None))
    def test_an_odd_reset_time_does_not_cost_the_pause(self):
        """Atlas refuses a time it cannot use, and with it the whole report. The used-up provider would go on."""
        for at in ("soon",-1,1e12,True,float("nan"),[1]):
            lines = json.dumps(dict(type="system",subtype="init",apiKeySource="none"))+"\n"+json.dumps(dict(type="rate_limit_event",rate_limit_info=dict(status="rejected",resetsAt=at)))
            r = providers.PROVIDERS["claude"].read(1,lines); self.assertEqual((r.state,r.resets_at),("quota",None),at); pauses.Pause(reason=r.state,detail=r.detail,resets_at=r.resets_at)
    def test_anything_unclear_about_billing_pauses(self):
        for name in providers.PROVIDERS:
            for mode in ("credits","garbled","nousage"): self.assertEqual(read(name,mode).state,"billing",(name,mode))
        self.assertEqual(read("claude","extra").state,"billing","Extra paid usage is switched on")
        lines = '{"type":"system","subtype":"init","apiKeySource":"ANTHROPIC_API_KEY"}\n{"type":"result","is_error":false,"usage":{"input_tokens":1,"output_tokens":1}}'
        self.assertEqual(providers.PROVIDERS["claude"].read(0,lines).state,"billing")
        self.assertEqual(providers.PROVIDERS["claude"].read(0,lines.split("\n")[1]).state,"billing","No billing source given")
    def test_a_sign_in_that_claude_refuses_pauses_and_says_so(self):
        # What Claude Code 2.1.358 ends with when the gateway passes a 401 on.
        lines = '{"type":"system","subtype":"init","apiKeySource":"none"}\n{"type":"result","subtype":"success","is_error":true,"api_error_status":401,"result":"Failed to authenticate. API Error: 401"}'
        r = providers.PROVIDERS["claude"].read(1,lines); self.assertEqual(r.state,"billing"); self.assertIn("did not take the sign-in",r.detail)
        self.assertEqual(providers.PROVIDERS["claude"].read(1,lines.replace("401","500")).state,"failed")
    def test_ordinary_failure_is_not_a_pause(self):
        self.assertEqual(providers.PROVIDERS["codex"].read(1,'{"type":"turn.failed","error":{"message":"stream disconnected"}}').state,"failed")
    def test_subscription_sign_in_only(self):
        for name,p in providers.PROVIDERS.items():
            for mode,good in (("ok",True),("key",False),("signedout",False)):
                r = subprocess.run([*fake(name,mode),*p.sign_in[1:]],capture_output=True,text=True)
                self.assertEqual(p.included(r.returncode,r.stdout+r.stderr),good,(name,mode))
            self.assertFalse(p.included(0,"something new"))
    def test_real_programs_are_switched_off(self):
        for bad in (None,[],["claude"],["/usr/local/bin/codex"],["env","claude"],["sh","-c","claude -p hi"],["npx","@openai/codex"],["claude","fake_provider.py"],
                    ["claude",str(HERE/"fake_provider.py")],[sys.executable,"/tmp/fake_provider.py"]):
            with self.assertRaises(providers.Off,msg=bad): providers.program("claude",bad)
        self.assertEqual(providers.program("claude",fake("claude","ok")),fake("claude","ok"))
        # GATE-10: Claude's own program may be named only by a caller that holds a gateway. Codex's may not be named at all.
        self.assertEqual(providers.program("claude",None,gated=True),["claude"]); self.assertEqual(providers.REAL,{"claude":"claude"})
        self.assertRaisesRegex(providers.Off,"only in a sandbox with a gateway",providers.program,"claude",None)
        for gated in (False,True): self.assertRaisesRegex(providers.Off,"switched off",providers.program,"codex",None,gated=gated)
        for bad in ([],["claude"],["env","claude"]):
            with self.assertRaises(providers.Off,msg=bad): providers.program("claude",bad,gated=True)
        with patch.dict(os.environ,{"ANTHROPIC_API_KEY":"x"}): self.assertRaisesRegex(providers.Off,"could be billed",providers.program,"claude",None,gated=True)
    def test_an_api_key_in_the_environment_stops_everything(self):
        for name,key in (("claude","ANTHROPIC_API_KEY"),("claude","ANTHROPIC_AUTH_TOKEN"),("claude","CLAUDE_CODE_USE_BEDROCK"),("codex","OPENAI_API_KEY"),("codex","CODEX_API_KEY")):
            with patch.dict(os.environ,{key:"x"}), self.assertRaises(providers.Off): providers.program(name,fake(name,"ok"))
    def test_a_prompt_cannot_become_an_option(self):
        for p in providers.PROVIDERS.values():
            with self.assertRaises(providers.Off): p.command("--dangerously-skip-permissions")
    def test_effort_reaches_the_command(self):
        self.assertIn("--effort high"," ".join(providers.PROVIDERS["claude"].command("x","high")))
        self.assertIn("model_reasoning_effort=high",providers.PROVIDERS["codex"].command("x","high"))
        self.assertNotIn("effort"," ".join(providers.PROVIDERS["claude"].command("x")))
    def test_commands_never_loosen_safety(self):
        for name,p in providers.PROVIDERS.items():
            text = " ".join(p.command("do it")); self.assertIn("do it",text)
            for bad in ("dangerously","bypass","--bare","danger-full-access","--yolo"): self.assertNotIn(bad,text)

class Switches(ApiCase):
    def setUp(self):
        super().setUp()
        self.scoped("robot","worker"); self.scoped("phone","read","task"); self.ok("owner","tasks",id="t",title="x")
    def state(self,name="claude"): return next(p for p in self.get("owner","overview")["providers"] if p["name"]==name)
    def claim(self,adapter="claude"):
        return self.post("robot","workers/claim",task_id="t",revision=self.get("owner","overview")["tasks"][0]["revision"],adapter=adapter)
    def on(self): self.ok("owner","providers/claude/switch",revision=self.state()["revision"],enabled=True)

    def test_off_by_default(self):
        for name in ("claude","codex"):
            self.assertFalse(self.state(name)["enabled"])
            r = self.claim(name); self.assertEqual(r.status_code,409); self.assertIn("switched off",r.json()["detail"])
        self.refused(403,"phone","providers/claude/switch",revision=1,enabled=True)
        self.on(); self.assertEqual(self.claim().status_code,200); self.assertFalse(self.state("codex")["enabled"])
    def test_a_pause_blocks_until_the_owner_resumes(self):
        self.on(); lease = self.claim().json()["lease_id"]
        t = self.ok("robot","workers/finish",lease_id=lease,outcome="paused",evidence="limit",pause=dict(reason="quota",detail="session limit",resets_at=self.clock+60))
        self.assertEqual((t["status"],t["attempts"]),("ready",0),"Running out of allowance is not a failed attempt")
        s = self.state(); self.assertEqual((s["paused"],s["resets_at_epoch"]),("quota",self.clock+60))
        self.clock += 3600
        self.assertIn("paused",self.claim().json()["detail"],"Passing the reset time must not restart work by itself")
        self.refused(403,"robot","providers/claude/resume",revision=s["revision"])
        self.refused(409,"owner","providers/claude/resume",revision=1)
        self.ok("owner","providers/claude/resume",revision=s["revision"])
        again = self.claim(); self.assertEqual((again.status_code,again.json()["attempt"]),(200,2))
    def test_a_worker_can_pause_before_it_starts(self):
        self.on()
        self.refused(403,"phone","providers/claude/pause",reason="billing",detail="x")
        self.ok("robot","providers/claude/pause",reason="billing",detail="signed in with a key")
        self.assertEqual(self.state()["paused"],"billing"); self.assertEqual(self.claim().status_code,409)
        self.refused(422,"robot","providers/other/pause",reason="billing",detail="x")
    def test_a_pause_that_holds_a_secret_still_pauses(self):
        self.on(); lease = self.claim().json()["lease_id"]; said = "limit reached, tok\u200ben: abcdef123456"
        self.ok("robot","workers/finish",lease_id=lease,outcome="paused",evidence=said,pause=dict(reason="quota",detail=said),usage=dict(model="ghp_"+"a1"*18))
        self.assertEqual((self.state()["paused"],self.state()["detail"]),("quota",pauses.LEFT_OUT))
        self.ok("robot","providers/codex/pause",reason="billing",detail=said); self.assertEqual(self.state("codex")["detail"],pauses.LEFT_OUT)
        with core.store(False) as c: kept = "\n".join(c.iterdump())
        self.assertNotIn("abcdef123456",kept); self.assertNotIn("a1a1a1",kept)
    def test_pause_belongs_to_the_provider_in_use(self):
        lease = self.claim("isolated").json()["lease_id"]
        self.refused(422,"robot","workers/finish",lease_id=lease,outcome="paused",evidence="x",pause=dict(reason="quota",detail="x"))
        self.refused(422,"robot","workers/finish",lease_id=lease,outcome="paused",evidence="x")

if __name__=="__main__": unittest.main()
