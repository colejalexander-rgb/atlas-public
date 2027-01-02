"""TICK-1 to TICK-3: which issues are tickets, what is never shown as current, and when GitHub is not asked. GitHub is made up."""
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
        real = httpx.Client
        def made_up(**how):
            def answer(request):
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
