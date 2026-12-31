"""FUEL-03: the allowance reader against made-up programs. FUEL-22 and FUEL-23. No account and no real figure was used.
The shapes are those of the programs' own documentation and of Codex 0.180.0's schema."""
import contextlib, io, json, os, sys, tempfile, time, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import allowance_reader as r, reporter

NOW = datetime.now(timezone.utc).replace(microsecond=0)
SOON,LATER = NOW+timedelta(hours=2),NOW+timedelta(days=4)
def row(kind,percent,reset): return dict(kind=kind,group="x",percent=percent,resets_at=reset and reset.isoformat().replace("+00:00","Z"),severity="normal",is_active=False)
ROWS = [row("weekly_scoped",99,LATER),row("weekly_all",41.2,LATER),row("session",23.5,SOON)]
def claude(rows=ROWS,code=0,version="2.1.358",**last):
    said = [dict(type="system",subtype="init",claude_code_version=version),
        dict(type="assistant",message={},**({} if rows is None else dict(usage_report=dict(session={},rate_limits=dict(limits=rows))))),
        {**dict(type="result",is_error=False,num_turns=0,result="Current week"),**last}]
    return code,"\n".join(map(json.dumps,said))
def window(used,minutes,reset): return dict(usedPercent=used,windowDurationMins=minutes,resetsAt=reset and int(reset.timestamp()))
def codex(primary=None,secondary=None,**more): return dict(id=1,result=dict(rateLimits=dict(primary=primary,secondary=secondary),**more))

class Answers(unittest.TestCase):
    def why(self,understand,answer,words):
        with self.assertRaises(r.Unread) as e: understand(answer)
        self.assertIn(words,str(e.exception))
    def test_claude(self):
        self.assertEqual(dict(left_pct=58.8,resets_at=LATER,short_left_pct=76.5,short_resets_at=SOON),r.claude(claude()))
        self.assertEqual(dict(left_pct=0,resets_at=LATER),r.claude(claude([row("weekly_all",104,LATER),row("session",0,None)])))
    def test_claude_without_a_reading(self):
        for answer,words in ((claude(None),"signed in"),(claude([]),"no weekly limit"),(claude([row("weekly_all",5,None)]),"no weekly limit"),(claude([row("weekly_scoped",5,LATER)]),"no weekly limit"),
                (claude([row("weekly_all","5",LATER)]),"no percentage"),(claude([row("weekly_all",None,LATER)]),"no percentage"),(claude([row("weekly_all",-1,LATER)]),"no percentage"),(claude([row("weekly_all",True,LATER)]),"no percentage"),
                (claude(version="2.1.200"),"too old"),(claude(num_turns=1),"asked a model"),(claude(is_error=True),"an error"),(claude(code=1),"an error"),((0,""),"an error"),((0,"[1]\nhello"),"an error"),
                (claude(result="Showing last-known usage"),"older figures"),(claude(result="Usage is rate limited until 3:14am"),"older figures"),(claude("x"),"signed in"),(claude([row("weekly_all",5,LATER),row("session",100,None)]),"five-hour limit has no reset"),
                (claude([dict(ROWS[1],resets_at="0001-01-01T00:00:00+14:00")]),"no weekly limit"),((0,claude()[1].replace('"message": {}','"message": {"content": [{"type": "text", "text": "Showing last-known usage"}]}')),"older figures")):
            self.why(r.claude,answer,words)
        self.assertEqual(58.8,r.claude(claude([None,5,*ROWS]))["left_pct"])
    def test_codex(self):
        week,short = window(30,10080,LATER),window(90,300,SOON)
        both = dict(left_pct=70,resets_at=LATER,short_left_pct=10,short_resets_at=SOON)
        self.assertEqual(both,r.codex(codex(short,week))); self.assertEqual(both,r.codex(codex(week,short)))
        self.assertEqual(dict(left_pct=70,resets_at=LATER),r.codex(codex(week)))
        self.assertEqual(both,r.codex(codex(window(1,10080,LATER),None,rateLimitsByLimitId=dict(codex=dict(primary=short,secondary=week),other=dict(primary=window(99,10080,LATER))))),"its own limit, not another program's")
    def test_codex_that_may_not_be_used(self):
        week,full = window(30,10080,LATER),window(100,300,SOON)
        for more in (dict(ordinaryUsageAllowed=False),dict(rateLimitsByLimitId=dict(codex=dict(primary=week,rateLimitReachedType="workspace_owner_credits_depleted"))),dict(rateLimitsByLimitId=dict(codex=dict(primary=week,spendControlReached=True)))):
            self.why(r.codex,codex(week,**more),"may not be used now")
        self.assertEqual(0,r.codex(codex(week,full,ordinaryUsageAllowed=False))["short_left_pct"],"the used-up limit holds agents back by itself")
        self.assertEqual(70,r.codex(codex(week,ordinaryUsageAllowed=None))["left_pct"]); self.why(r.codex,codex(week,window(100,300,None)),"five-hour limit has no reset")
    def test_codex_without_a_reading(self):
        for answer,words in ((dict(id=1,error=dict(message="codex account authentication required to read rate limits")),"signed in"),(codex(),"no weekly limit"),(codex(window(5,300,SOON)),"no weekly limit"),
                (codex(window(5,10080,None)),"no weekly limit"),(codex(window(5,None,LATER)),"no weekly limit"),(codex(window(None,10080,LATER)),"no percentage"),(dict(id=1,result=dict(rateLimits=None)),"no weekly limit"),
                (codex(dict(usedPercent=1,windowDurationMins=10080,resetsAt=10**30)),"no weekly limit")): self.why(r.codex,answer,words)

