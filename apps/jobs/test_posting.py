"""JOB-03: one key for one job, where it is worked from, and the settings. Every name and place here is made up."""
import copy, json, unittest
import posting
from posting import HYBRID, ONSITE, REMOTE, Job, job_key, place_key, example, settings, title_key, where

S = example()
def job(**given): return Job(**{**dict(source="greenhouse",external_id="1",company="Acme",title="Plant Care Helper",url="https://example.invalid/1"),**given})
def at(location,**more): return where(job(location=location,**more),S)
def changed(path,value):
    s = copy.deepcopy(S); part = s; *way,last = path.split(".")
    for step in way: part = part[step]
    part[last] = value
    return s

class OneKey(unittest.TestCase):
    """RULE-2."""
    def test_one_job_however_it_is_written(self):
        mine = job_key(job(company="Acme, Inc.",title="Gardener (Remote)",location="Remote - United States"),S)
        self.assertEqual(mine,job_key(job(company="ACME",title="Gardener",location="US-Remote"),S)); self.assertEqual("acme|gardener|remote",mine)
    def test_one_town_many_spellings(self):
        for text in ("Exampleton, OH","Exampleton, OH, USA","United States > Exampleton : 1 Sample Lane","Greater Exampleton Area","Exampleton, Ohio","Exampleton OH","University of Ohio Exampleton",
                     "North Campus (Exampleton) (Exampleton, OH)","OH-Sample Garden - Exampleton","Exampleton, OH 43000","USA-OH-Exampleton","United States - Ohio - Exampleton","OH - Exampleton"):
            self.assertEqual("exampleton",place_key(text),text)
        for a,b in (("La Sample, OH","LaSample, OH, USA"),("Mt. Sample, OH","Mount Sample, OH"),("NJ, USA","New Jersey, USA"),("Remote, USA","Anywhere in the U.S."),("Home","Remote - United States")): self.assertEqual(place_key(a),place_key(b),a)
    def test_different_places_stay_apart(self):
        for a,b in (("Remote-DE","Remote-TX"),("Remote, OH","Remote, USA"),("Exampleton, OH","Sampleville, OH"),("Remote - Canada, United States","Remote"),("Exampleton, OH","Remote")): self.assertNotEqual(place_key(a),place_key(b),a)
        self.assertEqual(["farsample","exampleton"],posting.place_keys("Farsample, TX; Exampleton, OH | Exampleton, OH"))
    def test_titles(self):
        for a,b in (("Seed Packer - Remote US (Any city, NJ, US, 99999)","Seed Packer"),("Remote: Gardener - Hybrid","Gardener"),("Gardener - Remote (Hybrid)","Gardener"),("Sr. Gardener","Senior Gardener")): self.assertEqual(title_key(a),title_key(b),a)
        self.assertNotEqual(title_key("Gardener I"),title_key("Gardener II")); self.assertEqual("remote",title_key("Remote"))
    def test_employers(self):
        same = lambda a,b:self.assertEqual(posting.employer_key(a,S),posting.employer_key(b,S),a)
        same("The Demo & Example Co.","demo and example"); same("Sample Blooms Outlet, Inc.","Sample Blooms"); same("SG Exampleton - Orchard","Sample Gardens"); same("Demo Holdings USA","Demo Holdings")
        self.assertNotEqual(posting.employer_key("Demo Bank",S),posting.employer_key("Demo Health",S)); self.assertEqual("",posting.employer_key(None,S))

