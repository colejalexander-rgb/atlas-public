"""JOB-22: the list of local jobs is made as in the older app. Every name and figure here is made up."""
import json, socket, time, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import local, posting

CASES = json.loads((Path(__file__).parent/"local-cases.json").read_text(encoding="utf-8"))["cases"]
NOW = datetime(2026,12,31,12,tzinfo=timezone.utc)
def judged(x,settings=None):
    job = posting.Job(x.get("source","greenhouse"),x["id"],x["company"],x["title"],"https://example.invalid/1",description=x["description"],posted_at=x.get("posted_at"),salary_min=x.get("salary_min"),salary_max=x.get("salary_max"),salary_text=x.get("salary_text"))
    return local.judge(job,posting.Where(x["mode"],x["bucket"],.8,"",x["minutes"]),settings or posting.example(),NOW)
def case(id): return next(x for x in CASES if x["id"]==id)
def changed(**more): s = posting.example(); s["local"].update(more); return s

class Local(unittest.TestCase):
    def test_every_case(self):
        """NEAR-1."""
        self.assertGreater(sum(x["answer"] is not None for x in CASES),30); self.assertGreater(sum(x["answer"] is None for x in CASES),10)
        for x in CASES:
            with self.subTest(x["id"]):
                got = judged(x); got = got and {k:json.loads(got[k]) if k in ("reasons","signals") else got[k] for k in x["answer"] or ()}
                self.assertEqual(x["answer"],got)
    def test_the_sum_behind_every_score(self):
        """JOB-30."""
        s = posting.example()["local"]
        for x in CASES:
            with self.subTest(x["id"]):
                if not (got := judged(x)): continue
                job = posting.Job(x.get("source","greenhouse"),x["id"],x["company"],x["title"],"https://example.invalid/1",description=x["description"])
                parts,weights,why,total = local.explain(job,got,s)
                self.assertEqual(got["score"],total); self.assertAlmostEqual(total,sum(weights[k]*v for k,v in parts.items())/sum(weights.values()),delta=.051); self.assertEqual(local.PARTS.keys(),why.keys())
    def test_what_the_settings_change(self):
        """NEAR-2."""
        plain = case("plain"); self.assertIsNone(judged(plain,changed(hourly_floor=19.51,hourly_good=20))); self.assertIsNone(judged(plain,changed(commute_max=11))); self.assertIsNone(judged(plain,changed(off=["stall"]))); self.assertIsNone(judged(case("part-time"),changed(part_time=False)))
        self.assertIsNotNone(judged(case("kind-off"),changed(off=[]))); self.assertEqual(100,judged(case("near"),changed(weights=dict(pay=0,commute=1,schedule=0,stability=0,fast=0)))["score"])
        s = posting.example(); del s["local"]; self.assertIsNone(judged(plain,s)); self.assertIsNone(local.problem(s)); self.assertIs(s,posting.settings(s)); self.assertIsNone(local.problem(posting.example()))
    def test_a_part_that_does_not_fit(self):
        """NEAR-2."""
        for more,says in ((dict(hourly_floor=18),"above local.hourly_good"),(dict(kinds={}),"local.kinds needs"),(dict(kinds=dict(stall=[]),off=[]),"local.kinds.stall needs"),(dict(off=["zoo"]),"unknown kind: zoo"),(dict(exclude=["("]),"cannot be read"),(dict(exclude_in_posting=[""]),"matches any"),
                (dict(weights=dict(pay=0,commute=0,schedule=0,stability=0,fast=0)),"only zeros"),(dict(part_time=1),"true or false"),(dict(extra=1),"has unknown extra"),(dict(hourly_floor="15"),"must be a number")):
            with self.subTest(says): self.assertIn(says,local.problem(changed(**more)) or ""); self.assertRaises(ValueError,local.check,changed(**more)["local"]); posting.settings(changed(**more))
    def test_hostile_text(self):
        """NEAR-10."""
        with patch.object(socket,"socket",side_effect=AssertionError),patch("builtins.open",side_effect=AssertionError):
            for text in ("$1"*100_000,"1 "*100_000,"monday "*30_000," "*200_000,"temp-to-"*25_000,"\0\ud800"*1000,"20 - "*40_000):
                start = time.process_time(); judged(dict(case("plain"),description=text)); judged(dict(case("plain"),title="market stall "+text)); self.assertLess(time.process_time()-start,8)
if __name__=="__main__": unittest.main()
