"""JOB-09: a kept posting is rated as in the older app. Every name and figure here is made up."""
import json, socket, time, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import gate, posting, rating

HERE = Path(__file__).parent
CASES = json.loads((HERE/"rating-cases.json").read_text(encoding="utf-8"))
NOW = datetime(2026,12,30,12,tzinfo=timezone.utc)
STOCK = rating.stock(c["description"] for c in CASES["cases"])
GIVEN = CASES["settings"]
LESSONS = [(x["title"],x["detail"]) for x in GIVEN["lessons"]]

def own():
    """The settings the recorded answers were made with."""
    s = posting.example()
    s["pay"] = dict(GIVEN["pay"]); s["years"] = dict(stretch=GIVEN["years"]["stretch"],max=GIVEN["years"]["max"]); s["titles"]["senior_max_years"] = GIVEN["years"]["senior_max"]
    s["rating"] = {k:v for k,v in json.loads(json.dumps(GIVEN)).items() if k not in ("pay","years","lessons")}
    s["rating"]["resumes"] = {kind:rating.counts(text) for kind,text in GIVEN["resumes"].items()}      # as Atlas keeps them
    return s
S = own()

def inputs(case):
    """The posting, and what the older app's filters read from it."""
    j = posting.Job("greenhouse",case["id"],"Acme",case["title"],"https://example.invalid/1",description=case["description"],salary_min=case.get("salary_min"),salary_max=case.get("salary_max"))
    if "employment_type" in case: j.employment_type = case["employment_type"]
    read = case["read"]
    g = gate.Gate(read["passes_the_filters"],[],read["years_from_filters"],read["family"],low=j.salary_min,high=read["pay_top"],lane=read["pay_lane"],eligible=True,senior="senior" in case["title"].lower())
    return j,g,posting.Where("remote","remote",case["location_weight"],"")
def rated(case,settings=S,stock=STOCK,lessons=LESSONS):
    j,g,place = inputs(case)
    return rating.rate(j,g,place,settings,NOW,stock,lessons)
def answer(out): return {k:json.loads(v) if isinstance(v,str) and k!="rule_verdict" else v for k,v in out.items()}
def case(id): return next(c for c in CASES["cases"] if c["id"]==id)

class SameAnswers(unittest.TestCase):
    """RATE-1, against the answers of the older app's own code."""
    def test_every_case(self):
        self.assertGreaterEqual(len(CASES["cases"]),47)
        growth = own(); growth["rating"]["lens"] = "growth"
        for c in CASES["cases"]:
            with self.subTest(c["id"]):
                then,read,got = c["answer"],c["read"],answer(rated(c))
                self.assertEqual([then[k] for k in ("parts","verdict","why","why_not","gaps","rank")],[got["rule_"+k] for k in ("components","verdict","why","why_not","gaps")]+[got["rank"]])
                self.assertEqual(then["rank_growth_lens"],rated(c,growth)["rank"])
                self.assertEqual([read["keyword_score"],read["keyword_hits"],read["keyword_missing"]],[got["kw_score"],got["kw_hits"],got["kw_missing"]])
                self.assertEqual(read["largest_years_asked"],rating.read_asks(c["description"],set())[0])
    def test_how_close_a_posting_reads(self):
        resumes = S["rating"]["resumes"]
        for c in CASES["cases"]:
            own_one = resumes.get(c["read"]["family"]) or resumes[GIVEN["fallback_family"]]
            against = list(resumes.values()) if c["read"]["family"]=="adjacent" else [own_one]
            got = max(rating.closeness(rating.weighed(rating.counts(c["description"]),STOCK),rating.weighed(r,STOCK)) for r in against)
            if c["description"].strip(): self.assertAlmostEqual(c["read"]["resume_closeness"],got,5,c["id"])
    def test_the_cases_reach_every_outcome(self):
        answers = [c["answer"] for c in CASES["cases"]]
        self.assertEqual({"apply","maybe","skip"},{a["verdict"] for a in answers}); self.assertEqual({"strong","good","look","skip"},{a["tier"] for a in answers})

class OnlySettings(unittest.TestCase):
    """RATE-2."""
    def test_without_the_part_or_with_one_that_does_not_fit_the_filters_still_work(self):
        s = own(); del s["rating"]
        self.assertIs(s,posting.settings(s)); self.assertIsNone(rated(case("apply"),s)); self.assertIn("no rating part",rating.problem(s))
        for part in ([],{},{"lens":"steady"},dict(S["rating"],resumes={"shop":"Served visitors at the till."})):
            s = dict(own(),rating=part)
            with self.subTest(part): self.assertIs(s,posting.settings(s)); self.assertIn("no longer fits",rating.problem(s))
        self.assertIsNone(rating.problem(S)); self.assertIsNone(rating.problem(posting.example()))
        self.assertEqual(S["rating"],posting.example()["rating"])
    def test_the_part_is_checked(self):
        def with_(path,value):
            s = own(); at = s["rating"]
            *up,last = path.split(".")
            for name in up: at = at[name]
            if value is None: del at[last]
            else: at[last] = value
            return s["rating"]
        for path,value in (("resumes",{}),("resumes",None),("families.plants.why",None),("families.adjacent",None),("certificates",""),("missing_degree.pattern",""),("front_line_titles.pattern",""),("unwanted_duties.pattern",""),
            ("skills",[]),("growth_words",[])):
            with self.subTest(path,value=value): rating.check(with_(path,value))
        for path,value,said in (("skills",None,"rating lacks skills"),("resumes",[],"group of word counts"),("resumes.shop","Built the display.","never the text"),("resumes.shop",{"till and display":1},"never the text"),("resumes.shop",{"till":0},"never the text"),
            ("resumes.shop",{"person@example.com":1},"never the text"),("lens","quick","names no set"),("families.other",None,"lacks other"),("families.plants.skill",101,"above 100"),("families.plants.why","","families.plants.why"),
            ("lenses.steady",{k:0 for k in S["rating"]["lenses"]["steady"]},"only zero"),("certificates","(","a letter or number"),("certificates","(CGK","cannot be read"),("certificates","x*","matches any title"),
            ("growth_words",["soil("],"cannot be read"),("experience_years",-1,"zero or more"),("surprise",1,"unknown surprise")):
            with self.subTest(path,value=value), self.assertRaisesRegex(ValueError,said): rating.check(with_(path,value))

