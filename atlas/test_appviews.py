"""The app pages show what the real app modules compute from sample data, and nothing else."""
import json, sqlite3, unittest
from unittest import mock
from api_case import ApiCase

class Apps(ApiCase):
    def setUp(self):
        super().setUp(); self.scoped("phone","read"); self.scoped("robot","worker")
        self.data = self.get("phone","apps")
    def test_needs_read_access(self):
        self.get("robot","apps",403); self.assertEqual(self.http.get("/v1/apps").status_code,401)
    def test_marked_as_sample_and_never_stored(self):
        self.assertTrue(self.data["simulated"])
        self.get("phone","apps")
        self.assertEqual(self.data,self.get("phone","apps"),"Reading the pages must not change them")
        c = sqlite3.connect(self.path); self.addCleanup(c.close)
        self.assertFalse({"jobs","tx","shifts","gc_bridge_shifts"} & {r[0] for r in c.execute("SELECT name FROM sqlite_master")})
    def test_jobs(self):
        j = self.data["jobs"]
        self.assertEqual((j["tracked"],j["applied"],len(j["due"])),(3,1,2))
        self.assertEqual([d["date"] for d in j["due"]],["2027-01-03","2027-01-04"])
        applied = [x for x in j["list"] if x["stage"]=="applied"]; self.assertEqual(len(applied),1)
        for x in j["list"]:
            self.assertTrue(x["title"] and x["company"]); self.assertIn(x["lane"],("ready","compromise","review","excluded"))
            if x["lane"] in ("review","excluded"): self.assertIsNone(x["score"]); self.assertTrue(x["reasons"])
    def test_late_and_due_today_for_a_stated_date(self):
        """JOB-02 criterion JOB-3."""
        j = self.data["jobs"]
        self.assertEqual(([d["date"] for d in j["overdue"]],[d["date"] for d in j["due_today"]]),(["2027-01-03"],["2027-01-04"]))
        self.assertEqual(j["overdue"]+j["due_today"],j["due"])
        self.assertEqual(len({d["title"] for d in j["due"]}),2)
        for day,late,today in (("2027-01-02",0,0),("2027-01-03",0,1),("2027-01-05",2,1),("2027-01-06",3,0)):
            j = self.get("phone","apps?as_of="+day)["jobs"]
            self.assertEqual((j["as_of"],len(j["overdue"]),len(j["due_today"])),(day,late,today))
        for bad in ("20270104","2027-W01-1","2027-02-30","1999-12-31","2101-01-01","","private-text"):
            r = self.http.get("/v1/apps",params=dict(as_of=bad),headers={"Authorization":"Bearer "+self.tokens["phone"]})
            self.assertEqual(r.status_code,422,bad); self.assertNotIn(bad or "private-text",r.text)
        self.assertEqual(self.http.get("/v1/apps?as_of=bad").status_code,401,"Sign-in is checked first")
    def test_jobs_fit_profiles_and_report_answers_by_week(self):
        j = self.data["jobs"]
        self.assertTrue(all(set(x["profiles"])<={"specialist","analyst","finance"} for x in j["list"]))
        self.assertEqual([(w["applications"],w["answered"],w["rate_pct"]) for w in j["weeks"]],[(1,0,0)])
    def test_bills_runway_and_target(self):
        f = self.data["finance"]
        self.assertEqual({b["name"]:b["status"] for b in f["bills"]},dict(rent="paid",phone="missing",insurance="upcoming"))
        self.assertEqual(f["gig"]["actual_cents"],self.data["gigcheck"]["totals"]["spendableCents"])
        self.assertIsNone(f["runway"]["runway_days"])
    def test_a_part_paid_bill_leaves_its_rest_in_the_runway(self):
        import appviews
        before = self.data["finance"]["runway"]["lowest_cents"]   # phone, $40, not paid
        for cents,rest in ((1500,2500),(4000,0),(4500,0)):
            row = f"2026-12-20,-{cents/100:.2f},Phone plan\n"
            with mock.patch.object(appviews,"BANK",appviews.BANK+row): f = appviews.finance(0)
            self.assertEqual(f["runway"]["lowest_cents"],before+4000-cents-rest,cents)
    def test_gigcheck(self):
        g = self.data["gigcheck"]
        self.assertEqual((len(g["shifts"]),g["totals"]["spendableCents"]),(4,9271))
        self.assertEqual(sum(s["spendableCents"] for s in g["shifts"]),9271)
        self.assertEqual(len({s["id"] for s in g["shifts"]}),4)
        self.assertEqual([s["date"] for s in g["shifts"]],sorted((s["date"] for s in g["shifts"]),reverse=True))
    def test_finance(self):
        f = self.data["finance"]; r = f["reconciliation"]
        self.assertEqual(r["difference"],0); self.assertEqual(r["opening"]+sum(t["amount"] for t in f["transactions"]),r["calculated_ending"])
        self.assertEqual(len(f["transactions"]),4)
        self.assertNotIn("Gig",json.dumps(f["transactions"]),"Shifts are not bank transactions")
        self.assertLess(f["loan_extra"]["interest"],f["loan"]["interest"])
