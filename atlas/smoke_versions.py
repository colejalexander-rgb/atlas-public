"""OWN-6 to OWN-8 in Chromium: write how an agent works, try it, put it in use and go back."""
import sys, tempfile, time
from acceptance import OWNER
from browser_case import browser, looks, picture, section, sideways, sign_in
import agents, loop

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def talk(page): return page.locator(".talk").inner_text()
def pick(page,name): page.locator(".topics").get_by_role("button",name=name,exact=True).click()
def rows(page): return [t.split("\n")[:2] for t in page.locator(".talk .item").all_inner_texts() if t.startswith("Version ")]
def at(page): return page.evaluate("document.activeElement.textContent")
def key(page,text): page.get_by_role("button",name=text,exact=True).focus(); page.keyboard.press("Enter")

with tempfile.TemporaryDirectory() as d, browser() as b:
    g = agents.Stage(d)
    try:
        url,ok = g.s.base,g.s.ok; errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
        ok("providers/codex/switch",dict(revision=1,enabled=True))
        for id,provider in (("builder","claude"),("checker","codex")): ok("crew",dict(id=id,name=id.title(),duty="Does one thing.",part="staff",provider=provider)); ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
        def see(): return next(a for a in ok("overview")["crew"] if a["id"]=="builder")
        sign_in(page,url,OWNER); section(page,"Agents"); pick(page,"Builder"); page.get_by_text("By the fixed words",exact=False).wait_for(); expect(rows(page)==[] and "Go back" not in talk(page),"an agent without versions: "+talk(page))
        # OWN-6: a check and a refusal keep what is typed.
        key(page,"Write how Builder works"); how = page.get_by_label("How it works, in your words"); form = page.locator(".ways"); expect(how.evaluate("n=>n===document.activeElement") and "pretend AI" in form.inner_text() and "tried by a second opinion instead" in form.inner_text(),"the form does not open, or hides what is simulated")
        key(page,"Save version"); form.get_by_text("Say how this agent works.").wait_for(); how.fill("You write short code.\n<b>Ask</b> nothing."); how.focus(); ok("tasks",dict(id="news",title="Fresh words",agent="builder",needs_review=True)); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("Fresh words").wait_for(); expect("<b>Ask" in how.input_value() and how.evaluate("n=>n===document.activeElement"),"a check loses what is typed, or the keyboard")
        ok("tasks/news/cancel",dict(revision=1)); how.fill("ghp_"+"a"*36); key(page,"Save version"); form.get_by_text("looks like it holds a password",exact=False).wait_for(); expect(how.input_value().startswith("ghp_") and at(page)=="Save version","a refusal loses the text or the keyboard: "+at(page))
        how.fill("You write short code.\n<b>Ask</b> nothing."); page.get_by_label("Effort").select_option("High"); model = page.get_by_label("Model (optional",exact=False); model.fill("--box"); key(page,"Save version"); form.get_by_text("not a model of this agent",exact=False).wait_for(); model.fill("sonnet"); page.get_by_label("What is new",exact=False).fill("First go"); key(page,"Save version"); page.locator(".talk").get_by_text("not tried yet").wait_for(); page.wait_for_timeout(200)
        v, = ok("crew/builder/versions")["versions"]; expect((v["instructions"],v["effort"],v["note"],v["model"])==("You write short code.\n<b>Ask</b> nothing.","high","First go","sonnet"),"the stored version: "+str(v)); expect(at(page)=="How it works" and how.input_value()=="" and not form.evaluate("n=>n.open"),"after saving: "+at(page)); expect("First go · sonnet · high effort" in talk(page) and "Use version 1" not in talk(page),"an untried version is offered for use: "+talk(page))
        # OWN-7: the text on request, as text.
        key(page,"Read version 1"); page.locator(".talk").get_by_text("<b>Ask</b> nothing.",exact=False).wait_for(); expect(at(page)=="Hide version 1","reading loses the keyboard: "+at(page)); key(page,"Hide version 1"); expect("<b>" not in talk(page),"the text cannot be hidden")
        # OWN-6: a new version starts from an earlier one, and unsaved text is never replaced.
        key(page,"New from 1"); expect(how.input_value().startswith("You write") and page.get_by_label("Effort").input_value()=="High" and model.input_value()=="sonnet","a new version does not start from the earlier one"); how.fill("You write short code. You test it."); key(page,"New from 1"); form.get_by_text("You have unsaved text here.",exact=False).wait_for(); expect(how.input_value().endswith("test it."),"unsaved text is replaced"); key(page,"Write how Builder works"); expect(how.input_value().endswith("test it."),"unsaved text is wiped for the same agent")
        pick(page,"Checker"); key(page,"Write how Checker works"); expect(how.input_value().endswith("test it.") and page.get_by_label("Agent to write for").input_value()=="builder","unsaved text moves to another agent"); key(page,"Save version"); page.locator(".talk").get_by_text("Version 2",exact=True).wait_for(); expect(rows(page)==[["Version 2","not tried yet"],["Version 1","not tried yet"]],f"two versions: {rows(page)}")
        # OWN-8: a trial, in use, back again, with the real loop.
        look = ok("identities",dict(name="loop",scopes=["read"]))["token"]; l = loop.Loop(loop.Atlas(url,look),str(g.repo),g.worker,g.reviewer,["corrected"],"checker",say=lambda t:None)
        for n in (1,2):
            key(page,f"Try version {n}"); expect(page.get_by_label("Works by").input_value()==str(n),"the job form does not name the version"); page.get_by_label("What should be done").fill(f"Sort list {n}"); key(page,"Give this job"); page.locator(".give").get_by_text(f"as a trial of version {n}.",exact=False).wait_for(); expect(not page.get_by_label("Works by").is_visible(),"the next job would be a trial too")
            page.locator(".talk").get_by_text("trial not started").wait_for(); t = next(t for t in ok("overview")["tasks"] if t["title"]==f"Sort list {n}"); expect((t["trial"],t["agent"],t["needs_review"])==(n,"builder",True),"the stored trial: "+str(t))
            l.turn(); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("trial waits for a check").wait_for(); expect(f"Use version {n}" not in talk(page),"a version is offered before its check"); l.turn(); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text(f"Use version {n}",exact=True).wait_for()
        expect(rows(page)==[["Version 2","tried, ready to use"],["Version 1","tried, ready to use"]] and see()["version"] is None,f"tried versions: {rows(page)}")
        for n in (2,1): key(page,f"Use version {n}"); page.get_by_text(f"By version {n}.",exact=True).wait_for(); page.wait_for_timeout(250); expect(see()["version"]==n and at(page)=="How it works" and dict(rows(page))[f"Version {n}"]=="in use",f"version {n} in use: {rows(page)}, {at(page)}")
        # OWN-13 to OWN-15: the checker is tried by a second opinion, which stands beside the real verdict.
        pick(page,"Checker"); key(page,"Write how Checker works"); how.fill("Look for a test first."); key(page,"Save version"); page.locator(".talk").get_by_text("not tried yet").wait_for(); expect("Try version" not in talk(page) and "Use version" not in talk(page),"the checker is offered a trial job: "+talk(page))
        before = ok("overview"); key(page,"Ask version 1 for a second opinion"); page.locator(".talk").get_by_text("second opinion asked").wait_for(); page.wait_for_timeout(250); expect(at(page)=="How it works" and "Use version" not in talk(page) and page.get_by_role("button",name="Ask version 1 again").count()==0,"asking: "+at(page)+talk(page))
        for _ in range(6):
            if l.turn()[0]=="opinion": break
        page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("It would approve it. The verdict that stands is the same.",exact=False).wait_for(); expect(rows(page)==[["Version 1","tried, ready to use"]] and ok("overview")["tasks"]==before["tasks"] and ok("overview")["reviews"]==before["reviews"],f"after the opinion: {rows(page)}")
        key(page,"Ask version 1 again"); page.locator(".talk").get_by_text("second opinion asked").wait_for(); l.turn(); page.evaluate("checkStatus()"); page.get_by_role("button",name="Ask version 1 again").wait_for(); key(page,"Ask version 1 again"); page.locator(".talk").get_by_text("There is no checked result left",exact=False).wait_for(); expect(at(page)=="Ask version 1 again","a refusal loses the keyboard: "+at(page))
        key(page,"Use version 1"); page.get_by_text("By version 1.",exact=True).wait_for(); page.wait_for_timeout(200)
        for width,theme in looks(page,(360,1440)): expect(not sideways(page),f"opinions {width} {theme} scrolls sideways"); picture(page,f"opinions-{width}-{theme}")
        page.set_viewport_size(dict(width=1440,height=900)); pick(page,"Builder"); page.get_by_text("By version 1.",exact=True).wait_for()
        # A change made elsewhere is refused with a reason, and nothing changes.
        page.route("**/v1/overview*",lambda r:r.abort()); page.route("**/v1/crew/map*",lambda r:r.abort()); ok("crew/builder/versions",dict(revision=see()["revision"],instructions="Elsewhere")); key(page,"Use version 2"); page.locator(".talk").get_by_text("This agent changed. Refresh first").wait_for(); expect(see()["version"]==1,"a stale page changes the version"); page.unroute("**/v1/overview*"); page.unroute("**/v1/crew/map*"); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("Version 3",exact=True).wait_for()
        # An answer that never came: the same words are saved once, also after a check. A list that cannot be renewed says so.
        key(page,"Write how Builder works"); how.fill("Only once"); page.route("**/v1/crew/builder/versions",lambda r:(r.fetch(),r.abort()) if r.request.method=="POST" else r.abort()); key(page,"Save version"); form.get_by_text("Atlas did not answer.",exact=False).wait_for(); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("This list may be old.",exact=False).wait_for(); page.unroute("**/v1/crew/builder/versions")
        key(page,"Save version"); page.locator(".talk").get_by_text("Version 4",exact=True).wait_for(); expect(how.input_value()=="" and len(ok("crew/builder/versions")["versions"])==4,"a lost answer saves a version twice")
        # Two trials of one version, the newer one cancelled: the open one still counts.
        for id in ("early","late"): ok("tasks",dict(id=id,title=id,agent="builder",trial=4))
        ok("tasks/late/cancel",dict(revision=1)); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("trial not started").wait_for(); ok("tasks/early/cancel",dict(revision=1)); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("not proven yet").wait_for()
        # The versions cannot be read for a moment. The page says so, and the next check brings them.
        pick(page,"Checker"); page.route("**/v1/crew/builder/versions",lambda r:r.abort()); pick(page,"Builder"); page.get_by_text("The versions are unavailable.",exact=False).wait_for(); page.unroute("**/v1/crew/builder/versions"); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("Version 3",exact=True).wait_for()
        for i in range(3): ok("crew/builder/versions",dict(revision=see()["revision"],instructions="More. "*600 if i==2 else "More.",note="A longer note about this version. "*5))
        page.evaluate("checkStatus()"); page.get_by_text("Show older versions (1)").wait_for(); expect([r[0] for r in rows(page)]==[f"Version {n}" for n in (7,6,5,4,3,1)],f"the version in use is hidden: {rows(page)}"); key(page,"Show older versions (1)"); expect(at(page)=="Hide older versions (1)" and rows(page)[5]==["Version 2","tried, ready to use"] and page.get_by_text("Use version 2",exact=True).count()==1,f"an older tried version cannot be used: {rows(page)}"); key(page,"Hide older versions (1)"); key(page,"Read version 7"); key(page,"Write how Builder works"); key(page,"Try version 7")
        for width,theme in looks(page): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"versions-{width}-{theme}")
        key(page,"Go back to the fixed words"); page.get_by_text("By the fixed words",exact=False).wait_for(); expect(see()["version"] is None and see()["enabled"],"going back: "+str(see()))
        # A version tried only by an opinion is not offered for work. An answer after the last start, one that never comes and a lost one all reach the page.
        judge = lambda path,**body: g.s.ok(path,body,token=g.reviewer); last = lambda: ok("overview")["opinions"][-1]["seq"]; rev = lambda id: next(a for a in ok("overview")["crew"] if a["id"]==id)["revision"]
        ok("crew",dict(id="spare",name="Spare",duty="Does one thing.",part="staff",provider="claude")); ok("crew/spare/switch",dict(revision=1,enabled=True)); ok("tasks",dict(id="brief",title="Brief",agent="spare",needs_review=True,max_seconds=8))
        for t in ok("overview")["tasks"]:
            if t["status"]=="review" and t["review"]=="approved": ok(f"tasks/{t['id']}/accept",dict(revision=t["revision"]))
        for _ in range(6):
            if any(r["task"]=="brief" for r in ok("overview")["reviews"]): break
            l.turn()
        ok("crew/builder/versions/7/opinion",dict(revision=rev("builder"))); s = last(); judge(f"opinions/{s}/begin",provider="claude"); judge(f"opinions/{s}/say",verdict="changes",evidence="Not short"); page.evaluate("checkStatus()"); pick(page,"Checker"); pick(page,"Builder"); page.locator(".talk").get_by_text("Not short",exact=False).wait_for()
        expect("The verdict that stands is to approve it. Reason: Not short" in talk(page) and rows(page)[0]==["Version 7","not tried yet"] and page.get_by_text("Use version 7",exact=True).count()==0 and "second opinion" not in " ".join(page.locator(".talk button").all_inner_texts()),"a builder tried by an opinion only: "+talk(page))
        expect("The verdict that stands is to ask for changes." in page.evaluate("opinion({title:'x',state:'approved',stands:'changes',evidence:'y'})"),"the verdict that stands is always an approval")
        pick(page,"Checker"); key(page,"Ask version 1 again"); page.locator(".talk").get_by_text("asked, no answer yet",exact=False).wait_for(); s = last()
        for _ in range(3): judge(f"opinions/{s}/begin",provider="codex")
        page.evaluate("checkStatus()"); page.wait_for_timeout(300); judge(f"opinions/{s}/say",verdict="changes",evidence="Too long"); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("Too long",exact=False).wait_for(); expect("The verdict that stands is to approve it. Reason: Too long" in talk(page),"an opinion that differs: "+talk(page))
        ok("crew/checker/versions",dict(revision=rev("checker"),instructions="Second")); page.evaluate("checkStatus()"); page.route("**/versions/2/opinion",lambda r:(r.fetch(),r.abort())); key(page,"Ask version 2 for a second opinion"); page.locator(".talk").get_by_text("Atlas did not answer.",exact=False).wait_for(); page.unroute("**/versions/2/opinion"); s = last()
        for _ in range(3): judge(f"opinions/{s}/begin",provider="codex")
        page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("asked, no answer yet",exact=False).wait_for(); page.wait_for_timeout(8200); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("no answer came",exact=False).wait_for(); expect(rows(page)[0]==["Version 2","gave no answer"] and page.get_by_text("Use version 2",exact=True).count()==0,f"given up: {rows(page)}")
        key(page,"Ask version 2 again"); page.locator(".talk").get_by_text("second opinion asked").wait_for(); expect(len(ok("crew/checker/versions/2")["opinions"])==2,"asking again after a lost answer does nothing")
        # The installed loop checks with the agent code-reviewer (agents_home.py), so that one is tried by an opinion too and never offered a trial job, which would not start.
        ok("crew",dict(id="code-reviewer",name="Code Reviewer",duty="Reads each job.",part="staff",provider="claude")); ok("crew/code-reviewer/versions",dict(revision=1,instructions="Look for a test first.")); page.evaluate("checkStatus()"); pick(page,"Code Reviewer"); page.locator(".talk").get_by_text("not tried yet").wait_for()
        expect("Ask version 1 for a second opinion" in talk(page) and "Try version" not in talk(page),"the installed checker: "+talk(page)); expect("code-reviewer" in page.locator(".give").inner_text(),"the job form does not name the installed checker")
        # A used-up allowance is no try, so the number of the newest attempt and the count of tries differ.
        seen = page.evaluate("""()=>{const was=[daily.data,crew.tasks],x={task:'w',agent:'z',evidence:'x'};daily.data={attempts:[{...x,number:1,outcome:'paused'},{...x,number:2,outcome:'passed'}],reviews:[]};crew.tasks=[{id:'w',title:'W',attempts:1,inputs:[{task:'first',attempt:1,current:true}]}]
            const out=[...runList({id:'z',provider:'claude'}).children].slice(1).map(n=>n.textContent.includes('Made from first attempt 1'));[daily.data,crew.tasks]=was;return out}"""); expect(seen==[False,True],f"what a run was made from stands on another run: {seen}")
        for name,scopes in (("phone",["read"]),("helper",["read","task"])):
            other = b.new_page(); other.on("pageerror",lambda e:errors.append(str(e))); sign_in(other,url,ok("identities",dict(name=name,scopes=scopes))["token"]); section(other,"Agents"); pick(other,"Builder"); other.locator(".talk").get_by_text("Read version 7").wait_for(); t = talk(other)
            expect(len(rows(other))==5 and not any(w in t for w in ("Use version","Try version","New from","Write how","Go back")) and other.locator(".ways").count()==0,f"what {name} is offered: "+t)
        page.click("#disconnect") if page.locator("#disconnect").is_visible() else None
        expect(not errors,str(errors))
    finally: g.s.stop()
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Custom agents on the page passed at 4 widths, 2 themes, with trials, refusals and other sign-ins")
