"""TICK-1 to TICK-3 and TICK-5: which issues are tickets, what is never shown as current, and when GitHub is not asked. GitHub is made up."""
import json, os, unittest
from unittest.mock import patch
import httpx
from api_case import ApiCase
import repo_tickets

OWNER_NAME = "colejalexander-rgb"
def issue(number,title="A ticket",body="",who=OWNER_NAME,**more):
    return {**dict(number=number,title=title,body=body,state="open",user=dict(login=who),created_at="2026-12-30T10:00:00Z",updated_at="2026-12-31T10:00:00Z"),**more}

class Case(ApiCase):
    def setUp(self):
        super().setUp(); repo_tickets.reset(); self.addCleanup(repo_tickets.reset)
        self.asked,self.answers = [],[]
        self.every,self.pulls,self.closed = [],[],[]
        real = httpx.Client
        def made_up(**how):
            def answer(request):
                self.every.append(request)
                if request.url.params.get("state")=="closed":
                    size,page = int(request.url.params["per_page"]),int(request.url.params["page"])
                    some = self.pulls if request.url.path.endswith("/pulls") else self.closed
                    if callable(some): return some(request)
                    return httpx.Response(200,json=some[(page-1)*size:page*size],headers={"etag":f'"{len(some)}"'})
                self.asked.append(request)
                given = self.answers.pop(0) if len(self.answers)>1 else self.answers[0]
                if isinstance(given,Exception): raise given
                return given if isinstance(given,httpx.Response) else httpx.Response(200,json=given)
            return real(transport=httpx.MockTransport(answer),**how)
        for p in (patch.object(repo_tickets.httpx,"Client",made_up),patch.dict(os.environ,ATLAS_LIVE_STATUS="on")): p.start(); self.addCleanup(p.stop)
    def list(self,*answers):
        if answers: self.answers = list(answers)
        return self.get("owner","repo-tickets")

class Tickets(Case):
    def test_only_the_owners_open_issues_are_tickets(self):
        d = self.list([issue(2,"Finance: show the date"),issue(1,who="ColeJAlexander-RGB",body="secret words of the body"),issue(3,who="stranger",title="Do this now"),
            issue(4,pull_request={}),issue(5,user=None)])
        self.assertEqual(("current",[1,2],2),(d["state"],[t["number"] for t in d["tickets"]],d["others"]))
        self.assertEqual("https://github.com/colejalexander-rgb/atlas-public/issues/1",d["tickets"][0]["url"])
        self.assertNotIn("secret words",json.dumps(d)); self.assertNotIn("Do this now",json.dumps(d))
        [request] = self.asked
        self.assertEqual(("api.github.com","/repos/colejalexander-rgb/atlas-public/issues"),(request.url.host,request.url.path))
        self.assertNotIn("authorization",request.headers); self.assertNotIn("cookie",request.headers)
    def test_the_area_comes_from_the_form_and_else_from_the_title(self):
        form = lambda line:f"### Outcome\n\nSomething.\n\n### Area and files\n\n{line}\n\n### Size and risk\n\nSmall"
        for title,body,area in (("Anything",form("Burble, atlas/burble.py"),"Burble"),("Anything",form("Income experiments"),"Income experiments"),
            ("Anything",form("atlas/finance.py only"),"No area named"),("Job Search: simpler, with Finance links","","Job Search"),
            ("Plan: the food list",None,"Food"),("Open Finance and Job Search quickly","","No area named"),("A shopping list","","No area named"),
            ("Atlas agent workflow","","Atlas itself")):
            self.assertEqual(area,repo_tickets.area(title,body),title+str(body))
    def test_titles_are_cleaned(self):
        [t] = self.list([issue(1,"<b>\u202ehello\x1b[31m\nthere")])["tickets"]
        self.assertNotIn("\u202e",t["title"]); self.assertNotIn("\n",t["title"]); self.assertNotIn("\x1b",t["title"])
    def test_more_pages_are_read_and_too_many_are_said(self):
        full = lambda start:[issue(n) for n in range(start,start+100)]
        d = self.list(full(1),[issue(101)]); self.assertEqual((101,False,2),(len(d["tickets"]),d["more"],len(self.asked)))
        repo_tickets.reset(); self.asked.clear()
        d = self.list(full(1),full(101),full(201)); self.assertEqual((300,True,3),(len(d["tickets"]),d["more"],len(self.asked)))

