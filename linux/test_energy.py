import contextlib, io, unittest
from energy import main, monthly

class Energy(unittest.TestCase):
    def test_formula(self): self.assertEqual(monthly(100,0.20),dict(kwh=72.0,cost=14.4))
    def test_unmeasured_is_unknown_and_negative_is_refused(self):
        self.assertIsNone(monthly(None,0.2))
        for watts,price in ((-1,.2),(1,-.2),(float("nan"),.2)):
            with self.assertRaises(ValueError): monthly(watts,price)
    def test_command(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): main(["--price","0.2","desktop=50","box=unknown"])
        self.assertEqual(out.getvalue().splitlines(),["desktop: 36.0 kWh, $7.20 a month","box: unknown"])

if __name__=="__main__": unittest.main()
