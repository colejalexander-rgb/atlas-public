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
    return rating.rate(j,g,place,settings,NOW,stock,lessons,older=True)      # compared with the older app's own answers
def judge(description="",title="Plant Care Assistant",settings=S,years=None,family="plants",lane="unknown",high=None,weight=0.9,lessons=(),stock=STOCK,employment_type=None):
    """One made-up posting, rated. The lists come back as lists, and the parts as a group."""
    j = posting.Job("greenhouse","1","Acme",title,"https://example.invalid/1",description=description); j.employment_type = employment_type
    g = gate.Gate(True,[],years,family,high=high,lane=lane,eligible=True)
    return answer(rating.rate(j,g,posting.Where("remote","remote",weight,""),settings,NOW,stock,lessons,older=True))
def changed(**more):
    s = own(); s["rating"].update(more); return s
def answer(out): return {k:json.loads(v) if isinstance(v,str) and k!="rule_verdict" else v for k,v in out.items()}
def case(id): return next(c for c in CASES["cases"] if c["id"]==id)
def unrounded(was,now):
    """The older app's parts beside the new ones, whose skill part is not rounded and is squeezed above 85 (JOB-30 SCORE-7)."""
    a,b = was["skill_fit"],now["skill_fit"]
    return {**now,"skill_fit":a} if abs(a-b)<=.51 or a>rating.SQUEEZE_FROM and rating.SQUEEZE_FROM<b<rating.SKILL_CAP else now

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
    def test_the_chance_of_being_hired(self):
        """JOB-30. The same parts, and only two of them make the rank. Its lines add up to it."""
        for c in CASES["cases"]:
            with self.subTest(c["id"]):
                told,(j,g,place) = {},inputs(c); got = rating.rate(j,g,place,S,NOW,STOCK,LESSONS,told); was = rated(c)
                parts = json.loads(got["rule_components"]); self.assertEqual(rating.SCALE,parts.pop("scale"))
                if not any(w in c["title"].lower() for w in ("greeter","trolley","front gate")): self.assertEqual(json.loads(was["rule_components"]),unrounded(json.loads(was["rule_components"]),parts))
                self.assertEqual(got["rank"],told["total"]); self.assertEqual(got["rank"],round(sum(x["points"] for x in told["parts"]+told["cuts"]),2))
                self.assertEqual([rating.PARTS[k] for k in rating.HIRE],[x["name"] for x in told["parts"]]); self.assertEqual(4,len(told["facts"])); self.assertTrue(all(x["why"] for x in told["parts"]+told["facts"]))
    def test_pay_hours_place_and_title_do_not_count(self):
        """JOB-30 SCORE-1 and 2."""
        def hire(title="Plant Care Assistant",text="Water the seedlings.",lane="meets",weight=1,high=90000):
            j = posting.Job("greenhouse","1","Acme",title,"https://example.invalid/1",description=text)
            out = rating.rate(j,gate.Gate(True,[],None,"plants",high=high,lane=lane,eligible=True),posting.Where("remote","remote",weight,""),S,NOW)
            return out["rank"],out["rule_verdict"]
        base = hire()
        for other in (hire(lane="below",high=1),hire(lane="compromise"),hire(weight=0),hire(text="Water the seedlings. Overtime and on-call."),hire(title="Front Gate Greeter")): self.assertEqual(base,other)
    def test_a_closer_resume_always_scores_higher(self):
        """JOB-30 SCORE-7. The older app's sum keeps its cap."""
        values = [rating.squeeze(v) for v in range(0,600)]
        self.assertEqual(values,sorted(set(values))); self.assertLess(values[-1],rating.SKILL_CAP); self.assertEqual(85,values[85])
        j,g,place = inputs(case("apply")); found = []
        for close in (.2,.21,.5,.7,1):
            with patch.object(rating,"closeness",return_value=close): new,old = (rating.rate(j,g,place,S,NOW,STOCK,older=older) for older in (False,True))
            found.append((new["rank"],json.loads(old["rule_components"])["skill_fit"]))
        ranks = [r for r,_ in found]; self.assertEqual(ranks,sorted(set(ranks))); self.assertEqual([95,95,95],[f for _,f in found[2:]])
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
        for path,value,said in (("skills",None,"rating lacks skills"),("resumes",[],"group of word counts"),("resumes.shop","Built the display.","never the text"),("resumes.shop",{"till and display":1},"never the text"),("resumes.shop",{"till":-1},"never the text"),
            ("resumes.shop",{"person@example.com":1},"never the text"),("lens","quick","names no set"),("families.other",None,"lacks other"),("families.plants.skill",101,"above 100"),("families.plants.why","","families.plants.why"),
            ("lenses.steady",{k:0 for k in S["rating"]["lenses"]["steady"]},"only zero"),("certificates","(","a letter or number"),("certificates","(CGK","cannot be read"),("certificates","x*","matches any title"),
            ("growth_words",["soil("],"cannot be read"),("experience_years",-1,"zero or more"),("surprise",1,"unknown surprise"),
            ("fallback_family","attic","names no kind"),("resumes",{"attic":{"till":1}},"for no kind"),("resumes.shop",{"beekeeping bees":0},"no longer listed"),("tiers.good",90,"above tiers.strong"),("verdict.skip_gaps",0,"skip every posting")):
            with self.subTest(path,value=value), self.assertRaisesRegex(ValueError,said): rating.check(with_(path,value))

    def test_a_tier_may_have_a_fraction(self):
        """RATE-10."""
        s = changed(tiers=dict(strong=66.5,good=58)); rating.check(s["rating"])
        for tiers in (dict(strong="66",good=58),dict(strong=True,good=0),dict(strong=66),dict(strong=58,good=58.5)):
            with self.subTest(tiers), self.assertRaisesRegex(ValueError,"rating.tiers"): rating.check(changed(tiers=tiers)["rating"])

