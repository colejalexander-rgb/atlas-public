"""Made-up memory lines only. Covers the parts of M3, M5 and M6 in SHARED-MEMORY.md that need no AI client."""
import contextlib, io, re, sys, tempfile, unittest, unittest.mock
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import recent

DAY = date(2027,1,10)
HEAD = "# Recent\n\nText above the list is ignored.\n\n"
A = "- 20270101-aaa | 2027-01-01 | projects | Cole via ChatGPT | The label for Project Fernwick is OTTER."
B = "- 20270102-bbb | 2027-01-02 | projects | Cole via Claude | The label for Project Fernwick is HERON. | replaces 20270101-aaa"


def states(*lines, today=DAY):
    found,bad = recent.read(HEAD+"\n".join(lines))
    if bad: raise AssertionError(bad)
    return recent.view(found,today)


def line(key, text, who="Cole via Claude", end=""):
    return f"- 20270103-{key} | 2027-01-03 | projects | {who} | {text}{end and ' | '+end}"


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
        self.assertEqual(states(A,A.replace("OTTER","LYNX"),B),{"20270101-aaa":"replaced","20270102-bbb":"current"})   # a correction settles it

    def test_a_guess_forgets_nothing_and_rejecting_one_keeps_the_fact(self):
        self.assertEqual(states(A,line("ggg","Gone.","guess by Claude","forget 20270101-aaa"))["20270101-aaa"],"current")
        guess = line("ggg","It is HERON.","guess by Claude","replaces 20270101-aaa")
        got = states(A,guess,line("fff","Removed when Cole asked.",end="forget 20270103-ggg"))
        self.assertEqual([got["20270101-aaa"],got["20270103-ggg"]],["current","removed"])
        got = states(A,guess,line("ccc","Yes, HERON.",end="replaces 20270103-ggg"))   # confirmed by Cole
        self.assertEqual(got,{"20270101-aaa":"replaced","20270103-ggg":"replaced","20270103-ccc":"current"})

    def test_forgetting_the_first_line_takes_the_correction_too(self):
        got = states(A,B,line("fff","Removed when Cole asked.",end="forget 20270101-aaa"))
        self.assertEqual([got["20270101-aaa"],got["20270102-bbb"]],["removed"]*2)

    def test_half_settled_rivals_stay_a_conflict_and_an_expired_one_does_not_count(self):
        rival = B.replace("bbb","ccc").replace("HERON","LYNX")
        got = states(A,B,rival,line("ddd","It is LYNX.",end="replaces 20270102-ccc"))
        self.assertEqual([got["20270102-bbb"],got["20270103-ddd"]],["conflict"]*2)
        got = states(A,B,rival+" | until 2027-01-05")
        self.assertEqual([got["20270102-bbb"],got["20270102-ccc"]],["current","expired"])

    def test_order_of_two_forget_lines_does_not_matter(self):
        lines = (A,B,B.replace("bbb","ccc"),line("fff","Removed.",end="forget 20270101-aaa"),line("ggg","Removed.",end="forget 20270102-bbb"))
        for given in (lines,lines[:3]+lines[:2:-1]):
            got = states(*given)
            self.assertEqual({got[k] for k in ("20270101-aaa","20270102-bbb","20270102-ccc")},{"removed"})

    def test_a_guess_to_forget_is_only_shown_as_a_guess(self):
        guess = line("ggg","The cat note.","guess by Claude","forget household.md")
        self.assertEqual(states(guess),{"20270103-ggg":"unconfirmed"})
        self.assertEqual(recent.add(HEAD+line("ggg","Gone.","guess by Claude","forget 20270101-aaa"),A,(),DAY)[0],"saved")

    def test_a_folded_line_is_not_current(self):
        found,_ = recent.read(HEAD+A,HEAD+line("ccc","It is HERON.",end="replaces projects.md"))
        self.assertEqual(recent.view(found,DAY,{"20270101-aaa"}),{"20270101-aaa":"folded","20270103-ccc":"current"})

    def test_guesses_in_a_circle_end(self):
        got = states(line("aaa","One.","guess by Claude","replaces 20270103-bbb"),line("bbb","Two.","guess by Claude","replaces 20270103-aaa"),line("ccc","Two it is.",end="replaces 20270103-bbb"))
        self.assertEqual(got["20270103-ccc"],"current")

    def test_a_circle_is_a_conflict(self):
        got = states(line("aaa","One.",end="replaces 20270103-bbb"),line("bbb","Two.",end="replaces 20270103-aaa"))
        self.assertEqual(set(got.values()),{"conflict"})

    def test_a_topic_file_can_be_corrected_or_forgotten(self):
        got = states(line("aaa","Two cats.",end="replaces topics/household.md"),line("bbb","New car.",end="replaces household.md"),line("ccc","The trailer note.",end="forget household.md"))
        self.assertEqual(list(got.values()),["current","current","note"])

    def test_a_line_that_cannot_be_read_is_reported_and_hides_nothing(self):
        for bad in ("- 2027-01-01-aaa | 2027-01-01 | x | Cole via Claude | y","20270101-zz | 2027-01-01 | x | Cole via Claude | y","- just a thought",A.replace("aaa","zzz")+" | until March 2027",A.replace("aaa","zzz").replace("OTTER","A | B")):
            with self.subTest(bad):
                found,problems = recent.read(HEAD+bad+"\n"+B)
                self.assertIn("20270102-bbb",found); self.assertEqual(len(found),1)
                self.assertEqual(len(problems),1); self.assertTrue(problems[0][0].startswith("line 5 "))
                self.assertEqual(recent.lost(HEAD+bad+"\n"+B,HEAD+B),[problems[0][0]])   # dropping it is noticed too
        for fine in ("  "+A,A.replace("- ","* ",1),A[2:],A.replace("aaa","AAA"),A.replace("projects","topics/projects.md")):
            with self.subTest(fine): self.assertEqual(recent.read(HEAD+fine),recent.read(HEAD+A))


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
        self.assertEqual(recent.view(recent.read(text)[0],DAY)["20270103-rrr"],"current")
        text = self.add(text,"- 20270104-fff | 2027-01-04 | projects | Cole via Claude | Removed when Cole asked. | forget 20270103-rrr")[1]
        self.assertNotIn("current",recent.view(recent.read(text)[0],DAY).values())
        for old in (A,B,back): self.assertEqual(self.add(text,old),("removed",text))
        # The same after the lines were folded away into an earlier file without their text.
        folded = re.sub(r"(Cole via \w+) \| [^|\n]*",r"\1 | (removed) ",text)
        self.assertNotIn("OTTER",folded)
        for old in (A,B,back): self.assertEqual(self.add(HEAD,old,folded),("removed",HEAD))
        only = text.splitlines()[-1]   # and even when only the last line was kept
        self.assertEqual(self.add(HEAD,back,only),("removed",HEAD))

    def test_refused_without_quoting(self):
        bad = {"short":"- 20270101-aaa | 2027-01-01 | x","date":A.replace("2027-01-01","2027-02-30"),"who":A.replace("Cole via ChatGPT","someone"),
               "unknown target":B,"ending":A+" | delete all","secret":A.replace("OTTER","ghp_"+"a1B2"*9),"long":A+"x"*500,"two":A+"\n"+B,"self":A+" | replaces 20270101-aaa"}
        for name,line in bad.items():
            with self.subTest(name),self.assertRaises(recent.Refused) as got: self.add(HEAD,line)
            self.assertNotIn("Fernwick",str(got.exception))

    def test_a_forget_line_that_cannot_be_read_blocks_the_old_line(self):
        broken = HEAD+line("fff","Removed.",end="forget 20270101-aaa.")+"\n"
        with self.assertRaises(recent.Refused): self.add(broken,A)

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
            path.write_text(HEAD+A.replace("OTTER","résumé →")+"\n- odd",encoding="utf-8")
            code,text = run("view"); self.assertEqual(code,1); self.assertIn("résumé →",text); self.assertIn("cannot read: recent.md line 6",text)
            path.unlink(); self.assertEqual(run("view")[0],2)   # unreadable is never reported as empty


if __name__=="__main__":
    unittest.main()
