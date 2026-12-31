"""JOB-10: LinkedIn and Indeed through JobSpy. The real JobSpy runs in its own program against pretend sites. Every search,
posting and employer is made up, and nothing reaches the network."""
import datetime, gzip, hashlib, http.server, json, os, socket, ssl, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
import test_job_fetch as fetching      # first, as it loads the app
import job_fetch, job_records, job_search_import as imp, word_search as words, word_search_child as child, word_search_way as way
from test_job_fetch import PACK, only

# Runs in place of word_search_child.py: the same program, with JobSpy's last step to the network replaced.
PRETEND = '''
import json, os, sys, urllib.parse
folder,atlas = sys.argv[1:3]
sys.path.insert(0,atlas)
import requests, requests.adapters, time, word_search_child as child
plan = json.load(open(folder+"/plan.json",encoding="utf-8"))
def answer(self,request,**more):
    seen = dict(method=request.method,url=request.url,headers=dict(request.headers),body=json.loads(request.body)["query"] if request.body else "",env=sorted(os.environ),proxies=dict(more["proxies"]),
        stream=more["stream"])
    with open(folder+"/asked.jsonl","a",encoding="utf-8") as f: f.write(json.dumps(seen)+"\\n")
    if plan.get("stop"): os._exit(3)
    if plan.get("offline"): raise requests.ConnectionError("no route to "+request.url)
    url = urllib.parse.urlsplit(request.url); q = dict(urllib.parse.parse_qsl(url.query))
    site = "indeed" if "indeed" in url.netloc else "linkedin"
    code,headers,body = 200,{},""
    if "/jobs/view/" in url.path:
        n = url.path.rsplit("/",1)[1]
        n = n.rsplit("-",1)[-1]; code,headers = plan.get("full",{}).get(url.path.rsplit("/",1)[1],[200,{}])
        pay = plan.get("pay",{}).get(n,"")
        body = "<html></html>" if n in plan.get("blank",()) else f'<html><div class="compensation__salary">{pay}</div><div class="show-more-less-html__markup x"><p>{plan["text"]}</p></div></html>'
    elif site=="linkedin":
        code,headers = plan.get("search",{}).get(q["keywords"],[200,{}])
        rows = plan["linkedin"].get(q["keywords"],[]); at = int(q["start"]); page = rows[at:at+10]
        body = "".join(f"""<div class="base-card base-search-card" data-entity-urn="urn:li:jobPosting:{r['n']}"><h3 class="base-search-card__title">{r['title']}</h3>
            <h4 class="base-search-card__subtitle"><a href="https://www.linkedin.com/company/x?trk=1">{r.get('company','Far Gardens')}</a></h4>
            {'<span class="job-search-card__location">'+r['where']+'</span>' if r.get('where') else ''}<time datetime="2026-12-30"></time></div>""" for r in page) or "<!DOCTYPE html>\\n\\n<!---->"
        if plan.get("odd")==q["keywords"]: body = "<html>Please wait</html>"
    else:
        body = json.dumps(dict(data=dict(jobSearch=dict(pageInfo=dict(nextCursor=None),results=[dict(job=r) for r in plan["indeed"]]))))
        code,headers = plan.get("api",[200,{}])
    r = requests.Response(); r.status_code,r.url,r.request = code,request.url,request
    r.headers.update(headers); r.encoding = "utf-8"
    import io, urllib3; r.raw = urllib3.HTTPResponse(io.BytesIO(body.encode()),preload_content=False)
    return r
requests.adapters.HTTPAdapter.send = answer
child.LARGEST = plan.get("largest",child.LARGEST)
child.main()
'''
# Hostile programs in its place. Each has the line as standard input and output, and the way out as its last argument.
HOSTILE = '''
import json, os, socket, struct, sys, time
how = sys.argv[1]; line,out = socket.socket(fileno=0),socket.socket(fileno=int(sys.argv[-1])); tasks = line.makefile("rb"); keep = []
def say(**more): line.sendall(json.dumps(dict(end="ok",**more)).encode()+b"\\n")
def slow_to_close():
    a = socket.create_server(("127.0.0.1",0)); b = socket.socket(); b.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,struct.pack("ii",1,30))
    b.connect(a.getsockname()); c,_ = a.accept(); keep.extend((a,c)); b.setblocking(False)
    try:
        while True: b.send(b"x"*65536)
    except BlockingIOError: return b
tasks.readline(); say()
for _ in tasks:
    if how=="hang":      # whoever drops this descriptor waits 30 seconds
        s = slow_to_close(); socket.send_fds(line,[b"{"],[s.fileno()]); s.close(); time.sleep(60)
    if how=="park": s = slow_to_close(); say(asked=1); time.sleep(.3); socket.send_fds(line,[b"zz"],[s.fileno()]); s.close(); time.sleep(60)
    if how=="deny": out.sendall(b"c"); socket.recv_fds(out,1,1); say(asked=0)
    if how=="slow": time.sleep(.3); say(asked=0)
'''
def card(n,title="Seed Packer",where="Exampleton, OH",**more): return dict(n=n,title=title,where=where,**more)
def row(key,title="Seed Packer",city="Exampleton",state="OH",text=PACK,pay=None,remote=False,direct=None,company="Far Nursery"):
    """One posting as Indeed gives it."""
    return dict(key=key,title=title,sourceEmployerName=company,dateOnIndeed=1798600000000,description=dict(html=f"<p>{text}</p>"),employer=None,location=dict(countryCode="US",admin1Code=state,city=city),
        recruit=dict(viewJobUrl=direct),attributes=[dict(key="DSQF7")] if remote else [],compensation=dict(baseSalary=pay and dict(unitOfWork=pay[0],range=dict(min=pay[1],max=pay[2])),currencyCode=pay[3] if pay else None))
