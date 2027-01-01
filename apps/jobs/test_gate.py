"""JOB-03: a posting is kept or dropped as in the older app, and says why. Every name and figure here is made up."""
import ast, copy, dataclasses, json, re, time, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import gate, posting
from test_posting import S, changed, job

HERE = Path(__file__).parent
CASES = json.loads((HERE/"rule-cases.json").read_text(encoding="utf-8"))
NOW = datetime(2026,12,30,12,tzinfo=timezone.utc)
def judge(s=S,similarity=None,**given):
    j = job(**{"location":"Remote - US",**given})
    return gate.gate(j,s,posting.where(j,s),NOW,similarity and (lambda text:similarity))

class SameAnswers(unittest.TestCase):
    """RULE-1, against the answers of the older app's own code. One rule differs on purpose, so it is off here."""
    @patch.object(posting,"SHORT_LIST",re.compile("(?!)"))
    def test_every_case(self):
        gate.read_years.cache_clear()
        now = datetime.fromisoformat(CASES["now"]); self.assertGreaterEqual(len(CASES["cases"]),150)
        for n,case in enumerate(CASES["cases"]):
            j,close,then = posting.Job(**case["job"]),case["similarity"],case["answer"]
            w = posting.where(j,S); ask = None if close is None else lambda text:close
            with self.subTest(n,job=case["job"]):
                self.assertEqual((then["id"],then["key"],then["places"]),(j.id,posting.job_key(j,S),posting.place_keys(j.location,j.work_mode_hint)))
                self.assertEqual(then["where"],list(dataclasses.astuple(w)))
                self.assertEqual(then["gate"],list(dataclasses.astuple(gate.gate(j,S,w,now,ask))))
                self.assertEqual(then["wide"],gate.gate(j,S,w,now,ask,wide=True).passed)
                self.assertEqual(then["asks"],[list(dataclasses.astuple(a)) for a in gate.years_asks(j.description)])
                self.assertEqual(then["sales"],list(gate.parse_salary(j.description)))
    def test_only_a_short_list_of_states_changes_an_answer(self):
        now,changed = datetime.fromisoformat(CASES["now"]),0
        for case in CASES["cases"]:
            j,close,then = posting.Job(**case["job"]),case["similarity"],case["answer"]; w = posting.where(j,S)
            g = gate.gate(j,S,w,now,None if close is None else lambda text:close)
            if [list(dataclasses.astuple(w)),list(dataclasses.astuple(g))]!=[then["where"],then["gate"]]: changed += 1; self.assertGreaterEqual(g.passed,then["gate"][0],"dropped where the older app kept it"); self.assertRegex(j.description,posting.SHORT_LIST); self.assertNotEqual(then["where"][5:9],[w.home,w.home_why,w.move,w.move_why])
        self.assertGreaterEqual(changed,5)
    def test_the_cases_reach_every_outcome(self):
        answers = [c["answer"] for c in CASES["cases"]]
        self.assertLessEqual({*S["weights"],"local_reject","elsewhere","remote_foreign","remote_home_excluded"},{a["where"][1] for a in answers})
        self.assertEqual({"red","yellow","clear","none"},{a["gate"][4] for a in answers}); self.assertEqual({"meets","compromise","below","unknown"},{a["gate"][9] for a in answers})
        self.assertGreater(sum(a["gate"][0] for a in answers),10)

