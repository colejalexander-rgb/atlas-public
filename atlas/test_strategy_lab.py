"""INCOME-07: the strategy lab, against a pretend exchange. Every market, price and result here is made up."""
import random, unittest
from contextlib import closing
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
        # A result once written stays, even when every file is read again and says the opposite.
        self.results.update({c:not v for c,v in results.items()})
        with closing(lab.prices()) as db, db: db.execute("DELETE FROM files WHERE day>=?",(TODAY.isoformat(),)); db.execute("DELETE FROM trades WHERE day>=?",(TODAY.isoformat(),))
        self.read(TODAY+timedelta(63))
        self.assertLessEqual(set(rows),set(self.sql("SELECT rule,contract,gain FROM income_lab_predictions")))
    def test_deadline_precedes_promotion_and_uses_unrounded_gain(self):
        rule = "2|yes|0|ALL"
        cutoff = date(2027, 2, 28)
        self.on(cutoff + timedelta(1))
        frozen = self.clock - 40 * 86400
        trades = [
            (rule, f"contract-{day}-{n}", (cutoff - timedelta(29-day)).isoformat(),
             frozen + (day+10) * 86400, 3, 95 if n < 6 else -5)
            for day in range(30) for n in range(100)
        ]
        with core.store() as db:
            db.execute("INSERT INTO income_lab_rules(rule,stage,since,why) VALUES(?,?,?,?)",
                       (rule, "live", frozen, ""))
            db.executemany("INSERT INTO income_lab_predictions VALUES(?,?,?,?,?,?)", trades)
        lab.follow({}, cutoff + timedelta(1))
        self.assertEqual([("stopped",)], self.sql("SELECT stage FROM income_lab_rules"))
        self.assertEqual([], self.asked)

    def test_deadline_boundary_and_exact_average(self):
        deadline = date(2027, 2, 28)
        self.on(deadline + timedelta(1))
        frozen = self.clock - 40 * 86400
        trials = [
            ("2|yes|0|ALL", "repeat", -1),
            ("2|yes|0|UHAAA", "repeat", 0),
            ("2|yes|0|UHBBB", "live", 1),
        ]
        with core.store() as db:
            for rule,stage,delta in trials:
                db.execute("INSERT INTO income_lab_rules(rule,stage,why,since,again) VALUES(?,?,?,?,?)",
                           (rule,stage,"",frozen,frozen+1 if stage=="repeat" else None))
                db.executemany("INSERT INTO income_lab_predictions VALUES(?,?,?,?,?,?)", [
                    (rule,f"round-{n}",str(deadline-timedelta(n%30)),frozen+3600+n,3,2+(delta if n==0 else 0))
                    for n in range(1000)
                ])
        # The rounded value would let this repeat reach the owner.
        with core.store(False) as db:
            self.assertEqual(2,lab.figures(db,trials[0][0],frozen)["mean"])
        lab.follow({},deadline)
        self.assertNotIn("Under 2 cents",self.sql("SELECT why FROM income_lab_rules WHERE rule='2|yes|0|ALL'")[0][0])
        # Compare the following day with the same trial states and samples.
        with core.store() as db:
            db.executemany("UPDATE income_lab_rules SET stage=?,why='' WHERE rule=?", [(stage,rule) for rule,stage,_ in trials])
        lab.follow({},deadline + timedelta(1))
        states = {rule:(stage,why) for rule,stage,why in self.sql("SELECT rule,stage,why FROM income_lab_rules")}
        self.assertIn("Under 2 cents",states[trials[0][0]][1]); self.assertEqual("stopped",states[trials[0][0]][0])
        for rule,_,_ in trials[1:]:
            self.assertNotIn("Under 2 cents",states[rule][1])
        lab.follow({},deadline + timedelta(2))
        self.assertEqual(3000,self.sql("SELECT count(*) FROM income_lab_predictions")[0][0])
        self.assertEqual([],self.asked)

    def test_the_deadline_needs_trades(self):
        """A rule with nothing bought yet is not stopped by the date."""
        self.trades,self.results = market(150,.10); self.switch()
        with patch.object(lab,"DEADLINE","2026-01-01"): self.read(TODAY+timedelta(1))
        self.assertGreater(self.view()["stages"]["live"],0)
    def test_the_deadline_comes_before_the_next_stage(self):
        """LAB-6. After the date a rule that makes under 2 cents stops, also on the day it would have passed a check."""
        self.ok("owner","lab",on=False); start = self.clock-90*86400
        def rule(name,stage,again,*runs):
            self.sql("INSERT INTO income_lab_rules VALUES(?,?,'',NULL,NULL,NULL,?,?)",name,stage,start,again)
            with core.store() as c:
                for at,n,wins,price in runs:      # one day after another, 100 contracts on each, alike
                    for i in range(n): c.execute("INSERT INTO income_lab_predictions VALUES(?,?,?,?,?,?)",(name,f"{at}-{i}",str(i//100),at,price,98-price if i%100<wins else -price-2))
        # 1 cent a contract over 20,000, then 5 cents over a fresh 2,000: 1.4 cents since it was frozen.
        rule("2|yes|9|ALL","repeat",start+30*86400,(start+1,20000,88,85),(start+31*86400,2000,92,85))
        rule("3|yes|9|ALL","live",None,(start+1,20000,88,85))
        rule("4|yes|9|ALL","live",None,(start+1,20000,92,85))
        stages = lambda:dict(self.sql("SELECT rule,stage FROM income_lab_rules"))
        lab.follow({},date(2027,3,1))
        self.assertEqual({"2|yes|9|ALL":"stopped","3|yes|9|ALL":"stopped","4|yes|9|ALL":"repeat"},stages())
        self.sql("UPDATE income_lab_rules SET stage=CASE rule WHEN '2|yes|9|ALL' THEN 'repeat' ELSE 'live' END")
        lab.follow({},date(2027,2,28)); self.assertEqual("yours",stages()["2|yes|9|ALL"])
    def test_made_up_winners_void_the_batch(self):
        self.trades,self.results = market(150,.10)
        with patch.object(engine,"made_up",lambda c,y:self.results[c]): self.switch()
        seen = self.view(); self.assertNotIn("live",seen["stages"]); self.assertGreater(seen["batch"]["control"],0)
    def test_older_records_are_not_scored_again(self):
        self.trades,self.results = market(150,.10); self.switch()
        self.sql("DELETE FROM income_lab_rules"); self.read(TODAY+timedelta(1))
        seen = self.view(); self.assertEqual(0,seen["tried"]); self.assertIn("not scored a second time",seen["last"]["why"])
    def test_a_bad_answer_is_said_and_no_day_counts_as_read(self):
        for answer in (httpx.Response(500),httpx.Response(403),httpx.Response(200,stream=httpx.ByteStream(b"<html>sorry</html>"))):
            with patch.object(lab,"TRANSPORT",httpx.MockTransport(lambda r:answer)):
                self.switch(); self.assertFalse(self.view()["last"]["ok"]); self.switch(False)
            with closing(lab.prices()) as db: self.assertEqual([],db.execute("SELECT day FROM files").fetchall())
    def test_a_bad_row_stops_nothing(self):
        """A price that is no number, an endless row, a stray quote and a | in a name are left out. The rest is read."""
        day = TODAY-timedelta(10); iso = f"{day}T12:00:00+00:00"; good = f"x,UHAAA_{day:%m%d%y}_1,{iso},1,0.5,0.5,{iso}"
        head = "pair_id,event_contract,expiration_date,quantity,yes_price,no_price,pair_time"
        rows = [head,good.replace("0.5,0.5","inf,0.5"),"x,"+"a"*200000,'x,"open quote,1',good.replace("UHAAA","UH|AA"),good]
        def answer(r): return httpx.Response(200,stream=httpx.ByteStream(("\n".join(rows) if "pairs" in r.url.path else "event_contract,subtype,expiration_date,settlement_price").encode()))
        with patch.object(lab,"TRANSPORT",httpx.MockTransport(answer)): self.switch()
        self.assertTrue(self.view()["last"]["ok"],self.view()["last"])
        with closing(lab.prices()) as db: self.assertEqual({f"UHAAA_{day:%m%d%y}_1"},{c for c, in db.execute("SELECT contract FROM trades")})
    def test_missing_files_wait_for_a_later_day(self):
        self.switch()
        with closing(lab.prices()) as db: self.assertEqual([],db.execute("SELECT day FROM files").fetchall())

if __name__=="__main__": unittest.main()
