"""POWN-10 in Chromium: the owner sets up the Product Owner of Job Search, reads what it would send, says yes, reads its note and decides on its tickets.
The pretend AI does the work through the real loop's own steps. Every record is made up."""
import json, os, re, sqlite3, sys, tempfile, time, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import asking, ways
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in
from test_job_day import fit, many
from test_owners import answer, ticket

A = "job-search-owner"; problems = []
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,body=None,token=TOKEN):
    call.n += 1; data = None if body is None else json.dumps(dict(body,request_id=f"a{call.n}")).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})))
call.n = 0
NASTY = "<img src=x onerror=\"document.title='bad'\"><script>document.title='bad'</script> "+"W"*300
with tempfile.TemporaryDirectory() as d:
    words = Path(d)/"words.txt"; words.write_text("# made up\nZebracorp\n",encoding="utf-8")
    with server(d,settings=dict(ATLAS_PRIVATE_WORDS=str(words))) as url, browser() as b:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds"); records = dict(postings=many(1,2,description="Work with plants. "+NASTY),ratings=[fit(1,90),fit(2)])
        call(url,"job-search/import",dict(import_id="a",as_of=now,parts=1,counts={k:len(records.get(k,())) for k in ("postings","decisions","passes","ratings","locals")})); call(url,"job-search/import/part",dict(import_id="a",part=1,records=json.dumps(records))); call(url,"job-search/import/finish",dict(import_id="a"))
        call(url,"providers/claude/switch",dict(revision=1,enabled=True)); call(url,"crew",dict(id="dev",name="Developer",duty="x",part="staff",provider="claude")); worker = call(url,"identities",dict(name="w",scopes=["worker"]))["token"]
        def run(text=None):
            """One run: the pretend AI's own answer, or this one."""
            h = call(url,f"owners/{A}/begin",dict(provider="claude"),worker); sent = call(url,f"owners/runs/{h['run']}/sent?claim={h['claim']}",token=worker); got = asking.ask(ways.Ways().fake("claude","owner"),sent["about"],sent["text"],None) if text is None else dict(outcome="answered",text=text,model="pretend")
            call(url,f"owners/runs/{h['run']}/give",dict(claim=h["claim"],**got),worker); return h["run"]
        def past(days):
            """Everything it did was this many days earlier."""
            c = sqlite3.connect(d+"/test.db",timeout=10)
            with c:
                for seq,day in c.execute("SELECT seq,day FROM owner_runs").fetchall(): c.execute("UPDATE owner_runs SET day=? WHERE seq=?",(str(date.fromisoformat(day)-timedelta(days=days)),seq))
                c.execute("UPDATE owners SET day=date(day,?)",(f"-{days} days",))
            c.close()
        errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
        box = page.locator("#jobowner"); head = box.locator("> summary"); says = lambda:box.inner_text(); fresh = lambda:page.evaluate("checkStatus()"); again = lambda:page.evaluate("loadOwner()")
        def press(name):
            """Press and wait for the end of it. The card is drawn anew then, so a key in between could meet a button that is just leaving."""
            page.evaluate("wm.textContent=''"); n = box.get_by_role("button",name=name,exact=True); n.focus(); page.keyboard.press("Enter")
            expect(comes(lambda:page.evaluate("!!wm.textContent||[...ownerBox.querySelectorAll('button')].some(b=>b.wrong?.isConnected)"),True),f"{name} never ends"); page.evaluate("loadOwner()")
        def part(name):
            n = box.locator("summary",has_text=re.compile("^"+re.escape(name)))
            if not n.evaluate("n=>n.parentElement.open"): n.focus(); page.keyboard.press("Enter")
        def told(text): box.get_by_text(text,exact=False).first.wait_for()
        # One closed line at first. Setting it up switches nothing on.
        sign_in(page,url,to="Apps"); page.locator("#apps").get_by_text("Job Search",exact=True).click(); expect(comes(head.inner_text,"Product Owner: not set up")=="Product Owner: not set up","at first: "+head.inner_text()); expect(box.bounding_box()["height"]<90,"closed it takes much room")
        head.focus(); page.keyboard.press("Enter"); told("It cannot open a page, apply, send or change anything."); press("Set up the Product Owner"); told("You have not said yes to what it sends."); expect("Product Owner: off"==head.inner_text(),"set up: "+head.inner_text())
        # What it sends: every field, the exact text before the yes, and hostile text as text.
        part("What it sends"); told("days without news"); press("Show the exact text"); told("With your yes this would have been sent at"); exact = lambda name:box.get_by_role("region",name=name,exact=True).text_content(); p = call(url,f"owners/{A}/preview")
        expect(exact("Text")==p["text"] and exact("Instructions")==p["about"],"not exactly what would be sent"); expect("| Work with plants. <img" in exact("Text"),"the posting's text"); expect(box.locator("img,script").count()==0 and page.title()!="bad","text became part of the page")
        press("Yes, send this to Claude"); told("You said yes to this list"); expect(comes(lambda:page.evaluate("document.activeElement.textContent"),"Take back my yes")=="Take back my yes","the yes loses the keyboard"); press("Take back my yes"); told("You have not said yes to this list"); press("Yes, send this to Claude"); told("You said yes to this list")
        part("Settings"); page.get_by_label("Not before").select_option("0"); press("Save its settings"); comes(lambda:call(url,"owners")["owners"][0]["hour"],0); press("Switch on the Product Owner"); told("It may run now"); expect(head.inner_text()=="Product Owner","on: "+head.inner_text())
        # The pretend AI's own note says that it is one.
        run(); again(); told("Pretend work. I was given 2 records"); expect("by the pretend AI" in says() and "note of " in head.inner_text(),"the first note: "+says()[:300]); part("Its runs"); told("Daily look on"); press("Read run 1"); told("What was sent: text"); expect(exact("What was sent: text")==call(url,"owners/runs/1")["text"],"what was sent"); press("Hide run 1")
        # A bad answer is said, and the note before it stays.
        past(1); c = sqlite3.connect(d+"/test.db",timeout=10); c.execute("DELETE FROM owner_told"); c.commit(); c.close(); run("Not in the form"); again(); told("The latest run: failed. The answer is not in the agreed form."); told("Pretend work. I was given 2 records")
        # A week later: a note with hostile text, three tickets in two weeks.
        past(8); run(answer(note="Open the first one.\n"+NASTY,notes="Second notes",tickets=[ticket(title="Show the age "+NASTY[:120]),ticket(title="Made for Zebracorp")])); past(8); run(answer(notes="Third notes",tickets=[ticket(title="Keep the order")])); again(); expect(comes(lambda:"3 tickets wait for you" in head.inner_text(),True),"the line: "+head.inner_text())
        row = lambda n:box.locator(".ticket",has_text=re.compile(f"Ticket {n} ·")); told("Its title holds something from your private list."); expect(not row(2).get_by_text("Approve ticket 2").count() and "Zebracorp" not in row(2).locator(".stop").inner_text(),"a private ticket can be approved, or its word is repeated")
        # A change that is being typed outlives a check, and takes the private word out.
        part("Change ticket 2"); title = row(2).get_by_label("Title",exact=True); title.fill("Made for all"); fresh(); again(); page.wait_for_timeout(300); expect(title.input_value()=="Made for all","a check wipes what is typed")
        call(url,"tickets/2/change",dict(ticket(title="Zebracorp again"),revision=1)); again(); told("This ticket was changed elsewhere meanwhile."); expect(row(2).get_by_label("Title",exact=True).input_value()=="Made for all","a change elsewhere wipes what is typed")
        # The keyboard stays where the owner took it, also when the card is drawn again.
        page.locator("#connect, #disconnect").locator("visible=true").first.focus(); left = page.evaluate("document.activeElement.id"); page.evaluate("drawOwner(true)"); expect(left and page.evaluate("document.activeElement.id")==left,"the card takes the keyboard back"); press("Save ticket 2"); expect(comes(lambda:row(2).locator("h4").first.inner_text(),"Made for all")=="Made for all" and comes(lambda:row(2).locator(".stop").count(),0)==0,"the changed ticket: "+row(2).inner_text())
        # Looks, with everything open.
        for name in ("Approve ticket 1","Turn down ticket 1","Its own notes"): part(name)
        told("Version 1, "); expect("Third notes" in says(),"the newest notes")
        for width,theme in looks(page,(320,390,768,1440)):
            page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways")
            small = page.evaluate("[...document.querySelectorAll('#jobowner :is(button,summary,.field)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent||n.ariaLabel)"); expect(not small,f"{width} {theme}: too small {small}")
            out = page.evaluate("[...document.querySelectorAll('#jobowner *')].filter(n=>n.checkVisibility()&&!n.closest('pre,option')&&n.getBoundingClientRect().right>innerWidth+1).map(n=>n.tagName)"); expect(not out,f"{width} {theme}: leaves the screen {out}"); picture(page,f"owner-{width}-{theme}")
        # Approve one, turn one down. Then bring the older notes back.
        press("Make a job of ticket 1"); told("Choose an agent, and name the project and its test."); expect(not call(url,"overview")["tasks"],"a job without a name")
        row(1).get_by_label("Agent that does it").select_option("dev"); row(1).get_by_label("Project, by its name on the agents’ computer").fill("atlas"); row(1).get_by_label("Its test, by its name there").fill("unit"); press("Make a job of ticket 1"); expect(comes(lambda:len(call(url,"overview")["tasks"]),1)==1,"approving makes no job: "+says()[:500])
        part("Turn down ticket 3"); row(3).get_by_label("Why (optional, only for you)").fill("Not now"); press("Turn down ticket 3 for good"); expect(comes(lambda:"1 ticket waits for you" in head.inner_text(),True),"after deciding: "+head.inner_text()); part("Decided tickets (2)"); told("The job is ticket-1."); told("Not now")
        part("Version 1, "); press("Bring back version 1"); expect(comes(lambda:call(url,"owners")["owners"][0]["notes"]["number"],4)==4,"older notes")
        # What is typed for one ticket never goes on in another's field of the same name.
        c = sqlite3.connect(d+"/test.db",timeout=10); names = [x[1] for x in c.execute("PRAGMA table_info(tickets)") if x[1]!="seq"]; c.execute(f"INSERT INTO tickets({','.join(names)}) SELECT {','.join(names)} FROM tickets WHERE seq=2"); c.commit(); c.close(); again(); part("Turn down ticket 2"); last = call(url,f"tickets?agent={A}")["waiting"][-1]["ticket"]; part(f"Turn down ticket {last}")
        why = lambda n:row(n).get_by_label("Why (optional, only for you)"); why(last).focus(); page.keyboard.type("ab"); page.evaluate("drawOwner(true)"); page.keyboard.type("cd"); expect((why(2).input_value(),why(last).input_value())==("","abcd"),"typing moves to another ticket"); press(f"Turn down ticket {last} for good")
        # Its words on the Agents page: tried on its area, never by a job, and then put in use there.
        crew = lambda:next(a for a in call(url,"overview")["crew"] if a["id"]==A); call(url,f"crew/{A}/versions",dict(revision=crew()["revision"],instructions="Be brief.")); ways_of = page.locator(".talk"); fresh(); section(page,"Agents"); page.locator(".topics").get_by_role("button",name=call(url,"owners")["owners"][0]["name"],exact=True).click()
        ways_of.get_by_text("not tried yet").wait_for(); expect("under Settings of the Product Owner" in ways_of.inner_text() and not ways_of.get_by_role("button",name=re.compile("Try version|Use version")).count(),"a version nobody tried: "+ways_of.inner_text())
        call(url,f"owners/{A}/settings",dict(revision=call(url,"owners")["owners"][0]["revision"],hour=0,trial=1)); past(1); c = sqlite3.connect(d+"/test.db",timeout=10); c.execute("DELETE FROM owner_told"); c.commit(); c.close(); run(); fresh(); ways_of.get_by_role("button",name="Use version 1",exact=True).click(); expect(comes(lambda:crew()["version"],1)==1,"the tried version is not in use")
        section(page,"Apps"); page.locator("#apps").get_by_text("Job Search",exact=True).click(); told("Its note")
        # What cannot be read is said.
        page.route("**/v1/owners**",lambda r:r.abort()); again(); told("Not updated."); page.unroute("**/v1/owners**"); again(); expect(comes(lambda:"Not updated." in says(),False) is False,"the trouble stays")
        page.click("#disconnect"); expect(page.evaluate("!ownerBox.children.length&&!owning.data&&!owning.forms.size&&!owning.open.size"),"something stays after signing out")
        guest = call(url,"identities",dict(name="guest",scopes=["read","task"]))["token"]; asked = []; page.on("request",lambda r:asked.append(r.url) if "/v1/owners" in r.url or "/v1/tickets" in r.url else None); sign_in(page,url,guest,to="Apps"); page.locator("#apps").get_by_text("Job Search",exact=True).click(); page.wait_for_timeout(400); expect(not asked and not box.count(),f"another sign-in: {asked}")
        expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Product Owner: set-up, what it sends, a yes, notes, tickets, runs, hostile text as text, 4 widths in 2 themes")
