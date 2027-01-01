"""JOB-29: employers' own careers sites. Every site, employer and posting is made up."""
import json, unittest
from unittest.mock import patch
import httpx
import job_careers as careers, job_sites, job_sources as sources, test_job_fetch as jobs

HOST = "careers.seedworks.invalid"
BASE = "https://"+HOST
ROBOTS = "User-agent: *\nDisallow: /*apply\nDisallow: /private/\nCrawl-delay: 3\nSitemap: "+BASE+"/us/en/sitemap.xml\nSitemap: https://elsewhere.invalid/sitemap.xml\n"
def urlset(*rows): return "<urlset>"+"".join(f"<url><loc>{BASE}{p}</loc><lastmod>{d}</lastmod></url>" for p,d in rows)+"</urlset>"
def index(*paths): return "<sitemapindex>"+"".join(f"<sitemap><loc>{BASE}{p}</loc></sitemap>" for p in paths)+"</sitemapindex>"
def page(title="Seed Packer",town="Exampleton",state="Ohio",**more):
    data = {"@context":"https://schema.org","@type":"JobPosting","title":title,"datePosted":"2026-12-30","description":"<p>Pack seeds at the bench.</p>",
        "jobLocation":[{"@type":"Place","address":{"addressLocality":town,"addressRegion":state,"addressCountry":"US"}}],**more}
    return '<html><head><script type="application/ld+json">{"@type":"WebPage"}</script><script nonce="a" type="application/ld+json">'+json.dumps(data)+"</script></head></html>"
def feed(*jobs_):
    job = lambda n,title,**more:"<job>"+"".join(f"<{k}><![CDATA[{v}]]></{k}>" for k,v in {**dict(title=title,date="Wed, 30 Dec 2026 18:00:00 GMT",requisitionid=str(n),url=f"{BASE}/us/en/jobs/{n}/x/?utm=1",
        city="Exampleton",state="Ohio",country="United States of America",remotetype="",description="<p>Pack seeds.</p>"),**more}.items())+"</job>"
    return '<?xml version="1.0"?><source><publisher>x</publisher>'+"".join(job(*j[:2],**(j[2] if len(j)>2 else {})) for j in jobs_)+"</source>"

