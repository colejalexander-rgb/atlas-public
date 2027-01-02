"""SHOWN-5 in Chromium: where a real AI worked, every place says so, and nothing says that only the pretend one can."""
import sys, tempfile
from acceptance import OWNER
from browser_case import browser, comes, looks, picture, section, sideways, sign_in
import agents

problems = []
def expect(ok,what): problems.append(what) if not ok else None
ONLY = "Only the pretend AI has run so far"
with tempfile.TemporaryDirectory() as d, browser() as b:
    g = agents.Stage(d)
    try:
        url,ok = g.s.base,g.s.ok; errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
        for id in ("builder","checker"): ok("crew",dict(id=id,name=id.title(),duty="Does one thing.",part="staff",provider="claude")); ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
        def seen(): return page.get_by_text(ONLY,exact=False).locator("visible=true").first
        def work(id,**real):
            """One job, done and checked, with the word real or without it."""
            ok("tasks",dict(id=id,title=f"Sort {id}",agent="builder",needs_review=True)); lease = ok("workers/claim",dict(task_id=id,revision=1,adapter="claude",agent="builder",**real),token=g.worker)["lease_id"]
            ok("workers/finish",dict(lease_id=lease,outcome="passed",evidence="The test passed",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)),token=g.worker)
            ok(f"tasks/{id}/check",dict(revision=3,number=1,agent="checker",provider="claude",**real),token=g.reviewer); ok(f"tasks/{id}/review",dict(revision=3,number=1,commit="b"*40,verdict="approved",evidence="It is fine",agent="checker"),token=g.reviewer)
        def runs(name):
            page.locator(".topics").get_by_role("button",name=name,exact=True).click(); page.locator(".talk").get_by_text("Runs, ",exact=False).wait_for(); page.locator(".talk details").evaluate_all("n=>n.forEach(x=>x.open=true)"); return page.locator(".talk").inner_text()
        work("one"); sign_in(page,url,OWNER); section(page,"Agents"); seen().wait_for()
        expect(comes(lambda:"pretend AI" in runs("Builder"),True) and "real AI" not in runs("Builder"),"a pretend run: "+runs("Builder")); expect(comes(lambda:"pretend AI" in runs("Checker"),True),"a pretend check: "+runs("Checker"))
        work("two",real=True); ok("crew/checker/versions",dict(revision=2,instructions="Look twice")); ok("crew/checker/versions/1/opinion",dict(revision=3)); ok("opinions/1/begin",dict(provider="claude",real=True),token=g.reviewer); ok("opinions/1/say",dict(verdict="approved",evidence="Fine too"),token=g.reviewer)
        page.locator("#connect").click(); page.get_by_text("Signed in to Atlas").wait_for(); section(page,"Agents"); seen().wait_for(state="hidden")
        for width,theme in looks(page,(320,390,768,1440)):
            at = f"{width} {theme}"; section(page,"Agents")
            for name in ("Builder","Checker"):
                said = comes(lambda:(t := runs(name)).count("· real AI")==1 and t.count("· pretend AI")==1,True); expect(said is True,f"{name} {at}: {runs(name)}"); expect(not sideways(page),f"{name} {at} scrolls sideways")
            expect("by a real AI: It would approve it" in page.locator(".talk").inner_text(),f"the opinion {at}"); picture(page,f"real-ai-{width}-{theme}")
            section(page,"Work"); page.get_by_text("1 attempt by a real AI · 1 simulated attempt",exact=False).wait_for(); said = page.locator("#ws-content").inner_text()
            expect("claude · on · 3 real runs, the last one" in said,f"the provider {at}: {said[:1500]}")
            section(page,"Usage"); page.get_by_text("Agent work",exact=True).click() if not page.get_by_text("claude · real AI",exact=True).is_visible() else None; said = page.locator("#ws-content").inner_text()
            for want in ("claude · real AI\n1 of 1 passed","claude · pretend AI\n1 of 1 passed"): expect(want in said,f"{want} is missing {at}: {said[:1500]}")
            expect(ONLY not in page.locator("body").inner_text() and not sideways(page),f"Usage {at}")
        expect(not errors,"errors on the page: "+str(errors))
    finally: g.s.stop()
if problems: print("\n".join(problems)); sys.exit(1)
print("A real AI's run, check, opinion and use read as real at 4 widths in 2 themes")
