"""GIG-02: Atlas works out and keeps what the older GigCheck app did. Every record here is made up."""
import json, unittest
from pathlib import Path
from api_case import ApiCase
import app, gig, recovery

FILE = Path(__file__).parent.parent/"apps/gigcheck/engine-cases.json"
CASES = json.loads(FILE.read_text(encoding="utf-8")) if FILE.is_file() else None
COSTS = dict(hourly_cents=2000,cost_cents=25,extra100=0,goal_cents=50000)
ONE = dict(id="made-up",day="2026-12-28",start="17:30",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)

@unittest.skipUnless(CASES,"needs apps/gigcheck/engine-cases.json, which the image leaves out")
class SameFigures(unittest.TestCase):
    """SHIFT-1, against the answers of the older app's own code."""
    def test_offers(self):
        for case in CASES["offers"]:
            pay,miles,minutes,hourly,cost,extra,b = case["in"]
            r = gig.offer(dict(pay_cents=pay,miles100=miles,minutes=minutes,spark=b and dict(zip(("bonus_cents","completed","required","take100","skip100"),b))),
                          dict(hourly_cents=hourly,cost_cents=cost,extra100=extra))
            self.assertEqual(case["out"],[r[k] for k in ("miles100","cost_cents","net_cents","budget","hourly_cents","meets")],case["in"])
            self.assertEqual(case["spark"],b and [r["scenario"][k] for k in ("remaining","change_cents","budget","hourly_cents")],case["in"])
    def test_a_bonus_on_half_a_cent_is_exact(self):
        """-8.1% of $5.00 is -40.5 cents, and a half goes up. The older app says -41: 5*(.169-.25) is just below."""
        r = gig.offer(dict(pay_cents=1200,miles100=600,minutes=30,spark=dict(bonus_cents=500,completed=0,required=1,take100=1690,skip100=2500)),dict(hourly_cents=2000,cost_cents=25,extra100=0))
        self.assertEqual((-40,2020),(r["scenario"]["change_cents"],r["scenario"]["hourly_cents"]))
    def test_vehicles(self):
        for case in CASES["vehicles"]: self.assertEqual(case["out"],gig.vehicle_rate(dict(zip(gig.VEHICLE,case["in"]))),case["in"])
    def test_shifts_and_weeks(self):
        rows = [dict(zip(gig.SHIFT,s)) for s in CASES["shifts"]]
        for r in rows: self.assertEqual(r["net_cents"],gig.left(r["gross_cents"],r["miles100"],r["rate_cents"]),r)
        for week in CASES["weeks"]:
            mine = gig.insights(rows,week["today"])
            platforms = mine.pop("by_platform")
            self.assertEqual(week,mine)
            self.assertEqual(sum(g["cents"] for g in week["days"]),sum(g["cents"] for g in platforms))
    def test_the_cases_are_not_empty(self): self.assertTrue(all(len(CASES[k])>=n for k,n in dict(offers=300,vehicles=60,shifts=100,weeks=7).items()))