class Careers(jobs.Fetching):
    def setUp(self):
        super().setUp(); self.web,self.asks,self.codes = {"/robots.txt":ROBOTS},[],{}
        inner = self.sites
        def answer(request):
            if request.url.host!=HOST: self.hosts.add(request.url.host); return inner(request)
            self.hosts.add(HOST); self.times.append(self.pace.monotonic())
            path = request.url.raw_path.decode(); self.asks.append(path)
            code = self.codes.get(path,200 if path in self.web else 404)
            return httpx.Response(code,stream=httpx.ByteStream(self.web[path].encode() if code==200 else b""))
        self.ip,self.times,self.hosts = "8.8.8.8",[],set()
        for p in (patch.object(sources,"TRANSPORT",httpx.MockTransport(answer)),patch.object(job_sites.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,"",(self.ip,443))])): p.start(); self.addCleanup(p.stop)
    def lists(self,url=BASE): return dict(companies=[dict(name="Seed Works",ats="careers",url=url)],remote_boards={})
    def went(self,later=86400): return self.fetch(later)["sources"][0]
    def held(self): return {p["external_id"]:p for p in self.postings().values()}
    def sitemap(self):
        self.web.update({"/us/en/sitemap.xml":index("/us/en/sitemap1.xml"),"/us/en/sitemap1.xml":urlset(("/us/en/job/R100/Seed-Packer","2026-12-30"),("/us/en/job/R101/Head-Seed-Packer","2026-12-31"),("/us/en/about","2026-12-31"),("/us/en/apply/job/R102/Seed-Packer","2026-12-31")),
            "/us/en/job/R100/Seed-Packer":page()})
    def test_a_sitemap_and_its_pages(self):
        """CAREERS-1 to 4."""
        self.sitemap(); self.ready(self.lists()); got = self.went()
        self.assertEqual((True,None,2,1),(got["ok"],got["why"],got["found"],got["added"]))
        p = self.held()[HOST+":R100"]; self.assertEqual(("careers","Seed Works","Seed Packer","Exampleton, Ohio",BASE+"/us/en/job/R100/Seed-Packer"),tuple(p[k] for k in ("source","company","title","location","url")))
        self.assertEqual(["/robots.txt","/us/en/sitemap.xml","/us/en/sitemap1.xml","/us/en/job/R100/Seed-Packer"],self.asks)      # no apply page, and no title that does not fit
        self.asks.clear(); self.went(); self.assertNotIn("/us/en/job/R100/Seed-Packer",self.asks)
    def test_a_feed(self):
        """CAREERS-5."""
        self.web["/us/en/jobs/xml/?rss=true"] = feed((1,"Seed Packer"),(2,"Head Seed Packer"),(3,"Seed Packer II",dict(remotetype="Fully remote")))
        self.ready(self.lists(BASE+"/us/en/jobs/xml/?rss=true")); got = self.went(); self.assertEqual((True,3,2),(got["ok"],got["found"],got["added"]))
        held = self.held(); self.assertEqual(BASE+"/us/en/jobs/1/x/",held[HOST+":1"]["url"]); self.assertEqual(2,len(self.asks))
    def test_one_posting_for_several_places(self):
        """CAREERS-5. A feed can name one posting once for each of its places."""
        self.web["/us/en/jobs/xml/?rss=true"] = feed((1,"Seed Packer",dict(city="Farville",state="Texas")),(1,"Seed Packer"),(2,"Head Seed Packer"),(2,"Seed Packer II",dict(url=BASE+"/us/en/jobs/2/y/")))
        self.ready(self.lists(BASE+"/us/en/jobs/xml/?rss=true")); got = self.went(); self.assertEqual(3,got["found"])
        self.assertEqual("Farville, Texas; Exampleton, Ohio",self.held()[HOST+":1"]["location"])
    def test_a_job_held_under_one_of_its_places(self):
        """CAREERS-5."""
        url = "/us/en/jobs/xml/?rss=true"; self.web[url] = feed((1,"Seed Packer"))
        self.ready(self.lists(BASE+url)); self.assertEqual(1,self.went()["added"])
        self.web[url] = feed((9,"Seed Packer",dict(city="Farville",state="Texas")),(9,"Seed Packer")); got = self.went(); self.assertEqual((1,0),(got["found"],got["added"]))
    def test_what_robots_does_not_allow(self):
        """CAREERS-2."""
        self.sitemap(); self.web["/robots.txt"] = "User-agent: job-reader\nDisallow: /us/\n\nUser-agent: *\nAllow: /\n"
        self.ready(self.lists()); got = self.went(); self.assertEqual(False,got["ok"]); self.assertEqual(["/robots.txt"],self.asks[:1]); self.assertNotIn("/us/en/sitemap.xml",self.asks)
        self.web["/robots.txt"] = "User-agent: *\nCrawl-delay: 120\n"; self.asks.clear(); got = self.went(); self.assertEqual("asks for longer pauses than a fetch has time for",got["why"]); self.assertEqual(["/robots.txt"],self.asks)
    def test_rules(self):
        r = careers.Rules("User-agent: *\nDisallow: /a*/b$\nDisallow: /q\nAllow: /q/ok\nDisallow: /*?query=\n")
        for path,ok in (("/a1/b",False),("/a/b/c",True),("/q/no",False),("/q/ok/1",True),("/s?query=x",False),("/s?x=1",True),("/",True)): self.assertEqual(ok,r.allow(BASE+path),path)
    def test_a_refusal_rests_the_site(self):
        """CAREERS-6."""
        for where,code in (("/robots.txt",403),("/us/en/sitemap1.xml",401)):
            with self.subTest(where):
                self.sitemap(); self.codes = {where:code}; self.ready(self.lists()); got = self.went(86400*40); self.assertEqual((False,sources.DENIED),(got["ok"],got["why"]))
                self.asks.clear(); got = self.went(86400*3); self.assertEqual((False,sources.DENIED,[]),(got["ok"],got["why"],self.asks))
    def test_only_a_public_site_of_its_own(self):
        """CAREERS-7."""
        for url in ("http://careers.seedworks.invalid","https://careers.seedworks.invalid:8443","https://a.wd5.myworkdayjobs.com/x","https://www.linkedin.com/jobs","https://boards.greenhouse.io/x","https://nas.local","https://127.0.0.1"): self.assertIsNone(careers.address(dict(url=url)),url)
        self.sitemap(); self.ip = "127.0.0.1"; self.ready(self.lists()); got = self.went(); self.assertEqual((False,"is not at a public address",[]),(got["ok"],got["why"],self.asks))
    def test_added_by_its_link(self):
        """CAREERS-8."""
        self.ready(self.lists()); import job_places
        self.assertEqual(dict(ats="careers",url="https://jobs.other.invalid"),job_places.at_link("https://jobs.other.invalid/us/en/search?x=1")[0])
        self.assertEqual(dict(ats="careers",url=BASE+"/us/en/jobs/xml/?rss=true"),job_places.at_link(BASE+"/us/en/jobs/xml/?rss=true")[0])
        with self.assertRaises(Exception): job_places.at_link("https://www.seedworks.invalid/careers")
    def test_a_page_without_that_data(self):
        """CAREERS-4."""
        self.sitemap(); own = dict(data=dict(job=dict(title="Seed Packer",city="Exampleton",state="Ohio",country="United States of America",postedDate="2026-12-29T00:00:00.000+0000",description="<p>Pack seeds.</p>")))
        self.web["/us/en/job/R100/Seed-Packer"] = '<script type="application/ld+json"></script><script>phApp.ddo = {"jobDetail":{"status":200},"x":{"jobDetail":'+json.dumps(own)+"}};</script>"
        self.ready(self.lists()); self.went(); self.assertEqual("Exampleton, Ohio",self.held()[HOST+":R100"]["location"])
    def test_the_newest_first_and_the_pause_the_site_asks(self):
        """CAREERS-2 and 3."""
        self.web.update({"/us/en/sitemap.xml":urlset(("/us/en/job/R1/Seed-Packer","2026-01-01"),("/us/en/job/R2/Seed-Packer","2026-12-31"),("/us/en/job/R3/Seed-Packer","2026-06-01")),**{f"/us/en/job/R{n}/Seed-Packer":page(town=f"Town{n}") for n in (1,2,3)}})
        self.ready(self.lists()); self.went(); self.assertEqual([f"/us/en/job/R{n}/Seed-Packer" for n in (2,3,1)],self.asks[2:]); self.assertGreaterEqual(min(b-a for a,b in zip(self.times,self.times[1:])),3)
    def test_nothing_leads_away(self):
        """CAREERS-1, 5 and 7."""
        other = "https://elsewhere.invalid"
        self.web["/us/en/sitemap.xml"] = f"<urlset><url><loc>{other}/us/en/job/R9/Seed-Packer</loc></url><url><loc>{BASE}/us/en/job/R100/Seed-Packer</loc></url></urlset>"; self.codes["/us/en/job/R100/Seed-Packer"] = 302
        self.ready(self.lists()); got = self.went(); self.assertEqual(0,got["added"]); self.assertEqual({HOST},self.hosts)
        self.web["/feed.xml"] = feed((1,"Seed Packer",dict(url=other+"/jobs/1"))); self.ready(self.lists(BASE+"/feed.xml")); got = self.went(); self.assertEqual((0,1),(got["found"],got["skipped"]))
    def test_ids_are_the_postings_own(self):
        """CAREERS-3."""
        for path,wanted in (("/job/exampleton/seed-packer/123/45678",("45678","exampleton seed packer")),("/en/jobs/2026/12/seed-packer",("2026/12/seed-packer","seed packer")),("/slug-words/job/J294745",("J294745","slug words")),("/job/seed-packer/exampleton-oh/123456",("123456","seed packer exampleton oh"))): self.assertEqual(wanted,careers.named(path),path)
        self.web["/us/en/sitemap.xml"] = urlset(*((f"/job/town-{c}/seed-packer-{c}/900100",d) for c,d in (("a","2026-12-30"),("b","2026-12-29"))))
        self.ready(self.lists()); self.assertEqual(2,self.went()["found"])
    def test_a_hostile_robots_file(self):
        """CAREERS-2."""
        r = careers.Rules("User-agent: *\n"*5000+"Disallow: /x\n"*5000); self.assertEqual((careers.RULES,True),(len(r.rules),r.over))
        self.assertFalse(careers.Rules("".join(f"User-agent: a{n}\n" for n in range(30))+"User-agent: *\nDisallow: /us/\n").allow(BASE+"/us/en"))
        self.sitemap(); self.web["/robots.txt"] = "User-agent: *\n"+"Disallow: /x\n"*600; self.ready(self.lists()); self.assertEqual("its robots.txt is longer than Atlas reads",self.went()["why"]); self.assertEqual(["/robots.txt"],self.asks)
        self.assertFalse(careers.Rules("\ufeffUser-agent: *\nDisallow: /us/\n").allow(BASE+"/us/en"))
    def test_a_check_for_visitors_rests_the_site(self):
        """CAREERS-6."""
        self.sitemap(); self.codes = {"/us/en/sitemap.xml":202}; self.ready(self.lists()); self.assertEqual(sources.DENIED,self.went()["why"])
        self.codes = {}; self.asks.clear(); self.assertEqual(sources.DENIED,self.went(86400*28)["why"]); self.assertEqual([],self.asks); self.assertTrue(self.went(86400*3)["ok"])
    def test_one_broken_page(self):
        self.sitemap(); self.web["/us/en/sitemap1.xml"] = urlset(("/us/en/job/R5/Seed-Packer","2026-12-31"),("/us/en/job/R100/Seed-Packer","2026-12-30")); self.codes["/us/en/job/R5/Seed-Packer"] = 500
        self.ready(self.lists()); got = self.went(); self.assertEqual((True,1,1),(got["ok"],got["added"],got["skipped"]))
    def test_a_second_address_of_one_job(self):
        """CAREERS-3."""
        self.sitemap(); self.web["/us/en/sitemap1.xml"] = urlset(("/us/en/job/R100/Seed-Packer","2026-12-30")); self.ready(self.lists()); self.went()
        self.web["/us/en/sitemap1.xml"] = urlset(("/us/en/job/R100/Seed-Packer","2026-12-30"),("/us/en/jobs/R100/Seed-Packer","2026-12-29"))
        got = self.went(); self.assertEqual((0,0,1),(got["added"],got["closed"],got["found"])); self.assertEqual({HOST+":R100"},set(self.held()))
    def test_three_broken_pages(self):
        paths = [f"/us/en/job/R{n}/Seed-Packer" for n in range(11,17)]
        self.web.update({"/us/en/sitemap.xml":urlset(*((p,f"2026-12-{30-i}") for i,p in enumerate(paths))),**{p:page(town=f"Town{i}") for i,p in enumerate(paths)}}); self.codes = dict.fromkeys((paths[1],paths[3],paths[4]),500)
        self.ready(self.lists()); got = self.went(); self.assertEqual((True,"too many of its job pages do not answer",2),(got["ok"],got["why"],got["added"]))
    def test_one_job_on_two_lists(self):
        """CAREERS-8."""
        self.sitemap(); self.web["/feed.xml"] = feed((1,"Seed Packer")); s = self.lists(); s["companies"].append(dict(name="Seed Works",ats="careers",url=BASE+"/feed.xml"))
        self.ready(s); self.assertEqual(1,self.fetch(86400)["added"])
    def test_places_of_a_page(self):
        """CAREERS-4."""
        self.sitemap(); self.web["/us/en/job/R100/Seed-Packer"] = page(jobLocation=[],jobLocationType="TELECOMMUTE",applicantLocationRequirements={"@type":"State","name":"Ohio"},
            baseSalary={"currency":"USD","value":{"minValue":40,"maxValue":45,"unitText":"HOUR"}}); self.ready(self.lists()); self.went()
        p = self.held()[HOST+":R100"]; self.assertEqual(("Remote, Ohio",83200,93600),tuple(p[k] for k in ("location","salary_min","salary_max")))

for name in [n for n in dir(jobs.Fetching) if n.startswith("test")]: setattr(Careers,name,None)      # those run in their own file
if __name__=="__main__": unittest.main()
