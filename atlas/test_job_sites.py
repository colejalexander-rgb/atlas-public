"""JOB-11: eight more hiring systems. The sites are pretend, and every employer, posting and address is made up."""
import asyncio, hashlib, json, re, time, unittest, urllib.parse
from unittest.mock import patch
import httpx
import app, job_careers, job_fetch, job_records, job_sites, job_sources as sources
from adapters.jobsearch import posting
import test_job_fetch as fetching
from test_job_fetch import PACK, Pace

ID = "11111111-2222-4333-8444-555555555555"
ADP = f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={ID}&ccId=19000101_000001"
LISTS = dict(
    icims=dict(url="https://careers-samplebank.icims.com"),
    ultipro=dict(url=f"https://recruiting2.ultipro.com/SAM1000PLE/JobBoard/{ID}/"),
    oracle=dict(url="https://abcd.fa.us1.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1"),
    adp=dict(url=ADP),rippling=dict(slug="sample-help"),
    paylocity=dict(url=f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{ID}"),
    neogov=dict(slug="exampletonoh"),
    taleo_tbe=dict(url="https://abc.tbe.taleo.net/abc01/ats/careers/v2/searchResults?org=SAMPLE&cws=38",state="OH"))
# What each site's ID for posting n is in the older app.
EXTERNAL = dict(icims="careers-samplebank.icims.com:{}",ultipro="U{}",oracle="abcd.fa.us1.oraclecloud.com:{}",adp=ID+":{}_1",rippling="sample-help:R{}",paylocity="{}",neogov="exampletonoh:{}",taleo_tbe="SAMPLE:{}")
HOSTS = {"careers-samplebank.icims.com":"icims","recruiting2.ultipro.com":"ultipro","abcd.fa.us1.oraclecloud.com":"oracle","workforcenow.adp.com":"adp","ats.rippling.com":"rippling","api.rippling.com":"rippling",
    "recruiting.paylocity.com":"paylocity","www.governmentjobs.com":"neogov","abc.tbe.taleo.net":"taleo_tbe"}
FULL = f"<p>{PACK}</p>"
def ident(site,n): return hashlib.sha1(f"{site}:{EXTERNAL[site].format(n)}".encode()).hexdigest()[:12]
def lists(*sites,**more): return dict(companies=[dict(name=f"Sample {s}",ats=s,**LISTS[s],**more.get(s,{})) for s in sites or LISTS],remote_boards={})
def schema(text): return f'<html><script type="application/ld+json">{json.dumps({"@type":"JobPosting","description":text,"datePosted":"2026-12-20"})}</script></html>'

def card(n,title,where="US-OH-Exampleton",more="",host="careers-samplebank.icims.com"):
    return (f'<li class="iCIMS_JobCardItem"><span class="sr-only field-label">Job Locations</span> <span >\n {where}</span><a href="https://{host}/jobs/{n}/seed-packer/job?in_iframe=1" class="x">'
        f'<h3 > {title}</h3></a><dl>{more}</dl></li>')
def field(name,value): return f'<div><dt class="iCIMS_JobHeaderField">{name}</dt><dd class="iCIMS_JobHeaderData"><span title="x">{value}</span></dd></div>'
def item(n,title,where="City Hall, Exampleton",per="Hour"):
    return (f'<item xmlns:joblisting="http://www.neogov.com/namespaces/JobListing"><link>https://www.governmentjobs.com/careers/exampletonoh/jobs/{n}-0</link><title>{title}</title>'
        f'<description>&lt;p&gt;{PACK} Caf\u00e9 garden.&lt;/p&gt;</description><joblisting:jobId>{n}</joblisting:jobId><joblisting:advertiseFromDate>Sat, 19 Dec 2026 00:00:00:0</joblisting:advertiseFromDate>'
        f'<joblisting:minimumSalary>40.5</joblisting:minimumSalary><joblisting:maximumSalary>45</joblisting:maximumSalary><joblisting:salaryInterval>{per}</joblisting:salaryInterval>'
        f'<joblisting:examplesofduties>&lt;ul&gt;&lt;li&gt;Label trays&lt;/li&gt;&lt;/ul&gt;</joblisting:examplesofduties><joblisting:location>{where}</joblisting:location></item>')
def row(n,title,where="Exampleton",link="https://abc.tbe.taleo.net/abc01/ats/careers/v2/viewRequisition?org=SAMPLE&amp;cws=38&amp;rid={}"):
    return f'<h4 class="oracletaleocwsv2-head-title"><a href="{link.format(n)}" class="viewJobLink">{title}</a></h4>\n<div tabindex="0" >Garden</div>\n<div tabindex="0" >{where}</div>'

class Sites:
    """Stands in for the eight sites. has: {site: [(number, title)]}."""
    def __init__(self):
        self.has,self.asked,self.says = {s:[(1,"Seed Packer")] for s in LISTS},[],lambda url:None
    def __call__(self,request):
        self.asked.append(request); url = request.url
        said = self.says(url)
        if said is None: said = getattr(self,HOSTS[url.host])(url,request)
        if isinstance(said,httpx.Response): return said
        return httpx.Response(200,stream=httpx.ByteStream((said if isinstance(said,str) else json.dumps(said)).encode()))
    def icims(self,url,_):
        if url.path!="/jobs/search": return schema(FULL)
        rows,at = self.has["icims"],int(url.params["pr"])*2
        return f"<html>Page\n   {at//2+1} of {max(1,-(-len(rows)//2))}<ul>"+"".join(card(*r) for r in rows[at:at+2])+"</ul></html>"
    def ultipro(self,url,request):
        if url.path.endswith("/OpportunityDetail"): return '<script>var o = {"Description":null,"W":{"Description":""},"X":{"Description":'+json.dumps(FULL)+',"Y":1}}</script>'
        at = json.loads(request.content)["opportunitySearch"]["Skip"]; rows = self.has["ultipro"]
        place = dict(LocalizedName="Main",Address=dict(City="Exampleton",State=dict(Code="OH")))
        return dict(totalCount=len(rows),opportunities=[dict(Id=f"U{n}",Title=t,Locations=[place],BriefDescription="Seeds.",PostedDate="2026-12-20T10:00:00.5Z") for n,t in rows[at:at+50]])
    def oracle(self,url,_):
        if url.path.endswith("Details"): return dict(items=[dict(ExternalDescriptionStr=FULL,ExternalQualificationsStr="<p>Gloves</p>")])
        at = int(re.search(r"offset=(\d+)",url.params["finder"])[1]); rows = self.has["oracle"]
        return dict(items=[dict(TotalJobsCount=len(rows),requisitionList=[dict(Id=str(n),Title=t,PrimaryLocation="Exampleton, OH, United States",PostedDate="2026-12-20",WorkplaceType="On-site",
            ShortDescriptionStr="Seeds.") for n,t in rows[at:at+50]])])
    def adp(self,url,_):
        if not url.path.endswith("/job-requisitions"): return dict(requisitionDescription=FULL)
        at = int(url.params["$skip"]); rows = self.has["adp"]
        place = dict(address=dict(cityName="Exampleton",countrySubdivisionLevel1=dict(codeValue="OH")),nameCode=dict(shortName=" Exampleton, OH, US"))
        return dict(meta=dict(totalNumber=len(rows)),jobRequisitions=[dict(itemID=f"{n}_1",requisitionTitle=t+" ",postDate="2026-12-20T19:40:00",requisitionLocations=[place],
            customFieldGroup=dict(stringFields=[dict(nameCode=dict(codeValue="ExternalJobID"),stringValue=f"9{n}")])) for n,t in rows[at:at+100]])
    def rippling(self,url,_):
        if url.host=="api.rippling.com": return dict(description=dict(role=FULL,company="<p>About us</p>"),createdOn="2026-12-20T08:45:04",payRangeDetails=[dict(rangeStart=40,rangeEnd=45,frequency="HOURLY",currency="USD")])
        rows,at = self.has["rippling"],int(url.params["page"])*2
        return dict(totalPages=-(-len(rows)//2),items=[dict(id=f"R{n}",name=t,url="https://elsewhere.example.invalid/",locations=[dict(name="Exampleton, OH",city="Exampleton",stateCode="OH",workplaceType="ON_SITE")]) for n,t in rows[at:at+2]])
    def paylocity(self,url,_):
        if "/Details/" in url.path: return schema(FULL)
        return "<script>\nwindow.pageData = "+json.dumps(dict(Jobs=[dict(JobId=n,JobTitle=t,LocationName="Main",JobLocation=dict(City="Exampleton",State="OH"),PublishedDate="2026-12-20T15:43:43-06:00",Description="Seeds.") for n,t in self.has["paylocity"]]))+";\n</script>"
    def neogov(self,url,_):
        return '<?xml version="1.0"?>\n<rss version="2.0"><channel><title>Exampleton, City of (OH), OH</title>'+"".join(item(n,t) for n,t in self.has["neogov"])+"</channel></rss>\n"
    def taleo_tbe(self,url,_):
        if url.path.endswith("/viewRequisition"): return f"<html><style>x{{}}</style><nav>Menu</nav><SCRIPT>if(a<b){{}}</SCRIPT><h1>{dict(self.has['taleo_tbe'])[int(url.params['rid'])]}</h1>{FULL}<footer>End</footer></html>"
        return "<html>"+"".join(row(n,t) for n,t in self.has["taleo_tbe"])+"</html>"

class Reading(fetching.ApiCase):
    ready,ended,fetch,postings = (getattr(fetching.Fetching,k) for k in ("ready","ended","fetch","postings"))
    def setUp(self):
        super().setUp(); self.sites = Sites()
        for p in (patch.object(sources,"time",Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.dict("os.environ",{"ATLAS_JOB_FETCH":"on"})):
            p.start(); self.addCleanup(p.stop)
        job_fetch._running,job_fetch._thread = False,None
        self.addCleanup(self.ended); self.get("owner","job-search")
    def full(self,site,n=1): return self.get("owner","job-search/postings/"+ident(site,n))["posting"]
    def read(self,site,said,**more):
        """(postings, whole, details) of one board that gives this answer."""
        self.sites.says = said if callable(said) else lambda url:said
        e = job_records.searches(json.dumps(lists(site,**{site:more})))["companies"][0]
        self.web = sources.Web(1e6); return sources.COMPANY[site](e,self.web)

    def test_every_site(self):
        """SITE-1 and SITE-3."""
        for site in LISTS: self.sites.has[site] = [(1,"Seed Packer"),(2,"Head Seed Packer")]
        self.ready(lists()); last = self.fetch()
        self.assertEqual([],[r for r in last["sources"] if not r["ok"] or r["skipped"]]); self.assertEqual((8,8),(len(last["sources"]),last["added"]))
        got = self.postings(); self.assertEqual({ident(s,1) for s in LISTS},set(got))
        for site in LISTS:
            p = got[ident(site,1)]; self.assertEqual((site,EXTERNAL[site].format(1),"Seed Packer",f"Sample {site}"),tuple(p[k] for k in ("source","external_id","title","company")))
            self.assertIn("Exampleton, OH",p["location"],site); self.assertIn(PACK,re.sub(r"\s+"," ",self.full(site)["text"]),site); self.assertTrue(p["url"].startswith("https://"))
            if site!="taleo_tbe": self.assertRegex(p["posted_at"],"^2026-12-(19|20)",site)
        self.assertEqual(set(HOSTS),{r.url.host for r in self.sites.asked}); self.assertFalse([r for r in self.sites.asked if "cookie" in r.headers])
        self.assertFalse([r.url for r in self.sites.asked if re.search(r"/2/seed|=U2|%222%22|/2_1|/R2|Details/2|rid=2",str(r.url))],"A posting that the rules drop is not read in full")
        self.assertEqual(dict(employers=8,boards=0,unread={}),self.get("owner","job-search/fetch")["lists"])
        before = len(self.sites.asked); again = self.fetch(); self.assertEqual((0,8,8),(again["added"],len(self.postings()),len(self.sites.asked)-before),"Nothing held is read in full again")
        self.assertEqual((40*2080,45*2080),tuple(got[ident("rippling",1)][k] for k in ("salary_min","salary_max")))
    def test_closed(self):
        """SITE-4. Only what the same employer listed is marked."""
        self.ready(lists())
        for site in LISTS: self.sites.has[site] = [(1,"Seed Packer"),(2,"Seed Packer II"),(3,"Seed Packer III")]
        self.fetch(); self.assertEqual(24,len(self.postings()))
        self.sql("UPDATE job_postings SET company='Other Farm',external_id='other:'||external_id,url='https://jobs.example.invalid/' WHERE id IN (%s)"%",".join("?"*8),*(ident(s,3) for s in LISTS))
        for site in LISTS: self.sites.has[site] = [(1,"Seed Packer")]
        last = self.fetch(); self.assertEqual([1]*8,[r["closed"] for r in last["sources"]])
        got = self.postings(); self.assertEqual([(1,0,1)]*8,[tuple(got[ident(s,n)]["active"] for n in (1,2,3)) for s in LISTS])
        for site in LISTS: self.sites.has[site] = []
        self.assertEqual([0]*8,[r.get("closed",0) for r in self.fetch()["sources"]],"A board that answers with nothing closes nothing")
    def test_pages(self):
        """SITE-4. Every page is read."""
        for site,n in dict(icims=5,ultipro=101,oracle=101,adp=201,rippling=5).items():
            with self.subTest(site):
                self.sites.has[site] = [(k,f"Seed Packer {k}") for k in range(1,n+1)]; del self.sites.asked[:]
                found,whole,details = self.read(site,lambda url:None); self.assertEqual((n,True,n,3),(len({j.id for j in found}),whole,len(details),len(self.sites.asked)))
    def test_a_board_that_may_hold_more_is_not_read_in_full(self):
        """SITE-4."""
        half = Sites()
        def short(site,**change):
            def said(url):
                data = getattr(half,site)(url,self.sites.asked[-1]); data.update(change) if site!="oracle" else data["items"][0].update(change); return data
            return said
        for site,said in dict(icims="<html>"+card(1,"Seed Packer"),ultipro=short("ultipro",totalCount=None),oracle=short("oracle",TotalJobsCount="7"),adp=short("adp",meta={}),rippling=short("rippling",totalPages=None),
                neogov="<rss><channel>"+item(1,"Seed Packer"),taleo_tbe="".join(row(n,"Seed Packer") for n in range(10))).items():
            with self.subTest(site): found,whole,_ = self.read(site,said); self.assertTrue(found); self.assertFalse(whole)
        self.assertFalse(self.read("oracle",lambda url:None,search=["seed"])[1],"Read through words")
        first = self.sites.has["icims"] = [(n,"Seed Packer") for n in range(1,5)]
        self.assertFalse(self.read("icims",lambda url:"<html>Page 2 of 2" if url.params["pr"]=="1" else None)[1],"A page without postings"); self.assertEqual(4,len(first))
        self.assertTrue(self.read("taleo_tbe","".join(row(n,"Seed Packer") for n in range(9)))[1])
    def test_a_full_posting_that_cannot_be_read(self):
        """SITE-3 and SITE-5. It is left out alone, and its employer is read."""
        full = {"icims":"/job","ultipro":"/OpportunityDetail","oracle":"Details","adp":"/1_1","rippling":"/jobs/R1","paylocity":"/Details/1","taleo_tbe":"/viewRequisition"}
        moved = lambda:httpx.Response(302,headers={"Location":"https://elsewhere.example.invalid/"},stream=httpx.ByteStream(b""))
        self.ready(lists(*full))
        for said in (lambda:"{}",moved,lambda:"[]"):
            self.sites.says = lambda url:said() if any(url.path.endswith(p) for p in full.values()) else None
            last = self.fetch(); self.assertEqual([(True,1,0)]*7,[(r["ok"],r.get("skipped"),r["added"]) for r in last["sources"]],(said(),last["sources"]))
        self.assertNotIn("elsewhere.example.invalid",{r.url.host for r in self.sites.asked}); self.assertEqual({},self.postings())
        self.sites.says = lambda url:httpx.Response(410,stream=httpx.ByteStream(b"")) if url.path.endswith("/job") else None
        last = self.fetch(); self.assertEqual((True,0,0),tuple(last["sources"][0][k] for k in ("ok","skipped","added")),"Closed since the list was read"); self.assertEqual(6,last["added"])
    def test_another_page_than_expected(self):
        """SITE-5."""
        self.ready(lists()); self.fetch(); before = self.postings()
        for said in ("<html>We are improving our site</html>","","{}","[]","null",'{"items":7,"jobRequisitions":7,"opportunities":7,"Jobs":7}',"window.pageData = {","window.pageData = ["+"["*5000):
            self.sites.says = lambda url:said; last = self.fetch()
            self.assertEqual({0},{r.get("closed",0)+r["added"] for r in last["sources"]}); self.assertEqual({"answer not readable"},{r["why"] for r in last["sources"]},said[:30]); self.assertEqual(before,{k:dict(v) for k,v in self.postings().items()})
    def test_strange_postings(self):
        """SITE-2 and SITE-5. One of another shape or from elsewhere is left out alone."""
        for site,said in dict(icims="<html>Page 1 of 1"+card(1,"Seed Packer")+card(2,"Seed Packer",host="elsewhere.example.invalid")+card("../3","Seed Packer")+'<li class="iCIMS_JobCardItem"></li>',
                taleo_tbe=row(1,"Seed Packer")+row(5,"Seed Packer",link="https://abc.tbe.taleo.net/abc01/ats/careers/v2/viewRequisition?org=OTHER&amp;rid={}")+row(2,"Seed Packer",link="https://elsewhere.example.invalid/abc01/ats/careers/v2/viewRequisition?org=SAMPLE&amp;rid={}")
                    +row(3,"Seed Packer",link="http://abc.tbe.taleo.net/abc01/ats/careers/v2/viewRequisition?rid={}"),
                ultipro=dict(totalCount=4,opportunities=[dict(Id="U1",Title="Seed Packer"),dict(Id="U2&x=1"),{},"x"]),
                oracle=dict(items=[dict(TotalJobsCount=4,requisitionList=[dict(Id=1,Title="Seed Packer"),dict(Id='1",x'),{},"x"])]),
                adp=dict(meta=dict(totalNumber=4),jobRequisitions=[dict(itemID="1_1",requisitionTitle="Seed Packer"),dict(itemID="../1"),{},"x"]),
                rippling=dict(totalPages=1,items=[dict(id="R1",name="Seed Packer"),dict(id="../R"),{},"x"]),
                paylocity="window.pageData = "+json.dumps(dict(Jobs=[dict(JobId=1,JobTitle="Seed Packer"),dict(JobId="1/../2"),{},"x"]))).items():
            with self.subTest(site): found,_,details = self.read(site,said); self.assertEqual(([ident(site,1)],3,1),([j.id for j in found],self.web.bad,len(details)))
    def test_places(self):
        """The places as the older app reads them."""
        icims = lambda where,more="":self.read("icims","Page 1 of 1"+card(1,"Seed Packer",where,more))[0][0]
        self.assertEqual(["Farsample-on-Lake, OH","Exampleton, OH; Remote","CA ON Toronto"],[icims(w).location for w in ("US-OH-Farsample-on-Lake","US-OH-Exampleton | US-Remote","CA-ON-Toronto")])
        j = icims("US-OH-Exampleton",field("Remote","Yes")+field("Posted Min Pay Rate","USD $21.50/Hr.")+field("Posted Max Pay Rate","USD $68,000.00/Yr."))
        self.assertEqual(("Exampleton, OH; Remote","remote",21.5*2080,68000),(j.location,j.work_mode_hint,j.salary_min,j.salary_max))
        def adp(*places): return self.read("adp",dict(meta=dict(totalNumber=1),jobRequisitions=[dict(itemID="1_1",requisitionTitle="Seed Packer",requisitionLocations=[dict(nameCode=dict(shortName=p),address={}) for p in places])]))[0][0]
        self.assertEqual([("Remote - United States","remote"),("North Farm",None)],[(j.location,j.work_mode_hint) for j in (adp("Remote Eligible, US"),adp("North Farm"))])
        def paylocity(**j): return self.read("paylocity","window.pageData = "+json.dumps(dict(Jobs=[dict(JobId=1,JobTitle="Seed Packer",**j),dict(JobId=2,IsInternal=True)])))[0]
        self.assertEqual([["Remote - OH"],["Remote; Main"],["Remote - United States"],["Main"]],[[p.location for p in paylocity(**j)] for j in (dict(LocationName="Remote Worker - OH"),dict(LocationName="Main",IsRemote=True),dict(IsRemote=True),dict(LocationName="Main"))])
        rows = [dict(id="R1",name="Seed Packer",locations=[dict(name="Exampleton, OH",city="Exampleton",stateCode="OH",workplaceType="ON_SITE")]),dict(id="R1",name="Seed Packer",locations=[dict(name="United States",country="United States",workplaceType="REMOTE")])]
        j, = self.read("rippling",dict(totalPages=1,items=rows))[0]; self.assertEqual(("Exampleton, OH; Remote - United States",None),(j.location,j.work_mode_hint))
        feed = lambda *items:"<rss><channel><title>Exampleton, City of (OH), OH</title>"+"".join(items)+"</channel></rss>"
        a,b = self.read("neogov",feed(item(1,"Seed &amp;amp; Bulb Packer"),item(2,"Seed Packer","Remote","Bi-Weekly")))[0]
        self.assertEqual(("Seed & Bulb Packer","City Hall, Exampleton, OH","2026-12-19",40.5*2080,"$40.50 - $45.00 per hour"),(html_once(a.title),a.location,a.posted_at,a.salary_min,a.salary_text))
        self.assertIn("Caf\u00e9",a.description); self.assertIn("- Label trays",a.description); self.assertEqual(("Remote",45*26),(b.location,b.salary_max))
        place = dict(LocalizedName="Remote, US",Address={}); j, = self.read("ultipro",dict(totalCount=1,opportunities=[dict(Id="U1",Title="Seed Packer",Locations=[place])]))[0]; self.assertEqual(("Remote, US","remote"),(j.location,j.work_mode_hint))
    def test_search_words(self):
        self.read("oracle",lambda url:None,search=['seed, "bulb"; x'])
        self.assertIn('finder=findReqs;siteNumber=CX_1,limit=50,offset=0,keyword=%22seed%20bulb%20x%22,sortBy=',str(self.sites.asked[-1].url))
    def test_the_owners_addresses(self):
        """SITE-2."""
        def bad(site,**change):
            s = lists("neogov",site) if site!="neogov" else lists("rippling",site); s["companies"][1].update(change)
            with self.assertRaisesRegex(ValueError,r"^companies\.2\.(url|slug|state) ?"): job_records.searches(json.dumps(s))
        for site,entry in LISTS.items():
            if "slug" in entry: bad(site,slug="../x"); bad(site,slug=None); continue
            url = entry["url"]; host = urllib.parse.urlsplit(url).netloc
            for other in (None,"",url.replace("https:","http:"),url.replace(host,"example.invalid"),url.replace(host,host+".example.invalid"),url.replace(host,"u"+chr(64)+host),url.replace(host,host+":444"),url.replace(host,"example.invalid/"+host)): bad(site,url=other)
        bad("ultipro",url="https://recruiting2.ultipro.com/SAM1000PLE/"); bad("adp",url=ADP.replace(ID,"1")); bad("paylocity",url="https://recruiting.paylocity.com/Recruiting/Jobs/All/1")
        bad("oracle",url="https://abcd.fa.us1.oraclecloud.com/hcmUI/"); bad("taleo_tbe",url=LISTS["taleo_tbe"]["url"].replace("cws=38","")); bad("taleo_tbe",state="Ohio")
    def test_a_list_saved_before(self):
        """SITE-2. An address that does not fit stops only its own employer."""
        s = lists("neogov","icims"); self.ready(lists("neogov"))
        for url in (None,"https://[x"): s["companies"][1]["url"] = url; self.sql("UPDATE job_searches SET data=?",json.dumps(s)); self.get("owner","job-search/fetch")
        last = self.fetch()
        self.assertEqual([("Sample neogov (neogov)",True,1)],[(r["name"],r["ok"],r["added"]) for r in last["sources"]]); self.assertEqual(dict(icims=1),self.get("owner","job-search/fetch")["lists"]["unread"])
    def test_two_employers_that_cannot_be_told_apart(self):
        """SITE-4."""
        for site,change in dict(adp=dict(url=ADP.replace("19000101_000001","9_1")),taleo_tbe=dict(url=LISTS["taleo_tbe"]["url"].replace("38","39")),paylocity=dict(name="Sample paylocity North",url=LISTS["paylocity"]["url"].replace("1111","2222"))).items():
            with self.subTest(site):
                s = lists(site); self.ready(s); self.sites.has[site] = [(1,"Seed Packer"),(2,"Seed Packer II")]; self.fetch()
                s["companies"].append(dict(s["companies"][0],**change)); self.ready(s); self.sites.has[site] = [(1,"Seed Packer")]
                self.assertEqual([(True,0)]*2,[(r["ok"],r["closed"]) for r in self.fetch()["sources"]]); self.assertEqual(1,self.postings()[ident(site,2)]["active"])
    def test_pages_that_contradict_each_other(self):
        """SITE-4."""
        half = Sites(); half.has = {s:[(n,"Seed Packer") for n in range(1,121)] for s in LISTS}
        def later(empty): return lambda url:empty if len(self.sites.asked)>1 else getattr(half,HOSTS[url.host])(url,self.sites.asked[-1])
        for site,empty in dict(ultipro=dict(totalCount=0,opportunities=[]),oracle=dict(items=[dict(TotalJobsCount=0,requisitionList=[])]),adp=dict(meta=dict(totalNumber=0)),rippling=dict(totalPages=60,items=[])).items():
            with self.subTest(site): del self.sites.asked[:]; self.assertFalse(self.read(site,later(empty))[1])
        self.assertFalse(self.read("rippling",dict(totalPages=3,items=[dict(id="R1",name="Seed Packer")]))[1],"The same page three times")
        self.assertFalse(self.read("icims","Page 1 of 2"+card(1,"Seed Packer"))[1],"The same page twice")
        self.assertEqual(1,len(self.read("icims",("Page 1 of 1"+card(1,"Seed Packer")).replace('CardItem"','CardItem featured"'))[0]))
    def test_the_data_for_search_engines_in_every_form(self):
        job = dict({"@type":"JobPosting"},description="x"); also = dict(job,**{"@type":["Thing","JobPosting"]}); site = {"@type":"WebSite"}
        text = lambda *given:"".join('<script type="application/ld+json">'+json.dumps(g)+"</script>" for g in given)
        for given,found in ((job,job),([site,job],job),({"@graph":[site,job]},job),(also,also),([site,{"@graph":[site,also]}],also)): self.assertEqual(found,job_sites.posting_data(text(site,"x",[1,None],given)))
        for given in (site,[],{"@type":None},{"@type":{"a":1}},{"@graph":"JobPosting"}):
            with self.assertRaises(ValueError): job_sites.posting_data(text(given))
    def test_pay(self):
        """SITE-6."""
        self.assertEqual([2080.0,26*2.0,24*2.0,60000.0,None,None,None],[job_sites.a_year(*p) for p in (("1","Per Hour"),(2,"Bi-Weekly"),(2,"Semi-Monthly"),(60000,""),(40.5,""),(40.5,"Per Shift"),(None,"Hour"))])
        self.assertEqual([60000,62400,78000,21.96*2080,None],[job_sites.icims_pay(p) for p in ("$5,000 per month","$1,200/week","$300 per day","USD $21.96/Hr.","DOE")])
        self.assertEqual([95000,52000],[job_sites.icims_pay(p) for p in ("$95,000 paid bi-weekly","$52,000 40-hour week")]); self.assertIsNone(job_sites.icims_pay("$1,200.00 USD weekly"))
        self.sites.says = lambda url:dict(description=dict(role=FULL),payRangeDetails=[dict(rangeStart=5000,rangeEnd=6000,frequency="MONTHLY")]) if url.host=="api.rippling.com" else None
        self.ready(lists("rippling")); self.fetch(); self.assertEqual(60000,self.postings()[ident("rippling",1)]["salary_min"])
    def test_unreadable_ones_do_not_keep_the_others_waiting(self):
        """SITE-3."""
        self.sites.has["paylocity"] = [(n,f"Seed Packer {n}") for n in range(1,5)]; self.ready(lists("paylocity"))
        self.sites.says = lambda url:"<html>" if url.path.endswith(("/1","/2")) else None
        with patch.object(job_fetch,"DETAILS",2): said = self.fetch()["sources"][0]
        self.assertEqual((2,2),(said["added"],said["skipped"]))
        self.sites.has["paylocity"] = [(n,f"Seed Packer {n}") for n in range(1,9)]; self.sites.says = lambda url:"<html>" if "/Details/" in url.path else None
        with patch.object(job_fetch,"DETAILS",2),patch.object(sources,"MOST_SOURCE",8): said = self.fetch()["sources"][0]
        self.assertEqual((True,2,4),(said["ok"],said["skipped"],said["waiting"]),"The limit on requests is not run into")
    def test_many_search_words(self):
        self.sites.has["oracle"] = [(n,"Seed Packer") for n in range(600)]; self.read("oracle",lambda url:None,search=[f"seed {n}" for n in range(30)]); self.assertEqual(90,len(self.sites.asked))
    def test_long_pages_take_no_longer_than_they_should(self):
        """SITE-5. Pages made to keep a pattern busy."""
        many = 1_000_000
        started = time.perf_counter()
        for text in ("<li class=\"iCIMS_JobCardItem\">"*(many//30),"Page "*(many//5),"Page"+" "*many,"<"*many,"<script "*(many//8),"<h4 class=\"oracletaleocwsv2-head-title\"><a href=\""*(many//50),"<rss>"+"<item>"*(many//6),"<rss>"+"<item><title>"*(many//13),"window.pageData ="+" "*many,"&"*many,'"Description":'*(many//14)):
            for site in ("icims","paylocity","neogov","taleo_tbe"):
                try: self.read(site,text)
                except sources.BAD: pass
            for site in ("icims","ultipro","paylocity","taleo_tbe"):
                job = sources.Job(site,"1","Sample","Seed Packer","https://x.example.invalid/")
                try: sources.full(job,"https://"+next(h for h,s in HOSTS.items() if s==site)+"/",self.web)
                except sources.BAD: pass
        self.assertLess(time.perf_counter()-started,60)
def html_once(text): return text.replace("&amp;","&")

class Slips:
    """Stands in for a PeopleSoft search: a short link, a redirect, a cookie, and a "more" that adds to the list."""
    SEARCH = "https://jobs.sampletown.gov/psc/CAREERS/x.GBL"
    def __init__(self,rows,size=2): self.rows,self.size,self.asked,self.leads = rows,size,[],self.SEARCH+"?Page=1"
    def shown(self,upto):
        cell = lambda name,n,v:f"<span class='ps_box-value' id='{name}${n}'>{v}</span>"
        return (f"<html><input type='hidden' name='ICStateNum' id='ICStateNum' value='2' /><input type='hidden' name='ICSID' id='ICSID' value='a&amp;b' /><span>{len(self.rows)} rows</span>"
            +"".join(cell("SCH_JOB_TITLE",n,t)+cell("HRS_APP_JBSCH_I_HRS_JOB_OPENING_ID",n,i)+cell("LOCATION",n,"Exampleton")+(cell("HRS_BU_DESCR",n,"Parks") if n else "")+cell("SCH_OPENED",n,"12/20/2026") for n,(i,t) in enumerate(self.rows[:upto])))
    def __call__(self,r):
        self.asked.append(r); url = str(r.url); say = lambda code,text="",**h:httpx.Response(code,headers=h,stream=httpx.ByteStream(text.encode()))
        if url.endswith("/77"): return say(302,Location=self.leads,**{"Set-Cookie":"PS=1; Path=/; Secure"})
        if "x.GBL" not in url: return say(200,f"<script>Introduction</script><p>Menu</p><p>Introduction</p>{FULL}")
        if r.headers.get("cookie")!="PS=1": return say(200,"<html>Your session has ended")
        if r.method=="GET": return say(200,self.shown(self.size))
        said = urllib.parse.parse_qs(r.content.decode()); assert (said["ICAction"],said["ICSID"])==(["HRS_AGNT_RSLT_I$hdown$0"],["a&b"])
        return say(200,self.shown((int(said["ICStateNum"][0]))*self.size))
class OwnHost(Reading):
    """JOB-11 v2. The name its postings are kept under is the owner's own."""
    ENTRY = dict(name="Sampletown",ats="town_jobs",system="peoplesoft",url="https://jobs.sampletown.gov/77",state="OH")
    def setUp(self):
        super().setUp(); self.town(5); p = patch.object(job_sites.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",(self.ip,443))]); self.ip = "8.8.8.8"; p.start(); self.addCleanup(p.stop)
    def town(self,n):
        self.at = Slips([(str(900+k),"Seed Packer "+"I"*(k+1)) for k in range(n)]); p = patch.object(sources,"TRANSPORT",httpx.MockTransport(self.at)); p.start(); self.addCleanup(p.stop)
    def lists(self,**change): return dict(companies=[dict(self.ENTRY,**change)],remote_boards={})
    def test_read(self):
        """SITE-7 and SITE-8."""
        self.ready(self.lists()); said = self.fetch()["sources"][0]; self.assertEqual((True,5,0,"Sampletown (town_jobs)"),tuple(said[k] for k in ("ok","added","skipped","name")),said)
        id = hashlib.sha1(b"town_jobs:900").hexdigest()[:12]; got = self.postings()[id]
        self.assertEqual(("town_jobs","900","https://jobs.sampletown.gov/900","Exampleton, OH","2026-12-20","live_in_feed"),tuple(got[k] for k in ("source","external_id","url","location","posted_at","link_status")))
        texts = [self.get("owner","job-search/postings/"+i)["posting"]["text"] for i in self.postings()]
        self.assertEqual([1,4],[sum(t.startswith(x) for t in texts) for x in ("Introduction","Department: Parks")]); self.assertIn(PACK,texts[0]); self.assertNotIn("Menu",texts[0])
        self.assertEqual({"jobs.sampletown.gov"},{r.url.host for r in self.at.asked}); self.assertEqual([None]*5,[r.headers.get("cookie") for r in self.at.asked if r.url.path[1:].startswith("90")],"Cookies end with the list")
        self.town(4); self.assertEqual(1,self.fetch()["sources"][0]["closed"])
        self.assertEqual({},self.get("owner","job-search/fetch")["lists"]["unread"])
        self.assertEqual(1,self.get("owner","job-search/fetch")["lists"]["employers"])
    def test_it_never_leaves_its_host(self):
        """SITE-7."""
        self.ready(self.lists())
        for to in ("https://elsewhere.example.invalid/x.GBL","http://jobs.sampletown.gov/psc/x.GBL","//elsewhere.example.invalid/","https://jobs.sampletown.gov:444/x.GBL","https://jobs.sampletown.gov/77"):
            self.at.leads,self.at.asked = to,[]; said = self.fetch()["sources"][0]
            self.assertEqual((False,"sent Atlas to another address"),(said["ok"],said["why"])); self.assertEqual({("https","jobs.sampletown.gov",None)},{(r.url.scheme,r.url.host,r.url.port) for r in self.at.asked}); self.assertLess(len(self.at.asked),7)
    def test_a_list_that_ends_early(self):
        """SITE-4."""
        self.at.shown = lambda upto,real=self.at.shown:real(2); e = job_records.searches(json.dumps(self.lists()))["companies"][0]
        found,whole,_ = sources.COMPANY["peoplesoft"](e,sources.Web(1e6)); self.assertEqual((2,False),(len(found),whole))
    def test_the_largest_count(self):
        """SITE-4."""
        self.town(2); s = self.lists()
        for says,whole in (("Showing 1 rows of ",True),("1,002 rows ",False),("1.002 rows ",False),("1 002 rows ",False),("1\u00a0002 rows ",False)):
            self.at.shown = lambda upto,real=Slips.shown:says+real(self.at,2); e = job_records.searches(json.dumps(s))["companies"][0]
            self.assertEqual(whole,sources.COMPANY["peoplesoft"](e,sources.Web(1e6))[1],says)
    def test_a_name_that_leads_home(self):
        """SITE-7."""
        self.ready(self.lists())
        for self.ip in ("192.0.2.7","127.0.0.1","::1","fe80::1%eth0","fec0::1","64:ff9b::c0a8:101","224.0.0.1"): self.assertEqual("is not at a public address",self.fetch()["sources"][0]["why"])
        self.assertEqual([],self.at.asked)
    def test_the_addresses_of_a_public_name(self):
        """HARD-11."""
        def found(*ips):
            with patch.object(job_sites.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",(ip,443)) for ip in ips]): return job_sites.outside("jobs.sampletown.gov")
        self.assertEqual(["8.8.8.8","2606:4700::1"],found("8.8.8.8","2606:4700::1","8.8.8.8")); self.assertEqual(["8.8.8.8"],found("::ffff:8.8.8.8")); self.assertEqual(["64:ff9b::808:808"],found("64:ff9b::808:808"))
        for ips in (("::ffff:6464:6464",),("::ffff:c0a8:101",),("::127.0.0.1",),("::8.8.8.8",),("::ffff:0:8.8.8.8",),("2002:7f00::1",),("127.0.0.1",),("fd7a::1",),("8.8.8.8","127.0.0.1"),()):
            with self.subTest(ips),self.assertRaises(sources.Trouble): found(*ips)
    def test_the_connection_goes_to_the_checked_address(self):
        """HARD-11. The name is still the one the certificate and the Host header are for, and the cookies stay with it."""
        asked,down = [],{"8.8.8.8"}
        def answer(request):
            asked.append(request)
            if request.url.host in down: raise httpx.ConnectError("made up")
            return httpx.Response(200,headers={"Set-Cookie":"kept=1; Path=/"},stream=httpx.ByteStream(b"ok"))
        async def both():
            async with sources.client(at=["8.8.8.8","2606:4700::1"]) as http:
                for _ in range(2): await sources.answer(http,"https://jobs.sampletown.gov/77",None,None,"text/html")
                return dict(http.cookies)
        with patch.object(sources,"TRANSPORT",None),patch.object(sources.httpx,"AsyncHTTPTransport",lambda **k:httpx.MockTransport(answer)): cookies = asyncio.run(both())
        self.assertEqual(["8.8.8.8","2606:4700::1"]*2,[r.url.host for r in asked]); self.assertEqual({("jobs.sampletown.gov","jobs.sampletown.gov")},{(r.headers["host"],r.extensions["sni_hostname"]) for r in asked})
        self.assertEqual(([None,None,"kept=1","kept=1"],dict(kept="1")),([r.headers.get("cookie") for r in asked],cookies))
    def test_the_checked_address_is_handed_on(self):
        """HARD-11."""
        self.ready(self.lists()); seen,real = [],sources.client
        with patch.object(sources,"client",lambda *a,**k:(seen.append(k.get("at")),real(*a,**k))[1]),patch.object(job_sites.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",("8.8.8.8",443))]): self.assertTrue(self.fetch()["sources"][0]["ok"])
        self.assertEqual([["8.8.8.8"]],[list(x) for x in {tuple(x) for x in seen}])
    def test_one_name_for_two_sites(self):
        """SITE-8."""
        s = self.lists(); s["companies"].append(dict(self.ENTRY,name="Othertown",url="https://jobs.othertown.gov/77"))
        with self.assertRaisesRegex(ValueError,r"^companies\.2\.ats"): job_records.searches(json.dumps(s))
        self.assertEqual([True,False],[sources.readable(e) for e in job_records.searches(json.dumps(s),saved=True)["companies"]])
    def test_only_a_public_host(self):
        """SITE-7."""
        for url in ("http://jobs.sampletown.gov/77","https://localhost/77","https://atlas.internal/77","https://box.tail1.ts"+".net/77","https://nas.fritz.box/77","https://127.0.0.1.nip.io/77","https://192.0.2.7/77","https://jobs.sampletown.gov:444/77","https://jobs.sampletown.gov/x?77","https://nas.local/77",None):
            with self.assertRaisesRegex(ValueError,r"^companies\.1\.url"): job_records.searches(json.dumps(self.lists(url=url)))
        for change in (dict(ats="greenhouse"),dict(ats="workday",url="https://x.wd1.myworkdayjobs.com/Jobs"),dict(system="other")):
            with self.assertRaisesRegex(ValueError,r"^companies\.1\.system"): job_records.searches(json.dumps(self.lists(**change)))
class Strangers(unittest.TestCase):
    def test_far_more_lists_than_any_board(self):
        """HARD-10."""
        with patch.object(sources,"BRACKETS",100):
            many = "["+"{},"*200+"{}]"
            with patch.object(sources.Web,"ask",lambda *a,**k:many.encode()),self.assertRaisesRegex(sources.Trouble,"not readable"): sources.Web(60).json("https://x.example.invalid/")
            with self.assertRaises(ValueError): job_sites.posting_data(f'<script type="application/ld+json">{many}</script>')
            with self.assertRaises(ValueError): job_sites.data_from("window.pageData = "+many,"window.pageData =")
            with self.assertRaises(ValueError): job_careers.own_data('"jobDetail":{"data":{}}'+many)
        self.assertEqual("[{},{}]",sources.sized("[{},{}]"))
    def test_characters_nobody_sees(self):
        """HARD-10. The posting is the same one, with the same keys, as when they were kept."""
        s = job_records.posting.example()
        def job(title,company,place): return posting.Job("greenhouse","samplegardens:1",company,title,"https://x.example.invalid/",place)
        got = job("Seed\u200b \u202ePacker\u2069","Sample\u00a0Gardens\x07","Example\u00adton, OH")
        self.assertEqual(("Seed Packer","Sample Gardens","Example ton, OH"),(got.title,got.company,got.location))
        clean = job("Seed Packer","Sample Gardens","Example ton, OH"); self.assertEqual((clean.id,posting.job_key(clean,s)),(got.id,posting.job_key(got,s)))
        self.assertEqual(posting.norm("Seed\u200bPacker"),posting.norm(job("Seed\u200bPacker","x","").title))
for name in dir(Reading):
    if name.startswith("test_") and name not in vars(OwnHost): setattr(OwnHost,name,None)      # they run once, above

if __name__=="__main__": unittest.main()
