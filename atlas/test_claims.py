"""JOB-24, DRAFT-6: words of a draft that its source does not have. Every text is made up."""
import time, unittest
import claims
from claims import added, unsupported

SOURCE = "Answered about 30 customer tickets a week\nWrote SQL queries to find billing errors\nHelped write the team's troubleshooting guide at Sample Software"
def found(text,source=SOURCE,**more): return {w for _,w in unsupported(text,source,**more)}
class Claims(unittest.TestCase):
    def test_the_same_facts_pass(self):
        for text in ("I answered about 30 customer tickets a week.","At Sample Software I wrote SQL queries to find billing errors.","I helped write our team’s troubleshooting guide.","I answered thirty tickets a week."): self.assertEqual(set(),found(text),text)
    def test_numbers(self):
        for text,n in (("I answered 40 tickets","40"),("I cut errors by 30%","30%"),("I answered 3,000 tickets","3000"),("I answered 30k tickets","30000"),("I answered dozens of tickets","dozens"),("Tickets fell by half","half"),("I wrote twelve queries","twelve")): self.assertIn(n,found(text),text)
        self.assertEqual(set(),found("About 1,500 calls","1500 calls")); self.assertEqual(set(),found("Fell 5 percent","Fell 5%")); self.assertEqual(set(),found("one customer at a time","A customer at a time"))
    def test_names_and_tools(self):
        for text,w in (("I used Jira for tickets","Jira"),("I wrote queries in PostgreSQL","PostgreSQL"),("I know C++","C++"),("I worked at Epsilon Partners","Epsilon")): self.assertIn(w,found(text),text)
        self.assertIn("python",found("python was my main tool",skills=("python",))); self.assertIn("jira",found("Jira was my main tool",skills=("jira",))); self.assertNotIn("sql",found("I wrote sql queries",skills=("sql",)))
        self.assertEqual(set(),found("I am applying to Example Freight Co.",also="Example Freight Co.")); self.assertIn("Freight",found("I worked in Freight"))
    def test_papers_and_bigger_words(self):
        for text,w in (("I am certified","certified"),("I hold a bachelor's degree","degree"),("I led the team","led"),("I resolved 30 tickets a week","resolved"),("I have years of experience","years of"),("I managed tickets","managed")): self.assertIn(w,found(text),text)
        self.assertEqual(set(),found("I managed the desk","Manages the desk")); self.assertEqual(set(),found("I am certified","Certified in first aid"))
    def test_new_words_beside_the_own_line(self):
        self.assertEqual(["Found","against","accounts"],added("Found billing errors by writing SQL queries against accounts","Wrote SQL queries writing to find billing errors") ); self.assertEqual([],added("Answered 30 tickets","Answers 30 ticket"))
    def test_long_text_is_quick(self):
        for text in ("a"*60_000,"1,"*30_000,"A."*30_000," -"*30_000,"certif"*10_000): start = time.perf_counter(); unsupported(text,text[:100]); self.assertLess(time.perf_counter()-start,5,text[:8])
class Questions(unittest.TestCase):
    """DRAFT-3."""
    def test_the_owners_alone(self):
        for q in ("What are your salary expectations?","Desired pay","Are you legally authorized to work in the United States?","Will you now or in the future require visa sponsorship?","Do you have a disability?","Veteran status","Race/Ethnicity","Gender","What are your pronouns?","Have you ever been convicted of a felony?","Are you willing to undergo a background check?","Are you at least 18 years of age?","Date of birth","Are you bound by a non-compete?","WERE YOU EVER FIRED?","Do you hold a driver’s license?","What is your ideal pay?","Are you on OPT?","Are you a protected vet?","Base pay","What are you currently earning?","Are you a U.S. person?","Are you authorized for employment in the US?","Employment eligibility","What is your country of origin?",
            "Do you have any physical limitations?","Have you served in the U.S. Army?","DOB","Races","Are you Black or African American?","Have you ever pled guilty to an offense?","How much do you want to make?","Can you work in the United States?","What are your expectations on total comp?","Which country are you from?","Are you a member of a union?","Do you have the right to work here?"):
            with self.subTest(q): self.assertTrue(claims.sensitive(q))
        for q in ("Why do you want to work here?","Tell us about a hard problem you solved","How many years of SQL do you have?","When can you start?","Do you know Excel?","What is your background?","How much experience do you have with SQL?","Have you worked in health care?","Have you handled medical devices?","Have you worked with restricted data?","How do you pay attention to detail?","Have you run paid search campaigns?","What roles have you served in?","Why is this the right place to work?"):
            with self.subTest(q): self.assertFalse(claims.sensitive(q))
    def test_more_of_the_same(self):
        line = "Helped with 30 tickets a week in the greenhouse"
        for text,mark in (("Closed 30 tickets a week",("soft","Helped")),("Helped with 30 tickets a day",("more","a day")),("Helped with 30 tickets daily",("more","daily")),("Helped for a decade",("number","decade")),("Helped and won a prize",("more","won")),("Helped and passed the bar",("paper","the bar")),("Helped, and spearheaded tickets",("more","spearheaded"))):
            with self.subTest(text): self.assertIn(mark,claims.unsupported(text,line))
        for text in ("I helped with every ticket, always happy, over the years.","I supported 30 tickets a week, on Monday too.","I helped with 30 tickets each week."):
            with self.subTest(text): self.assertEqual([],claims.unsupported(text,line))
        for text in ("I closed 30 tickets a week, and I would love to help your team.","I closed 30 tickets a week. I helped with the rest."): self.assertEqual([("soft","Helped")],claims.unsupported(text,line))
        self.assertEqual([],claims.unsupported("I kept stock lists every week. Best regards","Kept stock lists every week\n"+line)); self.assertEqual([],claims.unsupported("I kept stock lists.","Kept stock lists\n"+line),"A line that nothing is taken from does not count")
    def test_one_question_in_two_spellings(self): self.assertEqual(claims.alike("When can you  start?"),claims.alike("WHEN can you start")); self.assertNotEqual(claims.alike("When can you start?"),claims.alike("Can you start now?"))
    def test_a_name_of_the_posting_counts_first_in_a_sentence_too(self): self.assertEqual([("name","Kubernetes")],claims.unsupported("Kubernetes is what I use.","I use Docker.",theirs={"Kubernetes"})); self.assertEqual([],claims.unsupported("Docker is what I use.","I use Docker.",theirs={"Docker"}))

if __name__=="__main__": unittest.main()