class Place(unittest.TestCase):
    """RULE-3."""
    def test_remote(self):
        for text,hint,description,bucket,home in (
            ("Remote - US",None,"","remote","unstated"),("United States",REMOTE,"","remote","unstated"),("Remote - UK",None,"","remote_foreign","n/a"),("Remote - Ohio",None,"","remote","listed"),
            ("Remote - MN",None,"","remote_home_excluded","excluded"),("Remote (Texas or Delaware)",None,"","remote_home_excluded","excluded"),("Boston, MA; Remote (USA)",HYBRID,"","remote","unstated"),
            ("Remote",None,"We are unable to hire in the following states: CA, NY, OH.","remote_home_excluded","excluded"),("Remote",None,"We can hire in the following states: AZ, DE, GA, TX.","remote_home_excluded","excluded"),
            ("Remote",None,"Eligible states: Ohio, Texas.","remote","listed"),("Remote",None,"You can work from anywhere in the US.","remote","eligible"),
            
            # A code with only a word before it counts beside two more in a list.
            ("Remote",None,"Located in GA. Sites OH, TX, DE, GA based in the US.","remote","listed"),("Remote",None,"Sites OH, TX, DE based in the US.","remote_home_excluded","excluded"),
            # A short list is read whole. The older app missed its first state.
            ("Remote",None,"These states: OH, TX, DE.","remote","listed"),("Remote",None,"These states: OH, TX.","remote","listed"),("Remote",None,"Work from the following states OH and TX.","remote","listed"),("Remote",None,"These states: IL, TX.","remote","unstated"),("Remote",None,"These states: IL, TX, DE.","remote_home_excluded","excluded"),
            ("Remote",None,"We cannot hire in these states: OH, TX.","remote","unstated"),("Remote",None,"State: OH","remote","unstated"),("Remote",None,"Home state: OH Site state: TX","remote","unstated"),("Remote",None,"State: TX.","remote","unstated"),("Remote",None,"These states: TX.","remote","unstated"),
            ("Remote",None,"Staff who work from home in California, Illinois and Montana get an internet payment.","remote","unstated")):
            w = at(text,work_mode_hint=hint,description=description); self.assertEqual((bucket,home),(w.bucket,w.home),(text,description)); self.assertEqual(home=="excluded" or home=="n/a",w.weight==0)
    def test_a_list_cut_by_an_abbreviation_is_read_whole(self):
        self.assertEqual("listed",at("Remote",description="We offer remote work to residents of Alabama, Arizona, Dist. of Columbia, Delaware, Ohio. Other duties as assigned.").home)
    def test_a_short_list_only_adds_a_label_where_the_older_app_kept_the_job(self):
        for text,label in (("These states: IL, TX.",True),("We cannot hire in these states: OH, TX.",True),("These states: OH, TX.",False),("State: TX.",False)):
            w = at("Remote",description=text); self.assertEqual((.95,label),(w.weight,"seems not open to Ohio, read the original" in w.flags),text)
    def test_two_single_states_are_not_a_list(self):
        self.assertEqual(set(),posting.listed_states("Home state: OH Site state: TX")); self.assertEqual({"OH","TX"},posting.listed_states("States: OH, TX"))
    def test_a_sentence_over_1200_characters_is_not_a_list_of_states(self):
        text = "We cannot hire in Ohio"
        for length,home in ((1200,"excluded"),(1201,"unstated")): self.assertEqual(home,at("Remote",description=text+" "+"x"*(length-len(text)-1)).home,length)
    def test_a_later_move(self):
        self.assertEqual("home_only",at("Remote - OH").move); self.assertIn("location-locked",at("Remote - OH").flags[0])
        self.assertEqual("us_wide",at("Remote",description="Work from anywhere in the U.S. A visit each quarter.").move)
    def test_a_search_in_the_home_state_only_fills_a_gap(self):
        self.assertEqual("likely",at("United States",work_mode_hint=REMOTE,home_search=True).home)
        self.assertEqual("excluded",at("Remote-TX; Remote-IL",home_search=True).home)
    def test_drives(self):
        for text,bucket,minutes in (("Sampleville, OH","local_ideal",5),("Exampleton, OH","local_ok",20),("Fort Example, OH","local_stretch",35),("Farsample, OH","local_reject",70),("Nowhere Falls, OH","local_reject",None),
            ("Ohio, USA","commute_unverified",None),("Testburg County, OH","commute_unverified",None),("Statewide, OH","commute_unverified",None),("Exampleton, IL","elsewhere",None),("Austin, Texas","relocate",None),("","unknown",None),
            ("La Sample, OH","local_stretch",30),("Mt. Sample, OH","local_ok",25),("Ft Example, OH","local_stretch",35),("DEMO PRAIRIE, OH; Exampleton, OH","local_ok",20)):
            w = at(text); self.assertEqual((bucket,minutes),(w.bucket,w.minutes),text)
        self.assertIn("estimate, verify",at("Exampleton, OH").note); self.assertEqual(["long commute"],at("Fort Example, OH").flags)
        self.assertEqual("commute_unverified",where(job(location="Nowhere Falls, OH"),changed("commute.unlisted_is_far",False)).bucket)
    def test_only_the_code_of_the_home_state(self):
        """RULE-3. A posting naming only the state is kept as unverified, by its code too."""
        for place,bucket in (("OH","commute_unverified"),("US-OH","commute_unverified"),("OH, United States","commute_unverified"),("TX; OH, US","commute_unverified"),("TX","elsewhere"),("OHIO VALLEY WAY","elsewhere"),("Oh, somewhere","elsewhere")): self.assertEqual(bucket,where(job(location=place),S).bucket,place)
        self.assertEqual("elsewhere",where(job(location="IN an office"),changed("home.state","IN")).bucket); self.assertEqual("commute_unverified",where(job(location="IN, USA"),changed("home.state","IN")).bucket)
    def test_a_title_can_say_virtual(self): self.assertEqual(ONSITE,posting.work_mode(job(title="Virtual Garden Helper",location="Chicago, IL")))

