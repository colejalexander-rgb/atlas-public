"""JOB-26: the drives to towns, what counts as a local job, and the hidden employers. Every record is made up."""
import json, unittest
import app, job_fetch, job_options
import test_job_search as shared
from adapters.jobsearch import local
from api_case import ApiCase
from test_job_day import TODAY, fit, id, many
from test_job_search import nearby, own

EVERY = {**own()["local"]}
class Options(ApiCase):
    begin,send,finish,about,decide = (getattr(shared.Kept,n) for n in ("begin","send","finish","about","decide"))
    def hold(self,**records): self.send(records); self.finish()
    def setUp(self): super().setUp(); self.ok("owner","job-search/settings",revision=0,settings=json.dumps(self.start()))
    def start(self): return own()
    def now(self): return self.get("owner","job-search/options")
    def saved(self): return json.loads(self.sql("SELECT data FROM job_settings")[0][0])
    def save(self,part,value): return self.ok("owner",f"job-search/options/{part}",revision=self.now()["revision"],value=json.dumps(value))
    def no(self,words,part,value): was = self.saved(); self.assertIn(words,self.refused(422,"owner",f"job-search/options/{part}",revision=self.now()["revision"],value=json.dumps(value))); self.assertEqual(was,self.saved())
    def towns(self,far=True,**more): return dict(towns={**self.now()["towns"],**more},unlisted_is_far=far)
    def local(self,**more): return {**self.now()["local"],**more}
    def employers(self): return [(e["name"],e["jobs"]) for e in self.get("owner","job-search/hidden")["employers"]]
    def hide(self,name,yes=True): return self.ok("owner","job-search/hidden",employer=name,hide=yes)["changed"]
    def test_towns(self):
        """OPT-1 and 4. Saving what is shown changes nothing. Only the drives change."""
        d = self.now(); self.assertEqual((1,None,own()["commute"]["towns"],True,40),(d["revision"],d["problem"],d["towns"],d["unlisted_is_far"],d["furthest"]))
        self.save("towns",self.towns()); self.assertEqual(json.dumps(own()),json.dumps(self.saved()))
        want = own(); want["commute"]["towns"] = {"Exampleton":22,"New Sample":999,"Farsample":0}; want["commute"]["unlisted_is_far"] = False
        self.save("towns",dict(towns={"Exampleton":22,"  New   Sample ":999,"Farsample":0},unlisted_is_far=False)); self.assertEqual(json.dumps(want),json.dumps(self.saved()))
        for words,towns in (("One town has to stay",{}),("is there twice",{"Exampleton":1,"exampleton":2}),("no letter or number",{"--":3}),("less than or equal to 9999",{"Exampleton":10000}),("valid integer",{"Exampleton":2.5}),("greater than or equal to 0",{"Exampleton":-1})): self.no(words,"towns",dict(towns=towns,unlisted_is_far=True))
    def test_missing_towns(self):
        """OPT-2, by hand. Two jobs in Newtown, one in Oldtown. Not a listed town, a county, another state, a closed job or a repeat."""
        places = ["Newtown, OH","Newtown, Ohio","Oldtown, OH","Exampleton, OH","Sample County, OH","Newtown, TX","Elsewhere, OH","Newtown, OH",""]
        jobs = [dict(j,location=p,dedupe_key=f"k{n}") for n,(j,p) in enumerate(zip(many(*range(1,10),salary_min=None),places))]; jobs[6]["active"] = 0; jobs[7]["duplicate_of"] = id(1)
        self.hold(postings=jobs); self.assertEqual([dict(town="Newtown",jobs=2),dict(town="Oldtown",jobs=1)],self.now()["missing"])
        self.save("towns",self.towns(Newtown=9)); self.assertEqual(["Oldtown"],[m["town"] for m in self.now()["missing"]])
    def test_local(self):
        """OPT-3, 4 and 8."""
        d = self.now(); self.assertEqual(dict(hourly_floor=15,hourly_good=17.5,commute_max=30,part_time=True,kinds=dict(stall=dict(titles=["market stall","flower stall"],on=True),gate=dict(titles=["ticket booth","turnstile"],on=True),ferry=dict(titles=["ferry steward"],on=False)),leave_out=[],companies=["Sample Bargains"]),d["local"]); self.assertEqual(2,d["patterns"])
        self.save("local",self.local()); self.assertEqual(json.dumps(own()),json.dumps(self.saved()))
        want = own(); want["local"].update(hourly_floor=16.25,commute_max=25,part_time=False,kinds=dict(stall=["market stall"],lamp=["lamp helper"]),off=["stall"],exclude=[*EVERY["exclude"],r"\bnight\b"],exclude_companies=["Sample Bargains","Demo Shop"])
        self.save("local",self.local(hourly_floor=16.25,commute_max=25,part_time=False,kinds={"stall":dict(titles=["market stall"],on=False)," lamp ":dict(titles=["lamp helper","Lamp  helper"],on=True)},leave_out=["night"],companies=["Sample Bargains","Demo Shop"]))
        got = self.saved(); self.assertEqual("lamp helper",got["local"]["kinds"]["lamp"][0].lower()); got["local"]["kinds"]["lamp"] = ["lamp helper"]; self.assertEqual(want,got); self.assertEqual((["night"],2),(self.now()["local"]["leave_out"],self.now()["patterns"]))
        one = dict(titles=["x stall"],on=True)
        for words,change in (("above the good one",dict(hourly_floor=20)),("needs one kind",dict(kinds={})),("needs at least one title",dict(kinds=dict(a=dict(titles=[],on=True)))),("is there twice",dict(kinds={"a":one,"A":one})),("more in it than letters",dict(leave_out=["a.*"])),("Kinds a titles",dict(kinds=dict(a=dict(titles=[""],on=True)))),("without a letter",dict(kinds=dict(a=dict(titles=["-"],on=True)))),("valid boolean",dict(part_time=1))):
            with self.subTest(words): self.no(words,"local",self.local(**change))
    def test_a_local_part_is_started(self):
        """OPT-3. Without one, and with one that no longer fits."""
        given = dict(hourly_floor=14,hourly_good=18.5,commute_max=20,part_time=True,kinds=dict(shop=dict(titles=["shop helper"],on=True)),leave_out=["night"],companies=[])
        for broken in (False,True):
            s = own(); del s["local"]
            if broken: s["local"] = dict(hourly_floor="x")
            self.sql("UPDATE job_settings SET data=?",json.dumps(s)); d = self.now(); self.assertIsNone(d["local"]); self.assertEqual(broken,bool(d["local_problem"])); self.assertEqual(0,d["patterns"])
            self.save("local",given); part = self.saved()["local"]; local.check(part); self.assertEqual((14,18.5,20,dict(shop=["shop helper"]),[],[r"\bnight\b"],local.MOST),tuple(part[k] for k in ("hourly_floor","hourly_good","commute_max","kinds","off","exclude","weights"))); self.assertEqual(given,self.now()["local"])
            s.pop("local",None); self.assertEqual(s,{k:v for k,v in self.saved().items() if k!="local"})
    def test_elsewhere_and_once(self):
        """OPT-7."""
        body = dict(revision=1,value=json.dumps(self.towns(Newtown=9)),rid="same"); self.assertEqual(self.ok("owner","job-search/options/towns",**body),self.ok("owner","job-search/options/towns",**body)); self.assertEqual(2,self.now()["revision"])
        self.assertIn("changed elsewhere",self.refused(409,"owner","job-search/options/local",revision=1,value=json.dumps(self.local()))); self.assertEqual(2,self.now()["revision"])
    def test_hidden_employers(self):
        """OPT-6, by hand. Two jobs of Sample Gardens, one of Demo Lamps."""
        self.hold(postings=[dict(j,company=n) for j,n in zip(many(1,2,3,4,salary_min=None),("Sample Gardens","Sample Gardens, Inc.","Demo Lamps","Birch Parks"))],ratings=[fit(n,90-n) for n in (1,2,3,4)])
        self.assertEqual([],self.employers()); self.assertEqual(1,self.hide("  sample   gardens ")); self.assertEqual(0,self.hide("Sample Gardens Inc")); self.assertEqual(1,self.hide("Not Held Ltd")); self.assertEqual([("Not Held Ltd",0),("sample gardens",2)],self.employers())
        shown = lambda:{int(p["id"],16) for p in self.get("owner",TODAY)["picks"]}; self.assertEqual({3,4},shown())
        self.assertEqual(1,self.hide("Sample Gardens",False)); self.assertEqual(0,self.hide("Sample Gardens",False)); self.assertEqual([("Not Held Ltd",0)],self.employers()); self.assertEqual({1,3,4},shown(),"One pick of each employer")
        self.decide(3,status="passed",reasons=["company","pay"]); self.assertIn(("Demo Lamps",0),self.employers()); self.hide("Demo Lamps",False); self.assertEqual([["pay"]],[json.loads(r) for r, in self.sql("SELECT reasons FROM job_passes WHERE active=1 AND company='Demo Lamps'")])
        self.assertIn("names no employer",self.refused(422,"owner","job-search/hidden",employer=" - ",hide=True)); self.assertEqual([("Not Held Ltd",0)],self.employers())
    def test_a_later_copy_keeps_it(self):
        """OPT-6. The older app hides Birch Parks. Shown again here, it stays shown when the same copy comes once more."""
        old = dict(id=5,job_id=None,title=None,company="Birch Parks",reasons='["company"]',detail=None,note=None,created_at="2026-12-01T10:00:00+00:00",active=1); records = dict(postings=[dict(many(1,salary_min=None)[0],company="Birch Parks")],passes=[old])
        self.hold(**records); self.assertEqual([("Birch Parks",1)],self.employers()); self.hide("Birch Parks",False); self.hold(**records); self.assertEqual([],self.employers())
    def test_jobs_found_before(self):
        """OPT-5. What Atlas found gets the new drive when it is rated again, and what the older app brought keeps its own."""
        self.hold(postings=[dict(j,location="Exampleton, OH") for j in many(1,2,salary_min=None)],ratings=[fit(n,90,commute_min=20) for n in (1,2)]); self.sql("INSERT INTO job_fetched VALUES(?,1)",id(1)); held = lambda:dict(self.sql("SELECT id,commute_min FROM job_ratings"))
        job_fetch.drive_again(); self.assertEqual({id(1):20,id(2):20},held()); self.save("towns",self.towns(Exampleton=33)); self.assertEqual({id(1):20,id(2):20},held()); job_fetch.drive_again(); self.assertEqual({id(1):33,id(2):20},held())
        self.assertEqual(("local_stretch",),self.sql("SELECT bucket FROM job_ratings WHERE id=?",id(1))[0])
    def test_too_far_now(self):
        """OPT-5. A local job says its new drive although no rule keeps it now. A town that was taken away counts as too far, while the switch says so. Neither needs a rating part."""
        s = own(); del s["rating"]; self.ok("owner","job-search/settings",revision=1,settings=json.dumps(s))
        self.hold(postings=[dict(j,location="Exampleton, OH") for j in many(1,2,salary_min=None)],ratings=[fit(1,90,commute_min=20)],locals=[nearby(2,score=70,commute_min=20,hourly_min=None,hourly_max=None)]); self.sql("INSERT INTO job_fetched SELECT id,1 FROM job_postings"); shown = lambda:({int(p["id"],16) for p in self.get("owner",TODAY)["picks"]},self.get("owner",TODAY)["left_out"].get("limit_drive"))
        self.assertEqual(({1,2},None),shown()); self.save("towns",self.towns(Exampleton=300)); job_fetch.drive_again(); self.assertEqual((set(),2),shown())
        towns = self.now()["towns"]; del towns["Exampleton"]; self.save("towns",dict(towns=towns,unlisted_is_far=True)); job_fetch.drive_again(); self.assertEqual(({2},1),shown()); self.save("towns",dict(towns=towns,unlisted_is_far=False)); job_fetch.drive_again(); self.assertEqual(({1,2},None),shown())
    def test_odd_settings_stay(self):
        """OPT-8. What the older app's files can hold is saved back as it is, beside a change."""
        s = own(); s["commute"]["towns"].update({"exampleton":21,"Never":999}); s["local"].update(hourly_floor=16.125,commute_max=700); s["local"]["kinds"]["k"*120] = [f"helper {n}" for n in range(300)]; self.ok("owner","job-search/settings",revision=1,settings=json.dumps(s))
        self.save("local",self.local()); self.save("towns",self.towns()); self.assertEqual(json.dumps(s),json.dumps(self.saved())); self.save("towns",self.towns(Newtown=9)); s["commute"]["towns"]["Newtown"] = 9; self.assertEqual(s,self.saved())
    def test_undo_from_the_posting(self):
        """OPT-7. An employer hidden from a posting and shown again under Settings: Undo on the posting hides it again, and then takes the answer back."""
        self.hold(postings=many(1,salary_min=None)); self.decide(1,status="passed",reasons=["company","pay"]); name = self.employers()[0][0]; self.hide(name,False); self.assertEqual([],self.employers())
        for left in ([name],[]): self.ok("owner","job-search/undo",posting=id(1),version=self.about(1)["version"]); self.assertEqual(left,[e for e,_ in self.employers()])
        self.assertIsNone(self.about(1)["decision"])
    def test_only_the_owner(self):
        """OPT-9."""
        self.scoped("phone","read"); self.save("towns",self.towns(Secretville=9)); self.hide("Quietworks")
        for path in ("options","hidden"): self.get("phone","job-search/"+path,403)
        for path,body in (("options/towns",dict(revision=1,value="{}")),("options/local",dict(revision=1,value="{}")),("hidden",dict(employer="x",hide=True))): self.refused(403,"phone","job-search/"+path,**body)
        for table in ("request_log","audit"): self.assertNotRegex(json.dumps(self.sql(f"SELECT * FROM {table}")),"Secretville|Quietworks")
        self.assertEqual({"/v1/job-search/options","/v1/job-search/options/{part}","/v1/job-search/hidden"},{r.path for r in job_options.router.routes},"Try a new route here too")

if __name__=="__main__": unittest.main()