# One made-up program for both. It writes down how it was started, and plays what the file "plays" says.
PROGRAM = """#!{python}
import json, os, subprocess, sys, time
home = {home!r}; name = os.path.basename(sys.argv[0]); plays = json.load(open(home+"/plays"))[name]
json.dump(dict(args=sys.argv[1:],env=sorted(os.environ),folder=os.listdir("."),pid=os.getpid()),open(home+"/"+name+".seen","w"))
if plays=="silent":
    child = subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"]); open(home+"/child","w").write(str(child.pid)); time.sleep(60)
if name=="claude": print(plays); sys.exit()
for line in sys.stdin:
    q = json.loads(line)
    if q.get("id")==0: print(json.dumps(dict(id=0,result=dict()))); print(json.dumps(dict(method="configWarning",id=1)))
    if q.get("id")==1: print(json.dumps(plays))
    sys.stdout.flush()
"""
@unittest.skipIf(os.name=="nt","the made-up programs are Unix scripts")
class Runs(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.home = Path(d.name)
        for name in ("claude","codex"):
            p = self.home/name; p.write_text(PROGRAM.format(python=sys.executable,home=str(self.home))); p.chmod(0o755)
        self.token = self.home/"token"; self.token.write_text("made-up"); self.token.chmod(0o600)
        self.plays(claude()[1],codex(window(30,10080,LATER)))
        self.sent,self.refuse = [],{}
        def send(base,token,body,path):
            if path in self.refuse: raise reporter.Refused(f"Atlas refused the reading: {self.refuse[path]}")
            self.sent.append((path,token,body))
        for p in (patch.dict(os.environ,PATH=str(self.home)+os.pathsep+os.environ["PATH"],ANTHROPIC_API_KEY="made-up-paid",OPENAI_API_KEY="made-up-paid",ANTHROPIC_BASE_URL="x",CODEX_HOME="kept"),patch.object(reporter,"send",send)):
            p.start(); self.addCleanup(p.stop)
    def plays(self,a,b): (self.home/"plays").write_text(json.dumps(dict(claude=a,codex=b)))
    def run_it(self,*more):
        out,failed = io.StringIO(),None
        with contextlib.redirect_stdout(out):
            try: r.main(["--token-file",str(self.token),*more])
            except SystemExit as e: failed = str(e.code)
        return out.getvalue(),failed
    def seen(self,name): return json.loads((self.home/(name+".seen")).read_text())
    def gone(self,pid):
        for _ in range(50):
            try: state = Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[0]
            except OSError: return True
            if state=="Z": return True
            time.sleep(.1)
        return False
    def test_both_are_read_and_sent(self):
        before = datetime.now(timezone.utc); out,failed = self.run_it()
        self.assertIsNone(failed); self.assertEqual(["/v1/allowance/claude/report","/v1/allowance/codex/report"],[p for p,*_ in self.sent])
        a,b = (body for *_,body in self.sent)
        self.assertEqual({"request_id","observed_at","left_pct","resets_at","short_left_pct","short_resets_at"},set(a)); self.assertEqual({"request_id","observed_at","left_pct","resets_at"},set(b))
        self.assertEqual((58.8,70),(a["left_pct"],b["left_pct"])); self.assertGreaterEqual(datetime.fromisoformat(a["observed_at"]),before)
        self.assertIn("claude: 58.8% of the week left; codex: 70% of the week left",(self.home/"log.txt").read_text())
    def test_how_the_programs_are_started(self):
        self.run_it()
        self.assertEqual(["-p","/usage"],self.seen("claude")["args"][:2]); self.assertEqual(["app-server"],self.seen("codex")["args"])
        for name in ("claude","codex"):
            s = self.seen(name); self.assertEqual([],s["folder"]); self.assertIn("CODEX_HOME",s["env"]); self.assertTrue(self.gone(s["pid"]),name)
            self.assertFalse({"ANTHROPIC_API_KEY","OPENAI_API_KEY","ANTHROPIC_BASE_URL"}&set(s["env"]))
    def test_print_sends_nothing(self):
        out,failed = self.run_it("--print","--provider","codex")
        self.assertEqual(([],None),(self.sent,failed)); self.assertEqual(70,json.loads(out)["codex"]["left_pct"])
        self.assertFalse((self.home/"claude.seen").exists()); self.assertFalse((self.home/"log.txt").exists())
    def test_one_that_never_answers_is_ended_and_the_other_still_counts(self):
        for silent,other in (("claude","codex"),("codex","claude")):
            self.sent.clear(); play = dict(claude=claude()[1],codex=codex(window(30,10080,LATER))); play[silent] = "silent"; self.plays(play["claude"],play["codex"])
            with patch.object(r,"WAIT",2): out,failed = self.run_it()
            self.assertIn(f"{silent}: not read, its program did not answer in time",failed); self.assertEqual([f"/v1/allowance/{other}/report"],[p for p,*_ in self.sent])
            self.assertTrue(self.gone(self.seen(silent)["pid"])); self.assertTrue(self.gone(int((self.home/"child").read_text())),"what it started is ended too")
    def test_an_answer_nobody_foresaw_stops_only_its_own_provider(self):
        with patch.dict(r.PROVIDERS,claude=(r.ask_claude,lambda a:1/0)): self.assertIn("claude: not read, ZeroDivisionError",self.run_it()[1])
        self.assertEqual(["/v1/allowance/codex/report"],[p for p,*_ in self.sent])
    def test_other_ways_to_fail(self):
        (self.home/"claude").unlink(); self.refuse["/v1/allowance/codex/report"] = 403
        with patch.dict(os.environ,PATH=str(self.home)): out,failed = self.run_it("--provider","claude")
        self.assertIn("its program was not found",failed)
        self.assertIn("the owner has not named this sign-in",self.run_it("--provider","codex")[1])
        self.plays("",codex(window(5,10080,NOW+timedelta(seconds=20)))); self.assertIn("reset",self.run_it("--provider","codex")[1])
        self.plays("",codex(window(5,300,NOW+timedelta(seconds=20)),window(5,10080,LATER))); self.refuse.clear(); self.assertIsNone(self.run_it("--provider","codex")[1]); self.assertNotIn("short_left_pct",self.sent[-1][2])
        self.plays("",codex(window(100,300,NOW+timedelta(seconds=20)),window(5,10080,LATER))); self.assertIn("used up and about to reset",self.run_it("--provider","codex")[1])
        self.token.chmod(0o644); self.sent.clear(); self.assertIn("Other users can read",self.run_it()[1]); self.assertEqual([],self.sent)

if __name__=="__main__": unittest.main()
