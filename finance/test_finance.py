import unittest, finance
from finance import *
from demo import make_demo, render
class FinanceTest(unittest.TestCase):
    def setUp(self): self.c=db()
    def test_equal_transactions_and_replay(self):
        s="date,amount,description\n2026-12-02,-20.00,a\n2026-12-02,-20.00,a\n"
        self.assertEqual(import_csv(self.c,"a","s",s,"2026-12-01","2026-12-31")["added"],2)
        self.assertEqual(import_csv(self.c,"a","s",s,"2026-12-01","2026-12-31")["added"],0)
        self.assertEqual(reconcile(self.c,"a","2026-12-01","2026-12-31",100,60)["difference"],0)
        with self.assertRaises(ValueError):import_csv(self.c,"a","s",s+"2026-12-03,-5.00,b\n","2026-12-01","2026-12-31")
    def test_ids_overlap_conflict_atomic(self):
        h="transaction_id,date,amount,description\n"
        a="one,2026-12-02,-20.00,a\n";b="two,2026-12-02,-20.00,a\n"
        import_csv(self.c,"a","s",h+a,"2026-12-01","2026-12-31")
        self.assertEqual(import_csv(self.c,"a","s",h+a+b,"2026-12-01","2026-12-31")["added"],1)
        with self.assertRaises(ValueError): import_csv(self.c,"a","s",h+"three,2026-12-02,-5,c\n"+"one,2026-12-02,-21,a\n","2026-12-01","2026-12-31")
        self.assertEqual(self.c.execute("select count(*) from tx").fetchone()[0],2)
        with self.assertRaises(ValueError):import_csv(self.c,"a","other",h+a,"2026-12-01","2026-12-31")
    def test_validation(self):
        for a in ["nan","1.005","inf","bogus"]:
            with self.assertRaises(ValueError):cents(a)
    def test_shift(self):
        r=dict(shift_id="s",date="2026-12-14",platform="x",minutes=240,miles=60,gross_base=80,incentives=10,tips=10,tolls=0,vehicle_cost_per_mile=".35",reserve=".20")
        self.assertTrue(import_shift(self.c,r));self.assertFalse(import_shift(self.c,r));self.assertEqual(shift_summary(self.c)["net_hourly"],1975)
        self.assertEqual(shift_summary(self.c)["spendable"],6320);self.assertEqual(self.c.execute("select count(*) from tx").fetchone()[0],0)
        with self.assertRaises(ValueError):import_shift(self.c,dict(r,miles=61))
    def test_scenarios(self):
        r=scenario(4000,0,.2,0,{"rent":1200,"other":800})
        self.assertEqual(r["runway_months"],2);self.assertEqual(r["first_negative_month"],3)
        self.assertEqual(scenario(4000,60000,.2,0,{"bills":3000})["monthly_net"],100000)
        self.assertEqual(scenario(4000,0,.2,0,{"bills":1000},1000)["opening_after_move"],300000)
    def test_loan(self):
        self.assertEqual(loan(1000,0,100)["months"],10)
        self.assertIsNone(loan(1000,".12",10)["months"])
        self.assertLess(loan(8000,".07",200,100)["interest"],loan(8000,".07",200)["interest"])
    def test_demo(self):
        r=make_demo();self.assertEqual(r["reconciliation"]["difference"],0);self.assertIn("Synthetic fixtures only",render(r))

class BankExports(unittest.TestCase):
    """Formats that spreadsheet programs and banks commonly produce."""
    CSV="date,amount,description\n2026-12-01,1234.50,Pay\n2026-12-02,-20.00,Food\n"
    def load(self,c,text): return finance.import_csv(c,"chk","bank",text,"2026-12-01","2026-12-31")
    def test_byte_order_mark(self):
        c=finance.db(); self.addCleanup(c.close)
        self.assertEqual(self.load(c,"\ufeff"+self.CSV)["added"],2)
        self.assertTrue(self.load(c,self.CSV)["replay"])
    def test_thousands_separators(self):
        c=finance.db(); self.addCleanup(c.close)
        self.load(c,'date,amount,description\n2026-12-01,"1,234.50",Pay\n2026-12-02,"-12,345,678.90",House\n')
        self.assertEqual([r[0] for r in c.execute("SELECT amount FROM tx ORDER BY posted")],[123450,-1234567890])
    def test_unclear_separators_are_refused(self):
        for bad in ("1,23","12,34.00","1.234,56","1,2345","1234,567.00",",100","1,,000","1,000,","1_000"):
            with self.subTest(bad), self.assertRaises(ValueError): finance.cents(bad)

if __name__=="__main__":unittest.main()
