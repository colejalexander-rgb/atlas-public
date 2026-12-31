import tempfile
import unittest
from pathlib import Path

import status

SPEC = "# A thing\n\n*Last edited 31 December 2026.*\n\n{}\n\n## JOB-1 v1\n\n1. A-1. *State: installed.*\n"


class Status(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root/"process"/"specs").mkdir(parents=True)

    def spec(self, line, name="JOB-1"):
        (self.root/"process"/"specs"/f"{name}.md").write_text(SPEC.format(line).replace("JOB-1",name),"utf8")

    def build(self): (self.root/status.LIST).write_text(status.built(self.root),"utf8")

    def test_the_repositorys_own_list_is_current(self):
        self.assertEqual([],status.problems())

    def test_a_row_says_what_waits(self):
        self.spec("*State: off. Waits for the owner's key.*")
        self.build()
        self.assertEqual([],status.problems(self.root))
        self.assertIn("| [JOB-1](specs/JOB-1.md) | A thing | off | The owner's key |",(self.root/status.LIST).read_text("utf8"))

    def test_a_changed_state_makes_the_list_old_and_a_changed_date_does_not(self):
        self.spec("*State: off.*")
        self.build()
        path = self.root/"process"/"specs"/"JOB-1.md"
        path.write_text(path.read_text("utf8").replace("31 December","30 December"),"utf8")
        self.assertEqual([],status.problems(self.root))
        self.spec("*State: installed.*")
        self.assertIn("out of date",status.problems(self.root)[0])

    def test_a_missing_unknown_or_second_state_is_refused(self):
        for line in ("","*State: soon.*","*State: off.*\n\n*State: installed.*","*State: off.*\n\n*state: installed*","*State: off. Waits for a|b.*","State: off."):
            self.spec(line)
            self.assertIn("JOB-1.md needs one line",status.problems(self.root)[0],line)

    def test_a_spec_without_a_title_or_number_is_refused_in_words(self):
        path = self.root/"process"/"specs"/"JOB-x.md"
        path.write_text("*State: off.*\n\n## x v1\n","utf8")
        self.assertIn("needs a title",status.problems(self.root)[0])

    def test_a_spec_of_an_unknown_area_is_refused(self):
        self.spec("*State: off.*","ZEBRA-1")
        self.assertIn("belongs to no area",status.problems(self.root)[0])


if __name__=="__main__": unittest.main()