class Rarity(unittest.TestCase):
    """RATE-8 and RATE-9."""
    TEXTS = [c["description"] for c in CASES["cases"]]
    def test_the_same_answers_as_with_the_postings_themselves(self):
        s = changed(rarity=json.loads(json.dumps(rating.rarity(self.TEXTS)))); rating.check(s["rating"])
        for c in CASES["cases"]: self.assertEqual(rated(c),rated(c,s,rating.kept_stock(s)),c["id"])
        self.assertIsNone(rating.kept_stock(S))
    def test_words_common_in_the_trade_are_rare_among_all_postings(self):
        """What version 2 got wrong: over the kept postings alone every posting reads less close to a resume."""
        trade = ["Seedlings and compost, watering daily.","Seedlings and pruning, compost daily.","Compost, seedlings and ferns daily."]
        others = [f"Desk number{chr(97+n)} telephones daily." for n in range(20)]
        s = changed(resumes={"plants":{"seedlings":1,"compost":1,"roses":1}})
        fit = lambda texts:judge(trade[0],settings=s,stock=rating.kept_stock(changed(rarity=rating.rarity(texts))))["rule_components"]["skill_fit"]
        self.assertLess(fit(trade),fit(trade+others))
    def test_only_the_words_in_the_most_postings(self):
        texts = ["ferns moss","ferns moss roses","ferns roses","ferns moss tulips","ferns moss tulips roses roses","ferns"]
        with patch.object(rating,"MOST_WORDS",2): made = rating.rarity(texts); s = changed(rarity=made); rating.check(s["rating"])
        self.assertEqual(dict(postings=6,other=3,words=dict(ferns=6,moss=4)),made)      # roses stand in 3 and tulips in 2: (9+4)/5
        count,held = rating.kept_stock(s); self.assertEqual([6,4,3,3],[count,held["moss"],held["tulips"],held["never seen"]])
        self.assertEqual(dict(postings=1,other=0,words=dict(ferns=1)),rating.rarity(["ferns"]))
    def test_the_counts_are_checked(self):
        good = dict(postings=6,other=3,words=dict(ferns=6,moss=4)); rating.check(changed(rarity=good)["rating"])
        for bad in (None,[],{},dict(good,more=1),dict(good,postings=0),dict(good,postings=True),dict(good,postings="6"),dict(good,other=7),dict(good,other=-1),dict(good,other=1.5),dict(good,words=[]),dict(good,words={}),
            dict(good,words=dict(ferns=7)),dict(good,words=dict(ferns=0)),dict(good,words=dict(ferns=1.0)),dict(good,words={"Two words":1})):
            with self.subTest(bad), self.assertRaisesRegex(ValueError,"rating.rarity"): rating.check(changed(rarity=bad)["rating"])
        many = ["qq"+"".join(chr(97+n//26**i%26) for i in range(4)) for n in range(20_001)]; made = rating.rarity([" ".join(many)])
        self.assertEqual((20_000,1),(len(made["words"]),made["other"])); rating.check(changed(rarity=made)["rating"])
        with self.assertRaisesRegex(ValueError,"1 to 20000 words"): rating.check(changed(rarity=dict(made,words=dict.fromkeys(many,1)))["rating"])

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
    def test_no_address_and_no_named_word_gets_through(self):
        """However it is written."""
        texts = ("robinsample.com.","(robinsample.com/cv)","[site](robinsample.dev)","LinkedIn:linkedin.com/in/robinsample","robinsample.ai","robinsample.co.uk","robinsample.us/cv","robinsample.app","robinsample.com:80/robin",
            "robin [at] sample.invalid","robin (at) sample.invalid","www.robinsample.org","ftp://robinsample/cv")
        for text in texts:
            with self.subTest(text): self.assertEqual(dict(grew=1),rating.counts("Grew "+text))
        named = ("Robin","Sample","Smith-Jones")
        self.assertEqual(dict(grew=1),rating.counts("Grew Robin Sample robinsample samplerobin Smith Jones Smith‑Jones smithjones robin/sample",named))
    def test_as_close_as_with_the_whole_resume(self):
        """RATE-11 and RATE-12. One number stands in for the words left out."""
        text = "Robin Sample of Sampleville. Grew seedlings, ferns and compost daily."
        posts = ["Seedlings and compost daily.","Ferns and pruning.","Desk telephones.","Sampleville bakery daily."]
        whole,kept = dict(rating.Counter(rating.words(text))),rating.counts(text,("Robin","Sample","Sampleville")); stock = rating.stock(posts*3+["Robin sings."])
        share = rating.left_out(text,kept,stock); self.assertEqual((0,0),(rating.left_out(text,whole,stock),rating.left_out("",{},stock))); self.assertTrue(.3<share<1)
        self.assertEqual(share,round(share,3),"More decimals could tell which word was left out"); self.assertNotEqual(share,round(share,2))
        self.assertEqual((.999,0),(rating.left_out("Robin sings daily.",dict(daily=1),(9,rating.Counter(daily=9))),rating.left_out("Ferns.",dict(ferns=1,moss=1),stock)))
        def fit(post,resumes,family="plants",**more):
            s = changed(resumes=resumes,**more); rating.check(s["rating"]); return judge(post,settings=s,stock=stock,family=family)["rule_components"]["skill_fit"]
        with patch.object(rating,"SKILL_CAP",10**6):
            for post in posts[:3]: self.assertEqual(fit(post,dict(plants=whole)),fit(post,dict(plants=kept),left_out=dict(plants=share)),post)
            for post in posts[:2]: self.assertLess(fit(post,dict(plants=whole)),fit(post,dict(plants=kept)),post)
            # Each resume has its own share, also where the closest of all counts and where another kind falls back on one.
            both,one,seen = dict(plants=kept,shop=kept),dict(left_out=dict(plants=share)),posts[0]
            self.assertEqual(fit(seen,both),fit(seen,both,"adjacent",**one)); self.assertEqual(fit(seen,both,**one),fit(seen,both,"adjacent",left_out=dict(plants=share,shop=share)))
            self.assertEqual(fit(seen,both),fit(seen,both,"shop",**one)); self.assertEqual(fit(seen,both,**one),fit(seen,dict(plants=kept),"shop",fallback_family="plants",**one))
    def test_the_shares_are_checked(self):
        for good in ({},dict(plants=0),dict(plants=.243)): rating.check(changed(left_out=good)["rating"])
        for bad in (None,[],.2,dict(plants=1),dict(plants=-.1),dict(plants=True),dict(plants="0.2"),dict(plants=float("nan")),dict(plants=["Robin"]),dict(attic=.2)):
            with self.subTest(bad), self.assertRaisesRegex(ValueError,"rating.left_out"): rating.check(changed(left_out=bad)["rating"])
    def test_a_listed_skill_that_the_words_would_not_show(self):
        listed = ["QA","HTML","5S","seed","compost","window display","beekeeping"]
        held = rating.counts("QA checks. HTML/CSS pages. 5S. Care of seed/bulb and compost. A window display.",skills=listed)
        self.assertEqual({"qa":0,"html":0,"5s":0,"seed":0},{w:n for w,n in held.items() if not n})
        s = changed(skills=[],common_skills=listed,resumes={"plants":held}); rating.check(s["rating"])
        self.assertEqual(["beekeeping"],judge("We use QA, HTML, 5S, seed, compost, a window display and beekeeping.",settings=s)["kw_missing"])
        self.assertEqual(judge("Care of compost.",settings=s),judge("Care of compost.",settings=changed(skills=[],common_skills=listed,resumes={"plants":{w:n for w,n in held.items() if n}})))   # the count 0 weighs nothing
        self.assertEqual({},{w:n for w,n in rating.counts("I am QA.",("qa",),listed).items() if w=="qa"})      # a named word is not kept as a skill either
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

class Limits(unittest.TestCase):
    """What the recorded postings do not reach."""
    def test_a_lesson_alone_means_skip(self):
        out = judge("Care for compost. Some orchid grafting.",years=1,lane="meets",high=74000,lessons=LESSONS)
        self.assertEqual("skip",out["rule_verdict"]); self.assertGreaterEqual(out["rule_components"]["actionable"],S["rating"]["verdict"]["skip_below"])
    def test_the_larger_number_of_years_counts(self):
        for words_,filters,asked in (("Requires 1 year of experience.",5,5),("Requires 6 years of experience.",2,6)):
            self.assertEqual([f"asks for {asked}+ years"],judge(words_,years=filters)["rule_why_not"])
    def test_apply_needs_all_of_it(self):
        good = dict(lane="meets",high=74000)
        text = case("apply")["description"]
        self.assertEqual("apply",judge(text,**good)["rule_verdict"])
        for more in (dict(lane="below"),dict(title="Greeter"),dict(settings=changed(families={**S["rating"]["families"],"plants":dict(skill=54,growth=62)},resumes={}),stock=None,years=2,description="Nothing listed.")):
            with self.subTest(more): self.assertEqual("maybe",judge(**{**dict(description=text),**good,**more})["rule_verdict"])
        lenient = changed(verdict=dict(skip_below=40,apply_from=50,skip_gaps=2))
        self.assertEqual(["2+ years of pottery glazing"],judge(text+" Requires 2 years of pottery glazing experience.",settings=lenient,**good)["rule_gaps"])
        self.assertEqual("maybe",judge(text+" Requires 2 years of pottery glazing experience.",settings=lenient,**good)["rule_verdict"])
        self.assertEqual("apply",judge(text,settings=changed(families={**S["rating"]["families"],"plants":dict(skill=55,growth=62)},resumes={}),stock=None,years=2,**good)["rule_verdict"])
    def test_the_counts_that_are_limited(self):
        self.assertEqual((None,[]),rating.read_asks("16 years of pottery experience",set()))
        self.assertEqual(15,rating.read_asks("15 years of pottery experience",set())[0])
        asked = " ".join(f"Requires 2 years of {w} experience." for w in ("pottery","glazing","weaving","carving","dyeing","felting"))
        self.assertEqual(4,len(rating.read_asks(asked,set())[1]))
        many = [f"craft{chr(97+n)}" for n in range(14)]; s = changed(common_skills=many,skills=[])
        out = judge(" ".join(many),settings=s,stock=None)
        self.assertEqual(12,len(out["kw_missing"])); self.assertEqual(0,out["kw_score"]); self.assertEqual(S["rating"]["families"]["plants"]["skill"]-2*5,out["rule_components"]["skill_fit"])
        s = changed(skills=many)
        self.assertEqual(S["rating"]["families"]["plants"]["skill"]+4*6,judge(" ".join(many),settings=s,stock=None)["rule_components"]["skill_fit"])
    def test_every_wording(self):
        base = judge("Care for compost.")["rule_components"]["sustainability"]
        for words_,off,said in (("Open 24/7.",15,"on-call or after-hours support"),("Some after-hours support.",15,"on-call or after-hours support"),("30% travel.",25,"travel up to 30%"),("100% travel.",25,"travel up to 100%"),("Travel: 100%",25,"travel up to 100%"),("Travel up to 100%.",25,"travel up to 100%"),("Travel 25 %.",25,"travel up to 25%"),
            ("Travel 24%.",0,None),("No travel. 100% remote.",0,None),("We pay for travel and 100% of health insurance.",0,None),("Weekends as needed.",10,"overtime or weekends"),("150 hours of training.",0,None)):
            with self.subTest(words_):
                out = judge("Care for compost. "+words_); self.assertEqual(base-off,out["rule_components"]["sustainability"]); self.assertEqual([said] if said else [],out["rule_why_not"])
        for kind in ("Temporary","Temp-to-hire","Part-time","Contract"): self.assertIn("contract, temp or part-time",judge("Care.",employment_type=kind)["rule_why_not"],kind)
        self.assertEqual(2,rating.read_asks("2 years of work experience. Or 6 years of work experience in lieu of school.",set())[0])
        self.assertEqual([],rating.read_asks("2 years of seedlings experience",{"seedling"})[1])
    def test_how_far_around_an_ask_is_read(self):
        ask = "2 years of pottery experience"
        self.assertEqual(None,rating.read_asks("preferred"+"~"*40+ask,set())[0]); self.assertEqual(2,rating.read_asks("preferred"+"~"*60+ask,set())[0])
        self.assertEqual(None,rating.read_asks(ask+"~"*15+"preferred",set())[0]); self.assertEqual(2,rating.read_asks(ask+"~"*30+"preferred",set())[0])
        for text,found_ in (("Required: "+"."*60+"CGK",True),("Required: "+"."*90+"CGK",False),("CGK"+"."*25+"required",True),("CGK"+"."*40+"required",False)):
            with self.subTest(text): self.assertEqual(found_,bool(rating.certificates(S["rating"]["certificates"],text)))
    def test_the_ends_of_the_scales(self):
        s = changed(families={**S["rating"]["families"],"plants":dict(skill=50,growth=95)})
        self.assertEqual(100,judge("soil propagation planting harvest",settings=s)["rule_components"]["trajectory"])
        s = changed(lens="only",lenses={"only":dict(actionable=1,skill_fit=0,compensation=0,trajectory=0,sustainability=0,location=0)})
        worst = judge("Requires 9 years of pottery experience. CGK required.",settings=s,lane="compromise",years=9)
        self.assertEqual(0,worst["rank"])
    def test_a_kind_without_a_resume_uses_the_fallback_not_the_closest(self):
        s = changed(resumes={"shop":rating.counts("till and window display"),"grounds":rating.counts("gravel lawns hedges fences")})
        text = "Trim hedges, mow lawns and repair fences."
        stock = rating.stock([text,"till and window display","something else entirely"])
        self.assertEqual(36,judge(text,family="tools",settings=s,stock=stock)["rule_components"]["skill_fit"])
    def test_very_long_runs_of_small_gaps(self):
        gap = " "*8
        text = (f"5{gap}{gap}-{gap}8{gap}5{gap}years{gap}"*5000)[:200000]
        start = time.monotonic(); judge(text); self.assertLess(time.monotonic()-start,3)

class Decision(unittest.TestCase):
    def test_a_posting_dropped_for_good_is_not_rated(self):
        j,g,place = inputs(case("apply")); g.passed = g.eligible = False
        self.assertIsNone(rating.rate(j,g,place,S,NOW,STOCK))
    def test_with_the_filters_of_atlas(self):
        s = own(); c = case("apply"); j,_,_ = inputs(c); j.location = "Remote - US"
        place = posting.where(j,s); g = gate.gate(j,s,place,NOW)
        self.assertTrue(g.passed); out = rating.rate(j,g,place,s,NOW,STOCK)
        self.assertEqual(("apply",dict(c["answer"]["parts"],scale=rating.SCALE)),(out["rule_verdict"],unrounded(c["answer"]["parts"],json.loads(out["rule_components"]))))
    def test_a_posting_held_already(self):
        c = case("contract-field"); j,g,place = inputs(c)
        row = dict(passed=1,eligible=1,senior=0,yoe=g.years,family=g.family,salary_lane=g.lane,sal_min=g.low,sal_max=g.high,loc_weight=place.weight,employment_type="Contract")
        self.assertEqual(rated(c),rating.stored(dict(title=j.title,description=j.description),row,S,NOW,STOCK,LESSONS,older=True))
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
