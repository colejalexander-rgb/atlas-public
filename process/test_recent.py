"""Made-up memory lines only. Covers the parts of M3, M5 and M6 in SHARED-MEMORY.md that need no AI client."""
import contextlib, io, sys, tempfile, unittest, unittest.mock
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import recent

DAY = date(2027,1,10)
HEAD = "# Recent\n\nText above the list is ignored.\n\n"
A = "- 20270101-aaa | 2027-01-01 | projects | Cole via ChatGPT | The label for Project Fernwick is OTTER."
B = "- 20270102-bbb | 2027-01-02 | projects | Cole via Claude | The label for Project Fernwick is HERON. | replaces 20270101-aaa"


def states(*lines, today=DAY):
    return recent.view(*recent.read(HEAD+"\n".join(lines)),today)


class Recall(unittest.TestCase):
    def test_a_correction_from_the_other_assistant_wins_and_the_old_line_stays(self):
        self.assertEqual(states(A,B),{"20270101-aaa":"replaced","20270102-bbb":"current"})
        self.assertEqual(states(B,A),{"20270102-bbb":"current","20270101-aaa":"replaced"})   # order does not matter

    def test_guess_is_never_a_fact_and_cannot_replace_one(self):
        guess = A.replace("Cole via ChatGPT","guess by Claude").replace("aaa","ggg")
        self.assertEqual(states(guess)["20270101-ggg"],"unconfirmed")
        self.assertEqual(states(A,B.replace("Cole via Claude","guess by Claude")),{"20270101-aaa":"current","20270102-bbb":"unconfirmed"})

    def test_expired_the_day_after(self):
        line = A+" | until 2027-01-10"
        self.assertEqual(states(line)["20270101-aaa"],"current")
        self.assertEqual(states(line,today=date(2027,1,11))["20270101-aaa"],"expired")

    def test_an_expired_correction_does_not_bring_the_old_value_back(self):
        self.assertEqual(states(A,B+" | until 2027-01-05"),{"20270101-aaa":"replaced","20270102-bbb":"expired"})

    def test_two_corrections_of_one_line_are_both_held(self):
        got = states(A,B,B.replace("bbb","ccc").replace("HERON","LYNX"))
        self.assertEqual([got["20270102-bbb"],got["20270102-ccc"]],["conflict"]*2)
        settled = "- 20270103-ddd | 2027-01-03 | projects | Cole via Claude | It is LYNX. | replaces 20270102-ccc"
        also = "- 20270103-eee | 2027-01-03 | projects | Cole via Claude | Settled as LYNX. | forget 20270102-bbb"
        got = states(A,B,B.replace("bbb","ccc").replace("HERON","LYNX"),settled,also)
        self.assertEqual(got,{"20270101-aaa":"removed","20270102-bbb":"removed","20270102-ccc":"replaced","20270103-ddd":"current","20270103-eee":"note"})

    def test_forget_takes_the_whole_chain_out(self):
        gone = "- 20270104-fff | 2027-01-04 | projects | Cole via Claude | Removed when Cole asked. | forget 20270102-bbb"
        got = states(A,B,gone)
        self.assertEqual([got["20270101-aaa"],got["20270102-bbb"]],["removed"]*2)

    def test_one_id_with_two_texts(self):
        self.assertEqual(states(A,A.replace("OTTER","LYNX")),{"20270101-aaa":"conflict"})


class Save(unittest.TestCase):
    def add(self, text, line, *earlier):
        return recent.add(text,line,earlier,DAY)

    def test_replay_and_changed_replay(self):
        result,text = self.add(HEAD,A)
        self.assertEqual((result,text.count("OTTER")),("saved",1))
        self.assertEqual(self.add(text,A),("duplicate",text))
        self.assertEqual(self.add(text,A.replace("OTTER","LYNX")),("conflict",text))

    def test_second_writer_from_the_same_line_is_told(self):
        text = self.add(self.add(HEAD,A)[1],B)[1]
        self.assertEqual(self.add(text,B.replace("bbb","ccc").replace("HERON","LYNX")),("stale",text))

    def test_correct_restore_forget_then_import_again(self):
        text = self.add(self.add(HEAD,A)[1],B)[1]
        back = "- 20270103-rrr | 2027-01-03 | projects | Cole via ChatGPT | The label is OTTER again. | replaces 20270102-bbb"
        text = self.add(text,back)[1]
        self.assertEqual(recent.view(*recent.read(text),DAY)["20270103-rrr"],"current")
        text = self.add(text,"- 20270104-fff | 2027-01-04 | projects | Cole via Claude | Removed when Cole asked. | forget 20270103-rrr")[1]
        self.assertNotIn("current",recent.view(*recent.read(text),DAY).values())
        for old in (A,B,back): self.assertEqual(self.add(text,old),("duplicate",text))
        # The same after the lines were folded away into an earlier file.
        for old in (A,B,back): self.assertEqual(self.add(HEAD,old,text),("duplicate",HEAD))

    def test_refused_without_quoting(self):
        bad = {"short":"- 20270101-aaa | 2027-01-01 | x","date":A.replace("2027-01-01","2027-02-30"),"who":A.replace("Cole via ChatGPT","someone"),
               "unknown target":B,"ending":A+" | delete all","secret":A.replace("OTTER","ghp_"+"a1B2"*9),"long":A+"x"*500,"two":A+"\n"+B,"self":A+" | replaces 20270101-aaa"}
        for name,line in bad.items():
            with self.subTest(name),self.assertRaises(recent.Refused) as got: self.add(HEAD,line)
            self.assertNotIn("Fernwick",str(got.exception))

    def test_dropped_line_is_named(self):
        both = HEAD+A+"\n"+B+"\n"
        self.assertEqual(recent.lost(both,both),[])
        self.assertEqual(recent.lost(both,HEAD+A),["20270102-bbb"])
        self.assertEqual(recent.lost(both,HEAD+A+"\n"+B.replace("HERON","LYNX")),["20270102-bbb"])
        self.assertEqual(recent.lost(both,HEAD,[both]),[])   # folded, not lost

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"recent.md"; path.write_text(HEAD,encoding="utf-8")
            def run(command,line="",*more):
                out = io.StringIO()
                with unittest.mock.patch("sys.stdin",io.StringIO(line)),contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
                    return recent.main([command,str(path),*more,"--today","2027-01-10"]),out.getvalue()
            self.assertEqual(run("add",A),(0,"saved\n"))
            self.assertEqual(run("add",A),(0,"duplicate\n"))
            self.assertEqual(run("add",A.replace("OTTER","LYNX")),(1,"conflict\n"))
            self.assertEqual(run("add","nonsense")[0],2)
            code,text = run("view")
            self.assertEqual(code,0); self.assertIn("current: The label for Project Fernwick is OTTER.",text)
            path.unlink(); self.assertEqual(run("view")[0],2)   # unreadable is never reported as empty


if __name__=="__main__":
    unittest.main()