class Reading(unittest.TestCase):
    def test_years(self):
        for text,years in (("Requires 3+ years of experience in gardens.",3),("2-4 years of relevant experience",2),("Minimum of five years experience",5),("Minimum of nine years experience",9),("1+ years of experience required; 5+ years preferred",1),("5+ years of experience preferred",None),
            ("Experience: Minimum of 5 years as a gardener",5),("- 1+ years working with compost",1),("* **5–7 years** supporting a large garden",5),("Planting/Pruning (2 Years)",2),("A course preferred.\n - 2+ years of pruning experience",2),
            ("- 4+ years outdoor experience, with at least 2 years of pruning experience",4),("- Certificate with 5+ years’ experience or a degree with 3+ years’ experience.",3),("* 1+ years of experience in planting (large park preferred)",1),
            ("**Required Qualifications**\n* 3-5 years of planting work\n**Preferred Qualifications**\n* 1-2 years of seed experience",3),("For more than 25 years, people have turned to us.",None),("Must be at least 18 years of age.",None),
            ("We have 10 years of experience serving gardeners.",None),("Matching starts after 2 years of service.",None),("15 years of experience required",15),("16 years of experience required",None),("Someone two years ahead of the curve.",None),(None,None)): self.assertEqual(years,gate.years_required(text),text)
    def test_pay(self):
        for text,pay in (("The pay range is $70,000 - $85,000 annually.",(70000,85000)),("Compensation: $68K-$74K",(68000,74000)),("$22.00 - $28.00 per hour",(45760,58240)),("$25/hr",(52000,52000)),("We raised $50 million",(None,None)),("$4,000 to $5,000 a month",(48000,60000))):
            self.assertEqual(pay,gate.parse_salary(text)[:2],text)
    def test_pay_with_cents_or_the_currency(self):
        for text,pay in (("$62,500.00 - $74,000.00 per year",(62500,74000)),("$62,500.00/year",(62500,62500)),("$52,000.50 to $60,000",(52000.5,60000)),("$70,000 USD - $85,000 USD",(70000,85000)),("$70,000.00 USD to $85,000.00 USD annually",(70000,85000)),
            ("$4,000.00 - $5,000.00 a month",(48000,60000)),("$25.50 USD - $30.50 USD per hour",(53040,63440)),("We manage $62,500.00 - and 75 beds",(None,None))): self.assertEqual(pay,gate.parse_salary(text)[:2],text)
    def test_pay_by_the_day_or_visit_is_not_by_the_hour(self):
        for text in ("$100 - $150 per day","$45 - $65 a visit","$100-$150/shift","$90 - $120 USD per week"): self.assertEqual((None,None,None),gate.parse_salary(text),text)
        self.assertEqual((41600,52000),gate.parse_salary("$20 - $25 day shift")[:2]); self.assertEqual((41600,52000),gate.parse_salary("$45 - $65 a visit, or $20 - $25 per hour")[:2])
    def test_a_heading_or_a_day_shift_after_yearly_pay_takes_nothing_from_it(self):
        for text,pay in (("Salary: $60,000 - $70,000\n\nA day in the life",(60000,70000)),("$60,000 - $70,000 / Day shift",(60000,70000)),("$22 - $28\nA Day in the Life",(45760,58240)),("$22 - $28 a day shift",(45760,58240))):
            self.assertEqual(pay,gate.parse_salary(text)[:2],text)
    def test_money_paid_once_is_not_the_pay(self):
        self.assertEqual((70000,80000),gate.parse_salary("Sign-on bonus $5,000.00 - $16,000.00. Salary $70,000 - $80,000")[:2])
        self.assertEqual((70000,80000),gate.parse_salary("Pay plus bonus: $70,000 - $80,000")[:2])
    def test_one_k_for_both_ends(self):
        for text,pay in (("$60-$80k",(60000,80000)),("$60 - $80K a year",(60000,80000)),("$5-$6k a month",(60000,72000)),("$60k-$80k",(60000,80000)),("$60,000 - $80k",(60000,80000))): self.assertEqual(pay,gate.parse_salary(text)[:2],text)
        g = judge(description="Pay: $60-$80k."); self.assertEqual((60000,80000,"meets"),(g.low,g.high,g.lane))      # it was 124,800 to 80,000
    def test_families(self):
        for title,text,family in (("Seed Packer","","plants"),("Gardener","Turn the compost and do the pruning.","plants"),("Gardener","Turn the compost.","grounds"),("Helper","Set the window display and the price tags.","shop"),
            ("Helper","Pick paint colors.",None),("Distill Helper","",None),("Till Lead","","shop")): self.assertEqual(family,gate.job_family(title,text,S),title)
        self.assertEqual("plants",gate.job_family("Helper","Turn the compost.",S,.2)); self.assertIsNone(gate.job_family("Helper","Turn the compost.",S,.05))
    def test_a_phrase_may_begin_or_end_with_a_sign(self):
        s = changed("titles.families.plants",[".bulb care"]); s["titles"]["generic"] = ["c++"]
        self.assertEqual("plants",gate.job_family("Senior .bulb care helper","",s)); self.assertEqual("plants",gate.job_family("C++ person","Compost and pruning.",s))

