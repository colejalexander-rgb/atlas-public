"""TICK-6 and TICK-7: what is listed as waiting on the owner, and what the phone is told. GitHub is made up."""
import json, threading, unittest
from unittest.mock import patch
import needs_me, push, repo_tickets
from core import store
from test_repo_tickets import Case, issue, pull

TASK = "Started waiting for you: a task. See Development"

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
        self.assertEqual([TASK],self.told())
        self.answers = [[self.waiting_pull(2),self.waiting_pull(5)]]; self.clock += needs_me.BACKGROUND-1; asked = len(self.asked); needs_me.tick()
        self.assertEqual(asked,len(self.asked))
        self.clock += 1; needs_me.tick()
        self.assertEqual([TASK,"Started waiting for you: a pull request. See Development"],self.told())

    def test_an_unread_source_neither_forgets_nor_repeats(self):
        self.answers = [[self.waiting_pull(2)]]; self.switch(True)
        import httpx
        self.answers = [httpx.Response(500)]; self.clock += needs_me.BACKGROUND; needs_me.tick()
        self.answers = [[self.waiting_pull(2)]]; self.clock += needs_me.BACKGROUND; needs_me.tick()
        self.assertEqual([],self.told())

    def heard(self,holds,behind=1,pull=None,at=0):
        said = dict(installed="a"*40,newest=f"{behind:040x}",behind=behind,news=[],checks="passed",holds=holds,step="idle",trouble=None,last=None)
        with store() as c: c.execute("UPDATE updates SET heard=?,report=?,asked=?,pull=?",(self.clock+at,json.dumps(said),pull and self.clock,pull and json.dumps(pull)))

    def test_an_update_is_told_once_and_a_silent_updater_is_unread(self):
        self.heard([]); self.switch(True)
        self.heard(["data"]); needs_me.tick(); self.heard(["data"],behind=2); needs_me.tick()
        self.heard(["data"],at=-3600); self.assertEqual(["updates"],self.needs()["unread"]); needs_me.tick()
        self.heard(["data"],behind=3); needs_me.tick()
        self.assertEqual(["Started waiting for you: an update. See Development"],self.told())
        self.heard(["data"],pull=dict(commit=None,accept=["data"])); self.assertEqual([],self.titles())

    def test_a_job_that_is_out_of_tries_counts_while_a_mode_holds_it(self):
        held = dict(status="ready",waits="Gaming",max_attempts=1,attempts=1,title="Task",agent="x")
        with store() as c: c.execute("INSERT INTO tasks(id,title,revision,status) VALUES('a','Task',1,'ready')")
        with patch.object(needs_me.core,"task",lambda c,id:held): self.assertEqual(["Task"],self.titles())

    def test_a_notice_that_could_not_be_stored_is_tried_again(self):
        self.switch(True); self.review("a")
        with patch.object(needs_me,"words",side_effect=OSError):
            with self.assertRaises(OSError): needs_me.tick()
        needs_me.tick(); self.assertEqual([TASK],self.told())

    def test_a_look_that_waits_for_another_write_leaves_the_phones_free(self):
        self.switch(True); self.review("a")
        writing,done = threading.Event(),threading.Event()
        def write():
            with store(): writing.set(); done.wait(20)
        other = threading.Thread(target=write); other.start(); writing.wait(5)
        look = threading.Thread(target=needs_me.tick); look.start(); look.join(1)
        free = push._lock.acquire(timeout=1)
        if free: push._lock.release()
        done.set(); other.join(); look.join()
        self.assertTrue(free); self.assertEqual([TASK],self.told())

    def test_what_already_waits_at_github_when_switched_on_is_not_told(self):
        self.list(); self.answers = [[self.waiting_pull(2)]]; self.switch(True)
        self.clock += needs_me.BACKGROUND; needs_me.tick()
        self.assertEqual([],self.told())

    def test_a_failed_reading_at_the_press_keeps_the_last_list_and_its_time(self):
        import httpx
        self.answers = [[issue(1)]]; read = self.list()["read_at"]
        self.answers = [httpx.Response(500)]; self.switch(True)
        d = self.list(); self.assertEqual((read,"unknown",[1]),(d["read_at"],d["state"],[t["number"] for t in d["tickets"]]))

    def test_a_look_that_finds_nothing_new_any_more_stores_nothing(self):
        self.switch(True); self.review("a")
        first = needs_me.compared
        answers = iter([lambda k,n:first(k,n),lambda k,n:first(dict(k,seen={}),n)])
        with patch.object(needs_me,"compared",lambda k,n:next(answers)(k,n)): needs_me.tick()
        with store(False) as c: self.assertEqual(0,c.execute("SELECT count(*) FROM notices").fetchone()[0])

    def test_a_failed_reading_is_not_tried_again_for_half_an_hour(self):
        import httpx
        self.switch(True); self.answers = [httpx.Response(500)]; self.clock += needs_me.BACKGROUND; needs_me.tick()
        asked = len(self.asked); self.clock += needs_me.BACKGROUND-1; needs_me.tick()
        self.assertEqual(asked,len(self.asked))

    def test_off_and_on_again_starts_anew(self):
        self.switch(True); self.switch(False); self.review("a"); self.switch(True); needs_me.tick()
        self.assertEqual([],self.told())

    def test_only_the_owner_switches_it(self):
        self.scoped("phone","read"); self.assertEqual(403,self.post("phone","needs-me/notify",on=True).status_code)

    def test_such_a_notice_rings_under_its_own_title(self):
        said = json.loads(push.message([(1,0,"needs",json.dumps(["Task b"]))]))["notification"]
        self.assertEqual(("Atlas: waiting for you","Task b",False),(said["title"],said["body"],said["silent"]))

if __name__=="__main__": unittest.main()
