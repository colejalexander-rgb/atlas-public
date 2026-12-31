"""The comparison of a rebuilt Atlas, on made-up answers, and the settings of the second Atlas."""
import contextlib, io, json, os, re, unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import rebuild_check as c

root = Path(__file__).resolve().parent.parent
def answers(**changed):
    row = lambda i:dict(id=i,title="Made-up Secret Title")
    held = {"ledger/records":dict(records=json.dumps(dict(balance="1234.56"))),"ledger/settings":dict(settings='{"words":{}}',at="2026-12-30"),
        "job-search/settings":dict(revision=1,settings={},problem=None),"job-search/searches":dict(revision=0,searches=None,problem=None),"job-search/apply/answers":dict(revision=0,answers=[],note=""),
        "gig/shifts":dict(shifts=[],removed=[],settings={}),
        "burble":dict(simulated=False,revision=2,settings={},places_revision=1,places=[],fetching=True)}
    for kind in ("postings","decisions","passes","ratings","locals"):
        held[f"job-search/records/{kind}?limit=1000&after=0"] = dict(rows=[row("a")],yours=[],after=1)
        held[f"job-search/records/{kind}?limit=1000&after=1"] = dict(rows=[row("b")],yours=[],after=None)
    held.update(changed)
    return held.__getitem__

class Check(unittest.TestCase):
    def test_each_area_is_compared_by_itself(self):
        same = dict(c.compare(answers(),answers(burble=dict(answers()("burble"),fetching=False))))
        self.assertEqual([True]*6,list(same.values()),"whether it may ask outside is not part of what it holds")
        for name,path,new in (("finance records","ledger/records",dict(records="{}")),("finance settings","ledger/settings",dict(settings=None,at=None)),
                ("job postings with decisions","job-search/records/decisions?limit=1000&after=1",dict(rows=[],yours=[],after=None)),
                ("job settings","job-search/searches",dict(revision=1,searches={},problem=None)),("job settings","job-search/apply/answers",dict(revision=1,answers=[],note="")),("shifts","gig/shifts",dict(shifts=[{}],removed=[],settings={})),
                ("Burble settings","burble",dict(answers()("burble"),places=[{}]))):
            got = dict(c.compare(answers(),answers(**{path:new})))
            self.assertEqual({name},{k for k,v in got.items() if not v},name)
    def run_tool(self,first="http://127.0.0.1:8876",second="http://127.0.0.1:8877",one=None,two=None,env=None):
        given = iter((one or answers(),two or answers()))
        with patch.object(c,"reader",lambda *a:next(given)), patch.dict(os.environ,env if env is not None else dict(ATLAS_OWNER_TOKEN="x",ATLAS_OTHER_TOKEN="y"),clear=True), \
             contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            return c.main([first,second]),out.getvalue(),err.getvalue()
    def test_it_prints_same_or_different_and_nothing_it_read(self):
        code,out,err = self.run_tool()
        self.assertEqual((0,""),(code,err)); self.assertEqual([f"{name}: same" for name,_ in c.AREAS],out.splitlines())
        code,out,err = self.run_tool(two=answers(**{"ledger/records":dict(records='{"balance":"9999.99"}')}))
        self.assertEqual(1,code); self.assertEqual("finance records: different",out.splitlines()[0])
        for private in ("1234","9999","Secret"): self.assertNotIn(private,out+err)
    def test_it_will_not_compare_one_atlas_with_itself_or_send_a_sign_in_in_the_clear(self):
        for first,second in (("http://127.0.0.1:8876","http://localhost:8876/"),("http://atlas.example.ts.net","http://127.0.0.1:8877"),("http://127.0.0.1:8876","ftp://127.0.0.1")):
            code,out,_ = self.run_tool(first,second); self.assertEqual((2,""),(code,out),(first,second))
        code,_,err = self.run_tool(env=dict(ATLAS_OWNER_TOKEN="x")); self.assertEqual(2,code); self.assertIn("ATLAS_OTHER_TOKEN",err)
    def test_an_answer_that_is_not_atlas_stops_it(self):
        code,out,err = self.run_tool(two=lambda path:{})
        self.assertEqual((2,""),(code,out)); self.assertIn("same version",err)

class SecondAtlas(unittest.TestCase):
    def setUp(self):
        self.base,self.rebuild = ((root/"atlas"/name).read_text(encoding="utf-8") for name in ("compose.yaml","compose.rebuild.yaml"))
    def test_every_setting_of_atlas_is_empty_there_but_its_own_sign_in(self):
        names = set(re.findall(r"^\s{6}(ATLAS_\w+):",self.base,re.M))-{"ATLAS_OWNER_TOKEN","ATLAS_PRACTICE"}      # practice shows sample data and asks nobody
        self.assertGreaterEqual(len(names),6)
        for name in names: self.assertRegex(self.rebuild,rf'\n      {name}: ""\n',name+" has to be empty in the second Atlas")
        self.assertIn("ATLAS_OWNER_TOKEN: ${ATLAS_OTHER_TOKEN:?",self.rebuild)
        self.assertRegex(self.rebuild,r'\n      ATLAS_PRACTICE: "off" ')      # the same page as the installed one, and it asks nobody
    def test_it_cannot_touch_the_installed_one(self):
        self.assertIn("\nname: atlas-rebuild\n",self.rebuild); self.assertIn('ports: !override ["127.0.0.1:8877:8000"]',self.rebuild)
        self.assertIn('volumes: !override ["state:/state"]',self.rebuild); self.assertIn('restart: "no"',self.rebuild)
        self.assertNotIn("external",self.rebuild); self.assertNotIn("container_name",self.base+self.rebuild)
        limits = lambda text: sorted(re.findall(r"^    ((?:read_only|tmpfs|cap_drop|security_opt|cpus|mem_limit|memswap_limit|pids_limit): .*)$",text,re.M))
        self.assertEqual(limits((root/"atlas/compose.desktop.yaml").read_text(encoding="utf-8")),limits(self.rebuild))
if __name__=="__main__": unittest.main()