class Decision(unittest.TestCase):
    """RULE-4."""
    def dropped(self,why,**given):
        g = judge(**given); self.assertFalse(g.passed); self.assertIn(why,g.reasons[0]); return g
    def test_pay(self):
        g = self.dropped("below floor",description="Pay: $40,000 - $45,000 per year."); self.assertTrue(g.eligible)
        self.assertIn("compromise pay (50-60k): your call",judge(description="$52,000 - $58,000 per year").reasons)
        g = judge(); self.assertEqual((True,"unknown",["salary unknown"]),(g.passed,g.lane,g.reasons)); self.assertIn("45,760",self.dropped("below",salary_min=18.0,salary_max=22.0).reasons[0])
    def test_the_exact_limits(self):
        for top,lane in ((49999,"below"),(50000,"compromise"),(59999,"compromise"),(60000,"meets"),(299,"meets"),(300,"below")): self.assertEqual(lane,judge(salary_max=top).lane,top)
        ago = lambda days,seconds=0:judge(source="simplify",posted_at=(NOW-timedelta(days=days,seconds=seconds)).isoformat())
        self.assertEqual([True,False],[ago(45).passed,ago(45,1).passed]); self.assertEqual([True,False],[ago(60).eligible,ago(61).eligible])
    def test_titles(self):
        self.dropped("not in a target family",title="Chef"); self.dropped("title excluded",title="Seed Packer Manager")
        self.assertTrue(judge(title="Shop Staff").passed); self.dropped("excluded",title="Staff Gardener")
        self.assertTrue(judge(title="Night Plant Care").passed); self.dropped("night",title="Night Gardener")
    def test_senior_titles(self):
        self.assertIn("stretch: senior title (asks for 2+ years)",judge(title="Senior Seed Packer",description="Requires 2 years of experience.").reasons)
        self.assertTrue(self.dropped("senior",title="Senior Seed Packer",description="Requires 3 years of experience.").eligible)
        self.assertTrue(self.dropped("senior",title="Senior Seed Packer").read_posting)
        self.assertFalse(judge(changed("titles.senior_max_years",0),title="Senior Seed Packer",description="Requires 1 year of experience.").passed)
    def test_years_license_place_and_age(self):
        self.assertIn("stretch: asks for 3+ years",judge(description="Requires 3+ years of experience.").reasons)
        self.assertTrue(self.dropped("asks for 4+",description="Requires 4+ years of experience.").eligible); self.assertFalse(self.dropped("asks for 7+",description="Requires 7 years of experience.").eligible)
        self.dropped("requires a license: active pesticide license",description="An active pesticide license is required."); self.assertTrue(judge(description="An active pesticide license is preferred.").passed)
        self.assertTrue(self.dropped("location",location="Demo Ridge, OH").eligible); self.assertFalse(self.dropped("location",location="Farsample, OH",description="$95,000 per year").eligible)
        old = dict(posted_at="2026-11-15",source="simplify"); self.assertTrue(self.dropped("over 45 days",**old).eligible); self.assertTrue(judge(posted_at="2026-11-15").passed)
    def test_adjacent_titles(self):
        on = changed("titles.adjacent",True); given = dict(title="Fence Planner",description="Paint the fence.")
        self.assertEqual("adjacent",judge(on,.2,**given).family)
        for s,close in ((on,.05),(on,None),(S,.2)): self.assertFalse(judge(s,close,**given).passed)
        self.assertFalse(judge(on,.2,**{**given,"title":"Kitchen Planner"}).passed); self.assertTrue(judge(on,.2,title="Fence Planner").read_posting)
    def test_the_employer_to_watch_for_is_a_setting(self):
        """RULE-5."""
        for level,given in (("red",dict(title="Petalworks Plant Care")),("red",dict(description="Petalworks Trellis badge is required.")),("yellow",dict(description="Our garden uses Rootmap.")),("yellow",dict(company="Bloomdemo Inc")),
            ("yellow",dict(description="Work in an orchard.")),("clear",dict(company="cleared example",description="A garden.")),("none",dict(title="Plant Care, Petalworks Paints")),("none",{})): self.assertEqual(level,judge(**given).conflict,given)
        for between,level in ((110,"red"),(111,"none")):   # "required" ends 120 characters after the badge, then 121
            for text in ("Petalworks badge "+"x"*between+" required","required "+"x"*between+" Petalworks badge"): self.assertEqual(level,judge(description=text).conflict,text)
        for between,passed in ((70,False),(71,True)): self.assertEqual(passed,judge(description="active pesticide license "+"x"*between+" required").passed)
        self.dropped("Petalworks risk RED",title="Petalworks Plant Care"); self.assertTrue(judge(changed("conflict.show_red",True),title="Petalworks Plant Care").passed)
        self.assertEqual("none",judge(changed("conflict.name",""),title="Petalworks Plant Care").conflict)
        self.assertEqual("red",judge(changed("conflict.name","Otherbrand"),title="Otherbrand Plant Care").conflict)
        self.assertTrue(judge(changed("licenses",[]),description="An active pesticide license is required.").passed)

