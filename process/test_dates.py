"""Markdown files show when they were last edited, and an old date is noticed."""
import os, shutil, subprocess, tempfile, unittest
from datetime import date
from pathlib import Path
import dates

OLD,NEW = date(2026,12,28),date(2026,12,30)


class Dates(unittest.TestCase):
    def test_the_line_goes_under_the_title_once(self):
        text = dates.stamped("# T\n\nBody.\n",OLD)
        self.assertEqual("# T\n\n*Last edited 28 December 2026.*\n\nBody.\n",text)
        self.assertEqual(text.replace("28","30"),dates.stamped(text,NEW))
        self.assertEqual("# T\n\n*Last edited 28 December 2026.*\n\nTight.\n",dates.stamped("# T\nTight.\n",OLD))
        self.assertEqual("@A.md\n\n*Last edited 28 December 2026.*\n",dates.stamped("@A.md\n",OLD))
        hidden = dates.stamped("Fill in.\n",OLD,True)
        self.assertEqual("<!-- Last edited 28 December 2026 -->\nFill in.\n",hidden)
        self.assertEqual(OLD,dates.day(hidden))

    def test_no_date_or_an_impossible_one(self):
        self.assertIsNone(dates.day("# T\n\nLast edited soon.\n"))
        self.assertIsNone(dates.day("# T\n\n*Last edited 31 February 2026.*\n"))

    @unittest.skipUnless(shutil.which("git"),"needs git")
    def test_an_edit_needs_a_new_date_and_a_date_alone_is_no_edit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            env = {**os.environ,"GIT_AUTHOR_DATE":"2026-12-28T12:00:00-05:00","GIT_COMMITTER_DATE":"2026-12-28T12:00:00-05:00"}
            def git(*a): subprocess.run(["git","-c","user.name=t","-c","user.email=t@example.com","-c","commit.gpgsign=false",*a],cwd=d,env=env,check=True,capture_output=True)
            def put(name,text):
                (root/name).parent.mkdir(parents=True,exist_ok=True); (root/name).write_text(text,"utf8",newline="\n")
            git("init","-q")
            put("a.md","# A\nOne.\n"); put("b.md",dates.stamped("# B\n\nOne.\n",OLD))
            put("process/BRIEF.md","# Brief\nDate 2026-12-28\n"); put("process/handoffs/x-20261228.md","ID: x\n")
            git("add","."); git("commit","-q","-m","one"); git("update-ref","refs/remotes/origin/main","HEAD")
            self.assertEqual(["a.md"],[p.split()[0] for p in dates.problems(root,NEW)])
            put("a.md",dates.stamped((root/"a.md").read_text("utf8"),OLD))
            self.assertEqual([],dates.problems(root,NEW),"adding only the date is not an edit")
            put("b.md",dates.stamped("# B\n\nTwo.\n",OLD))
            self.assertEqual(["b.md"],[p.split()[0] for p in dates.problems(root,NEW)])
            put("process/handoffs/undated.md","ID: undated\n"); put("new.md","# New\n")
            self.assertEqual(["b.md","new.md","process/handoffs/undated.md"],sorted(p.split()[0] for p in dates.problems(root,NEW)))
            (root/"process/handoffs/undated.md").unlink()
            dates.write(root,NEW)
            self.assertEqual([],dates.problems(root,NEW))
            self.assertEqual([OLD,NEW,NEW],[dates.day((root/n).read_text("utf8")) for n in ("a.md","b.md","new.md")])
            self.assertEqual("# Brief\nDate 2026-12-28\n",(root/"process/BRIEF.md").read_text("utf8"))
            git("add","."); git("commit","-q","-m","two")
            self.assertEqual([],dates.problems(root,date(2027,1,5)),"a committed file keeps the day it was edited")


if __name__=="__main__": unittest.main()
