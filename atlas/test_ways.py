"""TEAM-8 and REAL-1. The loop runs the pretend AI or the real program, never one for the other, and says every missing piece before any job is claimed."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import providers, ways

HERE = Path(__file__).resolve().parent
KEYS = {f"ATLAS_{k}_TOKEN":"t" for k in ("LOOP","WORKER","REVIEWER")}
@unittest.skipIf(os.name=="nt","the gateway keeps its sign-ins on Linux")
class Ways(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.keys = Path(d.name)/"keys"; self.keys.mkdir(mode=0o700); self.key = self.keys/"claude"; self.sign("sk-ant-oat01-"+"x"*50); self.there = {"image":0,"network":0}
        for p in (patch.dict(os.environ,ATLAS_GATE_KEYS=str(self.keys)),patch.object(ways.gate,"docker",lambda kind,*a,**k:subprocess.CompletedProcess([],self.there[kind]))): p.start(); self.addCleanup(p.stop)
    def sign(self,text): self.key.write_text(text); self.key.chmod(0o600)
    def no(self,why,*a):
        with self.assertRaisesRegex(providers.Off,why): ways.chosen(*a)
    def test_only_claude_and_only_with_everything_there(self):
        self.assertEqual(ways.LOOP,("claude",),"Naming another provider is a reviewed change of its own")
        self.no("in a sandbox",["claude"],None,None); self.no("through a gateway",["claude"],"box",None); self.no("sandbox image too",["claude"],None,"gate"); self.no("may not start codex",["codex","claude"],"box","gate"); self.no("not a provider",["x"],"box","gate")
        for what,why in (("network","network atlas-gate-out"),("image","gateway gate is missing")): self.there[what] = 1; self.no(why,["claude"],"box","gate"); self.there[what] = 0
        real = ways.chosen(["claude"],"box","gate"); self.assertEqual(real.options("claude","ok"),["--gate","gate"]); self.assertIsNone(real.fake("claude","ok")); self.assertTrue(real.truly)
        with self.assertRaisesRegex(providers.Off,"starts nothing for codex"): real.fake("codex","ok")
        self.key.chmod(0o644); self.no("read or replaced by others",["claude"],"box","gate"); self.key.unlink(); self.no("no usable sign-in",["claude"],"box","gate")
    def test_the_sign_in_is_of_the_kind_the_plan_gives(self):
        for wrong in ("sk-ant-api03-"+"x"*50,"made-up-"+"x"*50,"sk-ant-oat01-short"): self.sign(wrong); self.no("not of the kind",["claude"],"box","gate")
    def test_pretend_is_what_nobody_asked_otherwise_for(self):
        pretend = ways.chosen([],"box",None); self.assertIn("fake_provider.py",pretend.options("claude","ok")[1]); self.assertIsNone(pretend.gateway("claude")); self.assertFalse(pretend.truly); self.assertIsNone(pretend.holds([]))
        self.no("Name one",[],"box","gate"); self.no("stand-in is given as",["claude"],"box","gate",{}); self.no("sandbox image too",[],None,"gate",{}); self.no("rehearsal with a gateway",["claude"],"box",None,{})
        self.sign("made-up-"+"x"*50); played = ways.chosen(["claude"],"box","gate",dict(network="n",proxy="http://p:1",authority="BEGIN CERTIFICATE")); self.assertFalse(played.truly,"a rehearsal is never told as real"); self.assertIn("--stand-in",played.options("claude","ok")); self.assertNotIn("--fake",played.options("claude","ok"))
    def test_the_gauge_must_be_on_and_have_room(self):
        real = ways.Ways(("claude",),"gate"); row = dict(provider="claude",enabled=True,may_start=True,why="room")
        self.assertIsNone(real.holds([row])); self.assertEqual(real.holds([{**row,"may_start":False,"why":"The reading is old"}]),"The reading is old")
        for none in ([],[{**row,"enabled":False}],[{**row,"provider":"codex"}]): self.assertIn("gauge for claude is switched off",real.holds(none))
    def test_the_program_itself_refuses_too(self):
        run = lambda *a:subprocess.run([sys.executable,"-B",str(HERE/"loop.py"),"--repo",".",*a],env={**os.environ,**KEYS},capture_output=True,text=True,timeout=20)
        for a,why in ((("--no-box","--real","claude"),"only in a sandbox"),(("--box","b","--real","codex"),"may not start codex"),(("--box","b","--real","claude"),"through a gateway")): r = run(*a); self.assertEqual(r.returncode,1); self.assertIn(why,r.stderr)

if __name__=="__main__": unittest.main()
