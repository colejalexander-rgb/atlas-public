"""The pull request reader against a pretend GitHub and a pretend Atlas on this machine. Nothing outside is contacted."""
import contextlib, io, json, os, re, subprocess, sys, tempfile, threading, time, unittest, urllib.parse
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
import changes_reader as cr, dns_reporter

APP,OK = 15368,("completed","success")
class Pretend:
    """One pretend repository."""
    def __init__(self): self.pulls,self.runs,self.names,self.classic,self.rules = [],{},[("build",APP),("tests",APP)],None,[]
    def pull(self,number,build=OK,tests=OK,sha=None,**more):
        sha = sha or f"{number:040x}"
        self.pulls = [p for p in self.pulls if p["number"]!=number]+[{**dict(number=number,state="open",title=f"Change {number}",user=dict(login="maker"),created_at="2026-12-30T10:00:00Z",draft=False,
            body=None,head=dict(sha=sha,ref=f"work-{number}"),base=dict(ref="main",repo=dict(private=False))),**more}]
        self.runs[sha] = [self.run(n,sha,name,*state) for n,(name,state) in enumerate((("build",build),("tests",tests)),1) if state]
    def run(self,id,sha,name,status,conclusion=None,app=APP): return dict(id=id,head_sha=sha,name=name,status=status,conclusion=conclusion,app=dict(id=app))
