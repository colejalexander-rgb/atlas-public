"""DRAFT-10 in Chromium: the owner's facts, the yes, asking for a draft and settling its parts. The person and every record are made up, and the pretend AI writes."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import fake_provider
from browser_case import TOKEN, browser, comes, job_settings, looks, picture, section, server, sideways, sign_in
from test_job_day import fit, id, many

B = "job-search/drafts"; problems = []
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,body=None,token=TOKEN):
    call.n += 1; data = None if body is None else json.dumps(dict(body,request_id=f"a{call.n}")).encode()
    with urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}),timeout=15) as r: return json.load(r)
call.n = 0
SMALL = "[...document.querySelectorAll('#jobday :is(button,summary,input:not([type=checkbox]),select,textarea,.tick)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent||n.key)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.checkVisibility()&&!n.closest('.jobline')&&!['INPUT','TEXTAREA','SELECT','PRE'].includes(n.tagName)&&n.scrollWidth>n.clientWidth+1&&!['inline','list-item'].includes(getComputedStyle(n).display)).map(n=>n.className||n.tagName)"
NAMELESS = "[...document.querySelectorAll('#jobday :is(input,select,textarea,button)')].filter(n=>n.checkVisibility()&&!n.labels?.length&&!n.ariaLabel&&!n.textContent.trim()).map(n=>n.key||n.tagName)"
EVIL = "<img src=x onerror=\"window.ran=1\">"
def records(url,**held):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds"); call(url,"job-search/import",dict(import_id="a",as_of=now,parts=1,counts={k:len(held.get(k,())) for k in ("postings","decisions","passes","ratings","locals")})); call(url,"job-search/import/part",dict(import_id="a",part=1,records=json.dumps(held))); call(url,"job-search/import/finish",dict(import_id="a"))
def reading(url,left=90): at = lambda h:(datetime.now(timezone.utc)+timedelta(hours=h)).isoformat(); call(url,"costs/reading",dict(provider="claude",observed_at=at(0),allowance_left_pct=left,resets_at=at(100)))
def views(page,name,rule):
    size = page.viewport_size
    for width,theme in looks(page,(320,390,768,1440)):
        where = f"{rule} {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
        for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found}")
        picture(page,f"{rule.split('-')[0].lower()}-{name}-{width}-{theme}")
    page.set_viewport_size(size)

def main():
    with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
        records(url,postings=many(1,2,description="Water the plants. Kubernetes helps. "+EVIL),ratings=[fit(1,90),fit(2)]); worker = call(url,"identities",dict(name="w",scopes=["worker"]))["token"]
        context = b.new_context(viewport=dict(width=1440,height=900)); context.grant_permissions(["clipboard-read","clipboard-write"],origin=url); page = context.new_page(); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
        box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True); clip = lambda:page.evaluate("navigator.clipboard.readText()"); active = lambda:page.evaluate("document.activeElement.key||document.activeElement.tagName")
        def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-1500:]}")
        def write(answer=None):
            """What the loop will do once it has a step for it."""
            n = call(url,B+"/next",token=worker)["draft"]; h = call(url,f"{B}/runs/{n}/begin",dict(provider="claude"),worker); s = call(url,f"{B}/runs/{n}/sent?claim={h['claim']}",token=worker)
            call(url,f"{B}/runs/{n}/give",dict(claim=h["claim"],outcome="answered",model="pretend",text=answer or fake_provider.pretend_draft(s["about"]+"\n\n"+s["text"])),worker); page.evaluate("loadDraft()")
        # It is off, and the page for applying says what it needs.
        sign_in(page,url); section(page,"Apps"); box.locator(".jobline-pick").first.click(); press("Get ready to apply").click(); says("It does not have the text of a resume yet."); expect(not press("Ask for a draft").is_visible(),"DRAFT-10 a draft can be asked for without facts"); press("Set up drafting").click(); says("What drafts are made from")
        # The facts. A secret is refused, and another tab does not get lost.
        field("Your name").fill("Robin Sample"); field("Contact details, one on each line").fill("robin@example.com"); press("Add a resume").click(); expect(active()=="me resume","DRAFT-10 the focus on a new resume: "+active()); field("Name of the resume").fill("plants"); field("Its text").fill("Robin Sample\nHelped with watering 400 trays a day\nKept stock lists in Excel"); field("More that is true about you, one thing on each line").fill("password: hunter22x")
        views(page,"settings","DRAFT-10"); facts = box.locator(".day-card",has_text="What drafts are made from"); facts.get_by_role("button",name="Save",exact=True).click(); says("Not done. This looks like it holds a password"); expect(field("Its text").input_value().startswith("Robin"),"DRAFT-10 what was typed is gone")
        call(url,B+"/me",dict(revision=0,me='{"name":"Other"}')); field("More that is true about you, one thing on each line").fill("I repaired a greenhouse pump"); page.evaluate("loadDraftSettings()"); page.wait_for_timeout(300); expect(field("Your name").input_value()=="Robin Sample","DRAFT-10 a reading takes what is typed"); facts.get_by_role("button",name="Save",exact=True).click(); says("changed elsewhere"); facts.get_by_role("button",name="Save",exact=True).click(); comes(lambda:call(url,B+"/me")["name"],"Robin Sample"); expect(call(url,B+"/me")["facts"]=="I repaired a greenhouse pump","DRAFT-10 the saved facts")
        # The yes, and the limits.
        says("You have not said yes to this list"); press("Yes, send this to Claude when I ask").click(); says("You said yes to this list"); expect(call(url,B)["agreed_epoch"] is not None and active()=="draft agree","DRAFT-10 the yes: "+active()); field("A day").fill("x"); limits = box.locator(".day-card",has_text="How many drafts"); limits.get_by_role("button",name="Save",exact=True).click(); says("Write whole numbers."); field("A day").fill("4"); limits.get_by_role("button",name="Save",exact=True).click(); comes(lambda:call(url,B)["per_day"],4); expect(call(url,B)["per_day"]==4,"DRAFT-10 the limits")
        # Which saved answers a draft may use. A sensitive one is refused.
        job_settings(page,"Answers for applying"); comes(lambda:field("Drafts may use this answer").count(),4); field("Answer").nth(1).fill("60000"); field("Drafts may use this answer").nth(1).check(); press("Save").click(); says("is never sent"); field("Drafts may use this answer").nth(1).uncheck(); field("Answer").nth(2).fill("In two weeks"); field("Drafts may use this answer").nth(2).check(); press("Save").click(); says("Your answers are saved."); expect([a["share"] for a in call(url,"job-search/apply/answers")["answers"]]==[False,False,True,False],"DRAFT-10 which answers are shared"); expect(field("Drafts may use this answer").nth(2).is_checked(),"DRAFT-10 the mark is lost")
        # Asking. Claude is off, then there is no reading, then it goes. What is shown is what is kept.
        page.locator(".jobviews button",has_text="Today").click(); box.locator(".jobline-pick").first.click(); press("Get ready to apply").click(); says("Claude is switched off"); expect(press("Ask for a draft").is_disabled(),"DRAFT-10 it can be asked while Claude is off"); call(url,"providers/claude/switch",dict(revision=1,enabled=True)); reading(url); page.evaluate("loadDraft()"); says("4 drafts left today")
        q = field("Questions on the form, one on each line"); q.fill("Why this job?\nWhat pay do you expect?\nTell us about plants"); page.evaluate("loadApply()"); press("Show what would be sent").click(); says("This was only shown."); shown = box.get_by_role("region",name="The exact text",exact=True).text_content(); expect("robin@example.com" not in shown and "Robin" not in shown and "What pay" not in shown and "R2: Helped with watering" in shown,"DRAFT-10 the text that is shown"); says("Not sent: “What pay do you expect?” (your saved answer is used)"); views(page,"asking","DRAFT-10")
        press("Ask for a draft").click(); says("waits for the agents’ loop"); n = call(url,B+"/next",token=worker)["draft"]; one = call(url,f"{B}/runs/{n}"); expect(one["about"]+"\n\n"+one["text"]==shown,"DRAFT-2 something else is kept than was shown"); press("Withdraw it").click(); says("It does not count."); expect(q.input_value().startswith("Why this job?"),"DRAFT-10 the questions are gone"); press("Ask for a draft").click(); says("waits for the agents’ loop"); write()
        # The draft: the pretend AI is named, an unsupported claim has a mark and no Copy, and an honest one can be copied.
        says("Written by the pretend AI"); says("the number 12"); says("Led"); change = box.locator(".draftpiece",has_text="Your line").filter(has=page.get_by_text("Instead")).first; expect(not change.get_by_role("button",name="Copy").count(),"DRAFT-6 a marked part can be copied"); expect(press("Copy the whole letter").is_disabled(),"DRAFT-6 an unsettled letter can be copied")
        views(page,"draft","DRAFT-10"); change.get_by_role("button",name="Change it").click(); area = field("Your words"); expect(active().startswith("words "),"DRAFT-10 the focus on the words: "+active()); area.fill("Kept stock lists in Excel for two rooms"); page.evaluate("(drafts.box.drawn='',loadDraft())"); page.wait_for_timeout(300); expect(field("Your words").input_value().endswith("two rooms"),"DRAFT-10 a reading takes the words"); press("Save my words").click(); says("In your words."); change.get_by_role("button",name="Copy").click(); says("The new line is copied."); expect(clip()=="Kept stock lists in Excel for two rooms","DRAFT-10 copied: "+clip())
        change.get_by_role("button",name="Back to the draft").click(); says("the number 12"); change.get_by_role("button",name="It is true, keep it").click(); says("You confirmed it."); letter = box.locator(".draftpiece").last; expect(not letter.get_by_role("button",name="It is true, keep it").count(),"DRAFT-10 a gap can be confirmed"); letter.get_by_role("button",name="Change it").click(); field("Your words").fill("I water plants."); press("Save my words").click(); comes(lambda:press("Copy the whole letter").is_enabled(),True); press("Copy the whole letter").click(); says("The letter is copied."); expect(clip()=="Hello,\n\nI water plants.\n\nThank you\nRobin Sample","DRAFT-10 the letter: "+clip())
        # A second one, with hostile text and a bad form.
        press("Ask for a draft").click(); says("waits for the agents’ loop"); write(json.dumps(dict(changes=[],answers=[dict(question="Q1",text=EVIL+"W"*200,sources=["R2"],missing="")],letter=[],lacks=[EVIL]))); says("onerror"); expect(not page.evaluate("window.ran") and not box.locator("img").count(),"DRAFT-10 a hostile draft"); says("Earlier drafts (1)"); says("This job has had its drafts"); views(page,"hostile","DRAFT-10")
        press("Back").click(); box.locator(".jobline-pick").nth(1).click(); press("Get ready to apply").click(); says("2 drafts left today"); press("Ask for a draft").click(); says("waits for the agents’ loop"); write("Hello"); says("could not be used. The answer is not in the agreed form")
        # The facts change: an older draft says so. Atlas away is said, and signing out leaves nothing.
        me = call(url,B+"/me"); call(url,B+"/me",dict(revision=me["revision"],me=json.dumps(dict(name="Robin Sample",resumes=me["resumes"])))); press("Back").click(); box.locator(".jobline-pick").first.click(); press("Get ready to apply").click(); says("You changed your facts since.")
        page.route("**/job-search/drafts/postings/*/preview",lambda r:r.abort()); press("Show what would be sent").click(); says("Atlas did not answer"); page.click("#disconnect"); expect(page.evaluate("!drafts.box&&!drafts.settings&&!drafts.typed.size") and "Robin" not in page.content(),"DRAFT-1 what stays behind"); expect(not errors,"script errors: "+"; ".join(errors))
    print("\n".join(problems) or "JOB-24 in the browser: all checks passed"); sys.exit(bool(problems))
if __name__=="__main__": main()