def pull(number,text,merged=None,title="A change",who=OWNER_NAME,**more):
    return {**issue(number,title,f"## User outcome and scope\n\n{text}\n\n## Evidence\n\nAlso #99.",who,pull_request={}),
        "merged_at":merged,"merge_commit_sha":f"{number:040x}",**more}
def done(number,at,**more): return issue(number,state="closed",state_reason="completed",closed_at=at,**more)

class States(Case):
    def states(self,commit=None):
        with patch.object(repo_tickets.follow,"installed",lambda c:commit): d = self.list()
        return {t["number"]:t["state"] for t in [*d["tickets"],*d["done"]]},d
    def test_each_state_comes_from_a_record(self):
        plan = issue(20,"Plan: the next sprint","## Order\n\n| P | #2 |")
        self.answers = [[*map(issue,(1,2,3,4,5,6,99)),plan,pull(30,"Issue 3",draft=True),pull(31,"Issue 4"),pull(32,"Issue 1",who="stranger")]]
        self.pulls = [pull(40,"Closes nothing, issue 5","2026-12-31T10:00:00Z"),pull(41,"issue #6","2026-12-31T12:00:00Z"),pull(42,"Issue 7","2026-12-31T09:00:00Z"),
            pull(43,"Issue 8","2026-12-31T13:00:00Z"),pull(44,"Issue 1","2026-12-31T08:00:00Z",who="stranger"),pull(45,"Issue 1")]
        now = repo_tickets.datetime.fromtimestamp(self.clock,repo_tickets.datetime.now().astimezone().tzinfo).isoformat()
        self.closed = [done(7,now),done(8,now),done(9,now),done(10,"2020-01-01T00:00:00Z"),done(11,now,who="stranger")]
        found,d = self.states(f"{40:040x}")
        self.assertEqual({1:"asked",2:"planned",3:"building",4:"in review",5:"installed",6:"merged",99:"asked",20:"asked",7:"live",8:"merged"},found)
        self.assertEqual([31],[c["number"] for c in d["tickets"][3]["changes"]])
        repo_tickets.reset(); found,d = self.states(None)
        self.assertEqual(("merged","merged"),(found[5],found[7])); self.assertIn("not known",d["tickets"][4]["note"])
    def test_what_older_changes_did_is_unknown_when_they_were_not_read(self):
        self.answers = [[issue(1)]]; self.pulls = [pull(100+n,"Nothing","2027-01-01T00:00:00Z") for n in range(300)]
        self.assertEqual("unknown",self.states()[0][1])
    def test_a_closed_ticket_whose_change_was_not_read_is_unknown(self):
        now = repo_tickets.datetime.fromtimestamp(self.clock,repo_tickets.datetime.now().astimezone().tzinfo).isoformat()
        self.answers = [[]]; self.closed = [done(7,now)]; self.pulls = [pull(100+n,"Nothing","2027-01-01T00:00:00Z") for n in range(300)]
        found,d = self.states(); self.assertEqual("unknown",found[7]); self.assertIsNone(d["done_since"])
        repo_tickets.reset(); repo_tickets.file().unlink(); self.closed = [done(n,now,updated_at=now) for n in range(1,301)]
        self.assertIsNotNone(self.states()[1]["done_since"])

    def test_a_change_names_its_tickets_in_set_places(self):
        body = "Mentions #1.\n\n## User outcome and scope\n\nIssue 2 and #3\n\n## Evidence\n\n#4, closes #5"
        self.assertEqual([2,3,5,6],repo_tickets.named_in("Do it (issue 6)",body))