class OnlyRules(unittest.TestCase):
    """RULE-6."""
    def test_nothing_but_the_standard_library_for_text(self):
        for name in ("posting.py","gate.py"):
            tree = ast.walk(ast.parse((HERE/name).read_text(encoding="utf-8")))
            used = {a.name for n in tree if isinstance(n,(ast.Import,ast.ImportFrom)) for a in (n.names if isinstance(n,ast.Import) else [ast.alias(n.module)])}
            self.assertLessEqual(used,{"copy","functools","hashlib","itertools","json","math","re","dataclasses","datetime","pathlib","posting"})
    def test_the_same_question_has_the_same_answer(self):
        s,j = copy.deepcopy(S),job(location="Remote; Exampleton, OH",description="Requires 3 years of experience.",posted_at="2026-12-01",source="simplify"); before = copy.deepcopy(j)
        first = gate.gate(j,s,posting.where(j,s),NOW); self.assertEqual(first,gate.gate(j,s,posting.where(j,s),NOW)); self.assertEqual((S,before),(s,j))
        self.assertIn("posted over 45 days ago",gate.gate(j,s,posting.where(j,s),datetime(2027,1,20,tzinfo=timezone.utc)).reasons,"The time is given, not read from the clock")

class Hostile(unittest.TestCase):
    """A posting is written by strangers. None may hold the rules up."""
    PIECES = """a|A |us |( |((a |) |- |--|, |. |; |/|$|$1 |$1,000 |$1 - |$1 to $2 |1 |1|1-2 |5 years |5+ years, or |5 years (|5 years experience |1 year\n|A, |OH, |OH, TX, DE,\n|Ohio, Texas,\n|Ohio, |and |or\n|remote |Remote-TX; |
        |hybrid |in |Exampleton; |Mt. |co |llc |co llc |l l c |inc corp |united states |usa |in the us |nationwide |the |active |active a b c |active pesticide license |required |Petalworks |Petalworks a b c |trained in Petalworks |seedlings |for more than |preferred |plus |University of Ohio |greater a |experience |&|’|• |* |**|not |i.e.|states: OH, TX, |: OH|/OH""".split("|")
    def read(self,**given):
        gate.read_years.cache_clear(); start = time.perf_counter()
        j = job(**{"source":"simplify","title":"Gardener","location":"Remote",**given}); posting.job_key(j,S); posting.place_keys(j.location); gate.gate(j,S,posting.where(j,S),NOW,lambda text:.5)
        self.assertLess(time.perf_counter()-start,5,{k:v[:60] for k,v in given.items()})   # each takes well under half a second. The rest is for a busy computer
    def test_long_repeats(self):
        for piece in self.PIECES:
            for start in ("","Remote ","5 years ","$1 "):
                text = lambda most:(start+piece*most)[:most-1]+"x"
                self.read(title=text(posting.TITLE),company=text(posting.TITLE),location=text(posting.LOCATION),description=text(posting.DESCRIPTION))
    def test_the_reported_ones(self):
        self.read(title="Remote"+" us"*90+" x"); self.read(title="Gardener"+" "*100000+"x"); self.read(description="5"+" "*100000+"x $"+" "*100000+"x"); self.read(location="Remote"+" "*100000+"x")
        start = time.perf_counter(); posting.title_key("Remote"+" us"*5000+" x"); gate.parse_salary("$1"+" "*100000+"x"); gate.years_required("1"+" "*100000+"x"); posting.company_key("a"+" co"*50000+" x"); self.assertLess(time.perf_counter()-start,5)
    def test_only_so_many_mentions_are_read(self): self.assertEqual([199,200],[len(gate.years_asks("5 years of experience\n"*n)) for n in (199,1000)])
    def test_ordinary_text_is_left_alone(self):
        text = "Pay: $52,000 - $58,000.\n\n  - 2 years of pruning\n      - Ohio, Texas"; self.assertEqual(text,posting.tidy(text,posting.DESCRIPTION)); self.assertEqual("a\n  - b  c",posting.tidy("a \n"+" "*20+"- b"+" "*20+"c",99))
        for case in CASES["cases"]:
            j = case["job"]; self.assertEqual((j["title"],j["location"],j["description"]),(posting.tidy(j["title"],posting.TITLE),posting.tidy(j["location"],posting.LOCATION),posting.tidy(j["description"],posting.DESCRIPTION)))

