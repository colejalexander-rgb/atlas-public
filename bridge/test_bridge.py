import unittest,subprocess,json
from pathlib import Path
from bridge import *
import finance
fixture=json.loads(subprocess.check_output(["node","fixture.js"],text=True))
def lines(*numbers,csv=None):
    """The fixture's header and the chosen rows, in the order given."""
    all_=(csv or fixture["csv"]).splitlines()
    return "\n".join([all_[0],*(all_[n] for n in numbers)])
def without_ids(csv): return "\n".join(l.split(",",1)[1] for l in csv.splitlines())
class Ids(unittest.TestCase):
 def setUp(self):
    self.c=finance.db(); setup(self.c)
 def count(self): return self.c.execute("SELECT COUNT(*) FROM gc_bridge_shifts").fetchone()[0]
 def test_reordered_export_adds_nothing(self):
    self.assertEqual(import_csv(self.c,lines(1,2,3,4))["added"],4); before=summarize(self.c)
    self.assertEqual(import_csv(self.c,lines(4,2,1,3)),{"added":0,"duplicates":4,"replay":True})
    self.assertEqual((self.count(),summarize(self.c)),(4,before))
 def test_larger_later_export_adds_only_the_new_shifts(self):
    import_csv(self.c,lines(1,2))
    self.assertEqual(import_csv(self.c,lines(1,2,3,4)),{"added":2,"duplicates":2,"replay":False})
    self.assertEqual(import_csv(self.c,lines(2,1))["added"],0)
    other=finance.db(); setup(other); import_csv(other,lines(1,2,3,4))
    self.assertEqual(summarize(self.c),summarize(other))
 def test_two_identical_shifts_in_one_day_both_count(self):
    a,b=(without_ids(lines(n)).splitlines()[1] for n in (2,3)); self.assertEqual(a,b)
    self.assertEqual(import_csv(self.c,lines(2,3))["added"],2)
 def test_changed_shift_is_refused_whole(self):
    import_csv(self.c,lines(1,2))
    ids=[l.split(",")[0] for l in fixture["csv"].splitlines()]
    swapped=fixture["csv"].replace(ids[1],"X").replace(ids[4],ids[1]).replace("X",ids[4])
    with self.assertRaisesRegex(ValueError,"differs"):import_csv(self.c,swapped)
    self.assertEqual(self.count(),2)
 def test_bad_ids_are_refused(self):
    ids=[l.split(",")[0] for l in fixture["csv"].splitlines()]
    for bad in (fixture["csv"].replace(ids[2],ids[1]),fixture["csv"].replace(ids[2],'""'),fixture["csv"].replace(ids[2],'"a b"')):
      with self.assertRaises(ValueError):import_csv(self.c,bad)
    self.assertEqual(self.count(),0)
 def test_old_exports_without_ids_never_mix_in(self):
    old=without_ids(fixture["csv"]); import_csv(self.c,old)
    self.assertEqual(import_csv(self.c,old)["added"],0)
    with self.assertRaisesRegex(ValueError,"manual review"):import_csv(self.c,lines(1,2))
    self.setUp(); import_csv(self.c,lines(1,2))
    with self.assertRaisesRegex(ValueError,"manual review"):import_csv(self.c,old)
    self.assertEqual(self.count(),2)
 def test_opens_tables_from_before_ids(self):
    c=finance.db()
    c.executescript("""CREATE TABLE gc_bridge_batches(digest TEXT PRIMARY KEY,lo TEXT NOT NULL,hi TEXT NOT NULL);
      CREATE TABLE gc_bridge_shifts(digest TEXT NOT NULL, ordinal INTEGER NOT NULL, payload TEXT NOT NULL,PRIMARY KEY(digest,ordinal));
      INSERT INTO gc_bridge_batches VALUES('d','2026-12-27','2026-12-27');""")
    c.execute("INSERT INTO gc_bridge_shifts VALUES('d',0,?)",(json.dumps(normalize({k:str(v) for k,v in fixture["rows"][0].items()})),)); c.commit()
    setup(c); setup(c)
    self.assertEqual(summarize(c)["spendableCents"],5900)
    self.assertEqual(import_csv(c,lines(2,3,4))["added"],3)
    with self.assertRaises(ValueError):import_csv(c,lines(1))
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=finance.db(); setup(self.c)
 def test_against_actual_js(self):
    for r in fixture["rows"]:
      a=normalize({k:str(v) for k,v in r.items()})
      for k in METRICS:self.assertEqual(a[k],r[k])
      self.assertEqual(a["miles100"],fixed(r["miles"]))
      self.assertEqual(a["minutes100"],fixed(r["minutes"]))
 def test_export_replay_equal_distinct_bank_cash(self):
    bank="date,amount,description\n2026-12-27,100,Settled deposit\n"
    finance.import_csv(self.c,"sample","bank",bank,"2026-12-27","2026-12-31")
    self.assertEqual(import_csv(self.c,fixture["csv"])["added"],4)
    self.assertEqual(import_csv(self.c,fixture["csv"].replace("\n","\r\n"))["added"],0)
    self.assertEqual(self.c.execute("SELECT COUNT(*) FROM tx").fetchone()[0],1)
    self.assertEqual(self.c.execute("SELECT COUNT(*) FROM shifts").fetchone()[0],0)
    self.assertEqual(finance.reconcile(self.c,"sample","2026-12-27","2026-12-31",0,100)["difference"],0)
    a=summarize(self.c); b=fixture["aggregate"]
    for k in ("payCents","bonusCents","vehicleCents","tollCents","preTaxCents","reserveCents","spendableCents","hourlyCents"):self.assertEqual(a[k],b[k])
    self.assertAlmostEqual(a["miles100"]/100,b["miles"]);self.assertAlmostEqual(a["minutes100"]/100,b["minutes"])
 def test_bad_export_atomic(self):
    broken=fixture["csv"].replace('"5900"','"5901"',1)
    self.assertNotEqual(broken,fixture["csv"])
    with self.assertRaises(ValueError):import_csv(self.c,broken)
    self.assertEqual(self.c.execute("SELECT COUNT(*) FROM gc_bridge_shifts").fetchone()[0],0)
 def test_overlap_conservative(self):
    old=without_ids(fixture["csv"]); import_csv(self.c,old)
    partial="\n".join(old.splitlines()[:2])
    with self.assertRaises(ValueError):import_csv(self.c,partial)
    self.assertEqual(self.c.execute("SELECT COUNT(*) FROM gc_bridge_shifts").fetchone()[0],4)
 def test_reserve_mismatch_explicit(self):
    r=fixture["rows"][0];self.assertEqual(r["reserveCents"],2000);self.assertEqual(r["spendableCents"],5900)
    # Original Finance shift contract reserves against net, not gross: don't combine.
    finance.import_shift(self.c,dict(shift_id="separate",date=r["date"],platform="Mixed",minutes=240,miles=60,gross_base=90,incentives=10,tips=0,tolls=0,vehicle_cost_per_mile=".35",reserve=".20"))
    self.assertEqual(finance.shift_summary(self.c)["spendable"],6320)
if __name__=="__main__":
    unittest.main()