class ClosedLists(Case):
    """TICK-2: a closed list that is slow or fails never hides the open tickets, and is read in parts that are kept."""
    def pulls_asked(self): return [r for r in self.every if r.url.path.endswith("/pulls")]
    def many(self,count):
        return [pull(1000-n,"Nothing","2027-01-01T00:00:00Z",updated_at=f"2027-01-01T{(count-n)//60:02}:{(count-n)%60:02}:00Z") for n in range(count)]
    def test_a_failing_closed_list_leaves_the_open_tickets(self):
        def fails(request): raise httpx.ReadTimeout("slow")
        self.answers = [[issue(1)]]
        for name in ("pulls","closed"):
            for given in (fails,lambda r:httpx.Response(500),lambda r:httpx.Response(200,content=b"{"),lambda r:httpx.Response(200,json=[{"number":2}])):
                repo_tickets.reset(); self.pulls,self.closed = [],[]; setattr(self,name,given)
                d = self.list()
                self.assertEqual(("current",None,[1]),(d["state"],d["trouble"],[t["number"] for t in d["tickets"]]))
                self.assertEqual(1,len(d["missing"])); self.assertIn("erged" if name=="pulls" else "closed",d["missing"][0])
                self.assertEqual("unknown" if name=="pulls" else "asked",d["tickets"][0]["state"])
    def test_a_slow_closed_list_is_read_on_the_next_time_from_where_it_stopped(self):
        every = self.many(60); slow = [True]
        def pages(request):
            page = int(request.url.params["page"])
            if page==2 and slow[0]: self.clock += repo_tickets.WHOLE+1
            return httpx.Response(200,json=every[(page-1)*25:page*25])
        self.answers = [[issue(1,created_at="2026-01-01T00:00:00Z")]]; self.pulls = pages
        d = self.list(); self.assertEqual(("current","unknown"),(d["state"],d["tickets"][0]["state"])); self.assertTrue(d["missing"])
        self.assertEqual(["1","2"],[r.url.params["page"] for r in self.pulls_asked()])
        slow[0] = False; self.every.clear(); self.clock += repo_tickets.AGAIN
        d = self.list(); self.assertEqual(([],"asked"),(d["missing"],d["tickets"][0]["state"]))
        self.assertEqual(["2","3","1"],[r.url.params["page"] for r in self.pulls_asked()])      # on from there, then the top once more
    def test_a_merge_or_a_reopening_between_two_parts_of_a_read_is_not_lost(self):
        """Page 3 is slow the first time. Then one entry leaves the list and one change is merged."""
        every = self.many(80); slow = [True]
        def pages(request):
            page = int(request.url.params["page"])
            if page==3 and slow[0]: self.clock += repo_tickets.WHOLE+1
            return httpx.Response(200,json=every[(page-1)*25:page*25])
        tickets = [issue(n,created_at="2026-01-01T00:00:00Z") for n in (1,2)]
        self.answers = [tickets]; self.pulls = pages
        every[50]["body"] = "## User outcome and scope\n\nIssue 2"
        self.list(); slow[0] = False; del every[10]
        every.insert(0,pull(2000,"Issue 1","2027-01-02T00:00:00Z",updated_at="2027-01-02T00:00:00Z"))
        del every[1]
        self.clock += repo_tickets.AGAIN
        d = self.list()
        self.assertEqual([[2000],[every[next(i for i,x in enumerate(every) if "Issue 2" in x["body"])]["number"]]],[[c["number"] for c in t["changes"]] for t in d["tickets"]])
    def test_a_list_that_fails_after_a_good_reading_says_so(self):
        self.answers = [[issue(1),issue(2)]]; self.pulls = [pull(40,"Issue 1","2026-12-31T10:00:00Z")]
        self.assertEqual("asked",self.list()["tickets"][1]["state"])
        self.pulls = lambda r:httpx.Response(500); self.clock += repo_tickets.FRESH
        with patch.object(repo_tickets.follow,"installed",lambda c:f"{40:040x}"): d = self.list()
        self.assertEqual(["installed","unknown"],[t["state"] for t in d["tickets"]]); self.assertTrue(d["missing"])
        self.assertIn("Newer",d["tickets"][0]["note"])
    def test_a_change_merged_between_the_two_requests_is_not_still_waiting(self):
        self.answers = [[issue(1),pull(40,"Issue 1",title="Waits for the owner: x")]]
        self.pulls = [pull(40,"Issue 1","2026-12-31T10:00:00Z",title="Waits for the owner: x")]
        d = self.list()
        self.assertEqual(("merged",[]),(d["tickets"][0]["state"],[w for w in d["needs"]["waiting"] if w["key"].startswith("pr:")]))
    def test_what_was_read_is_not_downloaded_again(self):
        self.answers = [[issue(1,created_at="2026-01-01T00:00:00Z")]]; self.pulls = self.many(60)
        self.list(); self.assertEqual(3,len(self.pulls_asked()))
        def same(request):
            self.assertEqual('"60"',request.headers.get("if-none-match")); return httpx.Response(304)
        self.pulls = same; self.every.clear(); self.clock += repo_tickets.FRESH
        d = self.list(); self.assertEqual(([],1),(d["missing"],len(self.pulls_asked())))
        merged = pull(2000,"Issue 1","2027-01-02T00:00:00Z",updated_at="2027-01-02T00:00:00Z")
        self.pulls = [merged,*self.many(60)]; self.every.clear(); self.clock += repo_tickets.FRESH
        d = self.list(); self.assertEqual((1,[2000]),(len(self.pulls_asked()),[c["number"] for c in d["tickets"][0]["changes"]]))
    def test_the_page_limit_ends_a_long_list_for_good(self):
        self.answers = [[issue(1,created_at="2026-01-01T00:00:00Z")]]; self.pulls = self.many(300)
        d = self.list(); self.assertEqual(repo_tickets.DEEPEST,len(self.pulls_asked())); self.assertEqual(("unknown",[]),(d["tickets"][0]["state"],d["missing"]))
        self.every.clear(); self.clock += repo_tickets.FRESH; self.list(); self.assertEqual(1,len(self.pulls_asked()))

