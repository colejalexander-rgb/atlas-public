"""LINE-02. The test of a design job: each design is a text that can be read in one sitting. That the job wrote nothing else is not asked here.
The computer that did the job looks at that itself, outside the sandbox (isolated.py)."""
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent/"docs/ai/designs"
EARLIER = FOLDER.parents[2]/"process/designs"     # a job given before 31 December 2026 still writes there
PARTS = ("Result","Today","Design","Not included","Steps","Risks","Way back")
MOST = 9000      # characters, about two pages

def lacks(text):
    """What is missing before a person can decide on this design, or None."""
    lines = [x.strip() for x in text.split("\n")]
    if not lines[0].startswith("# "): return "It does not begin with a title"
    if len(text)>MOST: return f"It has {len(text)} characters. At most {MOST} are two pages"
    heads = [x.lstrip("# 0123456789.").split(":")[0].casefold() for x in lines if x.startswith("## ")]
    if gone := [p for p in PARTS if p.casefold() not in heads]: return "It has no part named "+", ".join(gone)

class Designs(unittest.TestCase):
    def test_each_design_can_be_read_and_decided_on(self):
        for p in sorted(p for at in (FOLDER,EARLIER) for p in at.glob("*") if p.name!="README.md"):      # that one says what the folder is for
            with self.subTest(p.name): self.assertEqual(p.suffix,".md"); self.assertIsNone(lacks(p.read_text(encoding="utf-8")))
    def test_what_is_missing_is_named(self):
        whole = "# Show the age\n\n"+"".join(f"## {n}. {p}\n\nText.\n\n" for n,p in enumerate(PARTS,1))
        self.assertIsNone(lacks(whole)); self.assertIn("title",lacks("Show the age\n")); self.assertIn("named Risks",lacks(whole.replace("Risks","Chances"))); self.assertIn("two pages",lacks(whole+"x"*MOST)); self.assertIn("title",lacks(""))

if __name__=="__main__": unittest.main()
