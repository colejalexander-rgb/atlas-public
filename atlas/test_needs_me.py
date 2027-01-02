"""TICK-6 and TICK-7: what is listed as waiting on the owner, and what the phone is told. GitHub is made up."""
import json, unittest
from unittest.mock import patch
import needs_me, push, repo_tickets
from core import store
from test_repo_tickets import Case, issue, pull

class NeedsMe(Case):
    def setUp(self):
        super().setUp(); self.answers = [[]]
    def needs(self): return self.get("owner","repo-tickets")["needs"]
    def titles(self): return [w["title"] for w in self.needs()["waiting"]]
    def told(self):
        with store(False) as c: return [line for lines, in c.execute("SELECT lines FROM notices WHERE kind='needs' ORDER BY id") for line in json.loads(lines)]
    def switch(self,on): self.ok("owner","needs-me/notify",on=on)
    def review(self,id):
        with store() as c: c.execute("INSERT INTO tasks(id,title,revision,status,needs_review) VALUES(?,?,1,'review',0)",(id,"Task "+id))
    def waiting_pull(self,number): return pull(number,"Nothing",title=f"Waits for the owner: change {number}")

    def test_what_waits_is_listed_and_the_to_do_list_is_unknown(self):
        self.answers = [[issue(1),self.waiting_pull(2),pull(3,"x"),pull(4,"x",title="Waits for the owner: a stranger",who="stranger")]]
        self.review("a")
        with store() as c:
            c.execute("INSERT INTO approvals VALUES('p','phone','other','desktop',1,'waiting',?,?)",(self.clock,self.clock+600))
            c.execute("INSERT INTO tickets(agent,run,revision,body,state,at) VALUES('x',1,1,?,'proposed',?)",(json.dumps(dict(title="A proposal")),self.clock))
        d = self.needs()
        self.assertEqual(["Allow other desktop","Task a","A proposal","Waits for the owner: change 2"],[w["title"] for w in d["waiting"]])
        self.assertEqual(("unknown","current",[],False),(d["todo"]["state"],d["github"],d["unread"],d["notify"]["on"]))
        self.assertIn("key",d["todo"]["why"])

    def test_a_part_that_cannot_be_read_is_named(self):
        with patch.object(needs_me,"tasks",side_effect=ValueError): self.assertEqual(["tasks"],self.needs()["unread"])

    def test_off_nothing_is_told_and_github_is_not_asked(self):
        push.save({}); self.answers = [[self.waiting_pull(2)]]; self.review("a")
        needs_me.tick()
        self.assertEqual(([],[]),(self.told(),self.every))

    def test_each_new_thing_is_told_once_and_the_backlog_never(self):
        self.answers = [[self.waiting_pull(2)]]; self.review("a")
        self.switch(True); needs_me.tick()
        self.assertEqual([],self.told())
        self.review("b"); needs_me.tick(); needs_me.tick()
        self.assertEqual(["Task b"],self.told())
        self.answers = [[self.waiting_pull(2),self.waiting_pull(5)]]; self.clock += needs_me.BACKGROUND-1; asked = len(self.asked); needs_me.tick()
        self.assertEqual(asked,len(self.asked))
        self.clock += 1; needs_me.tick()
        self.assertEqual(["Task b","Waits for the owner: change 5"],self.told())

    def test_an_unread_source_neither_forgets_nor_repeats(self):
        self.answers = [[self.waiting_pull(2)]]; self.switch(True)
        import httpx
        self.answers = [httpx.Response(500)]; self.clock += needs_me.BACKGROUND; needs_me.tick()
        self.answers = [[self.waiting_pull(2)]]; self.clock += needs_me.BACKGROUND; needs_me.tick()
        self.assertEqual([],self.told())

    def test_off_and_on_again_starts_anew(self):
        self.switch(True); self.switch(False); self.review("a"); self.switch(True); needs_me.tick()
        self.assertEqual([],self.told())

    def test_only_the_owner_switches_it(self):
        self.scoped("phone","read"); self.assertEqual(403,self.post("phone","needs-me/notify",on=True).status_code)

    def test_such_a_notice_rings_under_its_own_title(self):
        said = json.loads(push.message([(1,0,"needs",json.dumps(["Task b"]))]))["notification"]
        self.assertEqual(("Atlas: waiting for you","Task b",False),(said["title"],said["body"],said["silent"]))

if __name__=="__main__": unittest.main()
