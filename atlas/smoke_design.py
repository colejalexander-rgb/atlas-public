"""LINE-02, DESIGN-5 in Chromium: a design first at a ticket, the design as plain text, and a result sent back with words. By keyboard, at every width. Every record is made up."""
import json, re, sqlite3, sys, tempfile, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from browser_case import open_app, sign_out, TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in
from test_job_day import many
from test_owners import ticket

A = "job-search-owner"; problems = []; calls = 0
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,body=None,token=TOKEN):
    global calls; calls += 1; data = None if body is None else json.dumps(dict(body,request_id=f"a{calls}")).encode()
    try: return json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})))
    except urllib.error.HTTPError as e: sys.exit(f"{path}: {e.code} {e.read().decode()[:300]}")
NASTY = "<img src=x onerror=\"document.title='bad'\"><script>document.title='bad'</script>"
PLAN = ["# Show the age","","## Result","- A line that starts like a change","+ and one more","@@ -0,0 +1 @@",NASTY,"turned \u202e around","W"*300,"## Way back","Take the line out."]
def added(at,lines): return f"diff --git a/{at} b/{at}\nnew file mode 100644\nindex 0000000..1111111\n--- /dev/null\n+++ b/{at}\n@@ -0,0 +1,{len(lines)} @@\n"+"".join(f"+{x}\n" for x in lines)
with tempfile.TemporaryDirectory() as d:
    words = Path(d)/"words.txt"; words.write_text("Zebracorp\n",encoding="utf-8")
    with server(d,settings=dict(ATLAS_PRIVATE_WORDS=str(words))) as url, browser() as b:
        call(url,"providers/claude/switch",dict(revision=1,enabled=True)); call(url,"owners",dict(area="job-search"))
        call(url,"job-search/import",dict(import_id="a",as_of=datetime.now(timezone.utc).isoformat(timespec="seconds"),parts=1,counts={k:2*(k=="postings") for k in ("postings","decisions","passes","ratings","locals")})); call(url,"job-search/import/part",dict(import_id="a",part=1,records=json.dumps(dict(postings=many(1,2))))); call(url,"job-search/import/finish",dict(import_id="a"))
        for id in ("developer","architect","tester"): call(url,"crew",dict(id=id,name=id.title(),duty="x",part="staff",provider="claude")); call(url,f"crew/{id}/switch",dict(revision=1,enabled=True))
        with sqlite3.connect(d+"/test.db",timeout=10) as c:
            for t in (ticket(title="Show the age",size="large"),ticket(title="Keep the order",size="small")): c.execute("INSERT INTO tickets(agent,run,revision,body,state,at) VALUES(?,1,1,?,'proposed',1)",(A,json.dumps(t)))
        c.close(); worker,judge,guest = (call(url,"identities",dict(name=n,scopes=s))["token"] for n,s in (("w",["worker"]),("judge",["read","review"]),("guest",["read","task"])))
        task = lambda id:next(t for t in call(url,"overview")["tasks"] if t["id"]==id)
        def end(id,diff,agent,exit_code=0):
            t = task(id); lease = call(url,"workers/claim",dict(task_id=id,revision=t["revision"],brief=t["brief"],adapter="claude",agent=agent),worker); call(url,"workers/finish",dict(lease_id=lease["lease_id"],outcome="passed",evidence="The test passed",result=dict(base="a"*40,commit="b"*40,diff=diff,log="fine",command="t",exit_code=exit_code)),worker)
        errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e))); page.on("dialog",lambda e:e.accept())
        box = page.locator("#jobowner"); row = lambda n:box.locator(".ticket",has_text=re.compile(f"Ticket {n} ·")); shown = lambda:page.evaluate("document.activeElement.textContent"); fresh = lambda:page.evaluate("checkStatus()")
        def enter(n): n.focus(); page.keyboard.press("Enter")
        # The choice at a ticket: on for a large one, off for a small one, and never made without its agent.
        sign_in(page,url,to="Apps"); open_app(page,"Job Search"); page.locator(".jobviews button",has_text="Settings").click(); page.locator(".jobsetnav button",has_text="Product Owner").click(); box.locator("> summary").click() if box.evaluate("n=>!n.open") else None; row(2).wait_for()
        tick = lambda n:row(n).get_by_label("Have a design written first"); who = lambda n:row(n).get_by_label("Agent that writes the design")
        for n in (1,2): enter(row(n).locator("summary",has_text=f"Approve ticket {n}"))
        expect((tick(1).is_checked(),tick(2).is_checked(),who(1).is_visible(),who(2).is_visible())==(True,False,True,False),"the choice at a large and a small ticket"); expect("This makes three jobs." in row(1).inner_text() and "This makes one job." in row(2).inner_text(),"what a press makes")
        tick(2).focus(); page.keyboard.press("Space"); expect(who(2).is_visible(),"a small ticket cannot get a design"); page.keyboard.press("Space"); expect(not who(2).is_visible(),"the choice cannot be taken back")
        for n in (1,2): row(n).get_by_label("Agent that does it").select_option("developer"); row(n).get_by_label("Project, by its name").fill("atlas"); row(n).get_by_label("Its test, by its name there").fill("unit")
        enter(row(1).get_by_role("button",name="Make a job of ticket 1")); box.get_by_text("Choose the agent that writes the design, and name its test.").wait_for(); expect(not call(url,"overview")["tasks"],"a job without the agent of its design")
        for width,theme in looks(page,(320,390,768,1440)): page.wait_for_timeout(60); expect(not sideways(page),f"ticket {width} {theme} scrolls sideways"); small = page.evaluate("[...document.querySelectorAll('#jobowner :is(button,summary,.field,.tick)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"); expect(not small,f"ticket {width} {theme}: too small {small}"); picture(page,f"design-ticket-{width}-{theme}")
        who(1).select_option("architect"); enter(row(1).get_by_role("button",name="Make a job of ticket 1")); box.get_by_text("Choose the agent that writes the tests, and name what runs them.").wait_for(); expect(not call(url,"overview")["tasks"],"a job without the agent of its tests")
        expect("This makes three jobs." in row(1).inner_text() and "without asking you" in row(1).inner_text(),"what the yes allows: "+row(1).inner_text()); first = row(1).get_by_label("Have another agent write the tests first"); first.focus(); page.keyboard.press("Space"); expect("This makes two jobs." in row(1).inner_text() and "without asking you" not in row(1).inner_text() and not row(1).get_by_label("Agent that writes the tests").is_visible(),"two jobs"); page.keyboard.press("Space")
        row(1).get_by_label("Agent that writes the tests").select_option("tester"); enter(row(1).get_by_role("button",name="Make a job of ticket 1")); expect(comes(lambda:len(call(url,"overview")["tasks"]),3)==3,"no three jobs: "+row(1).inner_text())
        page.evaluate("loadOwner()"); row(2).get_by_label("Agent that does it").wait_for(); enter(row(2).get_by_role("button",name="Make a job of ticket 2")); expect(comes(lambda:len(call(url,"overview")["tasks"]),4)==4,"no fourth job"); jobs = {t["id"]:t for t in call(url,"overview")["tasks"]}
        expect({k:(t["agent"],t["test"],t["needs"]) for k,t in jobs.items()}=={"ticket-1-design":("architect","design",[]),"ticket-1-tests":("tester","ticket",["ticket-1-design"]),"ticket-1":("developer","unit",["ticket-1-design","ticket-1-tests"]),"ticket-2":("developer","unit",[])},f"other jobs: {jobs}")
        decided = box.locator("summary",has_text="Decided tickets"); expect(comes(decided.inner_text,"Decided tickets (2)")=="Decided tickets (2)","decided"); enter(decided); box.get_by_text("Its design comes first, as ticket-1-design. Its tests come before the work, as ticket-1-tests.").wait_for()
        # The design is read as text, every character of it, and nothing in it becomes part of the page.
        at = "docs/ai/designs/ticket-1-design.md"; end("ticket-1-design",added(at,PLAN),"architect"); end("ticket-2","diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n","developer")
        def work(): page.evaluate("refresh()"); section(page,"Work")
        work(); page.get_by_text("What waits for it starts only after you accept it.").wait_for(); enter(page.get_by_role("button",name="Read the design of attempt 1: passed")); text = page.locator("#ws-content pre.design"); text.wait_for()
        expect(text.text_content()=="\n".join(PLAN).replace("\u202e","⟨U+202E⟩"),"the design reads: "+text.text_content()[:400]); expect(not text.locator("*").count() and page.title()!="bad","text of a design became part of the page"); expect(page.locator("#ws-content").get_by_text("Its test",exact=True).is_visible(),"no test")
        expect(page.locator("#ws-content").get_by_role("button",name="Read the design").count()==0 and page.get_by_role("button",name="Show attempt 1: passed").count()==1,"another result is shown as a design")
        # Sent back by keyboard. What is typed outlives a check and a refresh, and a press without words does nothing.
        back = lambda id:page.locator("#ws-content .sendback",has_text=f"Send {id} back"); field = lambda id:back(id).get_by_label("What should be different"); press = lambda id:back(id).get_by_role("button",name="Send it back with these words")
        enter(back("ticket-1-design").locator("summary")); page.keyboard.press("Tab"); expect(page.evaluate("document.activeElement.tagName")=="TEXTAREA","Tab does not lead to the words"); page.keyboard.press("Tab"); expect(shown()=="Send it back with these words","Tab does not lead to the button: "+shown()); page.keyboard.press("Enter"); back("ticket-1-design").get_by_text("Say what should be different.").wait_for(); expect(task("ticket-1-design")["status"]=="review","sent back without words")
        field("ticket-1-design").focus(); page.keyboard.type("Keep it "); fresh(); page.keyboard.type("short. "+NASTY); page.evaluate("refresh()"); expect(field("ticket-1-design").input_value()=="Keep it short. "+NASTY,"a check wipes the words: "+field("ticket-1-design").input_value()); expect(field("ticket-2").input_value()=="","the words of one job stand at another")
        enter(back("ticket-2").locator("summary"))
        for width,theme in looks(page,(320,390,768,1440)):
            page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways"); small = page.evaluate("[...document.querySelectorAll('#ws-content .sendback :is(button,summary,.field)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"); expect(not small,f"{width} {theme}: too small {small}")
            out = page.evaluate("[...document.querySelectorAll('#ws-content :is(pre.design,.sendback,.sendback *)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().right>innerWidth+1).map(n=>n.tagName)"); expect(not out,f"{width} {theme}: leaves the screen {out}"); picture(page,f"design-work-{width}-{theme}")
        enter(press("ticket-1-design")); expect(comes(lambda:task("ticket-1-design")["status"],"failed")=="failed","not sent back"); said = page.locator("#ws-content .owner-words"); said.wait_for(); expect(said.inner_text()=="You sent attempt 1 back: Keep it short. "+NASTY,"the words: "+said.inner_text()); expect(not said.locator("*").count() and page.title()!="bad","the words became part of the page"); expect(not back("ticket-1-design").count(),"it can be sent back twice")
        expect(call(url,"overview")["attempts"][0]["sent_back"] or call(url,"overview")["attempts"][1]["sent_back"],"the words are not kept")
        # The next try starts with an empty form, and a page that is behind changes nothing.
        end("ticket-1-design",added(at,["# Second"]),"architect"); page.evaluate("refresh()"); back("ticket-1-design").wait_for(); expect(field("ticket-1-design").input_value()=="","old words stand at a new try"); page.get_by_role("button",name="Read the design of attempt 2: passed").wait_for()
        lease = task("ticket-2")["revision"]; call(url,"tasks/ticket-2/send-back",dict(revision=lease,words="From elsewhere")); field("ticket-2").fill("From here"); enter(press("ticket-2")); expect(comes(lambda:"Stale" in page.inner_text("body") or "changed" in page.inner_text("body"),True),"a page that is behind says nothing"); expect([a["sent_back"] for a in call(url,"overview")["attempts"] if a["task"]=="ticket-2"]==["From elsewhere"],"it changed something")
        # Also from the agent's own page.
        section(page,"Agents"); page.locator(".topics").get_by_role("button",name="Architect",exact=True).click(); runs = page.locator("summary",has_text=re.compile("^Runs, 2")); enter(runs); page.locator(".owner-words",has_text="You sent attempt 1 back").first.wait_for(); page.get_by_role("button",name="Read the design of attempt 2: passed").locator("visible=true").first.wait_for(); expect(page.evaluate("deciding(crew.tasks.find(t=>t.id==='ticket-1-design')).map(n=>n.className).join()")=="sendback","where Work is hidden, a result that waits for its check cannot be sent back")
        # A change that is no new file is shown as one, and says so.
        call(url,"tasks/ticket-1-design/send-back",dict(revision=task("ticket-1-design")["revision"],words="Again")); end("ticket-1-design",f"diff --git a/{at} b/{at}\n--- a/{at}\n+++ b/{at}\n@@ -1 +1 @@\n-# A\n+# B\n","architect"); work(); enter(page.get_by_role("button",name="Read the design of attempt 3: passed")); page.get_by_text("This is not its one new file, so it is shown as a change.").wait_for()
        field("ticket-1-design").evaluate("n=>n.closest('details').open=true"); field("ticket-1-design").fill("Private thought"); sign_out(page); expect(page.evaluate("!backForms.size"),"typed words stay after signing out")
        # Another sign-in reads the words, and has no button.
        sign_in(page,url,guest,to="Work"); page.locator("#ws-content .owner-words").first.wait_for(); expect("The owner sent attempt" in page.locator("#ws-content").inner_text(),"who sent it back"); expect(not page.locator(".sendback").count(),"another sign-in can send back"); expect("Private thought" not in page.content(),"words of another sign-in"); page.get_by_text("only after the owner accepts it").wait_for()
        # Tests that passed on without the owner say so, and can still be sent back. (LINE-03, FIRST-6)
        def approve(id): t = task(id); call(url,f"tasks/{id}/review",dict(revision=t["revision"],number=t["attempts"],commit="b"*40,verdict="approved",evidence="Fine"),judge)
        approve("ticket-1-design"); call(url,"tasks/ticket-1-design/accept",dict(revision=task("ticket-1-design")["revision"])); end("ticket-1-tests",added("atlas/test_ticket_1.py",["import unittest"]),"tester",1); approve("ticket-1-tests"); expect(task("ticket-1-tests")["status"]=="accepted","not passed on")
        sign_out(page); sign_in(page,url,to="Work"); page.get_by_text("Once their review approves them they go on to it without asking, as you allowed at the ticket.").wait_for(); enter(back("ticket-1-tests").locator("summary")); back("ticket-1-tests").get_by_text("Work that was built on this has to be done again too.").wait_for(); field("ticket-1-tests").focus(); page.keyboard.type("Test two at once"); expect(not back("ticket-1-design").count(),"an accepted design can be sent back without opening it")
        for width,theme in looks(page,(390,1440)): page.wait_for_timeout(60); expect(not sideways(page),f"tests {width} {theme} scrolls sideways"); picture(page,f"first-work-{width}-{theme}")
        enter(press("ticket-1-tests")); expect(comes(lambda:task("ticket-1-tests")["status"],"failed")=="failed","passed-on tests were not sent back")
        expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Design: the choice at a ticket, the design as plain text, sending back by keyboard, 4 widths in 2 themes")
