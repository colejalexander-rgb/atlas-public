"""ORBIT-01, ORB-10 to ORB-12 in Chromium: a feature's progress, how it hangs together, and the made-up walkthrough from
the plan to an unknown deployment and back, at seven widths in two themes."""
import sys, tempfile
from browser_case import browser, comes, looks, picture, section, server, sideways, sign_in
from smoke_today import ask

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('.feature summary,.feature button')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"

with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    card = page.locator(".feature"); top = lambda:card.evaluate("n=>[...n.querySelectorAll(':scope>summary,:scope>p')].map(x=>x.textContent).join(' ')"); head = lambda:card.locator(">summary").inner_text(); stage = lambda title:card.locator(".stages details",has=page.locator("summary>span",has_text=title)); said = lambda title:stage(title).inner_text(); node = lambda title:card.locator(".node",has_text=title)
    task = lambda id:next(t for t in ask(url,"overview")["tasks"] if t["id"]==id); lines = lambda kind:page.locator(f".chain path{kind}").count(); fresh = lambda:page.evaluate("checkStatus()"); marked = lambda:card.locator(".stage strong").count()
    sign_in(page,url,to="Development"); page.get_by_text("Add a made-up feature to follow").click(); card.wait_for()
    # ORB-10: closed, one line says the state and what blocks (issue 223). The rest of the progress opens with it.
    expect(all(w in head() for w in ("Add recipe filters","in progress","sample data","Blocked: RF-3 failed")) and "Next:" not in head(),"the closed line: "+head())
    expect(all(w in top() for w in ("Add recipe filters","in progress","2 of 3 criteria proven","sample photographer working now","Check RF-3 failed by sample builder","sample data","Blocked: RF-3 failed","Next: Implementer: RF-3 failed")),"progress: "+top()); expect("%" not in top(),"a percentage nobody can know")
    # ORB-12: from Today it is one press to the feature, open at the stage where it stands, with the proof and who corrects it.
    section(page,"Today"); page.locator("#today").get_by_role("button",name="Add recipe filters").first.click(); stage("Checks").wait_for()
    expect(page.evaluate("document.activeElement.closest('.feature')!=null") and all(w in said("Checks") for w in ("RF-3 failed for revision 1","An empty page without a word","docs/ai/specs/JOB-02.md","sample builder corrects RF-3")),"one press from Today: "+said("Checks"))
    # ORB-11: the drawing and the list say the same, with a join, a branch of its own and work that went back.
    expect(page.locator(".node b").all_inner_texts()==[t.split(". ",1)[1] for t in page.locator(".stages summary span").all_inner_texts()],"the list and the drawing differ"); expect(comes(lambda:lines(""),10)==10 and lines(".back")==1 and lines(".old")==0,f"the lines: {lines('')}, back {lines('.back')}, old {lines('.old')}")
    node("Sample: filter the list").click(); expect(page.evaluate("document.activeElement.textContent").startswith("5. Sample: filter the list"),"a box does not lead to its stage"); expect(all(w in said("filter the list") for w in ("Tries\n1 of 3","sample builder","Made from: Sample: name the filters, try 1, the accepted one","Made from: Sample: plan the filters, try 1, the accepted one","Goes to: Checks")),"a job: "+said("filter the list"))
    stage("filter the list").get_by_text("Made from: Sample: name the filters").click(); expect("Ingredient, time and season" in said("name the filters") and page.evaluate("document.activeElement.textContent").startswith("3."),"what it was made from is not a press away")
    node("photos").click(); expect("working" in said("photos") and "Nothing in this feature builds" not in said("photos") and "Goes to" not in said("photos"),"the separate branch: "+said("photos"))
    # A check with nothing new leaves the page alone. One with news keeps the keyboard where it was.
    page.evaluate("document.querySelector('.feature').kept=1"); fresh(); page.wait_for_timeout(300); expect(page.evaluate("document.querySelector('.feature').kept")==1,"a check redraws what did not change")
    def late(r): a = r.fetch(); o = a.json(); [l.update(expired=True) for l in o["pool"]["leases"]]; r.fulfill(response=a,json=o)
    page.route("**/v1/overview*",late); fresh(); expect(comes(lambda:"no answer" in said("photos"),True) is True and "nobody is working on it now" in top(),"a job whose time ran out still works"); expect("photos" in page.evaluate("document.activeElement.textContent"),"a check with news moves the keyboard"); page.unroute("**/v1/overview*"); fresh(); comes(lambda:"working" in said("photos"),True)
    page.route("**/v1/overview*",lambda r:r.abort()); fresh(); expect(comes(lambda:"unknown" in said("photos") and "working now" not in top(),True) is True,"after a failed refresh somebody still works"); page.unroute("**/v1/overview*"); fresh(); comes(lambda:"working" in said("photos"),True)
    def everywhere(name):
        for width,theme in looks(page,(320,390,768,840,1024,1150,1440)):
            page.wait_for_timeout(60); expect(not sideways(page),f"{name} {width} {theme} scrolls sideways"); expect(page.locator(".chain").is_visible()==(width>=1150),f"{width}: the drawing"); small = page.evaluate(SMALL); expect(not small,f"{name} {width}: too small {small}"); picture(page,f"chain-{name}-{width}-{theme}") if name else None
        page.set_viewport_size(dict(width=1440,height=900))
    everywhere("failed")
    # The correction. What was proven for the first revision does not count for the second, and what failed stays in view.
    # The keyboard stays on a button that decides when a check draws the page anew.
    page.get_by_text("Next made-up step: correct").focus(); page.route("**/v1/overview*",late); fresh(); comes(lambda:"nobody" in top(),True); expect("correct what failed" in page.evaluate("document.activeElement.textContent"),"a check takes the keyboard off a button"); page.unroute("**/v1/overview*"); fresh(); comes(lambda:"working now" in top(),True)
    page.get_by_text("Next made-up step: correct what failed").click(); expect(comes(lambda:"waiting for review" in top(),True) is True and "3 of 3" in top(),"the correction: "+top()); stage("Checks").locator("summary").click() if not stage("Checks").evaluate("n=>n.open") else None
    expect(all(w in said("Checks") for w in ("For revision 2","What went back","RF-3 failed for revision 1 and went back to sample builder","checked again")),"the second revision: "+said("Checks")); node("filter the list").click(); expect("Try 1 failed for revision 1" in said("filter the list") and "Tries\n2 of 3" in said("filter the list"),"the first try is gone")
    expect("waits for a reviewer" in said("Independent review") and not page.get_by_text("Accept this commit").count(),"the owner is asked before the review")
    page.get_by_text("Next made-up step: have it reviewed").click(); page.get_by_text("Accept this commit").wait_for(); expect("waits for the decision" in said("Owner’s decision") and "waiting for the owner" in top() and not page.get_by_text("Next made-up step").count(),"the owner's turn: "+top()); everywhere("")
    page.get_by_text("Accept this commit").click(); expect(comes(lambda:"Nothing recorded says" in said("Deployment"),True) is True and "accepted" in card.locator(">summary .state").inner_text() and "Nothing recorded says whether it was deployed" in said("Deployment"),"after the decision: "+said("Deployment"))
    # An input is opened again. Nothing that rests on it looks current.
    t = task("recipe-plan"); ask(url,"tasks/recipe-plan/reopen",revision=t["revision"]); fresh(); expect(comes(marked,5)==5 and "reopened" in top() and "0 of 3 criteria proven now" in top() and "outdated, was accepted" in said("Owner’s decision") and "outdated, was approved" in said("Independent review"),f"outdated: {marked()} {top()}"); expect(lines(".old")>=5 and not page.get_by_text("Mark complete").count(),f"outdated lines {lines('.old')}")
    node("name the filters").click(); expect("opened again or replaced since" in said("name the filters"),"why it is outdated: "+said("name the filters")); everywhere("outdated")
    node("Sample: plan").click(); stage("plan the filters").get_by_text("Go to this job").click(); expect(comes(lambda:page.evaluate("document.activeElement.nextElementSibling?.task"),"recipe-plan")=="recipe-plan","the job is not a press away")
    # A press that never gets an answer does not hold back what the page knows, and is forgotten with the sign-out.
    section(page,"Development"); card.wait_for(); page.evaluate("growth.busy=1"); page.route("**/v1/overview*",lambda r:r.abort()); fresh(); expect(comes(lambda:"is unknown" in top(),True) is True,"a waiting press hides that nothing is current: "+top()); page.unroute("**/v1/overview*")
    page.route("**/v1/features",lambda r:r.abort()); fresh(); page.get_by_text("Features are unavailable").wait_for(); page.evaluate("growth.busy--"); page.unroute("**/v1/features"); fresh(); card.wait_for(); expect(page.evaluate("growth.busy")==0,"one failed read stops the page for good")
    # Signing out leaves nothing, and another sign-in reads it without any button that decides.
    page.click("#disconnect"); expect(page.evaluate("!featuresBox.children.length&&!growth.data&&!growth.cards.size"),"something stays after signing out")
    guest = ask(url,"identities",name="guest",scopes=["read"])["token"]; sign_in(page,url,guest,to="Development"); card.wait_for(); expect("reopened" in top() and not page.get_by_text("Add the JOB-02 sample").count() and not page.get_by_text("Reject this commit").count(),"another sign-in")
    expect(not errors,f"page errors: {errors}")
with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_PRACTICE":"off","ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
    page = b.new_page(); sign_in(page,url,to="Development"); page.get_by_text("No feature is recorded yet.").wait_for(); expect(not page.get_by_text("made-up",exact=False).count(),"an installed copy offers the walkthrough")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Chain: progress, the walkthrough, what went back and what is outdated, 7 widths in 2 themes")
