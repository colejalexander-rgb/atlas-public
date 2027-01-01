"""INCOME-07: the strategy lab, against a pretend exchange. Every market, price and result here is made up."""
import random, unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
import httpx
from api_case import ApiCase
import core, lab_engine as engine, recovery, strategy_lab as lab

TODAY = date(2027,1,10)
CITIES = ("UHAAA","UHBBB","UHCCC","UHDDD")

def market(days,edge,seed=1,first=TODAY-timedelta(150)):
    """Trades 10 hours before the end, and results. Yes sells for 85 and wins 85 times in 100, plus edge."""
    rnd,trades,results = random.Random(seed),[],{}
    for d in range(days):
        day = first+timedelta(d); end = datetime(day.year,day.month,day.day,12,tzinfo=timezone.utc).timestamp()+86400
        for city in CITIES:
            for strike in range(6):
                c = f"{city}_{day:%m%d%y}_{strike}"; trades.append((c,city,day.isoformat(),end,end-10*3600,85)); results[c] = rnd.random()<.85+edge
    return trades,results

class Engine(unittest.TestCase):
    def run_batch(self,edge,seed=1):
        trades,results = market(150,edge,seed); days = sorted({t[2] for t in trades})
        found = list(engine.fills(trades))
        return engine.batch(engine.tally(found,lambda c,_:results[c]),days[100],days[-1])
    def test_a_planted_edge_is_found_and_none_without_one(self):
        """LAB-3 and LAB-5."""
        live = [r for r,x in self.run_batch(.10).items() if x["stage"]=="live"]
        self.assertIn("2|yes|9|ALL",live)
        for seed in range(5): self.assertEqual([],[r for r,x in self.run_batch(0,seed).items() if x["stage"]=="live"])
    def test_the_locked_days_do_not_pick(self):
        """LAB-4. Changing only the newest days cannot change which rules are looked at on them."""
        trades,results = market(150,.10); days = sorted({t[2] for t in trades}); found = list(engine.fills(trades))
        a = engine.batch(engine.tally(found,lambda c,_:results[c]),days[100],days[-1])
        new = {t[0] for t in trades if t[2]>=days[100]}
        b = engine.batch(engine.tally(found,lambda c,_:False if c in new else results[c]),days[100],days[-1])
        self.assertEqual({r:x["older"] for r,x in a.items()},{r:x["older"] for r,x in b.items()})
        self.assertEqual({r for r,x in a.items() if x["stage"]!="screen"},{r for r,x in b.items() if x["stage"]!="screen"})
        self.assertEqual([],[r for r,x in b.items() if x["stage"]=="live"])
    def test_the_bar_rises_and_a_day_is_one_sample(self):
        self.assertLess(engine.bar(1),1.7); self.assertGreater(engine.bar(2000),4)
        self.assertEqual(2,engine.figures([[10,50],[30,50]],9)["days"])
        self.assertLess(engine.figures([[260,20]]*20,9)["t"],3*2.6*2)
    def test_the_first_trade_in_a_window_is_the_fill(self):
        end = 100000.0; t = lambda h,y:("c","UHAAA","d",end,end-h*3600,y)
        self.assertEqual([("c",3,"UHAAA","d",end-17*3600,50)],list(engine.fills([t(17,50),t(13,60)])))
        self.assertEqual([60],[x[5] for x in engine.fills([t(17,50),t(13,60)],since=end-15*3600)])
        self.assertIsNone(engine.trade(99,"yes",True)); self.assertEqual((0,94),engine.trade(96,"no",False))

class Lab(ApiCase):
    def setUp(self):
        super().setUp(); self.on(TODAY); self.asked,self.trades,self.results = [],[],{}
        p = patch.object(lab,"TRANSPORT",httpx.MockTransport(self.pretend)); p.start(); self.addCleanup(p.stop); self.addCleanup(self.done)
    def on(self,day): self.clock = datetime(day.year,day.month,day.day,18,tzinfo=timezone.utc).timestamp()
    def done(self):
        if lab._thread: lab._thread.join(60); self.assertFalse(lab._thread.is_alive())
    def pretend(self,request):
        """The two files of one day, named as the exchange names them."""
        self.asked.append(str(request.url)); name = request.url.path.rsplit("_",1)
        day = datetime.strptime(name[1][:8],"%Y%m%d").date(); iso = lambda at:datetime.fromtimestamp(at,timezone.utc).isoformat()
        if day>=date.fromisoformat(max((t[2] for t in self.trades),default="2000-01-01"))+timedelta(3): return httpx.Response(404)
        if "pairs" in name[0]:
            rows = ["pair_id,event_contract,expiration_date,quantity,yes_price,no_price,pair_time"]
            rows += [f"x,{c},{iso(end)},1,{yes/100},{1-yes/100},{iso(at)}" for c,_,_,end,at,yes in self.trades if datetime.fromtimestamp(at,timezone.utc).date()==day]
        else:
            rows = ["event_contract,subtype,expiration_date,date,settlement_price"]
            rows += [f"{c},YES,{iso(end)},{day},{int(self.results[c])}" for c,_,_,end,_,_ in {t[0]:t for t in self.trades}.values() if datetime.fromtimestamp(end,timezone.utc).date()==day]
        return httpx.Response(200,stream=httpx.ByteStream(("\n".join(rows)+"\n").encode()))      # not read yet, as a real one
    def view(self): return self.get("owner","lab")
    def switch(self,on=True): self.ok("owner","lab",on=on); self.done()
    def read(self,day): self.on(day); lab.tick(); self.done()
    def test_off_asks_nothing(self):
        """LAB-1."""
        lab.tick(); self.done(); self.assertEqual([],self.asked); self.assertFalse(self.view()["on"])
    def test_only_the_owner(self):
        self.scoped("other","read"); self.get("other","lab",403); self.refused(403,"other","lab",on=True)
        self.assertFalse(lab.switch().exists())
    def test_read_score_and_follow(self):
        """LAB-2 to LAB-7, through the files."""
        self.trades,self.results = market(150,.10); self.switch(); seen = self.view()
        self.assertTrue(seen["on"]); self.assertTrue(seen["last"]["ok"],seen["last"]); self.assertEqual(0,seen["batch"]["control"])
        live = seen["stages"]["live"]; self.assertGreater(live,0); self.assertGreater(seen["tried"],live)
        asked = len(self.asked); self.read(TODAY+timedelta(1)); self.assertLessEqual(len(self.asked)-asked,2)      # each day is read once
        # Days that come after the rules are frozen are the live ones.
        more,results = market(60,.10,2,TODAY); self.trades += more; self.results.update(results)
        self.read(TODAY+timedelta(62))
        rows = self.sql("SELECT rule,contract,gain FROM income_lab_predictions"); self.assertTrue(rows)
        self.assertGreater(self.view()["stages"].get("repeat",0)+self.view()["stages"].get("yours",0),0)
        # A result once written stays, whatever a later file says.
        self.results.update({c:not v for c,v in results.items()}); self.read(TODAY+timedelta(63))
        self.assertLessEqual(set(rows),set(self.sql("SELECT rule,contract,gain FROM income_lab_predictions")))
    def test_a_restored_copy_is_off(self):
        self.assertIn("income_lab_rules",recovery.APPS["income"]); self.switch(); self.switch(False)
        self.assertFalse(lab.switch().exists())
    def test_a_failure_is_said(self):
        with patch.object(lab,"TRANSPORT",httpx.MockTransport(lambda r:httpx.Response(500))): self.switch()
        self.assertFalse(self.view()["last"]["ok"])

if __name__=="__main__": unittest.main()