class Settings(unittest.TestCase):
    """RULE-5."""
    def test_a_full_set_is_taken(self): self.assertEqual(S,settings(json.loads(json.dumps(S))))
    def test_another_home(self):
        s = changed("home.state","TX")
        self.assertEqual(("listed","excluded"),tuple(where(job(location=l),s).home for l in ("Remote - TX","Remote - OH")))
        self.assertEqual("elsewhere",where(job(location="Exampleton, OH"),s).bucket)
    def test_what_is_wrong_is_named(self):
        for path,value,said in (("home.state","Ohio","home.state"),("home.state","","home.state"),("commute.max","40","commute.max"),("commute.max",5,"must rise"),("commute.towns",{"Exampleton":"20"},"commute.towns.Exampleton"),("commute.towns",{" ":5},"commute.towns"),
            ("titles.exclude",["("],"titles.exclude"),("titles.exclude","manager","titles.exclude"),("titles.adjacent",1,"titles.adjacent"),("pay.floor",True,"pay.floor"),("pay.floor",float("nan"),"pay.floor"),("years.max",None,"years.max"),
            ("commute.towns",{"Exampleton":40.5},"Exampleton must be a whole number"),("commute.max",40.5,"commute.max must be a whole number"),("commute.towns",{},"commute.towns needs"),
            ("titles.families",{},"titles.families needs"),("titles.families",{**S["titles"]["families"],"plants":[]},"titles.families.plants needs"),("titles.families",{**S["titles"]["families"],"adjacent":["x"]},"name adjacent"),
            ("titles.families",{"plants":["seed packer"]},"unknown family: "),("titles.in_lane",["plant"],"unknown family: plant"),("titles.exclude_unless_in_lane",["nights"],"not in titles.exclude"),
            ("titles.generic",["helper "],"a space too many"),("titles.generic",["seed  packer"],"a space too many"),("titles.roles",["--"],"without a letter"),("conflict.name"," ","conflict.name"),("conflict.name","Petalworks ","conflict.name"),
            ("titles.exclude",["manager|"],"matches any title"),("titles.exclude",["x*"],"matches any title"),("titles.exclude",[r"\b"],"matches any title"),("titles.exclude",["."],"matches any title"),("titles.off_lane",[""],"matches any title"),("titles.exclude",[r"\s"],"matches any title"),("titles.exclude",["[a-z]"],"matches any title"),("titles.exclude",["[aeiou]"],"matches any title"),
            ("titles.exclude",["a{1,99999999999}"],"titles.exclude has a pattern that cannot be read"),("max_age_days",10**12,"max_age_days is too large"),("pay.target",10**400,"pay.target is too large"),("weights.remote",10**400,"weights.remote is too large"),
            ("employers.aliases",{"Demo":""},"employers.aliases.Demo"),("employers.aliases",{"Demo":" "},"employers.aliases.Demo"),("employers.aliases",{"":"Demo"},"employers.aliases"),("employers.starts_with",{"Demo":"."},"employers.starts_with.Demo"),
            ("weights",dict.fromkeys(S["weights"],0),"weights would drop"),("pay.floor",70000,"above pay.target"),
            ("licenses",[""],"licenses"),("conflict.product","x","unknown product"),("titles.context",[dict(family="plants",terms=[])],"titles.context lacks over")):
            with self.subTest(path=path,value=value),self.assertRaisesRegex(ValueError,said): settings(changed(path,value))
        for part in S.keys()-{"rating","local"}:      # rating.py and local.py read those, and they may be left out
            with self.subTest(part),self.assertRaisesRegex(ValueError,"The file lacks "+part): settings({k:v for k,v in S.items() if k!=part})
        for nothing in ([],None,"{}"):
            with self.assertRaisesRegex(ValueError,"group"): settings(nothing)
    def test_the_example_is_a_copy(self):
        example()["home"]["state"] = "TX"; self.assertEqual("OH",example()["home"]["state"])

if __name__=="__main__": unittest.main()
