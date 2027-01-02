"""Every section of the page draws from a full overview without a script error or a stray blank."""
import json, shutil, subprocess, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from api_case import ApiCase
import job_records

HERE = Path(__file__).resolve().parent

@unittest.skipUnless(shutil.which("node"),"needs Node")
class Page(ApiCase):
    def owns_a_posting(self):
        """A made-up posting, brought in as the importer does it. Most of its values are missing."""
        at = "2026-12-20T10:00:00+00:00"; row = {**dict.fromkeys(job_records.Posting.model_fields),**dict(id="0"*11+"1",source="a",external_id="1",company="Sample Lamps",title="Lamp Tester",first_seen=at,last_seen=at,active=1)}
        self.ok("owner","job-search/import",import_id="a",as_of=at,parts=1,counts=dict(postings=1,decisions=0,passes=0,ratings=0,locals=0))
        self.ok("owner","job-search/import/part",import_id="a",part=1,records=json.dumps(dict(postings=[row]))); self.ok("owner","job-search/import/finish",import_id="a")
    def test_every_section_draws(self):
        self.scoped("reviewer","review"); self.scoped("maker","task")
        self.ok("owner","tasks",id="r",title="Reviewed task",needs_review=True)
        for n in range(3):
            self.ok("maker","tasks/r/attempt",revision=1+2*n,provider="claude",outcome="passed",evidence="x",command="c"); self.ok("reviewer","tasks/r/review",revision=2+2*n,number=n+1,verdict="changes",evidence="Explain why"); self.clock += 700
        now = datetime.fromtimestamp(self.clock,timezone.utc).isoformat()
        def home(action):
            rev = self.get("owner","overview")["device"]["revision"]
            self.ok("owner","home",revision=rev,action=action)
        self.ok("owner","status/report",reading=dict(id="sample-computer",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,
            max_age_minutes=5,payload=dict(condition="up",cpu_pct=5,backup=dict(result="success",completed_at=now))))
        self.ok("owner","alerts/planned",source="sample-computer",until=datetime.fromtimestamp(self.clock+3600,timezone.utc).isoformat())
        for a in ("plug-on","network-up","observe-running","restart"): home(a)
        self.ok("owner","usage",task_id="t",provider="claude",observed_at=now)
        self.ok("owner","compare/rate",provider="claude",observed_at=now,fresh_cents=1,cached_cents=1,output_cents=1)
        self.ok("owner","costs/reading",provider="claude",observed_at=now,cost_cents=2000,period_start="2026-12-01T00:00:00Z",period_end="2027-01-01T00:00:00Z")
        self.ok("owner","tasks",id="t",title="Sample task")
        self.ok("owner","tasks/t/attempt",revision=1,provider="claude",outcome="passed",evidence="x",command="c")
        self.ok("owner","tasks",id="gone",title="Dropped"); self.ok("owner","tasks/gone/cancel",revision=1,reason="Not needed")
        self.ok("owner","memory",revision=1,project="P",note="n")
        self.ok("owner","projects",revision=1,project="atlas",source="Atlas",verified="gates",next="home day")
        self.ok("owner","radio/report",receiver="attic",decoder="ok",headers=["ZCZC-WXR-TOR-039001+0045-3630000-KABC/NWS-"])
        self.ok("owner","dns/report",resolver="sample-pihole",answering=True,api_ok=True,blocking="enabled",queries_total=200,queries_blocked=30)
        today = int(self.clock//86400)
        for back in range(2,12): self.sql("INSERT INTO dns_days VALUES('sample-pihole',?,1,1440,1439,?,90,7)",today-back,1000+back)
        self.ok("owner","dns/change",revision=1,action="deny",domain="ads.example.com")
        self.ok("owner","features/sample"); self.ok("owner","changes/sample")
        self.owns_a_posting()
        self.ok("owner","gig/shifts",id="made-up",day="2026-12-28",start="17:30",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
        when = datetime.now().date(); day = lambda back:str(when-timedelta(days=back))
        ledger = {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1200.50",balanceDate=day(1))},
            transactions={"t":dict(id="t",accountId="a",amount="42.10",date=day(0),description="Paper shop",status="posted"),"u":dict(id="u",accountId="a",amount="-9.00",date=day(40),description="Kite refund",status="posted")})}
        self.ok("owner","ledger/import",records=json.dumps(ledger)); self.ok("owner","ledger/settings",settings=(HERE.parent/"apps/finance/owner.sample.json").read_text(encoding="utf8"))
        self.ok("owner","burble/import",settings=json.dumps(dict(homeLat=12.5,homeLon=-30.25)),places=json.dumps([dict(name="Sample Strip",dzId=900001,lat=12.4,lon=-30.2),dict(name="Sample Faraway",dzId=900002,lat=40.0,lon=-60.0)]),replace=True)
        self.ok("owner","services/sample"); self.ok("owner","services",id="web",name="Old web app"); self.ok("owner","services/web/retire",revision=1,retired=True)
        self.ok("owner","crew",id="builder",name="Builder",duty="Writes the change",part="staff",provider="claude")
        self.ok("owner","owners",area="job-search")
        shown = {f"services/{s}/history":self.get("owner",f"services/{s}/history") for s in ("sample-job-search","sample-gigcheck","sample-finance","sample-network","sample-new","web")}
        data = {**shown,"absent":["Host history"],"owners":(mine := self.get("owner","owners")),"tickets":self.get("owner","tickets?agent="+mine["owners"][0]["agent"]),"advisors":self.get("owner","advisors"),"services":self.get("owner","services"),"changes":self.get("owner","changes"),"crew/map?days=7":self.get("owner","crew/map"),"gig":self.get("owner","gig?today=2026-12-30"),"job-search/find":self.ok("owner","job-search/find"),"ledger/screen":self.get("owner","ledger/screen"),"burble":self.get("owner","burble"),"burble/weather":self.get("owner",f"burble/weather?day={day(0)}"),"overview":self.get("owner","overview"),"apps":self.get("owner","apps"),"features":self.get("owner","features"),"repo-tickets":self.get("owner","repo-tickets"),
            "expect":["Live readings are switched off, so GitHub is not asked.","All issues at GitHub","Product Owner: off","Checks failed · 1","Ready for your decision · 1","sample/busy-app #21","2 of 3 required checks passed","from someone else: sample-stranger","GitHub cannot be reached. Last tried","No reader has reported on it.","Nothing open in sample/quiet-app.","unknown (was: checks passed)","The hourly limit left no room to ask about its checks yet.","Choose the projects","Weather fetching is switched off","Sample Strip","Not listed: farther than 250 miles (1)","This is not a safety decision","Home latitude","Net worth","$1,200.50","This is a copy of your older Finance app. It does not update by itself.","How long the cash lasts","Not known: No commitments are entered.","Bills due","Not known: No monthly limit is set.","Paper shop","-$42.10","$9.00","Lamp Tester","Sample Lamps · place unknown","1 posting","A copy of your records from","$415.00 to go this week","2026-12-28 17:30 · Spark","$100.00 paid, less $15.00 for 60 miles at $0.25 a mile, leaves $85.00","By platform","Hourly goal, $","Builder","The gauge is off and holds nothing back","5%, a guess until 5 are measured","Add or change an agent","Second choice, when the first cannot be used","2 agents · 0 working","Not configured","It is switched off. You can change this.","Choose an agent to see its runs","Sample GigCheck · sample data","Add or change a service","unknown (was running)","Ran out of memory","109 of 156 hours checked","not checked","Bring back Old web app","Day by day (UTC)","stopped","Older days","Desktop · sample data","restart in progress","Agent work","By task","Add or change","Allowance left","Subscriptions in ","Lines of code","Lines by day (UTC)","Code only","This month","Radio scanner · receive only",
                      "Project index","Agree and switch on Astra","Check an offer","Compare a shift with its forecast","Forecast miles","Actual minutes","Desktop power","Practice: pretend to be the sensors","Emergency: frozen desktop","Open Chrome Remote Desktop","Pause heavy jobs","JOB-02 · Overdue and due-today follow-ups","No independent review yet","Expected: 1 and 1","How it hangs together","Observed cost","3 failures in a row","changes requested by reviewer: Explain why","Let it continue","Cancelled: Not needed","Home DNS · Pi-hole","sample-pihole, day by day (UTC)","answered 100% of 1 check","answered 99.9% of 1440 checks","no reading","Counts cover the 24 hours before the last reading of each day","Older days of sample-pihole","Queries 1,011","ads.example.com","(15%)"]}
        r = subprocess.run(["node","render.cjs"],cwd=HERE,input=json.dumps(data),capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stderr)
        # NET-5: another sign-in is told that the DNS totals are the owner's, not that they are unknown.
        self.scoped("phone","read")
        owners = data; data = data | dict(overview=self.get("phone","overview"),gig={},**{"ledger/screen":{},"burble":{}},changes={},expect=["Only the owner’s sign-in shows these.","Cash runway","Only the owner’s sign-in shows the real records.","Week of","Overdue: ","Due today: ","Finished shifts","Home DNS · Pi-hole","Blocking enabled","Totals are shown only to the owner"],absent=["sample/busy-app","Choose the projects","How long the cash lasts","Paper shop","Sample Strip","Lamp Tester","to go this week","Queries ","sample-pihole, day by day","on blocklists"])
        r = subprocess.run(["node","render.cjs"],cwd=HERE,input=json.dumps(data),capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stderr)
        # NEXT-6: NextDNS's reader only counts, so the page says nothing it cannot know and never calls it a Pi-hole.
        def network(who,expect,absent):
            view = self.get(who,"overview"); view["dns"] = dict(view["dns"],resolvers=[x for x in view["dns"]["resolvers"] if x["kind"]=="nextdns"])
            r = subprocess.run(["node","render.cjs"],cwd=HERE,input=json.dumps((owners if who=="owner" else data)|dict(overview=view,expect=["Home DNS · NextDNS",*expect],
                absent=["Home DNS · Pi-hole","Whether it answers","Blocking enabled","answered 100%","on blocklists"," · devices ",*absent])),capture_output=True,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stderr)
        self.ok("owner","dns/report",resolver="nextdns",kind="nextdns",answering=True,api_ok=True,blocking="unknown",queries_total=5000,queries_blocked=1000,queries_month=61000)
        network("owner",["counts are current","Lookups, 24 hours","5,000","1,000","20%","Lookups this month","61,000","300,000 lookups a month","Full bar: lookups","not bytes","nextdns, day by day (UTC)","1 reading","Lookups 5,000 · blocked 1,000 (20%)"],[])
        network("phone",["counts are current","Totals are shown only to the owner"],["5,000","61,000","Lookups, 24 hours","nextdns, day by day","Full bar"])
        self.ok("owner","dns/report",resolver="nextdns",kind="nextdns",answering=True,api_ok=False)
        network("owner",["counts could not be read","NextDNS gave no counts","unknown"],["counts are current"])
        self.clock += 4*3600; network("owner",["unknown (stale)","No reading in over 3 hours"],["counts are current","NextDNS gave no counts"])
        # NEXT-6: a first reading that failed draws no graph, and nothing on it reads as zero.
        view = self.get("owner","overview"); r0 = view["dns"]["resolvers"][0]
        for day in r0["days"]: day.update(queries_total=None,queries_blocked=None,blocked_pct=None)
        view["dns"] = dict(view["dns"],resolvers=[r0])
        r = subprocess.run(["node","render.cjs"],cwd=HERE,input=json.dumps(owners|dict(overview=view,expect=["Home DNS · NextDNS","Last heard from"],absent=["Full bar","Tallest"])),capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stderr)
        # NEXT-7: before any reading the owner is told what is missing. Nothing reads as zero.
        view = self.get("owner","overview"); view["dns"] = dict(view["dns"],resolvers=[])
        r = subprocess.run(["node","render.cjs"],cwd=HERE,input=json.dumps(owners|dict(overview=view,expect=["NextDNS counts: unknown","needs a NextDNS key","not bytes"],absent=["Lookups this month","No resolver has reported"])),capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stderr)

if __name__=="__main__": unittest.main()