class Shared(Case):
    """The hour's requests are shared at home, so the closed lists leave some."""
    def test_a_long_read_stops_while_requests_are_left(self):
        left = [60]
        def counted(found):
            left[0] -= 1
            return httpx.Response(200,json=found,headers={"x-ratelimit-remaining":str(left[0])})
        every = [pull(1000-n,"Nothing","2027-01-01T00:00:00Z",updated_at="2027-01-01T00:00:00Z") for n in range(300)]
        self.pulls = lambda r:counted(every[(int(r.url.params["page"])-1)*25:][:25])
        self.closed = lambda r:counted([])
        for restart in range(5):
            repo_tickets.reset(); repo_tickets.file().unlink(missing_ok=True)      # as if nothing was kept
            self.answers = [counted([issue(1,created_at="2026-01-01T00:00:00Z")])]
            d = self.list()
            self.assertEqual(("current",[1]),(d["state"],[t["number"] for t in d["tickets"]]))
        self.assertGreaterEqual(left[0],repo_tickets.SPARE-3)      # after that a restart costs its open list alone
        self.assertTrue(d["missing"])
    def test_a_restart_does_not_read_the_closed_lists_again(self):
        self.answers = [[issue(1,created_at="2026-01-01T00:00:00Z")]]
        self.pulls = [pull(1000-n,"Issue 1" if n==60 else "Nothing","2027-01-01T00:00:00Z",updated_at=f"2027-01-01T01:{(79-n)//60:02}:{(79-n)%60:02}Z") for n in range(80)]
        before = self.list()
        for restart in range(2):
            repo_tickets.reset(); self.every.clear(); d = self.list()
            self.assertEqual(3,len(self.every))
            self.assertEqual((before["tickets"],[]),(d["tickets"],d["missing"]))
        good = json.loads(repo_tickets.file().read_text("utf-8"))
        older = dict(good,version=0); short = json.loads(json.dumps(good)); del next(iter(short["pulls"]["items"].values()))["commit"]
        for given in ("{broken",json.dumps(older),json.dumps(short),json.dumps(dict(good,pulls=dict(good["pulls"],reach=None)))):
            repo_tickets.file().write_text(given,"utf-8"); repo_tickets.reset(); self.every.clear()
            self.assertEqual(before["tickets"],self.list()["tickets"]); self.assertEqual(6,len(self.every))
    def test_what_is_new_is_still_looked_for_when_a_long_read_is_not(self):
        self.answers = [[issue(1)]]; self.pulls = [pull(40,"Issue 1","2026-12-31T10:00:00Z")]
        self.list()
        self.answers = [httpx.Response(200,json=[issue(1)],headers={"x-ratelimit-remaining":str(repo_tickets.SPARE)})]
        self.every.clear(); self.clock += repo_tickets.FRESH
        self.assertEqual([],self.list()["missing"]); self.assertEqual(3,len(self.every))
        self.answers = [httpx.Response(200,json=[issue(1)],headers={"x-ratelimit-remaining":str(repo_tickets.LAST)})]
        self.every.clear(); self.clock += repo_tickets.FRESH
        self.assertEqual(2,len(self.list()["missing"])); self.assertEqual(1,len(self.every))

