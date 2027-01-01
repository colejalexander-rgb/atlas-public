"""DASH-01 in Chromium: the JOB-02 sample from blocked to complete with made-up actors, then reopened by a new commit.
Four widths in both themes at each stage, a restart in the middle, and nothing left after disconnect."""
import json, tempfile, urllib.request
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

NEW = "b"*64
class Actor:
    n = 0
    def __init__(self,url,token): self.url,self.token = url,token
    def ask(self,path,**body):
        Actor.n += 1
        r = urllib.request.Request(self.url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"s{Actor.n}")).encode() if body else None,headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    def feature(self): return self.ask("features")["features"][0]
    def step(self,name,**body): f = self.feature(); return self.ask("features/JOB-02/"+name,**{"revision":f["revision"],"commit":f["commit"],**body})
def words(page): return page.locator("#ws-content").inner_text()
def open_it(page):
    section(page,"Development"); page.locator(".feature>summary",has_text="JOB-02").wait_for()
    if not page.get_by_text("How it hangs together").is_visible(): page.locator(".feature>summary",has_text="JOB-02").click()
    if not page.get_by_text("Agreed",exact=True).is_visible(): page.get_by_text("Everything recorded").click()
def check(page,name,*wants):
    for width,theme in looks(page):
        open_it(page); page.locator(".feature>summary",has_text=wants[0]).wait_for(); text = words(page)
        for want in wants: assert want in text,(name,width,theme,want)
        assert page.evaluate("[...document.querySelectorAll('.facts dd')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.textContent)")==[],(width,theme,"text leaves its box")
        assert not sideways(page),(name,width,theme); picture(page,f"features-{name}-{width}-{theme}")
    print(f"{name}: as expected at 4 widths in 2 themes")

with tempfile.TemporaryDirectory() as d, browser() as b:
    errors = []
    def visit(url): page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); return page
    with server(d) as url:
        page = visit(url); section(page,"Development"); page.get_by_text("No feature is recorded yet.").wait_for(); page.get_by_text("Add the JOB-02 sample").click()
        check(page,"blocked","in progress","No independent review yet","JOB-4 has no result yet","Expected: One overdue","Actual: 1 overdue","Deployment\nunknown","Observed cost\nunknown","The owner has not accepted this commit")
        owner = Actor(url,TOKEN); tokens = {n:owner.ask("identities",name=n,scopes=s)["token"] for n,s in (("sample-claude",["read","task"]),("sample-chatgpt",["read","review"]))}
        claude,chatgpt = (Actor(url,tokens[n]) for n in tokens)
        for k in ("JOB-4","JOB-5"): claude.step("check",criterion=k,status="pass",actual="Shown with made-up actors",evidence="atlas/smoke_features.py",environment="simulation")
        check(page,"evidence supplied","waiting for review","JOB-5","Shown with made-up actors")
        chatgpt.step("review",approved=True,evidence="docs/ai/specs/JOB-02.md")
        check(page,"reviewed","waiting for the owner","sample-chatgpt","Accept this commit")
        history = claude.feature()["history"]; page.close()
    with server(d) as url:   # the same database after a restart
        claude,chatgpt = (Actor(url,tokens[n]) for n in tokens)
        assert claude.feature()["history"]==history==chatgpt.feature()["history"],"Both assistants read the same history after a restart"
        page = visit(url); open_it(page); page.get_by_text("Accept this commit").click(); page.get_by_text("Mark complete").click(); page.locator(".feature>summary .state",has_text="complete").wait_for()
        check(page,"complete","complete","Nothing blocks completion","Deployment\nunknown")
        claude.step("commit",commit=NEW)
        check(page,"reopened","reopened","JOB-1 has a result for an older commit","The review was for an older commit","The owner has not accepted this commit")
        assert claude.feature()["history"][:len(history)]==history
        page.click("#disconnect"); assert words(page)=="" and not errors,errors
