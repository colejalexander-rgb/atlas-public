"""GIVE-1 to GIVE-3 in Chromium: a job given to an agent on the page, its open jobs, refusals and other sign-ins."""
import os, sys, tempfile, time
from acceptance import OWNER
from browser_case import browser, comes, looks, picture, section, sideways, sign_in
import agents, loop

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def talk(page): return page.locator(".talk").inner_text()
def pick(page,name): page.locator(".topics").get_by_role("button",name=name,exact=True).click()
def rows(page): return [t.split("\n")[:2] for t in page.locator(".talk .item:visible").all_inner_texts()]

with tempfile.TemporaryDirectory() as d, browser() as b:
    g = agents.Stage(d)
    try:
        url = g.s.base; errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url,OWNER); section(page,"Agents")
        page.get_by_text("No agent is set up yet.",exact=False).wait_for(); expect(page.get_by_text("Give an agent a job").count()==0,"a job is offered with nobody to do it")
        g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
        for id,provider in (("builder","claude"),("checker","codex"),("idle","claude")): g.s.ok("crew",dict(id=id,name=id.title(),duty="Does one thing.",part="staff",provider=provider))
        for id in ("builder","checker"): g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
        page.evaluate("checkStatus()"); pick(page,"Builder"); expect("Open jobs" in talk(page) and "None." in talk(page),"an agent without jobs: "+talk(page))
        # GIVE-1 and GIVE-3: a check keeps what is typed, a refusal says why there, and the stored job is what was asked.
        page.get_by_text("Give Builder a job").click(); what = page.get_by_label("What should be done"); form = page.locator(".give",has=what); expect(what.evaluate("n=>n===document.activeElement") and page.get_by_label("Agent for this job").input_value()=="builder","the form does not open for this agent")
        def give(): page.get_by_text("Give this job").focus(); page.keyboard.press("Enter")
        give(); form.get_by_text("Say what should be done.").wait_for(); what.fill("Stop  duplicate\nreminders"); page.get_by_label("How soon").select_option("Before other jobs"); what.focus(); page.evaluate("checkStatus()"); page.wait_for_timeout(300); expect(what.input_value()=="Stop  duplicate\nreminders" and page.get_by_label("How soon").input_value()=="Before other jobs" and what.evaluate("n=>n===document.activeElement"),"a check loses what is typed, or the keyboard")
        g.s.ok("controls/stop",dict()); give(); form.get_by_text("stopped",exact=False).wait_for(); expect("duplicate" in what.input_value() and not g.s.ok("overview")["tasks"],"a refusal loses what was typed, or the job was made")
        c = g.s.ok("overview")["controls"]; g.s.ok("controls/resume",dict(revision=c["revision"])); give(); form.get_by_text("Given to Builder (builder).").wait_for(); page.locator(".talk").get_by_text("Stop duplicate reminders").wait_for(); page.wait_for_timeout(200)
        t, = g.s.ok("overview")["tasks"]; expect((t["title"],t["agent"],t["priority"],t["needs_review"])==("Stop duplicate reminders","builder",1,True) and what.input_value()=="","the stored job: "+str(t)); expect(page.evaluate("document.activeElement.textContent")=="Give this job","giving a job loses the keyboard")
        # READ-3: the form says who reads the text, and a refused secret is said there and stored nowhere.
        expect("The agent reads your text" in form.inner_text() and "pretend AI" in form.inner_text(),"the form hides who reads the text"); what.fill("ghp_"+"a"*36); give(); form.get_by_text("looks like it holds a password",exact=False).wait_for(); expect(what.input_value().startswith("ghp_") and len(g.s.ok("overview")["tasks"])==1,"a secret is stored, or what was typed is lost")
        # The same words again are a second job, and an agent that is off keeps its job.
        what.fill("Stop duplicate reminders"); page.get_by_label("How soon").select_option("After other jobs"); give(); page.locator(".talk").get_by_text("after other jobs",exact=False).wait_for(); expect(len(g.s.ok("overview")["tasks"])==2,"the same job twice makes one")
        page.get_by_label("Agent for this job").select_option("idle"); what.fill("Keep notes"); give(); page.locator(".talk").get_by_text("Keep notes").wait_for(); expect("Idle is switched off" in talk(page) and comes(lambda:rows(page),[["Keep notes","not started"]])==[["Keep notes","not started"]],"a job for an agent that is off: "+talk(page))
        # TEAM-10: details, a project and a test, what a computer is missing, and text shown as text.
        more,project,test = page.get_by_label("Details, as long",exact=False),page.get_by_label("Project (optional",exact=False),page.get_by_label("Its test",exact=False); page.get_by_label("Agent for this job").select_option("idle")
        what.fill("Tidy the sample"); more.fill("First line.\n\n  <b>Second</b> "+"long"*60); project.fill("sample"); give(); form.get_by_text("Name the project and its test together, or neither.").wait_for(); expect("<b>" in more.input_value() and what.input_value()=="Tidy the sample","a missing test loses what was typed")
        test.fill("../unit"); give(); page.wait_for_timeout(300); expect("Given to" not in form.locator("p[role=status]").inner_text() and test.input_value()=="../unit","a path is taken for a test: "+form.inner_text()[-200:])
        test.fill("unit"); give(); form.get_by_text("Given to Idle (idle).").wait_for(); page.locator(".talk").get_by_text("project sample, test unit",exact=False).wait_for(); expect((more.input_value(),project.input_value(),test.input_value())==("","sample","unit"),"what the next job starts with")
        t = next(t for t in g.s.ok("overview")["tasks"] if t["project"]); expect(g.s.ok(f"tasks/{t['id']}/details")["details"].startswith("First line.\n\n  <b>Second</b>"),"the stored details"); expect("First line" not in talk(page),"details are shown before they are asked for")
        page.get_by_role("button",name="Read the details").click(); page.locator(".talk").get_by_text("<b>Second</b>",exact=False).wait_for(); expect(page.evaluate("document.activeElement.textContent")=="Hide the details","reading the details loses the keyboard")
        g.s.ok(f"tasks/{t['id']}/missing",dict(why="The project sample is not set up on this computer"),token=g.worker); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("On the computer of claude-worker: The project sample is not set up on this computer",exact=False).wait_for(); expect("cannot start there, needs you" in talk(page) and "<b>Second</b>" in talk(page),"what is missing: "+talk(page))
        for width,theme in looks(page): expect(not sideways(page),f"job form {width} {theme} scrolls sideways"); picture(page,f"job-form-{width}-{theme}")
        page.get_by_role("button",name="Hide the details").click(); g.s.ok(f"tasks/{t['id']}/cancel",dict(revision=1)); project.fill(""); test.fill(""); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("Tidy the sample").wait_for(state="hidden")
        # GIVE-2: the loop does the jobs, a check brings the list up to date, and what needs the owner is first.
        look = g.s.ok("identities",dict(name="loop",scopes=["read"]))["token"]; end = time.time()+60; pick(page,"Builder"); two = [["Stop duplicate reminders","not started"]]*2; seen = comes(lambda:rows(page),two); expect(seen==two,f"two new jobs: {seen}")
        loop.Loop(loop.Atlas(url,look),str(g.repo),g.worker,g.reviewer,["ok","corrected"],"checker",say=lambda t:None).run(until=lambda:time.time()>end or any(t["review"]=="approved" for t in g.s.ok("overview")["tasks"]),idle=.3)
        g.s.ok("tasks",dict(id="other",title="Not for an agent")); page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("waits for you").first.wait_for(); expect(comes(lambda:[r[1] for r in rows(page)[:1]],["waits for you"])==["waits for you"] and "Not for an agent" not in talk(page),f"after the loop: {rows(page)}")
        done = next(t for t in g.s.ok("overview")["tasks"] if t["review"]=="approved"); g.s.ok(f"tasks/{done['id']}/accept",dict(revision=done["revision"])); page.evaluate("checkStatus()"); left = comes(lambda:[r[1] for r in rows(page)],["sent back by the checker"]); expect(done["id"] not in talk(page) and left==["sent back by the checker"],f"an accepted job stays open: {left}")
        # Every state in words, those that need the owner first and then the newest. Long titles wrap.
        def job(id,**more): g.s.ok("tasks",dict(id=id,title=id*20 if id=="after" else id,agent="idle",needs_review=True,**more))
        for id,more in (("fresh",{}),("tried",dict(max_attempts=2)),("spent",dict(max_attempts=1)),("heldup",dict(max_attempts=5,retry_wait=1)),("read",{}),("sent",{}),("gone",{}),("after",dict(needs=["gone"])),("later",dict(needs=["fresh"]))): job(id,**more)
        def attempt(id,outcome): t = next(t for t in g.s.ok("overview")["tasks"] if t["id"]==id); g.s.ok(f"tasks/{id}/attempt",dict(revision=t["revision"],provider="codex",outcome=outcome,evidence="By hand",command="by hand"))
        for id in ("tried","spent","heldup","heldup","heldup"):
            t = next(t for t in g.s.ok("overview")["tasks"] if t["id"]==id); time.sleep(max(0,(t["retry_at"] or 0)-time.time()+.1)); attempt(id,"failed")
        attempt("read","passed"); g.s.ok("tasks/gone/cancel",dict(revision=1)); page.evaluate("checkStatus()"); pick(page,"Idle"); page.locator(".talk").get_by_text("out of tries").wait_for(); page.wait_for_timeout(300)
        want = [["after"*20,"cannot start, needs you"],["heldup","on hold, needs you"],["spent","out of tries, needs you"],["later","waits for another job"],["sent","not started"],["read","waits for a check"],["tried","last try failed"],["fresh","not started"],["Keep notes","not started"]]
        seen = comes(lambda:rows(page),want); expect(seen==want,f"the states and their order: {seen}")
        for i in range(4): job(f"more{i}")
        page.evaluate("checkStatus()"); page.locator(".talk").get_by_text("And 3 more.",exact=False).wait_for(); expect(comes(lambda:([r[0] for r in rows(page)[3:4]],len(rows(page))),(["more3"],10))==(["more3"],10),f"the newest job is hidden: {rows(page)}")
        for width,theme in looks(page): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"jobs-{width}-{theme}")
        # A sign-in that may only read sees the jobs and no form. One that may create jobs gets this form and not the settings.
        for name,scopes in (("phone",["read"]),("helper",["read","task"])):
            other = b.new_page(); other.on("pageerror",lambda e:errors.append(str(e))); sign_in(other,url,g.s.ok("identities",dict(name=name,scopes=scopes))["token"]); section(other,"Agents"); pick(other,"Builder"); t = talk(other)
            expect("Open jobs" in t and "Stop duplicate" in t and "you" not in t.split("Open jobs")[1] and ("Give Builder a job" in t)==("task" in scopes)==("Cancel them" in t)==(other.get_by_text("Give an agent a job").count()==1) and other.get_by_text("Add or change an agent").count()==0,f"what {name} is offered: "+t)
        expect(not errors,str(errors))
    finally: g.s.stop()
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Giving an agent a job passed at 4 widths, 2 themes, stopped, off and with other sign-ins")