class Log(ApiCase):
    def look(self,today="2026-12-30"): return self.get("owner","gig?today="+today)
    def test_worked_by_hand(self):
        r = self.ok("owner","gig/offer",pay_cents=1200,miles100=600)
        self.assertEqual((150,1050,31,None),(r["cost_cents"],r["net_cents"],r["budget"],r["hourly_cents"]))
        self.assertEqual(2100,self.ok("owner","gig/offer",pay_cents=1200,miles100=600,minutes=30)["hourly_cents"])
        self.assertEqual([],self.sql("SELECT * FROM gig_shifts"))
        # Six miles back at $0.25 cost $1.50 more, and a toll $1.25: $7.75 is left. At $20 an hour, 30 minutes need $14.25.
        r = self.ok("owner","gig/offer",pay_cents=1200,miles100=600,back100=600,tolls_cents=125,minutes=30)
        self.assertEqual((1200,425,775,1425,False),tuple(r[k] for k in ("miles100","cost_cents","net_cents","minimum_cents","meets")))
        self.assertTrue(self.ok("owner","gig/offer",pay_cents=1425,miles100=600,back100=600,tolls_cents=125,minutes=30)["meets"])
        # No miles back given: the saved ones. None on purpose: none.
        self.ok("owner","gig/settings",revision=1,**{**COSTS,"extra100":200})
        self.assertEqual([800,600],[self.ok("owner","gig/offer",pay_cents=1200,miles100=600,**b)["miles100"] for b in ({},dict(back100=0))])
        self.refused(422,"owner","gig/offer",pay_cents=1200,miles100=600,spark=dict(bonus_cents=1,completed=2,required=2,take100=1,skip100=1))
    def test_a_shift_keeps_the_rate_of_its_day(self):
        self.ok("owner","gig/shifts",**ONE)
        self.ok("owner","gig/settings",revision=1,**{**COSTS,"cost_cents":40})
        self.ok("owner","gig/shifts",**{**ONE,"id":"later"})
        self.assertEqual([("later",40,7600),("made-up",25,8500)],[(s["id"],s["rate_cents"],s["net_cents"]) for s in self.look()["shifts"]])
        self.assertEqual(dict(cents=16100,minutes=480,count=2),self.look()["week"])
        self.assertEqual(0,self.look("2027-01-04")["week"]["count"])
        self.assertEqual(0,self.look("2026-12-27")["week"]["count"],"A later shift is not part of an earlier week")
    def test_saved_once(self):
        first = self.post("owner","gig/shifts",rid="same",**ONE); again = self.post("owner","gig/shifts",rid="same",**ONE)
        self.assertEqual((200,first.json()),(again.status_code,again.json()))
        self.assertFalse(self.ok("owner","gig/shifts",**ONE)["added"])
        self.assertIn("other figures",self.refused(409,"owner","gig/shifts",**{**ONE,"gross_cents":1}))
        self.assertEqual(1,self.look()["count"])
    def test_removed_and_put_back(self):
        self.ok("owner","gig/shifts",**ONE); self.ok("owner","gig/shifts/made-up/removed",removed=True)
        v = self.look(); self.assertEqual((0,0,[],["made-up"]),(v["count"],v["week"]["count"],v["days"],[s["id"] for s in v["removed"]]))
        self.assertEqual(1,v["removed_count"])
        self.ok("owner","gig/shifts/made-up/removed",removed=False)
        self.assertEqual((1,[]),(self.look()["count"],self.look()["removed"]))
        self.refused(404,"owner","gig/shifts/nobody/removed",removed=True)
        self.ok("owner","gig/shifts/made-up/removed",removed=True)
        self.assertIn("was removed",self.refused(409,"owner","gig/shifts",**ONE)); self.assertEqual(0,self.look()["count"])
    def test_settings(self):
        car = dict(gas_cents=300,mpg100=3000,upkeep_cents=7,wear_cents=8)
        self.assertEqual((1,None,25),tuple(self.look()["settings"][k] for k in ("revision","vehicle","cost_cents")))
        no_rate = {k:v for k,v in COSTS.items() if k!="cost_cents"}
        self.ok("owner","gig/settings",revision=1,**no_rate,vehicle=car)
        self.assertEqual((2,car,25),tuple(self.look()["settings"][k] for k in ("revision","vehicle","cost_cents")))
        self.assertIn("changed",self.refused(409,"owner","gig/settings",revision=1,**COSTS))
        self.assertIn("does not match",self.refused(422,"owner","gig/settings",revision=2,**{**COSTS,"cost_cents":26},vehicle=car))
        self.assertIn("$5.00",self.refused(422,"owner","gig/settings",revision=2,**no_rate,vehicle={**car,"gas_cents":2500,"mpg100":100}))
        self.refused(422,"owner","gig/settings",revision=2,**no_rate)
        self.ok("owner","gig/settings",revision=2,**COSTS); self.assertIsNone(self.look()["settings"]["vehicle"])
    def test_bad_input_is_refused(self):
        for wrong in (dict(day="2026-02-30"),dict(day="28-12-2026"),dict(start="24:00"),dict(platform="Other"),dict(gross_cents=-1),dict(gross_cents=1.5),dict(gross_cents="100"),dict(gross_cents=True),
                      dict(miles100=200001),dict(minutes=0),dict(minutes=1441),dict(id="a b"),dict(more=1)): self.refused(422,"owner","gig/shifts",**{**ONE,**wrong})
        self.get("owner","gig?today=2026-13-01",422); self.get("owner","gig",422); self.look("0001-01-01")
        self.assertEqual([],self.sql("SELECT * FROM gig_shifts"))
    def test_only_the_owner(self):
        """SHIFT-3."""
        self.ok("owner","gig/shifts",**ONE)
        self.scoped("helper","read","task","memory","home","report"); self.scoped("checker","read","review"); self.scoped("maker","worker")
        for who in ("helper","checker","maker"):
            for path in ("gig?today=2026-12-30","gig/shifts"): self.get(who,path,403)
            for path,body in (("gig/offer",dict(pay_cents=1,miles100=1)),("gig/settings",dict(revision=1,**COSTS)),("gig/shifts",{**ONE,"id":"x"}),("gig/shifts/made-up/removed",dict(removed=True)),("gig/import",dict(records="{}"))): self.refused(403,who,path,**body)
        self.assertEqual(401,self.http.get("/v1/gig/shifts").status_code)
        self.ok("owner","gig/settings",revision=1,**{**COSTS,"hourly_cents":4321})
        self.ok("owner","gig/import",records=json.dumps(dict(shifts=[dict(ONE,id="old",gross_cents=98765,rate_cents=0,net_cents=98765)])))
        # Whole values, not text: digits of an amount can turn up inside a time.
        done = [(a,json.loads(r)) for a,r in self.sql("SELECT action,result FROM audit WHERE action LIKE 'gig:%' AND result LIKE '{%'")]
        self.assertEqual([("gig:shift",dict(id="made-up",added=True)),("gig:settings",dict(revision=2)),("gig:import",dict(added=1,already=0,settings="none"))],done)
        def values(x): return [v for y in (x.values() if isinstance(x,dict) else x) for v in values(y)] if isinstance(x,(dict,list)) else [x]
        self.assertFalse({10000,8500,4321,98765}&{v for v in values(self.get("helper","overview")) if isinstance(v,(int,float))})
        self.assertNotRegex(json.dumps(self.sql("SELECT payload,result FROM request_log")),r"gross_cents\W+98765","An import is kept twice")
    def test_a_recovery_copy_keeps_them(self):
        """SHIFT-5."""
        self.ok("owner","gig/shifts",**ONE); self.ok("owner","gig/settings",revision=1,**COSTS)
        before = [self.sql("SELECT * FROM gig_shifts"),self.sql("SELECT * FROM gig_settings")]
        recovery.check(self.path,self.path+".copy"); self.path += ".copy"
        self.assertEqual(before,[self.sql("SELECT * FROM gig_shifts"),self.sql("SELECT * FROM gig_settings")])

if __name__=="__main__": unittest.main()