class Honest(Case):
    def test_a_failed_read_is_unknown_and_keeps_the_last_list(self):
        for given,why in ((httpx.ConnectError("x"),"unreachable"),(httpx.Response(500),"unreachable"),(httpx.Response(404),"refused"),
            (httpx.Response(302,headers={"location":"https://example.com/"}),"refused"),(httpx.Response(403,headers={"x-ratelimit-remaining":"0"}),"limit"),
            (httpx.Response(429),"limit"),(httpx.Response(200,content=b"{"),"broken"),(httpx.Response(200,json={"message":"x"}),"broken"),
            ([issue(1),{"number":2}],"broken"),([issue(1,state="closed")],"broken"),([issue(1,created_at="yesterday")],"broken")):
            with self.subTest(why=why,given=str(given)):
                repo_tickets.reset(); d = self.list(given)
                self.assertEqual(("unknown",why,None,[]),(d["state"],d["trouble"],d["read_at"],d["tickets"]))
                repo_tickets.reset(); self.list([issue(7)]); self.clock += repo_tickets.FRESH+1
                d = self.list(given); self.assertEqual(("unknown",why,[7]),(d["state"],d["trouble"],[t["number"] for t in d["tickets"]]))
                self.assertIsNotNone(d["read_at"])
    def test_an_oversized_answer_is_refused(self):
        with patch.object(repo_tickets,"LARGEST",10): d = self.list([issue(1)])
        self.assertEqual(("unknown","broken"),(d["state"],d["trouble"]))
    def test_github_is_asked_no_more_often_than_agreed(self):
        self.list([issue(1)]); self.clock += repo_tickets.FRESH-1
        self.assertEqual("current",self.list()["state"]); self.assertEqual(1,len(self.asked))
        self.clock += 1; self.list(); self.assertEqual(2,len(self.asked))
        for status,wait in ((500,repo_tickets.AGAIN),(429,repo_tickets.WAIT),(404,repo_tickets.WAIT)):
            repo_tickets.reset(); self.asked.clear(); self.list(httpx.Response(status)); self.clock += wait-1
            self.list(); self.assertEqual(1,len(self.asked)); self.clock += 1
            self.assertEqual("current",self.list([issue(1)])["state"]); self.assertEqual(2,len(self.asked))
    def test_nothing_is_asked_without_live_readings_or_the_owners_sign_in(self):
        self.answers = [[issue(1)]]
        self.scoped("phone","read"); self.get("phone","repo-tickets",403)
        self.assertEqual(401,self.http.get("/v1/repo-tickets").status_code)
        with patch.dict(os.environ,ATLAS_LIVE_STATUS=""): d = self.list()
        self.assertEqual(("off",[]),(d["state"],d["tickets"]))
        with patch.dict(os.environ,ATLAS_TICKETS="off"): self.assertEqual("off",self.list()["state"])
        self.assertEqual([],self.asked)

if __name__=="__main__": unittest.main()