class Resumes(unittest.TestCase):
    """RATE-6."""
    def test_only_words_and_how_often(self):
        text = "Pat Sample-Case, pat@example.com, https://example.invalid/pat www.example.org/x patsample.dev/cv\nGrew seedlings. Grew ferns for Exampleton."
        self.assertEqual(dict(grew=2,seedlings=1,ferns=1,sample=1),rating.counts(text+" sample",("Pat","case","Exampleton")))
        self.assertEqual(dict(grew=2,seedlings=1,ferns=1),rating.counts(text,("Pat","Sample","Exampleton")))
    def test_without_them_nothing_is_compared_or_named_missing(self):
        s = own(); del s["rating"]["resumes"]
        for c in CASES["cases"]:
            out = rated(c,s)
            with self.subTest(c["id"]):
                self.assertEqual((None,None),(out["kw_score"],out["kw_missing"])); self.assertFalse([g for g in json.loads(out["rule_gaps"]) if "years of" in g])
        start = S["rating"]["families"]["plants"]["skill"]+4*2
        for given,stock in ((s,STOCK),(S,None)): self.assertEqual(start,json.loads(rated(case("no-years"),given,stock,())["rule_components"])["skill_fit"])
    def test_a_skill_of_several_words_needs_each(self):
        s = own(); s["rating"].update(common_skills=["window display","seed trays"],skills=["compost"],resumes={"plants":dict(window=1,trays=1,seed=1)})
        self.assertEqual(["window display"],json.loads(rated(dict(case("no-years"),description="Window display and seed trays."),s)["kw_missing"]))

class Lessons(unittest.TestCase):
    def test_a_lesson_counts_only_when_given(self):
        c = case("lesson")
        self.assertEqual("skip",rated(c)["rule_verdict"]); self.assertNotIn("passed on",rated(c,lessons=())["rule_why_not"])
    def test_from_the_stored_answers(self):
        row = lambda **more:dict(dict(title="Orchid Helper",detail="orchid grafting",reasons='["experience","pay"]',active=1),**more)
        self.assertEqual([("Orchid Helper","orchid grafting")],rating.lessons([row(),row(active=0),row(detail=None),row(reasons='["pay"]'),row(reasons="not JSON"),row(reasons=None)]))

class Decision(unittest.TestCase):
    def test_a_posting_dropped_for_good_is_not_rated(self):
        j,g,place = inputs(case("apply")); g.passed = g.eligible = False
        self.assertIsNone(rating.rate(j,g,place,S,NOW,STOCK))
    def test_with_the_filters_of_atlas(self):
        s = own(); c = case("apply"); j,_,_ = inputs(c); j.location = "Remote - US"
        place = posting.where(j,s); g = gate.gate(j,s,place,NOW)
        self.assertTrue(g.passed); out = rating.rate(j,g,place,s,NOW,STOCK)
        self.assertEqual(("apply",c["answer"]["parts"]),(out["rule_verdict"],json.loads(out["rule_components"])))
    def test_a_posting_held_already(self):
        c = case("contract-field"); j,g,place = inputs(c)
        row = dict(passed=1,eligible=1,senior=0,yoe=g.years,family=g.family,salary_lane=g.lane,sal_min=g.low,sal_max=g.high,loc_weight=place.weight,employment_type="Contract")
        self.assertEqual(rated(c),rating.stored(dict(title=j.title,description=j.description),row,S,NOW,STOCK,LESSONS))
    def test_only_what_is_given_decides(self):
        """RATE-5."""
        def no(*a,**k): raise AssertionError("asked for more than it was given")
        with patch("builtins.open",no),patch.object(socket,"socket",no):
            for c in CASES["cases"]: rated(c)
        j,g,place = inputs(case("apply"))
        self.assertEqual(rating.rate(j,g,place,S,NOW,STOCK),rating.rate(j,g,place,S,datetime(2001,1,1,tzinfo=timezone.utc),STOCK))
    def test_hostile_and_very_long_text_cannot_hold_it_up(self):
        """RATE-5."""
        texts = ["5 years of "+"a "*100000,"5 years "+"a"*200000,"5 years of x experience in y, or z "*6000,"one+ years "*20000,"5 years in "+"a-"*100000,"travel "*40000,"travel"+" "*200000+"9%",
            "1 to "*50000,"5"+" "*200000+"years","9999 "*50000,"required CGK "*20000,"5 years of experience in "+" or ".join(["a, b"]*20000)]
        lessons = [("Orchid Helper",f"orchid grafting {n}") for n in range(500)]
        for n,text in enumerate(texts):
            with self.subTest(n):
                start = time.monotonic()
                rated(dict(case("apply"),description=text,title="Plant Care "+"x "*100000),lessons=lessons)
                self.assertLess(time.monotonic()-start,5)

if __name__=="__main__": unittest.main()