class Cut(unittest.TestCase):
    """Text too long to be read whole never drops a posting, or makes two of them one, without saying so."""
    def test_long_places_are_read_whole(self):
        offices = "; ".join(f"Sampletown {n}, Suite {n}, Delaware" for n in range(150)); self.assertGreater(len(offices),5000)
        self.assertEqual(("remote","listed"),(lambda w:(w.bucket,w.home))(posting.where(job(location=offices+"; Remote - Ohio"),S)))
        names = [n for n in posting.STATES.values() if n not in ("Ohio","Texas")][:33]; keys = {posting.job_key(job(location=", ".join(["Remote",*names,last])),S) for last in ("Ohio","Texas")}
        self.assertEqual({"acme|plant care helper|remote oh","acme|plant care helper|remote tx"},keys)
    def test_a_long_posting_is_read_whole(self):
        text = "Water the pots. "*3000; self.assertGreater(len(text),40000)
        self.assertEqual("listed",posting.where(job(location="Remote",description=text+"Work from these states: Alabama, Texas, Ohio."),S).home); self.assertFalse(judge(description=text+"Requires 7 years of experience.").passed)
    def test_past_the_limits_it_is_kept_with_a_label(self):
        long = "Water the pots. "*13000
        for given in (dict(description="Requires 7 years of experience. "+long),dict(description=long),dict(title="Chef "*300),dict(location="Austin, TX; "*2000),dict(company="Acme "*300),dict(title="Seed Packer Manager "+"a "*600),
            dict(description="7 years of experience required. "*300),dict(description="Requires "+"a "*3000+" 7 years of experience")):
            g = judge(**given); self.assertEqual((True,True,gate.CUT),(g.passed,g.eligible,g.reasons[0]),str(given)[:80])
        self.assertIn("asks for 7+ years",judge(description="Requires 7 years of experience. "+long).reasons); self.assertNotIn(gate.CUT,judge(description=long[:190000]).reasons)
    def test_the_cut_falls_after_a_whole_sentence(self):
        j = job(location="Remote",description="Water the pots. "*12499+"Work from these states: Alabama, Texas, Ohio."); self.assertEqual(("description",),j.cut); self.assertTrue(j.description.endswith("pots."))
        self.assertEqual("unstated",posting.where(j,S).home); self.assertEqual(("description",),dataclasses.replace(j).cut)
    def test_a_cut_place_or_title_is_never_the_same_job(self):
        for name,text in dict(location="Remote "+"us "*7000,title="Gardener "*200,company="Acme "*300).items():
            a,b = (posting.job_key(job(external_id=n,**{name:text}),S) for n in ("1","2")); self.assertNotEqual(a,b,name)

if __name__=="__main__": unittest.main()