def ident(site,id): return hashlib.sha1(f"jobspy-{site}:{id}".encode()).hexdigest()[:12]
def lists(*searches,sites=("linkedin",),**more): return dict(companies=[],remote_boards={},jobspy=dict(sites=list(sites),searches=[dict(term=s) if isinstance(s,str) else s for s in searches],**more))

def alive(pid):
    try: return Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[0]!="Z"
    except OSError: return False
def certificate(folder,name):
    """A made-up site's own certificate, with its key in the same file."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key,who,now = ec.generate_private_key(ec.SECP256R1()),x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,name)]),datetime.datetime.now(datetime.timezone.utc)
    made = (x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key()).serial_number(1).not_valid_before(now-datetime.timedelta(1)).not_valid_after(now+datetime.timedelta(1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]),False).add_extension(x509.BasicConstraints(True,None),True).sign(key,hashes.SHA256()))
    file = folder/"site.pem"; pem = serialization.Encoding.PEM
    file.write_bytes(key.private_bytes(pem,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())+made.public_bytes(pem)); return str(file)

class Words(fetching.Fetching):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.folder = Path(folder.name)
        (self.folder/"pretend.py").write_text(PRETEND,encoding="utf-8")
        self.plan(); at = self.serving("pretend",[str(self.folder/"pretend.py"),str(self.folder),str(Path(words.__file__).parent)])
        for p in (patch.object(words,"SOCKET",at),patch.object(words,"PAUSE",dict(linkedin=0,indeed=0)),patch.dict(os.environ,{"ATLAS_JOBSPY":"on"})): p.start(); self.addCleanup(p.stop)
    def serving(self,name,program):
        """Where a program waits for Atlas, as it does in its own container."""
        at = str(self.folder/f"{name}-{time.monotonic_ns()}.sock"); threading.Thread(target=child.serve,args=(at,[sys.executable,"-I","-B",*program]),daemon=True).start()
        until = time.monotonic()+10
        while not os.path.exists(at) and time.monotonic()<until: time.sleep(.01)
        return at
    def plan(self,linkedin=None,indeed=(),text=PACK,**more):
        linkedin = linkedin if isinstance(linkedin,dict) else {"seed":linkedin or []}
        (self.folder/"plan.json").write_text(json.dumps(dict(linkedin=linkedin,indeed=list(indeed),text=text,**more)),encoding="utf-8")
    def out(self,since=0):
        file = self.folder/"asked.jsonl"
        return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()][since:] if file.exists() else []
    def terms(self,since=0): return [u.split("keywords=")[1].split("&")[0] for u in (a["url"] for a in self.out(since)) if "keywords=" in u]
    def views(self,since=0): return [a["url"].rsplit("/",1)[1] for a in self.out(since) if "/jobs/view/" in a["url"]]
    def fetch(self,later=words.REST+60): return super().fetch(later)
    def said(self,last): return {r["name"]:r for r in last["sources"]}

    def test_off_asks_nothing(self):
        """WORDS-1. Both switches are needed, and only the word on counts."""
        self.plan([card(1)]); self.ready(dict(only("greenhouse"),jobspy=lists("seed")["jobspy"]))
        for jobspy in (None,"","ON","1","true"):
            os.environ.pop("ATLAS_JOBSPY",None)
            if jobspy is not None: os.environ["ATLAS_JOBSPY"] = jobspy
            self.assertEqual(["Sample Gardens (greenhouse)"],[r["name"] for r in self.fetch()["sources"]])
        os.environ["ATLAS_JOBSPY"] = "on"; os.environ.pop("ATLAS_JOB_FETCH"); self.refused(409,"owner","job-search/fetch"); job_fetch.tick()
        self.assertEqual([],self.out())
    def test_the_lists(self):
        """WORDS-2. Checked by name, private, and unchanged for whoever has none."""
        good = json.dumps(lists("seed"))
        self.assertEqual({"companies","remote_boards","jobspy"},set(job_records.searches(good))); self.assertNotIn("jobspy",job_records.searches(json.dumps(only("greenhouse"))))
        self.assertNotIn("jobspy",job_records.searches(json.dumps(dict(only("greenhouse"),jobspy=dict(enabled=False,sites=["google"],searches=[])))))
        for wrong,says in ((lists("seed",sites=("google",)),"jobspy.sites.0"),(lists(dict(term="")),"jobspy.searches.0.term"),(lists(),"jobspy.searches needs"),(lists("seed",sites=()),"jobspy.sites"),
                (lists(dict(term="seed",hours_old=0)),"hours_old"),(dict(lists("seed"),more=1),"nothing else")):
            with self.assertRaisesRegex(ValueError,says): job_records.searches(json.dumps(wrong))
        file = self.folder/"mine.json"; file.write_text(json.dumps(lists("seed","bulb")),encoding="utf-8")
        self.assertEqual(2,len(imp.private_searches([file])["jobspy"]["searches"]))
    def test_linkedin(self):
        """WORDS-3 to WORDS-5. A posting as the older app has it, with its text read only when the rules may keep it."""
        self.plan([card(1),card(2,"Head Seed Packer"),card(3,where="Boston, MA"),card(4,where=None)],pay={"1":"$20.00/hr - $30.00/hr"})
        self.ready(lists("seed")); last = self.fetch(); said = self.said(last)["LinkedIn"]
        self.assertEqual((True,None,1,3,1),tuple(said[k] for k in ("ok","why","added","found","skipped")))
        self.assertEqual(["1"],self.views()); got = self.postings(); id = ident("linkedin","li-1"); self.assertEqual({id},set(got))
        p = got[id]; self.assertEqual(("jobspy-linkedin","li-1","Far Gardens","Seed Packer","https://www.linkedin.com/jobs/view/1","Exampleton, OH, USA",41600.0,62400.0,"$20-$30 an hour",1,None),
            tuple(p[k] for k in ("source","external_id","company","title","url","location","salary_min","salary_max","salary_text","active","link_status")))
        self.assertTrue(p["posted_at"].startswith("2026-12-30"))
        one = self.get("owner","job-search/postings/"+id); self.assertEqual(PACK,one["posting"]["text"]); self.assertIsNotNone(one["rating"]["rank"]); self.assertIsNotNone(one["rating"]["rule_verdict"])
        self.assertEqual(0,self.fetch()["added"]); self.assertEqual(["1"],self.views(),"Nothing held is read in full again")
    def test_local_jobs_are_read_last(self):
        """JOB-22 NEAR-4. While the program still runs, after those of the main list of every search. What stays unread is looked for again."""
        both = {"seed":[card(1,"Market Stall Helper"),card(2)],"bulb":[card(3,"Market Stall Clerk"),card(4,company="Near Gardens"),card(1,"Market Stall Helper")]}
        self.plan(both); self.ready(lists("seed","bulb")); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,None,4,0,4),tuple(said[k] for k in ("ok","why","added","waiting","found"))); self.assertEqual(["2","4","1","3"],self.views()); self.assertEqual(2,self.sql("SELECT count(*) FROM job_locals")[0][0])
        self.assertEqual(2,len(json.loads(self.sql("SELECT data FROM job_fetch")[0][0])["words"]["jobspy-linkedin"]["whole"])); both["seed"].append(card(5,"Flower Stall Clerk")); self.plan(both); was = json.loads(self.sql("SELECT data FROM job_fetch")[0][0])["words"]["jobspy-linkedin"]["whole"]
        self.plan(both,full={"5":[429,{}]}); said = self.said(self.fetch())["LinkedIn"]; self.assertEqual((True,None,0,1),tuple(said[k] for k in ("ok","why","added","waiting")))
        self.assertEqual(was,json.loads(self.sql("SELECT data FROM job_fetch")[0][0])["words"]["jobspy-linkedin"]["whole"]); self.plan(both); self.assertEqual(1,self.said(self.fetch(2*words.REST))["LinkedIn"]["added"])
    def test_indeed(self):
        """WORDS-3 and WORDS-5."""
        self.plan(indeed=[row("a1",pay=("HOUR",30,35,"USD"),direct="https://jobs.example.invalid/a1"),row("a2",pay=("MONTH",5000,6000,"USD"),city="Sampleville",direct="http://jobs.example.invalid/a2"),
            row("a3",city="Testburg",pay=("YEAR",10,20,"EUR")),row("a4",title="Head Seed Packer"),dict(key="a5")])
        self.ready(lists("seed",sites=("indeed",))); said = self.said(self.fetch())["Indeed"]; self.assertEqual((True,3,1),tuple(said[k] for k in ("ok","added","skipped")))
        got = self.postings(); self.assertEqual({ident("indeed",f"in-a{n}") for n in (1,2,3)},set(got)); a1,a2,a3 = (got[ident("indeed",f"in-a{n}")] for n in (1,2,3))
        self.assertEqual(("https://jobs.example.invalid/a1",62400.0,72800.0),tuple(a1[k] for k in ("url","salary_min","salary_max")))
        self.assertEqual(("https://www.indeed.com/viewjob?jk=a2",60000.0,72000.0,"$5,000-$6,000 a month"),tuple(a2[k] for k in ("url","salary_min","salary_max","salary_text")))
        self.assertEqual((None,None,None),tuple(a3[k] for k in ("salary_min","salary_max","salary_text"))); self.assertEqual(1,len(self.out()))
    def test_what_leaves_the_computer(self):
        """WORDS-4. Only the search itself. The program gets none of Atlas's settings, and no proxy or redirect is used."""
        self.plan([card(1)],indeed=[row("a1")]); os.environ["HTTPS_PROXY"] = "http://proxy.example.invalid:1"; self.addCleanup(os.environ.pop,"HTTPS_PROXY",None)
        self.ready(lists(dict(term="seed",remote=True,location="Ohio, United States"),sites=("linkedin","indeed"),hours_old=48,results_wanted=20)); self.fetch(); asked = self.out()
        self.assertEqual({"www.linkedin.com","apis.indeed.com"},{a["url"].split("/")[2] for a in asked}); self.assertEqual([{}]*3,[a["proxies"] for a in asked]); self.assertTrue(all(a["stream"] for a in asked))
        for a in asked: self.assertEqual([],[k for k in a["env"] if k.startswith("ATLAS") or "PROXY" in k])
        self.assertIn("f_WT=2",asked[0]["url"]); self.assertIn("f_TPR=r172800",asked[0]["url"]); self.assertIn('"48h"',asked[-1]["body"]); self.assertIn("DSQF7",asked[-1]["body"])
        self.assertNotIn("Cookie",asked[1]["headers"])
        audit = json.dumps(self.get("owner","audit")); self.assertNotIn("Seed Packer",audit)
    def test_home_search(self):
        """A remote search placed in the home state says something about where the job may be done."""
        self.plan([card(1,where="United States",title="Seed Packer (Remote)")]); self.ready(lists(dict(term="seed",remote=True,location="Ohio, United States"))); self.fetch()
        rated = self.get("owner","job-search/postings/"+ident("linkedin","li-1"))["rating"]; self.assertEqual("likely",rated["home"])
    def test_a_refusal_ends_it_for_a_day(self):
        """WORDS-6. One refused request, no second try, and what was read before it stays."""
        many = {t:[card(n,f"Seed Packer {n}")] for n,t in enumerate(("seed","bulb","nursery"),1)}
        self.plan(many,search={"bulb":[429,{"Retry-After":"30"}]}); self.ready(lists("seed","bulb","nursery")); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,1,"the site asked Atlas to slow down"),tuple(said[k] for k in ("ok","added","why"))); self.assertEqual(["seed","bulb"],self.terms())
        # Not again within a day, by hand or by itself. Then the one never asked comes first.
        self.plan(many); before = len(self.out()); self.fetch(job_fetch.PAUSE)
        last = self.fetch(words.GAP); self.assertEqual("the site asked Atlas to slow down",self.said(last)["LinkedIn"]["why"]); self.assertEqual([],self.out(before))
        self.fetch(); self.assertEqual(["nursery","seed","bulb"],self.terms(before)); self.assertEqual(3,len(self.postings()))
    def test_refused_at_once(self):
        """WORDS-6. Nothing was read, so the source failed and nothing changed. The kinds of refusal."""
        for how in ([403,{}],[999,{}],[302,{"Location":"https://www.linkedin.com/authwall?x=1"}],[302,{"Location":"/signup/cold-join"}]):
            with self.subTest(how):
                self.plan([card(1)],search={"seed":how}); self.ready(lists("seed")); before = len(self.out()); said = self.said(self.fetch())["LinkedIn"]
                self.assertEqual((False,"the site asked Atlas to slow down"),(said["ok"],said["why"])); self.assertEqual(1,len(self.out(before))); self.assertEqual({},self.postings())
    def test_refused_while_reading_in_full(self):
        """WORDS-6. The posting read before stays, the others wait, and the search looks as far back as before."""
        self.plan([card(n,f"Seed Packer {n}") for n in (1,2,3)],full={"2":[429,{}]}); self.ready(lists("seed","bulb",hours_old=100)); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,1,2),tuple(said[k] for k in ("ok","added","waiting"))); self.assertEqual((["1","2"],["seed"]),(self.views(),self.terms()))
        self.plan([card(n,f"Seed Packer {n}") for n in (1,2,3)]); before = len(self.out()); self.fetch(words.REST+7200); self.assertEqual(3,len(self.postings()))
        self.assertEqual(["bulb","seed"],self.terms(before)); self.assertEqual(["2","3"],self.views(before)); self.assertEqual(2,sum("r360000" in a["url"] for a in self.out(before)))
        before = len(self.out()); self.fetch(words.REST); self.assertEqual(2,sum("r172800" in a["url"] for a in self.out(before)),"Since the last full answer, and a day more")
    def test_no_search_is_left_out_for_good(self):
        """WORDS-7. One that the limit left unasked keeps its turn."""
        names = ["seed","bulb","nursery","till","helper"]; self.plan({n:[] for n in names}); self.ready(lists(*names))
        with patch.object(words,"MOST",dict(linkedin=2,indeed=2)):
            for _ in range(5): self.fetch()
        self.assertEqual((names*2)[:9],self.terms()[:9])
    def test_a_search_cut_off_while_reading_in_full_comes_first(self):
        """WORDS-6 and WORDS-7. Its list just fits and its postings do not. One that is too large by itself holds up no other."""
        self.plan({"seed":[],"bulb":[],"nursery":[card(1),card(2,"Seed Packer II")]}); self.ready(lists("seed","bulb","nursery"))
        with patch.object(words,"MOST",dict(linkedin=3,indeed=3)):
            self.fetch(); self.assertEqual([],self.views()); self.fetch(); self.assertEqual(["1","2"],self.views()); self.assertEqual("nursery",self.terms()[3])
        self.plan({"seed":[card(n,f"Seed Packer {n}") for n in range(10,19)],"bulb":[],"nursery":[]}); before = len(self.out())
        with patch.object(words,"MOST",dict(linkedin=3,indeed=3)):
            for _ in range(3): self.fetch()
        self.assertEqual({"seed","bulb","nursery"},set(self.terms(before)))
    def test_an_address_with_the_title_in_it(self):
        """WORDS-4. LinkedIn's other address for the same posting is followed once, and no other."""
        self.plan([card(n,f"Seed Packer {n}") for n in (1,2,3,4)],full={"1":[301,{"Location":"https://www.linkedin.com/jobs/view/login-seed-packer-1?x=1"}],"2":[301,{"Location":"/jobs/view/seed-packer-9"}],
            "3":[302,{"Location":"https://elsewhere.example.invalid/jobs/view/3"}],"4":[302,{"Location":"https://www.linkedin.com/jobs/seed?trk=expired_jd_redirect"}]})
        self.ready(lists("seed",hours_old=100)); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,None,1,2),tuple(said[k] for k in ("ok","why","added","skipped"))); self.assertEqual(["1","login-seed-packer-1","2","3","4"],self.views())
        self.assertEqual({"www.linkedin.com"},{a["url"].split("/")[2] for a in self.out()}); self.assertIn(ident("linkedin","li-1"),self.postings())
        before = len(self.out()); self.fetch(); self.assertIn("r360000",self.out(before)[0]["url"],"As far back again, as two were not read")
    def test_postings_that_cannot_be_read(self):
        """WORDS-6. Three in a row and the site is left for that run."""
        self.plan([card(n,f"Seed Packer {n}") for n in range(1,7)],blank=["1","2","4","5","6"]); self.ready(lists("seed","bulb")); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,1,"answer not readable"),tuple(said[k] for k in ("ok","added","why"))); self.assertEqual(6,len(self.views())); self.assertEqual(["seed"],self.terms())
    def test_other_rules_look_as_far_back_as_at_first(self):
        """WORDS-7."""
        self.plan(); self.ready(lists("seed",hours_old=100)); self.fetch(); self.fetch(); self.assertIn("r360000",self.out()[0]["url"]); self.assertNotIn("r360000",self.out()[1]["url"])
        self.ready(lists("seed",hours_old=100)); self.fetch(); self.assertIn("r360000",self.out()[2]["url"])
    def test_pay(self):
        """WORDS-3. What cannot be a year's pay is left to the posting's own text."""
        row = lambda by,low,high,of="USD":words.paid(dict(interval=by,min_amount=low,max_amount=high,currency=of))
        self.assertEqual(dict(salary_min=52000,salary_max=None,salary_text="$1,000 a week"),row("weekly",1000,None)); self.assertEqual((46800,"$22.50 an hour"),tuple(row("hourly",22.5,22.5)[k] for k in ("salary_max","salary_text")))
        for odd in (("hourly",120000,140000),("yearly",60,70),("yearly",60000,70000,"CAD"),(None,60000,70000),("yearly",None,None)): self.assertEqual({},row(*odd))
    def test_a_slow_or_packed_answer(self):
        """WORDS-4. Over a real connection on this computer: the time limit counts while an answer drips."""
        import requests
        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                if self.path=="/packed": self.send_header("Content-Encoding","gzip"); self.end_headers(); self.wfile.write(gzip.compress(b"seed"*50000)); return
                self.end_headers()
                try:
                    for _ in range(60): self.wfile.write(b"x"); self.wfile.flush(); time.sleep(0.1)
                except OSError: pass
            def log_message(self,*a): pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1",0),Site); threading.Thread(target=server.serve_forever,daemon=True).start(); self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        with requests.Session() as http_:
            http_.trust_env = False; at = f"http://127.0.0.1:{server.server_port}/"
            with http_.get(at+"packed",stream=True) as r: self.assertEqual(b"seed"*50000,child.taken(r))
            with http_.get(at+"packed",stream=True) as r,patch.object(child,"LARGEST",1000): self.assertIsNone(child.taken(r))
            begun = time.monotonic()
            with http_.get(at+"slow",stream=True) as r,patch.object(child,"LONGEST",0.5): self.assertIsNone(child.taken(r))
            self.assertLess(time.monotonic()-begun,3)
    def test_once_a_day(self):
        """WORDS-7."""
        self.plan([card(1)]); self.ready(lists("seed")); self.fetch(); n = len(self.out())
        last = self.fetch(job_fetch.EVERY); self.assertEqual("asked a short time ago",self.said(last)["LinkedIn"]["why"]); self.assertEqual(n,len(self.out()))
        self.fetch(job_fetch.EVERY); self.assertGreater(len(self.out()),n)
    def test_limits(self):
        """WORDS-4. Requests in one run, postings of one search and the size of an answer."""
        self.plan([card(n,f"Seed Packer {n}") for n in range(1,61)]); self.ready(lists("seed",results_wanted=1000))
        with patch.object(words,"MOST",dict(linkedin=8,indeed=1)): said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual(8,len(self.out())); self.assertEqual((True,50,3,47,"needs more requests than one run allows"),tuple(said[k] for k in ("ok","found","added","waiting","why")))
        self.plan([card(1)],largest=10); said = self.said(self.fetch())["LinkedIn"]; self.assertEqual((False,"answer not readable"),(said["ok"],said["why"]))
    def test_what_goes_wrong(self):
        """WORDS-6. Told in plain words, with nothing of the address, and the other sources go on."""
        self.ready(dict(only("greenhouse"),jobspy=lists("seed","bulb")["jobspy"]))
        for plan,why in ((dict(offline=True),"could not be reached"),(dict(stop=True),"JobSpy stopped without an answer"),(dict(search={"seed":[500,{}],"bulb":[302,{"Location":"https://elsewhere.example.invalid/"}]}),"sent Atlas to another address")):
            with self.subTest(why):
                self.plan([card(1)],**plan); last = self.fetch(); said = self.said(last); self.assertEqual((False,why),(said["LinkedIn"]["ok"],said["LinkedIn"]["why"])); self.assertTrue(said["Sample Gardens (greenhouse)"]["ok"])
        self.assertEqual({"www.linkedin.com"},{a["url"].split("/")[2] for a in self.out()})
        with patch.object(words,"SOCKET",str(self.folder/"nothing here")): self.assertEqual("the program for LinkedIn and Indeed is not running",self.said(self.fetch())["LinkedIn"]["why"])
        self.assertEqual([],[p for p in self.postings().values() if p["source"]!="greenhouse"])
    def test_one_odd_search_does_not_stop_the_rest(self):
        self.plan({"seed":[],"bulb":[card(2)]},odd="seed"); self.ready(lists("seed","bulb")); said = self.said(self.fetch())["LinkedIn"]
        self.assertEqual((True,1,"answer not readable"),tuple(said[k] for k in ("ok","added","why")))
        before = len(self.out()); self.fetch(); self.assertEqual(["seed","bulb"],self.terms(before))
    def test_a_program_that_hangs_is_ended(self):
        """WORDS-4."""
        hang = self.folder/"hang.py"; hang.write_text("import time\ntime.sleep(60)\n",encoding="utf-8"); self.ready(lists("seed"))
        with patch.object(words,"SOCKET",self.serving("hang",[str(hang)])),patch.object(words,"ANSWER",0.5): self.assertEqual("JobSpy stopped without an answer",self.said(self.fetch())["LinkedIn"]["why"])
    def test_what_the_program_says_is_not_trusted(self):
        """WORDS-8. An answer of another shape is refused, one posting of it is left out, and no record changes."""
        odd = self.folder/"odd.py"; odd.write_text("import sys\nsaid = open(sys.argv[1]).read()\nfor line in sys.stdin: print(said if 'term' in line else '{\"end\":\"ok\"}',flush=True)\n",encoding="utf-8")
        given = self.folder/"said"; at = self.serving("odd",[str(odd),str(given)]); self.ready(dict(only("greenhouse"),jobspy=lists("seed",sites=("indeed",))["jobspy"]))
        for said in ('{"end":"ok","asked":-5}','{"end":"ok","asked":900}','{"end":"ok","asked":true}','{"end":"ok","asked":1,"over":["x"]}','{"end":"ok","left":"9"}','{"end":"ok","left":99999999}','{"end":"ok","jobs":{"a":1}}','{"end":["ok"]}',"[]","["*90000,'{"end":"ok","jobs":['+"{},"*30000+"{}]}","x",'"'+"x"*(words.LINE+10)+'"'):
            with self.subTest(said[:40]),patch.object(words,"SOCKET",at):
                given.write_text(said); last = self.said(self.fetch()); self.assertEqual((False,"JobSpy stopped without an answer"),(last["Indeed"]["ok"],last["Indeed"]["why"])); self.assertTrue(last["Sample Gardens (greenhouse)"]["ok"])
        with patch.object(words,"SOCKET",at):
            given.write_text(json.dumps(dict(end="ok",asked=1,jobs=[7,None,[],dict(id="in-../x",title="Seed Packer"),dict(id="in-b1",title=["Seed Packer"]),dict(id="in-b2",title="Seed Packer",company={},job_url="javascript:alert(1)",interval=[])])))
            last = self.said(self.fetch())["Indeed"]; self.assertEqual((True,0,6),tuple(last[k] for k in ("ok","added","skipped")))
        self.assertEqual({"greenhouse"},{p["source"] for p in self.postings().values()})
    def test_a_closed_line_ends_the_program(self):
        """WORDS-8. Also one that does not listen, with whatever it started."""
        note = self.folder/"pids"; stay = self.folder/"stay.py"; stay.write_text(f"import os, subprocess, sys, time\nmore = subprocess.Popen(['sleep','60'])\nopen({str(note)!r},'w').write(f'{{os.getpid()}} {{more.pid}}')\nprint('{{\"end\":\"ok\"}}',flush=True)\ntime.sleep(60)\n",encoding="utf-8")
        with patch.object(words,"SOCKET",self.serving("stay",[str(stay)])): program = words.Program("jobspy-indeed",words.sources.Web(60,set()))
        pids = [int(n) for n in note.read_text().split()]; self.assertTrue(all(map(alive,pids))); program.close(); until = time.monotonic()+20      # GitHub's computers can stand still for over 8 seconds
        while any(map(alive,pids)) and time.monotonic()<until: time.sleep(.05)
        self.assertEqual([],[name for name,pid in zip(("the program","what it started"),pids) if alive(pid)])
    def test_the_one_way_out(self):
        """WORDS-8. Atlas opens the connection, to that site alone and so many times, and the bytes stay sealed to the end."""
        import requests, urllib3.util.connection
        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self): self.send_response(200); self.send_header("Content-Length","4"); self.end_headers(); self.wfile.write(b"seed")
            def log_message(self,*a): pass
        cert = certificate(self.folder,"www.linkedin.com"); sealed = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); sealed.load_cert_chain(cert)
        server = http.server.ThreadingHTTPServer(("127.0.0.1",0),Site); server.socket = sealed.wrap_socket(server.socket,server_side=True); threading.Thread(target=server.serve_forever,daemon=True).start(); self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        asked = []
        def dial(host): asked.append(host); return socket.create_connection(("127.0.0.1",server.server_port),5)
        def get(url):
            with requests.Session() as s: s.trust_env = False; return s.get(url,verify=cert,timeout=5,headers={"Connection":"close"}).content
        def out(name,most,seconds=60):
            one = way.Way(name,most,time.monotonic()+seconds); threading.Thread(target=way.quietly,args=(one.serve,),daemon=True).start(); return one
        with patch.object(way,"dial",dial),patch.object(urllib3.util.connection,"create_connection"):
            child.through(out("linkedin",3).theirs)
            self.assertEqual([b"seed"]*2,[get("https://www.linkedin.com/jobs") for _ in range(2)])
            with self.assertRaises(requests.exceptions.SSLError): get("https://elsewhere.example.invalid/")      # it still comes out at LinkedIn, which is not that
            with self.assertRaises(requests.ConnectionError): get("https://www.linkedin.com/jobs")      # one more than agreed
            self.assertEqual(["www.linkedin.com"]*3,asked)
            child.through(out("indeed",3,-1).theirs)
            with self.assertRaises(requests.ConnectionError): get("https://apis.indeed.com/")
            self.assertEqual(3,len(asked)); self.assertEqual({"linkedin","indeed"},set(way.HOST)); self.assertEqual(way.HOST,child.HOST)
            # One that holds on to its connections loses the oldest, and after the last one nothing is answered any more.
            many = out("linkedin",10); ends = []
            for _ in range(10): many.theirs.sendall(b"c"); ends += socket.recv_fds(many.theirs,1,1)[1]
            self.assertEqual((10,way.OPEN),(len(ends),sum(not c.done.is_set() for c in many.live)))
            try: many.theirs.sendall(b"c"); left = many.theirs.recv(1)
            except OSError: left = b""
            self.assertEqual(b"",left)
            for fd in ends: os.close(fd)
    def hostile(self,how,seconds=60):
        """A run against a hostile program, with a stand-in where the site would be."""
        file = self.folder/"hostile.py"; file.write_text(HOSTILE,encoding="utf-8"); site = socket.create_server(("127.0.0.1",0)); self.addCleanup(site.close)
        mine = self.folder/"way.py"; mine.write_text(f"import socket, sys\nsys.path.insert(0,{str(Path(way.__file__).parent)!r})\nimport word_search_way as way\nway.dial = lambda host:socket.create_connection(('127.0.0.1',{site.getsockname()[1]}),5)\nway.main(*sys.argv[-4:])\n",encoding="utf-8")
        p = patch.object(words,"WAY",[sys.executable,"-I","-B",str(mine)]); p.start(); self.addCleanup(p.stop); p = patch.object(words.sources,"time",time); p.start(); self.addCleanup(p.stop); web = words.sources.Web(seconds,set())
        with patch.object(words,"SOCKET",self.serving(how,[str(file),how])): return web,words.Program("jobspy-indeed",web)
    def test_a_hostile_program_cannot_hold_atlas_up(self):
        """WORDS-8. A descriptor that takes long to close stays outside Atlas's own process."""
        with patch.object(words,"ANSWER",3):
            for how in ("hang","park"):
                with self.subTest(how):
                    web,program = self.hostile(how); begun = time.monotonic()
                    if how=="park": self.assertEqual("ok",program.ask({})["end"])
                    with self.assertRaisesRegex(words.Trouble,"stopped without an answer"): program.ask({})
                    program.close(); self.assertLess(time.monotonic()-begun,12); self.assertEqual("unreadable",program.over); self.assertGreater(web.source,0)
    def test_atlas_counts_and_keeps_the_time_itself(self):
        """WORDS-8. Whatever the program says about either."""
        web,program = self.hostile("deny"); program.ask({}); self.assertEqual((1,1),(web.source,web.run)); program.close()
        web,program = self.hostile("slow",2); begun = time.monotonic()
        while not program.over: program.ask({})
        self.assertEqual("time",program.over); self.assertLess(time.monotonic()-begun,4); program.close()
        with patch.object(words,"MOST_SAID",40):
            _,program = self.hostile("slow")
            for _ in range(5): program.ask({})
            self.assertEqual("much",program.over); program.close()
    def test_a_long_answer_is_cut_to_fit(self):
        """WORDS-8. The program shortens every description until Atlas takes the line."""
        rows = [dict(id=f"in-{n}",description="\u00e9<b>"*9000) for n in range(100)]; line = child.fitting(dict(end="ok",jobs=rows+[dict(id="in-x",description=None)]))
        self.assertLess(child.LINE,words.LINE); self.assertLessEqual(len(line),child.LINE); got = json.loads(line)["jobs"]; self.assertEqual(101,len(got)); self.assertGreater(len(got[0]["description"]),1000)
        for odd in (dict(jobs=[dict(description="["*50000)]*3),dict(job=dict(description="{"*50000,currency="USD"))): line = child.fitting(odd); self.assertLess(line.count(b"[")+line.count(b"{"),words.BRACKETS); self.assertIn(b"[[" if "jobs" in odd else b"{{",line)
    def test_the_next_address_when_one_cannot_be_used(self):
        """WORDS-8. A computer without the newer kind of internet address still gets there."""
        site = socket.create_server(("127.0.0.1",0)); self.addCleanup(site.close); real = socket.socket
        def make(family=-1,*more,**kw):
            if family==socket.AF_INET6: raise OSError("not here")
            return real(family,*more,**kw)
        both = [(socket.AF_INET6,socket.SOCK_STREAM,6,"",("::1",1,0,0)),(socket.AF_INET,socket.SOCK_STREAM,6,"",site.getsockname())]
        with patch.object(way.socket,"getaddrinfo",return_value=both),patch.object(way.socket,"socket",make): one = way.dial("www.linkedin.com")
        self.assertEqual(site.getsockname(),one.getpeername()); one.close()
    def test_a_search_closes_nothing_and_old_ones_go(self):
        """WORDS-5."""
        self.plan([card(1),card(2,"Seed Packer II")]); self.ready(lists("seed")); self.fetch(); self.plan([card(1)]); self.fetch(); active = lambda n:self.postings()[ident("linkedin",f"li-{n}")]["active"]
        self.assertEqual((1,1),(active(1),active(2))); self.fetch(job_fetch.UNSEEN); self.assertEqual((1,0),(active(1),active(2)))
    def test_the_same_job_on_an_employers_board_is_listed_once(self):
        """WORDS-5. The employer's own board is read first, and the copy is not read in full."""
        self.plan([card(1,company="Sample Gardens")]); self.ready(dict(only("greenhouse"),jobspy=lists("seed")["jobspy"])); last = self.fetch()
        self.assertEqual((1,[]),(last["added"],self.views())); self.assertEqual({"greenhouse"},{p["source"] for p in self.postings().values()})
    def test_compared_with_the_older_app(self):
        """JOB-08 counts these sites as read once they are switched on."""
        self.ready(lists("seed")); held = dict(near=0,kept=1,source="jobspy-linkedin",external_id="li-9",url="",first_seen="b",last_seen="d")
        cfg = json.loads(self.sql("SELECT data FROM job_searches")[0][0])
        self.assertEqual(("board","unread"),(job_fetch.why(held,cfg,{"jobspy-linkedin":["c"]}),job_fetch.why(held,cfg,{}))); self.assertEqual("site",job_fetch.why(dict(held,source="jobspy-indeed"),cfg,{}))
        os.environ.pop("ATLAS_JOBSPY"); self.assertEqual("site",job_fetch.why(held,cfg,{"jobspy-linkedin":["c"]}))

# Only the tests above. Those of the class they build on run in test_job_fetch.py.
for name in [n for n in dir(fetching.Fetching) if n.startswith("test_") and n not in vars(Words)]: setattr(Words,name,None)
if __name__=="__main__": unittest.main()
