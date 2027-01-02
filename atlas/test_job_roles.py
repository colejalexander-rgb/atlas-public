"""JOB-33: titles the owner does not search for that their skills fit. The job boards are pretend and every record is made up."""
import json, os, unittest
from unittest.mock import patch
import httpx
import app, job_fetch, job_roles
import test_job_fetch as boards
import test_job_search as shared
from api_case import ApiCase
from test_job_day import fit, id, many
from test_job_fetch import Sites, only
from test_job_search import one, own

SKILLED = "Seedlings, compost and pruning in the greenhouse. Pay $55,000 - $60,000 a year."
def drop(n,title="Fern Tender",text=SKILLED,**more): return dict(n=n,title=title,text=text,**more)
def two(title,first,**more): return [drop(first,title,**more),drop(first+1,title,where="Sampleville, OH",**more)]
class Suggested(ApiCase):
    begin,send,finish,about,decide,undo = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide","undo"))
    ready,ended,fetch = (getattr(boards.Fetching,n) for n in ("ready","ended","fetch"))
    def setUp(self):
        super().setUp(); self.sites = Sites(); sources = job_fetch.sources; job_fetch._running,job_fetch._thread = False,None
        for p in (patch.object(sources,"time",boards.Pace()),patch.object(sources,"TRANSPORT",httpx.MockTransport(self.sites)),patch.object(sources,"GAP",0),patch.object(sources,"SLOW_GAP",0),patch.dict(os.environ,{"ATLAS_JOB_FETCH":"on"})): p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.ended); self.get("owner","job-search")
    def rules(self):
        s = own(); s["titles"]["generic"] = ["helper","assistant"]; return s
    def board(self,drops):
        self.ready(only("greenhouse")); self.ok("owner","job-search/settings",revision=self.get("owner","job-search/settings")["revision"],settings=json.dumps(self.rules())); self.sites.has["greenhouse"] = drops; return self.fetch()
    def roles(self): return self.get("owner","job-search/roles")
    def names(self): return [r["role"] for r in self.roles()["roles"]]
    def test_role_of_a_title(self):
        for title,role in (("Sr. Fern Tender II","fern tender"),("Fern Tender - Night Team","fern tender"),("Remote - Fern Tender (Exampleton)","fern tender"),("Fern Tender, Glasshouse","fern tender"),("III",""),("A very long title of many many words",""),("","")):
            with self.subTest(title): self.assertEqual(role,job_roles.role_of(title))
    def test_a_title_the_skills_fit(self):
        """ROLE-1 and 5. One posting, one posting twice and two skills suggest nothing."""
        added = self.board([drop(1),drop(2,where="Sampleville, OH",title="Sr Fern Tender"),*two("Moss Tender",3,text="Seedlings and compost."),drop(5,"Bark Tender"),*two("Ledger Clerk",6,text="Ledgers.")])["added"]
        self.assertEqual(0,added); d = self.roles(); self.assertIsNone(d["problem"]); self.assertEqual(["plants","shop","grounds"],d["kinds"]); self.assertEqual([],d["roles"],"A senior title with no years asked is turned away by the rules")
        self.assertEqual(2,self.sql("SELECT count(*) FROM job_dropped WHERE about IS NOT NULL")[0][0],"Only those that qualify keep anything")
    def test_two_postings(self):
        """ROLE-1 and 3."""
        self.board([*two("Fern Tender",1),drop(3,"Fern Tender",where="Sampleville, OH")]); r, = self.roles()["roles"]
        self.assertEqual(("fern tender",2,2),(r["role"],r["jobs"],len(r["examples"])),"The same employer, title and town twice is one"); self.assertEqual("https://jobs.example.invalid/g/1",min(e["url"] for e in r["examples"]))
        self.assertTrue({"seedlings","compost","pruning"}<={w for w,_ in r["have"]}); self.assertEqual({""},{line for _,line in r["have"]},"No record line says them")
        entry = dict(kind="work",title="Grower",checked=True,lines=[dict(text="Mixed compost for the beds",checked=True),dict(text="Pruning of roses",checked=False)])
        self.ok("owner","job-search/record",revision=0,entries=json.dumps(dict(entries=[entry]))); have = dict(self.roles()["roles"][0]["have"]); self.assertEqual(("Mixed compost for the beds",""),(have["compost"],have["pruning"]))
    def test_what_is_not_suggested(self):
        """ROLE-2."""
        self.board([*two("Fern Helper",1),*two("Head Fern Tender",3),*two("Vine Tender",5,text=SKILLED+" An active forklift license is required."),drop(7,"Soil Tender",where="Newtown, OH"),drop(8,"Soil Tender",where="Farsample, OH"),
            *two("Bulb Tender",9),*two("Leaf Tender",11,text="Seedlings, compost and pruning. Pay $30,000 - $35,000 a year.")])
        self.assertEqual([],self.names(),"A general word, a leave-out word, a license, a far town, a searched phrase and low pay")
    def test_one_job_twice_and_one_word(self):
        """ROLE-1. Two spellings of one town are one job, and a single word would match too much."""
        self.board([drop(1,"Fern Tender"),drop(2,"Fern Tender",where="Exampleton, Ohio"),*two("Tender",3)]); self.assertEqual([],self.names())
    def test_held_beyond_the_limits(self):
        """ROLE-2. What is held passes the same limits as the picks."""
        self.ready(only("greenhouse")); hits = json.dumps(["seedlings","compost","pruning"])
        self.hold(postings=[one(n,company=f"Garden {n}",title="Fern Tender",salary_min=None) for n in (1,2)],ratings=[fit(n,kw_hits=hits,yoe=9) for n in (1,2)])
        self.assertEqual([],self.names())
    def test_the_owners_answers(self):
        """ROLE-2. Experience they said they lack, and work they did not want."""
        self.ready(only("greenhouse")); self.hold(postings=many(1,2,3),ratings=[fit(1),fit(2),fit(3)])
        self.decide(1,status="passed",reasons=["experience"],detail="grafting"); self.board([*two("Fern Tender",5,text=SKILLED+" Grafting daily."),*two("Bark Tender",7)])
        self.assertEqual(["bark tender"],self.names()); self.sql("UPDATE job_passes SET title='Bark Tender',reasons=? WHERE active=1",json.dumps(["work"])); self.assertEqual([],self.names())
    def hold(self,**records): self.send(records); self.finish()
    def test_what_atlas_holds(self):
        """ROLE-1 and 2. Held postings count, closed ones do not."""
        self.ready(only("greenhouse")); hits = json.dumps(["seedlings","compost","pruning"])
        self.hold(postings=[one(n,company=f"Garden {n}",title="Fern Tender",**({"active":0} if n==3 else {})) for n in (1,2,3)],ratings=[fit(n,kw_hits=hits,kw_missing='["irrigation"]') for n in (1,2,3)])
        r, = self.roles()["roles"]; self.assertEqual((2,[["irrigation",2]]),(r["jobs"],r["lack"])); self.assertEqual({id(1),id(2)},{e["id"] for e in r["examples"]})
    def test_saved_and_gone(self):
        """ROLE-4 and 8."""
        self.board(two("Fern Tender",1)); d = self.get("owner","job-search/limits"); new = d["limits"]; new["look_for"]["plants"].append("fern tender")
        self.assertEqual(["fern tender"],self.names()); self.ok("owner","job-search/limits",revision=d["revision"],limits=json.dumps(new)); self.assertEqual([],self.names())
        self.scoped("w","worker","read","task"); self.get("w","job-search/roles",403)

if __name__=="__main__": unittest.main()
