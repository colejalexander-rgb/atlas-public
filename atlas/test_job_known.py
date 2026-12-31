"""JOB-21: employers picked from a public list. The download is a pretend one and every employer is made up."""
import contextlib, gzip, io, json, os, tarfile, unittest
from unittest.mock import patch
import httpx
import app, job_known as known, job_sources as sources
import test_job_places as shared

def row(ats,url,name,**more): return dict(ats=ats,careers_url=url,name=name,**more)
ROWS = [row("greenhouse","https://job-boards.greenhouse.io/fernco","Fern Co"),row("lever","https://jobs.lever.co/demonursery","Demo Nursery"),row("lever","https://jobs.eu.lever.co/northfern","North Fern"),row("ashby","https://jobs.ashbyhq.com/FernHouse","Fernhouse"),
    row("workday","https://moss.wd5.myworkdayjobs.com/External","Moss & Fern Gardens"),row("rippling","https://ats.rippling.com/ivy/jobs","Ivy"),row("lever","https://jobs.lever.co/old-fern","Old Fern"),row("oraclecloud","https://bulb.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs","Bulb Works"),
    row("paylocity",f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{shared.ID}","Root \t Cellar"),
    row("lever","https://jobs.lever.co/gone","Gone Fern",retired=True),row("lever","https://evil.example.invalid/x","Evil Fern"),row("lever","http://jobs.lever.co/plain","Plain Fern"),row("lever","https://jobs.lever.co/bell","Bell \u202e Fern"),row("lever","https://jobs.lever.co/ghp_0123456789abcdefghijABCDEFGHIJ012345","Key Fern"),dict(name="No Link Fern"),row("lever",4,"Number Fern")]
def packed(rows=ROWS,extra=(),top="career-ops-main"):
    """The project as GitHub packs it."""
    out,files = io.BytesIO(),{}
    for r in rows: files.setdefault(f"{top}/employers/boards/{r.get('ats','lever')}/a.ndjson",[]).append(json.dumps(r))
    with tarfile.open(fileobj=out,mode="w:gz") as tar:
        for name,data in [(f"{top}/run.mjs",b"process.exit(1)"),(f"{top}/employers/boards/breezy/a.ndjson",json.dumps(row("lever","https://jobs.lever.co/breezy","Breezy Fern")).encode()),*((k,("\n".join(v)+"\nnot json\n").encode()) for k,v in files.items()),*extra]:
            t = tarfile.TarInfo(name); t.size = len(data); tar.addfile(t,io.BytesIO(data))
        t = tarfile.TarInfo(f"{top}/employers/boards/lever/b.ndjson"); t.type = tarfile.SYMTYPE; t.linkname = "/etc/passwd"; tar.addfile(t)
    return out.getvalue()
def body(data): return lambda:httpx.Response(200,stream=httpx.ByteStream(data))
class Known(shared.Places):
    def setUp(self):
        super().setUp(); self.give,self.got = body(packed()),[]
        def answer(r): self.got.append(r); return self.give() if callable(self.give) else self.give
        for p in (patch.object(sources,"TRANSPORT",httpx.MockTransport(answer)),patch.object(known,"LEAST",5)): p.start(); self.addCleanup(p.stop)
        self.addCleanup(lambda:known.at().unlink(missing_ok=True))
    def find(self,words): r = self.post("owner","job-search/known/find",words=words); self.assertEqual(200,r.status_code,r.text); return r.json()
    def names(self,words): return [r["name"] for r in self.find(words)["rows"]]
    def test_got_and_kept(self):
        """KNOWN-1 to 4."""
        self.full(); self.assertEqual((None,0,False,True),tuple(self.get("owner","job-search/known")[k] for k in ("day","employers","getting","fetching"))); self.assertEqual([],self.names("fern")); self.assertEqual([],self.got)
        self.assertEqual(9,self.ok("owner","job-search/known/get")["employers"]); r, = self.got; self.assertEqual(known.FROM,str(r.url)); self.assertNotIn("authorization",r.headers); self.assertNotIn("cookie",r.headers); self.assertEqual(9,self.get("owner","job-search/known")["employers"])
        kept = dict(known.held()[1]); self.assertEqual({"Fern Co","Demo Nursery","North Fern","Fernhouse","Old Fern","Moss & Fern Gardens","Ivy","Bulb Works","Root Cellar"},set(kept)); self.assertEqual("https://boards.greenhouse.io/fernco",kept["Fern Co"]); self.assertEqual("https://jobs.eu.lever.co/northfern",kept["North Fern"])
        for link in kept.values(): self.assertEqual(link,known.link_of(shared.places.at_link(link)[0]))
    def test_what_changes_nothing(self):
        """KNOWN-2."""
        self.full(); self.ok("owner","job-search/known/get"); before = known.at().read_bytes(); whole = packed()
        def cut():
            class Parts(httpx.SyncByteStream):
                def __iter__(self): yield whole[:200]; raise httpx.ReadError("gone")
            return httpx.Response(200,stream=Parts())
        for says,give in (("status 302",httpx.Response(302,headers=dict(location="https://evil.example.invalid"))),("status 404",httpx.Response(404)),("not whole",body(b"hello")),("not whole",body(whole[:len(whole)//2])),("cut off",cut),("too few",body(packed(ROWS[:3])))):
            with self.subTest(says): self.give = give; self.assertIn(says,self.refused(409,"owner","job-search/known/get")); self.assertEqual(before,known.at().read_bytes())
        self.give = body(whole)
        for name,value,says in (("LARGEST",300,"too large"),("UNPACKED",3000,"too large"),("ONE",10,"another shape"),("MOST",3,"another shape"),("KEPT",300,"another shape"),("LONGEST",-1,"too long")):
            with self.subTest(name),patch.object(known,name,value): self.assertIn(says,self.refused(409,"owner","job-search/known/get"))
        
        with patch.object(os,"replace",side_effect=OSError): self.assertIn("could not be kept",self.refused(409,"owner","job-search/known/get"))
        self.assertEqual(before,known.at().read_bytes()); self.assertEqual([known.at().name],[p.name for p in known.at().parent.glob("employers*")]); self.ok("owner","job-search/known/get")
    def test_hostile_archives(self):
        """KNOWN-2. What a header claims is not taken into memory, and one that lies changes nothing."""
        self.full(); self.ok("owner","job-search/known/get"); before = known.at().read_bytes(); plain = gzip.decompress(packed()); asked = []
        def head(name,size,kind): t = tarfile.TarInfo(name); t.size = size; t.type = kind; return t.tobuf(tarfile.USTAR_FORMAT)
        real = gzip.GzipFile.read
        def watched(f,n=-1): asked.append(n); return real(f,n)
        for says,data in (("too large",head("x",900<<20,tarfile.XHDTYPE)+bytes(5<<20)),("too large",head("x",900<<20,tarfile.GNUTYPE_LONGNAME)+bytes(5<<20)),("not whole",plain[:100]+b"z"+plain[101:]),("not whole",plain[:1024]),("not whole",b"")):
            with self.subTest(says),patch.object(known,"UNPACKED",4<<20),patch.object(gzip.GzipFile,"read",watched): self.give = body(gzip.compress(data)); self.assertIn(says,self.refused(409,"owner","job-search/known/get"))
        self.assertLessEqual(max(asked),1<<16); self.assertNotIn(-1,asked); self.assertEqual(before,known.at().read_bytes())
        long = "career-ops-main/"+"x"*120+"/a.md"; self.give = body(packed(extra=[(long,b"long")])); self.assertEqual(9,self.ok("owner","job-search/known/get")["employers"])
    def test_a_much_shorter_list(self):
        """KNOWN-2."""
        self.full(); self.ok("owner","job-search/known/get"); self.give = body(packed(ROWS[:4]))
        with patch.object(known,"LEAST",1): self.assertIn("far fewer",self.refused(409,"owner","job-search/known/get")); self.give = body(packed(ROWS[:5])); self.assertEqual(5,self.ok("owner","job-search/known/get")["employers"])
    def test_off_and_one_at_a_time(self):
        """KNOWN-1."""
        self.full()
        with known._getting: self.assertIn("already",self.refused(409,"owner","job-search/known/get")); self.assertTrue(self.get("owner","job-search/known")["getting"])
        os.environ.pop("ATLAS_JOB_FETCH"); self.assertIn("switched off",self.refused(409,"owner","job-search/known/get")); self.assertEqual([],self.got)
    def test_a_damaged_file(self):
        """KNOWN-4."""
        self.full(); self.ok("owner","job-search/known/get"); whole = known.at().read_text(encoding="utf-8")
        for text in ("",whole[:-60],"x\n","2026-12-31\t1\nonly a name",whole.replace("\t9\n","\t8\n")): known.at().write_text(text,encoding="utf-8"); self.assertIsNone(self.get("owner","job-search/known")["day"],text[:20]); self.assertEqual([],self.names("fern"))
    def test_a_search(self):
        """KNOWN-5."""
        self.full(); self.ok("owner","job-search/known/get"); self.assertEqual(["Fern Co","Fernhouse","Old Fern","North Fern","Moss & Fern Gardens"],self.names(" FERN ")); self.assertEqual(["Moss & Fern Gardens"],self.names("gardens fern")); self.assertEqual([],self.names("  ")); self.assertEqual([],self.names("zebra")); self.assertEqual(["Moss & Fern Gardens"],self.names("moss")); self.assertEqual("Fernhouse",self.names("fernh")[0])
        self.assertEqual(("Demo Nursery","Lever"),tuple(self.find("demo")["rows"][0][k] for k in ("held","site"))); self.assertIsNone(self.find("ivy")["rows"][0]["held"])
        with patch.object(known,"SHOWN",2): d = self.find("fern"); self.assertEqual((2,5),(len(d["rows"]),d["total"]))
        known.at().write_text("2026-12-31\t3\nA House\thttps://jobs.lever.co/a\nHouse of a long name\thttps://jobs.lever.co/b\nB House\thttps://jobs.example.invalid/x\n",encoding="utf-8"); self.assertEqual(["House of a long name","A House"],self.names("house"),"what starts with it first, and one that cannot be read is passed over")
    def test_only_the_owner_and_no_trace(self):
        """KNOWN-8."""
        self.full(); self.scoped("w","worker","read","task"); self.get("w","job-search/known",403)
        for path,more in (("get",{}),("find",dict(words="fern"))): self.refused(403,"w","job-search/known/"+path,**more)
        self.assertEqual([],self.got); said = io.StringIO()
        with contextlib.redirect_stderr(said),contextlib.redirect_stdout(said),patch.object(httpx,"Client",wraps=httpx.Client) as made: self.ok("owner","job-search/known/get"); self.find("quietword")
        self.assertEqual((False,False),tuple(made.call_args.kwargs[k] for k in ("trust_env","follow_redirects"))); self.assertNotIn("quietword",said.getvalue())
        with shared.sources_db() as c: self.assertEqual([],[t for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'") if any("quietword" in str(r) or "Fernhouse" in str(r) for r in c.execute(f"SELECT * FROM {t}"))])
if __name__=="__main__": unittest.main()