class GitHub(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        s = self.server; s.seen.append((self.path,dict(self.headers))); parts = urllib.parse.urlsplit(self.path)
        for start,(code,raw,headers) in s.instead.items():
            if start in self.path: return self.answer(code,raw,headers)
        if s.slow and s.slow in self.path: s.stop.wait(5); return
        if s.drip:
            with contextlib.suppress(OSError):
                self.wfile.write(b"HTTP/1.1 200 OK\r\n\r\n")
                while not s.stop.wait(.05): self.wfile.write(b" ")
            return
        m = re.fullmatch(r"/repos/(maker/[^/]+)/(.+)",parts.path); r = m and s.repos.get(m[1])
        if not r: return self.answer(404,b"{}")
        q = dict(urllib.parse.parse_qsl(parts.query)); page = int(q.get("page",1))
        if m[2]=="pulls": out = r.pulls[:100]
        elif m[2].startswith("rules/branches/"): out = [dict(type="deletion"),dict(type="required_status_checks",parameters=dict(required_status_checks=[{"context":n,**({} if a is None else dict(integration_id=a))} for n,a in r.names]))]*bool(r.names)+r.rules
        elif m[2].startswith("branches/"): out = dict(protected=True,protection=dict(required_status_checks=r.classic or dict(enforcement_level="off",contexts=[],checks=[])))
        else:
            runs = r.runs[m[2].split("/")[1]]; out = dict(total_count=len(runs),check_runs=runs[100*(page-1):100*page])
        self.answer(200,json.dumps(out).encode())
    def answer(self,code,raw,headers={}):
        self.send_response(code)
        for k,v in headers.items(): self.send_header(k,v)
        self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
class Atlas(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self): self.server.seen.append((self.path,self.headers["Authorization"])); self.reply(200,json.dumps(dict(projects=self.server.projects)).encode())
    def do_POST(self):
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); self.server.got.append((self.path,self.headers["Authorization"],sent)); self.reply(self.server.code,b"{}")
    def reply(self,code,raw): self.send_response(code); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Case(unittest.TestCase):
    def serve(self,handler,**more):
        s = ThreadingHTTPServer(("127.0.0.1",0),handler); s.daemon_threads = True; s.seen = []; s.stop = threading.Event(); vars(s).update(more)
        threading.Thread(target=s.serve_forever,args=(.02,),daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.addCleanup(s.stop.set)
        return s,"http://127.0.0.1:%d"%s.server_port
    def setUp(self):
        self.repo = Pretend(); self.hub,self.hub_url = self.serve(GitHub,repos={"maker/tool":self.repo},instead={},slow="",drip=False)
        self.atlas,self.base = self.serve(Atlas,projects=[dict(repo="maker/tool",simulated=False),dict(repo="sample/made-up",simulated=True)],got=[],code=200)
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.state = self.dir/"state.json"
        t = self.dir/"token"; t.write_text("sample-token\n"); os.chmod(t,0o600)
        self.late = 0; real = time.time; p = mock.patch.object(cr.time,"time",lambda:real()+self.late); p.start(); self.addCleanup(p.stop)
    def run_it(self,*more,live=True):
        out = io.StringIO(); self.atlas.got.clear(); self.hub.seen.clear()
        try:
            with contextlib.redirect_stdout(out): cr.main(["--base",self.base,"--github",self.hub_url,"--token-file",str(self.dir/"token"),"--state",str(self.state),*(["--live"] if live else []),*more])
        except SystemExit as e: return out.getvalue(),str(e)
        return out.getvalue(),None
    def read(self,*more):
        """One run. Gives the one reading that Atlas got."""
        self.assertEqual(("",None),self.run_it(*more)); [(path,auth,sent)] = self.atlas.got
        self.assertEqual(("/v1/changes/report","Bearer sample-token"),(path,auth)); return sent
    def states(self,sent): return {x["number"]:[k["state"] for k in x["checks"]] if "checks" in x else None for x in sent["changes"]}
    def asked(self,what=""): return [p for p,_ in self.hub.seen if what in p]

class Reading(Case):
    def test_what_arrives(self):
        self.repo.pull(3,title="A title",body="Why.\r\n\r\nTask: tidy-inbox\r\n",draft=True); sent = self.read(); [x] = sent["changes"]
        self.assertEqual((False,False,False,"maker/tool"),(sent["private"],sent["simulated"],sent["more"],sent["repo"]))
        self.assertEqual({"number":3,"title":"A title","branch":"work-3","author":"maker","draft":True,"created_at":"2026-12-30T10:00:00+00:00","commit":f"{3:040x}","task":"tidy-inbox","left_out":False,
            "checks":[dict(name="build",state="passed"),dict(name="tests",state="passed")]},{k:v for k,v in x.items() if k!="checked_at"})
    def test_each_result_arrives_as_itself(self):
        cases = {1:OK,2:("completed","failure"),3:("in_progress",None),4:("queued",None),5:("completed","skipped"),6:None,7:("completed","cancelled"),8:("completed","timed_out"),9:("completed","neutral"),10:("completed","something-new"),11:("odd",None)}
        for n,state in cases.items(): self.repo.pull(n,tests=state)
        want = ("passed","failed","running","running","skipped","missing","stopped","failed","skipped","unknown","unknown")
        self.assertEqual({n:["passed",w] for n,w in enumerate(want,1)},self.states(self.read()))
    def test_the_right_app_and_the_worst_of_several_runs_count(self):
        self.repo.pull(1); sha = f"{1:040x}"; run = self.repo.run
        self.repo.runs[sha] = [run(9,sha,"build",*OK),run(5,sha,"build",*OK),run(12,sha,"tests",*OK,app=666),run(3,sha,"tests","in_progress"),run(4,sha,"other","completed","failure")]
        self.assertEqual({1:["passed","running"]},self.states(self.read()))
        self.repo.runs[sha].append(run(1,sha,"build","completed","failure")); self.late = 600; self.assertEqual({1:["failed","running"]},self.states(self.read()))
    def test_a_new_commit_takes_the_old_result_away(self):
        self.repo.pull(1); self.read(); self.repo.pull(1,sha="b"*40,tests=("queued",None)); sent = self.read()
        self.assertEqual({1:["passed","running"]},self.states(sent)); self.assertEqual("b"*40,sent["changes"][0]["commit"])
    def test_a_name_like_the_owners_is_not_the_owners(self):
        for n,name in enumerate(("maker\u200b"," maker","maker[bot]","maker"),1): self.repo.pull(n,user=dict(login=name))
        self.repo.pull(5,user=None); self.assertEqual(["maker (odd name)","maker (odd name)","maker[bot]","maker",""],[x["author"] for x in self.read()["changes"]])
    def test_unreadable_checks_are_not_guessed(self):
        self.repo.pull(1)
        for start,raw in (("/rules/",b"[{}]"),("/rules/",b"nonsense"),("/check-runs",b"{}"),("/check-runs",b"[1"),("/check-runs",json.dumps(dict(total_count=999,check_runs=[])).encode()),("/check-runs",json.dumps(dict(total_count=2,check_runs=[])).encode()),("/branches/main",b"{}")):
            self.hub.instead = {start:(200,raw,{})}; self.state.unlink(missing_ok=True); sent = self.read(); self.assertEqual({1:None},self.states(sent),raw); self.assertFalse(sent["changes"][0]["left_out"])
        self.hub.instead = {}; self.assertEqual({1:["passed","passed"]},self.states(self.read()))
    def test_both_kinds_of_protection_count(self):
        self.repo.pull(1,tests=("completed","failure")); self.repo.names = []; [x] = self.read()["changes"]; self.assertEqual([],x["checks"]); self.assertEqual([],self.asked("/check-runs"))
        self.repo.names = [("build",APP)]; self.repo.classic = dict(enforcement_level="everyone",contexts=["build","tests"],checks=[dict(context="build",app_id=APP)])
        self.late = cr.RULES; self.assertEqual({1:["passed","failed"]},self.states(self.read()))      # a new rule takes the old result away too
    def test_a_rule_it_cannot_follow_is_unknown(self):
        self.repo.pull(1); self.repo.rules = [dict(type="code_scanning")]; self.assertEqual({1:["unknown","passed","passed"]},self.states(self.read()))
        self.repo.names = []; self.late = cr.RULES; self.assertEqual({1:["unknown"]},self.states(self.read()))
    def test_too_many_required_checks_are_unreadable(self):
        self.repo.pull(1); self.repo.names = [(f"n{n}",APP) for n in range(51)]; self.assertEqual({1:None},self.states(self.read()))
    def test_more_than_a_page_of_runs(self):
        self.repo.pull(1); sha = f"{1:040x}"; self.repo.runs[sha] = [self.repo.run(n,sha,f"share-{n}",*OK) for n in range(10,140)]+self.repo.runs[sha]
        self.assertEqual({1:["passed","passed"]},self.states(self.read()))
    def test_a_long_list_says_that_there_is_more(self):
        for n in range(1,101): self.repo.pull(n)
        sent = self.read(); self.assertEqual((100,True),(len(sent["changes"]),sent["more"]))
    def test_what_a_description_names(self):
        for body,want in ((None,None),("Task: a-1","a-1"),("**Task:** `a-1`","a-1"),("- task id: a-1","a-1"),("Task: a-1\nTask: b-2",None),("Task: a-1\nTask: a-1","a-1"),("My Task: a-1",None),("Task: two words",None),("Task: ../x",None),("Task: -x",None),("Task: "+"a"*65,None),("<!-- Task: a-1 -->",None),(5,None)):
            self.assertEqual(want,cr.task(body),body)

class Trouble(Case):
    def test_github_never_gets_a_key_and_is_only_read(self):
        self.repo.pull(1); self.read(); self.assertTrue(self.hub.seen)
        for path,headers in self.hub.seen: self.assertFalse({"authorization","cookie"}&{k.lower() for k in headers}); self.assertNotIn("sample-token",path+str(headers)); self.assertNotIn("made-up",path)
    def test_no_list_says_why(self):
        far = str(int(time.time())+1200)
        for instead,why in (((500,b"",{}),"unreachable"),((404,b"{}",{}),"not-public"),((301,b"",{"Location":"/repos/maker/other/pulls"}),"not-public"),((200,b"<html>",{}),"broken"),((200,b"{}",{}),"broken"),((200,b"[{}]",{}),"broken"),((200,b"["*100000,{}),"broken"),
                ((403,b"{}",{"X-RateLimit-Remaining":"40"}),"broken"),((403,b"{}",{"X-RateLimit-Remaining":"0","X-RateLimit-Reset":far}),"limit"),((429,b"",{"Retry-After":"100"}),"limit")):
            self.state.unlink(missing_ok=True); self.hub.instead = {"/pulls":instead}; sent = self.read(); self.assertEqual(why,sent["trouble"],instead[:2]); self.assertNotIn("changes",sent); self.assertEqual(1,len(self.asked()))
    def test_one_private_change_stops_the_list(self):
        self.repo.pull(1,base=dict(ref="main",repo=dict(private=True)),title="Zebra"); sent = self.read(); self.assertEqual("not-public",sent["trouble"]); self.assertNotIn("Zebra",json.dumps(sent))
        del self.repo.pulls[0]["base"]["repo"]["private"]; self.assertEqual("broken",self.read()["trouble"])
        self.repo.pull(1,base=dict(ref=["main"],repo=dict(private=False))); self.assertEqual("broken",self.read()["trouble"])
    def test_a_slow_or_dripping_github_ends_in_time(self):
        self.repo.pull(1)
        with mock.patch.object(cr,"WAIT",.4):
            began = time.monotonic(); self.hub.slow = "/pulls"; self.assertEqual("unreachable",self.read()["trouble"]); self.hub.slow,self.hub.drip = "",True; self.assertEqual("unreachable",self.read()["trouble"])
            self.assertLess(time.monotonic()-began,4)
    def test_it_stays_away_until_the_limit_is_over(self):
        self.repo.pull(1); far = str(int(time.time())+1200); self.hub.instead = {"/pulls":(403,b"{}",{"X-RateLimit-Remaining":"0","X-RateLimit-Reset":far})}; self.read()
        self.hub.instead = {}; self.late = 600; self.assertEqual("limit",self.read()["trouble"]); self.assertEqual([],self.asked())
        self.late = 1300; self.assertEqual({1:["passed","passed"]},self.states(self.read()))
    def test_checks_that_fail_to_come_do_not_lose_the_list(self):
        self.repo.pull(1,tests=("queued",None)); self.read(); self.late = 600; self.hub.instead = {"/check-runs":(500,b"",{})}; sent = self.read(); [x] = sent["changes"]
        self.assertEqual({1:["passed","running"]},self.states(sent)); self.assertLess(x["checked_at"],sent["observed_at"])      # the old answer with its own time

class Limit(Case):
    def day(self,runs,step=600):
        """Runs as the schedule does and gives, for each hour that starts with a run, how many requests it held."""
        times = []
        for n in range(runs): self.late = n*step; self.run_it(); times += [self.late]*len(self.hub.seen); yield n,self.atlas.got[:]
        self.most = max(sum(t<=x<t+3600 for x in times) for t in set(times))
    def test_twenty_open_changes_stay_within_the_limit(self):
        for n in range(1,21): self.repo.pull(n,tests=("in_progress",None))
        left = 0
        for n,got in self.day(13):
            [(_,_,sent)] = got; self.assertIn("changes",sent,n); left += sum(x["left_out"] for x in sent["changes"])
            for x in sent["changes"]: self.assertTrue(x["left_out"] or "checks" in x)
        self.assertTrue(40<=self.most<=50,self.most); self.assertGreater(left,0)
    def test_every_project_keeps_its_list(self):
        names = [f"maker/t{n}" for n in range(3)]; self.atlas.projects = [dict(repo=n,simulated=False) for n in names]; self.hub.repos = {}
        for name in names:
            self.hub.repos[name] = r = Pretend()
            for n in range(1,21): r.pull(n,tests=("completed","failure"))
        for n,got in self.day(13): self.assertEqual(names,[s["repo"] for _,_,s in got]); self.assertTrue(all("changes" in s for _,_,s in got),n)
        self.assertLessEqual(self.most,50)
    def reads(self,runs):
        """How often the checks of each change arrived freshly read, over a number of runs."""
        fresh,last = {},{}
        for _,got in self.day(runs):
            for _,_,sent in got:
                for x in sent["changes"]:
                    k = sent["repo"],x["number"]; fresh.setdefault(k,0)
                    if x.get("checked_at")!=last.get(k): fresh[k] += 1; last[k] = x.get("checked_at")
        self.assertLessEqual(self.most,50); return fresh
    def test_a_new_commit_keeps_its_place_until_it_was_tried(self):
        for n in range(1,41): self.repo.pull(n,tests=("in_progress",None))
        for _ in self.day(4): pass
        self.repo.pull(9,sha="b"*40); d = json.loads(self.state.read_text()); d["asked"] = [[time.time(),"lost"]]*43; self.state.write_text(json.dumps(d))
        self.late += 600; self.assertIsNone(self.states(self.read())[9]); d = json.loads(self.state.read_text()); d["asked"] = []; self.state.write_text(json.dumps(d))
        self.late += 600; self.assertEqual(["passed","passed"],self.states(self.read())[9]); self.assertIn("b"*40,self.asked("/commits/")[0])
    def test_a_third_plain_refusal_stops_the_run(self):
        for n in range(1,9): self.repo.pull(n)
        self.hub.instead = {"/check-runs":(403,b"{}",{"X-RateLimit-Remaining":"40"})}; self.read(); self.assertEqual(3,len(self.asked("/check-runs"))); self.late = 300; self.assertEqual("limit",self.read()["trouble"])
    def test_no_change_waits_for_ever(self):
        # Seven whose checks always break, three with too many runs, and one stranger with forty changes.
        for n in range(1,21): self.repo.pull(n,tests=("completed","failure"))
        for n in range(14,17): sha = f"{n:040x}"; self.repo.runs[sha] = [self.repo.run(k,sha,"x",*OK) for k in range(301)]
        for n in range(30,70): self.repo.pull(n,user=dict(login="stranger"))
        self.hub.instead = {f"/commits/{n:040x}/":(500,b"",{}) for n in range(1,8)}
        fresh = self.reads(24); self.assertGreaterEqual(min(fresh["maker/tool",n] for n in (*range(8,14),*range(17,21))),4,fresh); self.assertGreaterEqual(sum(fresh["maker/tool",n]>0 for n in range(30,70)),4,fresh)
    def test_many_bases_do_not_use_up_the_checks(self):
        for n in range(1,24): self.repo.pull(n,base=dict(ref=f"stack/{n}",repo=dict(private=False)),tests=("in_progress",None))
        self.assertGreater(min(self.reads(24).values()),0)
    def test_a_passed_commit_is_asked_about_less_often(self):
        self.repo.pull(1); self.repo.pull(2,tests=("completed","failure")); self.read(); self.late = 600; sent = self.read()
        self.assertEqual([f"/repos/maker/tool/commits/{2:040x}/check-runs?per_page=100&page=1"],self.asked("/commits/")); self.assertEqual([],self.asked("/rules/")); self.assertEqual({1:["passed","passed"],2:["passed","failed"]},self.states(sent))
        self.repo.pull(1,tests=("completed","failure")); self.late = cr.PASSED; self.assertEqual({1:["passed","failed"],2:["passed","failed"]},self.states(self.read()))      # run again on the same commit
    def test_a_new_rule_counts_within_half_an_hour(self):
        self.repo.pull(1); self.read(); self.repo.names.append(("lint",APP)); self.late = cr.RULES; self.assertEqual({1:["passed","missing","passed"]},self.states(self.read()))
    def test_rules_that_stay_unreadable_take_the_result_away(self):
        self.repo.pull(1); self.read(); self.hub.instead = {"/rules/":(500,b"",{})}; self.late = 1800; self.assertEqual({1:["passed","passed"]},self.states(self.read())); self.late = cr.HOUR; self.assertEqual({1:None},self.states(self.read()))
    def test_a_long_absence_does_not_bring_back_an_old_result(self):
        self.repo.pull(1); self.read(); self.hub.instead = {"/pulls":(500,b"",{})}; self.late = 25*3600; self.read(); self.repo.names.append(("lint",APP)); self.hub.instead = {}; self.late += 600
        self.assertEqual({1:["passed","missing","passed"]},self.states(self.read()))
    def test_a_damaged_state_file_counts_as_a_used_up_hour(self):
        self.repo.pull(1)
        for bad in ("nonsense","[]","["*100000,'{"asked":[],"away":NaN,"rules":{},"changes":{}}','{"asked":[[1e999,"list"]],"away":0,"rules":{},"changes":{}}','{"asked":[['+"9"*400+',"list"]],"away":0,"rules":{},"changes":{}}'):
            self.state.write_text(bad); self.late = 0; self.assertEqual("budget",self.read()["trouble"],bad[:40]); self.assertEqual([],self.asked()); self.late = 3700; self.assertIn("changes",self.read())
    def test_odd_or_future_entries_are_read_again(self):
        self.repo.pull(1); self.read(); good = self.state.read_text()
        def spoil(where,key,value):
            d = json.loads(good); d["asked"] = []; [one] = d[where].values()
            if key: one[key] = value
            else: d[where] = {k:value for k in d[where]}
            self.state.write_text(json.dumps(d)); self.assertEqual({1:["passed","passed"]},self.states(self.read()),(where,key,value)); self.assertTrue(self.asked("/check-runs" if where=="changes" else "/rules/"),(where,key,value))
        for where in ("rules","changes"):
            for value in (time.time()+86400,"soon",None,[],10**400): spoil(where,"at",value)
            spoil(where,"names",[["build"]]); spoil(where,None,5)
        spoil("changes","checks",[{}])
    def test_two_runs_at_once_do_not_both_ask(self):
        with cr.alone(self.state): self.assertIn("not done yet",self.run_it()[1]); self.assertEqual([],self.asked())
        self.repo.pull(1); self.read()
    def test_a_run_that_is_cut_short_still_counts(self):
        with mock.patch.object(cr.GitHub,"fetch",side_effect=KeyboardInterrupt), mock.patch.object(threading,"excepthook",lambda *a:None): self.read()
        self.assertEqual(1,len(json.loads(self.state.read_text())["asked"]))
    def test_a_state_file_that_cannot_be_written_stops_it(self):
        self.state = self.dir/"none"/"state.json"; self.assertIn("could not be kept",self.run_it()[1]); self.assertEqual([],self.asked())

class FullDisk(unittest.TestCase):
    def test_a_state_that_cannot_be_written_leaves_no_half_file(self):
        with tempfile.TemporaryDirectory() as d:
            memory = cr.Memory(Path(d)/"state.json")
            with mock.patch.object(cr.json,"dump",side_effect=OSError(28,"No space left on device")), self.assertRaises(SystemExit): memory.save()
            self.assertEqual([],list(Path(d).iterdir()))

class Program(Case):
    def test_without_live_nothing_is_asked(self):
        out,error = self.run_it(live=False); self.assertIsNone(error); self.assertIn("maker/tool",out); self.assertNotIn("made-up",out); self.assertEqual(([],[]),(self.asked(),self.atlas.got))
    def test_print_sends_nothing(self):
        self.repo.pull(1); out,_ = self.run_it("--print"); self.assertIn('"Change 1"',out); self.assertEqual([],self.atlas.got)
    def test_atlas_says_no_or_something_odd(self):
        self.atlas.code = 403; self.assertIn("maker/tool: Atlas refused",self.run_it()[1])
        for odd in ("../../user","a/b?c","a/..","https://example.com"): self.atlas.projects = [dict(repo=odd,simulated=False)]; self.assertIn("broken",self.run_it()[1]); self.assertEqual([],self.asked())
        self.atlas.projects = []; self.assertIn("No projects",self.run_it()[0])
    def test_addresses_must_be_safe(self):
        for bad in ("http://example.com","ftp://127.0.0.1","https://a b"):
            for flag in ("--base","--github"): self.assertIn("must use https",self.run_it(flag,bad)[1])
    def test_units(self):
        out,_ = self.run_it("--units",str(self.dir/"u")); text = (self.dir/"u/atlas-changes.service").read_text(); self.assertIn("Nothing is scheduled",out); self.assertIn(" --live",text); self.assertNotIn("{",text); self.assertIn("600",(self.dir/"u/atlas-changes.timer").read_text())
    def test_the_log_says_how_each_run_ended(self):
        log = self.dir/"log.txt"; self.repo.pull(1); run = lambda:(self.run_it("--log",str(log)),log.read_text().splitlines()[-1])[1]
        self.assertRegex(run(),r"^\d{4}-\d\d-\d\d \d\d:\d\d UTC Told Atlas: maker/tool 1 open$")
        self.hub.instead = {"/pulls":(500,b"",{})}; self.assertIn("Told Atlas: maker/tool unreachable",run())
        self.atlas.code = 403; self.assertIn("Failed: maker/tool: Atlas refused",run())
        with mock.patch.object(cr,"readings",side_effect=ZeroDivisionError("private words")), self.assertRaises(ZeroDivisionError): run()
        self.assertIn("Failed: ZeroDivisionError",(text := log.read_text())); self.assertNotIn("private words",text); self.assertNotIn("sample-token",text)
        log.write_text("old\n"*1000); run(); self.assertEqual(cr.KEEP,len(log.read_text().splitlines()))
        log.unlink(); log.mkdir(); self.atlas.code = 200; self.hub.instead = {}; self.assertEqual(("",None),self.run_it("--log",str(log)))
        self.assertIsNone(cr.options([]).log)
    def test_without_a_window_there_is_nowhere_to_print(self):
        self.repo.pull(1)      # as under pythonw
        with mock.patch.object(sys,"stdout",None), mock.patch.object(sys,"stderr",None):
            cr.main(["--base",self.base,"--github",self.hub_url,"--token-file",str(self.dir/"token"),"--state",str(self.state),"--live"])
        self.assertEqual(1,len(self.atlas.got))

ME = "S-1-5-21-1-2-3-1001"
class Lines(Case):
    """LOC-01: the same run counts main of Atlas and hands Atlas the numbers."""
    def setUp(self):
        super().setUp()
        self.source = self.dir/"github"; self.source.mkdir()
        env = dict(os.environ,GIT_AUTHOR_NAME="Maker",GIT_AUTHOR_EMAIL="m@example.invalid",GIT_COMMITTER_NAME="Maker",GIT_COMMITTER_EMAIL="m@example.invalid",GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM="1")
        self.git = lambda *a: subprocess.check_output(["git","-C",str(self.source),*a],env=env,text=True).strip()
        self.git("init","--quiet","-b","main"); self.commit("one\ntwo\n")
    def commit(self,text):
        (self.source/"tool.py").write_text(text); self.git("add","-A"); self.git("commit","--quiet","-m","work"); return self.git("rev-parse","HEAD")[:12]
    def counted(self): return cr.count_lines(self.dir,str(self.source))
    def test_main_is_counted_again_when_it_moves(self):
        first = self.counted(); self.assertEqual((self.git("rev-parse","HEAD")[:12],2),(first["revision"],first["trend"][-1][1]))
        moved = self.commit("one\ntwo\nthree\n"); second = self.counted()
        self.assertEqual((moved,3,cr.loc.GIT),(second["revision"],second["trend"][-1][1],["git"]))
        self.assertFalse((self.dir/"atlas.git"/"tool.py").exists())  # Nothing is checked out.
    def test_what_a_cut_off_run_left_does_not_stop_the_next(self):
        self.counted(); mirror = self.dir/"atlas.git"
        (mirror/"HEAD").unlink(); (mirror/"refs/heads/main.lock").write_text(""); (mirror/"objects/pack/tmp_pack_half").write_text("x")
        moved = self.commit("one\n")
        self.assertEqual(moved,self.counted()["revision"])
        self.assertFalse((mirror/"objects/pack/tmp_pack_half").exists())
    def test_the_same_main_is_not_counted_twice(self):
        first = self.counted()
        with mock.patch.object(cr.loc,"count",side_effect=AssertionError("counted again")): again = self.counted()
        self.assertEqual(json.loads(json.dumps(dict(first,read=again["read"]))),json.loads(json.dumps(again)))
        (self.dir/"lines.json").write_text("damaged"); self.assertEqual(first["revision"],self.counted()["revision"])
    def test_a_refused_report_still_says_what_the_count_did(self):
        self.atlas.code = 403
        with mock.patch.object(cr,"ATLAS","maker/tool"),mock.patch.object(cr,"count_lines",side_effect=KeyError()):
            with self.assertRaises(SystemExit) as e: self.log()
        self.assertIn("; lines not counted: KeyError",str(e.exception.code))
    def test_only_the_numbers_go_to_atlas(self):
        data = self.counted()
        with mock.patch.object(cr,"count_lines",return_value=data),mock.patch.object(cr,"ATLAS","maker/tool"): said = self.log()
        self.assertIn("; lines at "+data["revision"],said)
        self.assertEqual([("/v1/changes/report",),("/v1/usage/code",)],[(p,) for p,_,_ in self.atlas.got])
        self.assertEqual(json.loads(json.dumps(data)),self.atlas.got[-1][2])
    def test_not_counted_unless_atlas_is_on_the_list_and_never_when_printing(self):
        with mock.patch.object(cr,"count_lines") as count:
            self.read()
            with mock.patch.object(cr,"ATLAS","maker/tool"): self.run_it("--print")
            count.assert_not_called()
    def test_a_failure_leaves_the_pull_requests_alone(self):
        with mock.patch.object(cr,"ATLAS","maker/tool"):
            with mock.patch.object(cr,"count_lines",side_effect=subprocess.TimeoutExpired("git",120)): said = self.log()
        self.assertIn("; lines not counted: TimeoutExpired",said)
        self.assertEqual(["/v1/changes/report"],[p for p,_,_ in self.atlas.got])
    def log(self):
        """One run. Gives what it says at the end."""
        self.atlas.got.clear()
        return cr.work(cr.options(["--base",self.base,"--github",self.hub_url,"--token-file",str(self.dir/"token"),"--state",str(self.state),"--live"]))

class Windows(Case):
    """The Windows side with a pretend answer from PowerShell. What Windows itself says is not tried here."""
    def test_only_the_owners_own_file_will_do(self):
        good = f"{ME}\r\nAllow S-1-5-18\r\nAllow S-1-5-32-544\r\nAllow {ME}\r\n"; self.assertTrue(dns_reporter.private(good)); self.assertTrue(dns_reporter.private(good+"Deny S-1-1-0\r\n"))
        for other in ("S-1-1-0","S-1-5-11","S-1-5-32-545","S-1-5-21-1-2-3-1002","S-1-5-21-1-2-3-10011",""): self.assertFalse(dns_reporter.private(good+f"Allow {other}\r\n"),other)
        for odd in ("",ME,"Allow S-1-5-18","\n\n",f"Allow {ME}\nAllow {ME}",good+"Something else"): self.assertFalse(dns_reporter.private(odd),odd)
    def test_a_token_others_can_read_is_refused(self):
        self.repo.pull(1); os.chmod(self.dir/"token",0o644); says = dict(return_value=f"{ME}\nAllow {ME}\n")
        with mock.patch.object(dns_reporter,"WINDOWS",True):
            with mock.patch.object(dns_reporter,"windows_access",**says): self.read("--log",str(self.dir/"log"))
            for wrong,why in ((dict(return_value=f"{ME}\nAllow S-1-5-11\n"),"Other users can read"),(dict(side_effect=FileNotFoundError),"Cannot tell"),(dict(side_effect=subprocess.TimeoutExpired("x",1)),"Cannot tell")):
                with mock.patch.object(dns_reporter,"windows_access",**wrong): self.assertIn(why,self.run_it("--log",str(self.dir/"log"))[1]); self.assertEqual([],self.asked())
            (self.dir/"token").unlink(); self.assertIn("Cannot read",self.run_it("--log",str(self.dir/"log"))[1])
    def test_its_files_have_a_place_of_their_own(self):
        with mock.patch.object(dns_reporter,"WINDOWS",True): a = cr.options([])
        self.assertEqual([str(Path.home()/"AtlasReader"/n) for n in ("token","state.json","log.txt")],[a.token_file,a.state,a.log])

if __name__=="__main__": unittest.main()
