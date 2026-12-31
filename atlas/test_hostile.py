"""Hostile input: every write route answers with a refusal, never a crash, and the overview keeps working."""
import json, unittest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from api_case import ApiCase
import app

HUGE = 10**30
DATES = ("0001-01-01T00:00:00+14:00","9999-12-31T23:59:59-14:00","1969-12-31T00:00:00Z")
TEXT = ("\\ud800","\\u0000","<script>alert(1)</script>","'; DROP TABLE tasks; --","../../etc/passwd","é"*50)
class Hostile(ApiCase):
    def setUp(self):
        super().setUp()
        self.http = TestClient(app.app,base_url="http://localhost",raise_server_exceptions=False)
        for n,s in (("w","worker"),("t","task"),("r","report"),("h","home"),("e","read")): self.scoped(n,s)
    def raw(self,who,path,body):
        """Send JSON as written, so lone surrogates and NaN reach the server the way an attacker would send them."""
        r = self.http.post("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens[who],"Content-Type":"application/json"},content=body)
        self.assertLess(r.status_code,500,(path,body[:300],r.text[:200]))
        o = self.http.get("/v1/overview",headers={"Authorization":"Bearer "+self.tokens["owner"]}); self.assertEqual(o.status_code,200,(path,body[:300]))
        return r
    def variants(self,who,path,good):
        """Replace each field in turn, however deep, with each hostile value."""
        def spots(v,at=()):
            if isinstance(v,dict):
                for k,x in v.items(): yield from spots(x,at+(k,))
            elif isinstance(v,list):
                for i,x in enumerate(v): yield from spots(x,at+(i,))
            else: yield at
        n = 0
        for at in spots(good):
            for bad in ['"%s"'%t for t in TEXT]+['"%s"'%d for d in DATES]+["NaN","Infinity","-1","1e308",str(HUGE),"true","null","[]","{}"]:
                copy = json.loads(json.dumps(good)); node = copy
                for k in at[:-1]: node = node[k]
                node[at[-1]] = "@@"
                n += 1
                if at[0]!="request_id": copy["request_id"] = f"v{path.replace('/','-')}{n}"
                self.raw(who,path,json.dumps(copy).replace('"@@"',bad))
        return n
    def test_every_write_route(self):
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        soon,later = (datetime.fromtimestamp(self.clock+s,timezone.utc).isoformat() for s in (3600,86400))
        self.ok("t","tasks",id="a",title="x"); self.ok("owner","services/sample"); self.ok("owner","allowance/claude",revision=1,reader="r")
        reading = dict(id="pc",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,payload=dict(condition="up",cpu_pct=1,temp_c=1,uptime_s=1,
            services=[dict(name="web",state="running")],backup=dict(result="success",completed_at=now,target_hours=24,restore_verified=True,restore_at=now)))
        base = dict(request_id="x")
        cases = [("t","tasks",dict(id="b",title="x",needs=["a"],max_attempts=2,max_seconds=9)),
            ("t","tasks/a/attempt",dict(revision=1,provider="claude",model="m",outcome="failed",evidence="x",fresh_tokens=1,cached_tokens=1,output_tokens=1,duration_ms=1,commit="abcdef0",command="c",effort="low")),
            ("owner","tasks/a/limits",dict(revision=1,max_attempts=3,max_seconds=9)),("t","tasks/zz/cancel",dict(revision=1)),
            ("w","tasks/a/missing",dict(why="x")),("r","status/report",dict(reading=reading)),("owner","alerts/planned",dict(source="pc",until=now)),("owner","status/zz/remove",{}),
            ("owner","costs/reading",dict(provider="claude",observed_at=now,allowance_left_pct=5,resets_at=now,cost_cents=5,period_start=now,period_end=now,short_left_pct=5,short_resets_at=now)),("owner","fuel/claude",dict(revision=1,enabled=True,keep_early=40,keep_middle=20,keep_last=5)),
            ("owner","allowance/codex",dict(revision=1,reader="r")),("r","allowance/claude/report",dict(observed_at=now,left_pct=5,resets_at=later,short_left_pct=5,short_resets_at=soon)),
            ("owner","crew",dict(id="a",name="A",duty="x",part="staff",provider="claude",fallback="codex",share_pct=5)),("owner","crew/a/change",dict(revision=1,name="A",duty="x",part="staff",provider="claude",fallback="codex",share_pct=5)),("owner","crew/a/switch",dict(revision=1,enabled=True)),
            ("w","providers/claude/pause",dict(reason="quota",detail="x",resets_at=5)),("owner","providers/claude/switch",dict(revision=1,enabled=True)),
            ("h","approvals",dict(action="restart",revision=1)),("owner","approvals/zz/approve",dict(minutes=5)),("h","home",dict(revision=1,action="light-on",approval="x")),
            ("w","workers/claim",dict(task_id="a",revision=1,adapter="claude",ttl=9,agent="a")),("owner","memory",dict(revision=1,project="P",note="x")),
            ("owner","identities",dict(name="n",scopes=["read"])),("owner","controls/resume",dict(revision=1)),
            ("owner","usage",dict(task_id="a",provider="claude",model="m",effort="low",observed_at=now,outcome="passed",fresh_tokens=1,cached_tokens=1,output_tokens=1,duration_ms=1)),
            ("owner","usage/1/remove",{}),("h","voice",dict(source="kitchen",heard="lights on")),("h","voice",dict(source="kitchen",heard="add x to the backlog")),
            ("r","radio/report",dict(receiver="a",decoder="ok",headers=["ZCZC-WXR-TOR-039001+0045-3630000-KABC/NWS-"])),("owner","radio/clear",{}),("owner","projects",dict(revision=1,project="p",source="s",verified="v",blocker="b",next="n")),
            ("owner","services",dict(id="web",name="Web",group="Apps",address="http://box:8090/",host="box")),("owner","services/zz/change",dict(revision=1,name="Web",address="http://box/",host="h")),("owner","services/zz/retire",dict(revision=1,retired=True)),
            ("r","services/report",dict(service="sample-new",observed_at=now,state="running",reason="x",opens_total=1,errors_total=1,memory_mb=1,storage_mb=1)),
            ("owner","memory/rollback",dict(revision=1,project="P",to=2)),("owner","compare/rate",dict(provider="claude",observed_at=now,fresh_cents=1,cached_cents=1,output_cents=1)),("owner","controls/heavy",dict(revision=1,paused=True)),("owner","home",dict(revision=1,action="emergency-cycle",confirm="data-loss")),
            ("owner","advisors/fable/switch",dict(revision=1,enabled=True,zone="UTC",agree=True)),("owner","advisors/astra/settings",dict(revision=1,per_week=1,model="m",stand_in="wait")),("w","advisors/1/begin",{}),("owner","advisors/1/withdraw",{}),
            ("w","advisors/ask",dict(advisor="fable",kind="line",task="a",question="x",lean="y",project="a/b",commit="a"*40,files=[dict(path="a.py",text="x")])),("w","advisors/1/give",dict(claim="a"*16,outcome="answered",text="x",model="m",resets_at=5)),
            ("owner","owners",dict(area="job-search")),("owner","owners/job-search-owner/agree",dict(revision=1,agree=True,mark="a"*16,zone="UTC")),("owner","owners/job-search-owner/settings",dict(revision=1,hour=6,trial=1)),("owner","owners/job-search-owner/notes",dict(revision=1,number=1)),
            ("w","owners/job-search-owner/begin",dict(provider="claude")),("w","owners/runs/1/give",dict(claim="a"*16,outcome="answered",text="{}",model="m",resets_at=5)),
            ("owner","tickets/1/change",dict(revision=1,title="x",notice="x",today="x",checks=["x","y"],unchanged="x",size="small")),("owner","tickets/1/turn-down",dict(revision=1,why="x")),("owner","tickets/1/approve",dict(revision=1,agent="a",project="p",test="t")),
            ("owner","owners/job-search-owner/agree",dict(revision=1,agree=True,mark="a"*16,zone="UTC",what="career")),("owner","job-search/drafts/me",dict(revision=0,me='{"name":"x"}')),("owner","job-search/drafts/postings/zz",dict(questions="x",resume="r",letter=True)),("owner","job-search/drafts/postings/zz/preview",dict(questions="x",resume="r",letter=True)),
            ("owner","job-search/drafts/agree",dict(revision=1,agree=True,mark="a"*16,zone="UTC")),("owner","job-search/drafts/settings",dict(revision=1,per_day=1,per_week=1,again=1,model="sonnet")),("w","job-search/drafts/runs/1/begin",dict(provider="claude")),
            ("w","job-search/drafts/runs/1/give",dict(claim="a"*16,outcome="answered",text="{}",model="m",resets_at=5)),("owner","job-search/drafts/runs/1/withdraw",{}),("owner","job-search/drafts/runs/1/settle",dict(revision=1,n=0,text="x"))]
        for who,path,body in cases: self.assertGreater(self.variants(who,path,{**base,**body}),10,path)
    def test_finishing_work(self):
        good = dict(request_id="x",lease_id="L",outcome="failed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=1),
            usage=dict(model="m",fresh_tokens=1,cached_tokens=1,output_tokens=1,effort="low"))
        for i,(field,bad) in enumerate([(("result","exit_code"),str(HUGE)),(("usage","fresh_tokens"),str(HUGE)),(("usage","model"),'"\\ud800"'),(("result","log"),'"\\ud800"'),(("result","diff"),'"\\u0000"'),(("evidence",),'"\\udfff"')]):
            self.ok("t","tasks",id=f"f{i}",title="x")
            lease = self.ok("w","workers/claim",task_id=f"f{i}",revision=1,adapter="isolated")["lease_id"]
            body = json.loads(json.dumps(good)); body.update(request_id=f"fin{i}",lease_id=lease); node = body
            for k in field[:-1]: node = node[k]
            node[field[-1]] = "@@"
            self.raw("w","workers/finish",json.dumps(body).replace('"@@"',bad)); self.ok("t",f"tasks/f{i}/cancel",revision=next(t for t in self.get("owner","overview")["tasks"] if t["id"]==f"f{i}")["revision"])
    def test_odd_addresses(self):
        for path in ("tasks/%00/attempts/1/result","tasks/a/attempts/"+str(HUGE)+"/result","tasks/..%2f..%2fetc/attempts/1/result"):
            self.assertLess(self.http.get("/v1/"+path,headers={"Authorization":"Bearer "+self.tokens["e"]}).status_code,500,path)
    def test_a_reporter_cannot_fill_the_alert_list(self):
        for n in range(30):
            self.clock += .01; now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
            self.ok("r","status/report",reading=dict(id="pc",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,
                payload=dict(condition="up",services=[dict(name=f"s{n}-{i}",state="stopped") for i in range(30)])))
        self.assertLessEqual(len(self.get("owner","overview")["alerts"]["open"]),60)

if __name__=="__main__": unittest.main()
