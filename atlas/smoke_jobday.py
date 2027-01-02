"""JOB-12 in Chromium: the day's picks, one job at a time with Undo, and the applications. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import TOKEN, all_jobs, browser, comes, looks, open_app, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&!n.closest('.jobline')&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
EVIL = '<img src=x onerror="window.ran=1"><script>window.ran=1</script>'
now = datetime.now(timezone.utc); at = lambda days:(now-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Pack seeds.\n\nKeep the bench tidy. "*20,first_seen=at(9),last_seen=at(1),active=1),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=id(n),passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why='["close to the last job"]',rule_why_not='["asks for weekends"]',rule_gaps="[]",reasons="[]",scored_at=at(1)),**more})
def went(n,status,days,**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(days),updated_at=at(days)),**more})
day = lambda days:(datetime.now()+timedelta(days=days)).strftime("%Y-%m-%d")
RECORDS = dict(passes=[],locals=[],
    postings=[one(1,title="Greenhouse Coordinator",first_seen=at(0)),one(2,title=EVIL,company=EVIL,location=EVIL,description=EVIL,url="javascript:window.ran=1"),one(3,title="Head Gardener with a very long title "+"Unbroken"*9,location=None),*(one(n) for n in range(4,13)),*(one(n,title=f"Orchard Hand {n}") for n in range(30,36))],
    ratings=[rated(1,rank=93.4,rule_verdict="apply",sal_min=50000,sal_max=60000,yoe=3,kw_hits='["compost","spreadsheets"]',kw_missing='["pruning"]',commute_min=12,work_mode="hybrid"),rated(2,sal_max=45000,rule_why=json.dumps([EVIL])),rated(6,sal_max=44000),*(rated(n) for n in (3,4,7,8,9)),rated(5,sal_max=48000),*(rated(n,rank=5.0,rule_verdict="skip") for n in (10,11,12))],
    decisions=[went(30,"applied",3,next_action="Follow up",next_action_at=day(4)),went(31,"applied",20),went(32,"interview",12,updated_at=at(2),next_action="Prepare for the interview",next_action_at=day(1)),went(33,"offer",26,updated_at=at(1)),went(34,"rejected",40,updated_at=at(20)),went(35,"applied",9,next_action="Send the form",next_action_at=day(-2))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    # These checks hold readings back and stand in answers, so the page is not told of writes (LIVE-01).
    page.route("**/v1/live",lambda r:r.abort())
    box = page.locator("#jobday"); text = lambda:box.inner_text(); title = lambda:page.evaluate("(pickSeen()?jobDay.querySelector('.picktitle'):jobTop())?.textContent"); told = lambda:box.locator(".jobtold p").inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True)
    view = lambda name:box.locator(".jobviews button",has_text=name); active = lambda:page.evaluate("document.activeElement.key||document.activeElement.className||document.activeElement.tagName"); about = lambda n:call(url,"job-search/postings/"+id(n))["change"]
    def key(k): comes(lambda:page.evaluate("jobEarly()"),False); page.keyboard.press(k)          # a new job takes no press in its first moment
    def pressed(name): comes(lambda:page.evaluate("jobEarly()"),False); press(name).click()
    def says(words): got = comes(lambda:words in text(),True); expect(got,f"not said: {words}: {text()[:900]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"DAY-11 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"DAY-11 {name} {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"DAY-11 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"day-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    # DAY-10. Nothing brought over yet: only the list's own words, and no empty pages.
    sign_in(page,url); section(page,"Apps"); page.locator("#hunt").get_by_text("Atlas holds no Job Search records yet",exact=False).wait_for(); expect(comes(lambda:box.locator("button").all_inner_texts(),["All jobs","Resumes","Settings"])==["All jobs","Resumes","Settings"],"DAY-10 pages without a record")
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    page.click("#disconnect"); sign_in(page,url); section(page,"Apps"); says("9 jobs worth your time"); says("So the picks do not know your lowest pay or your years."); expect(not page.locator("#hunt").is_visible(),"the list shows under Today")
    given = kept.own(); given["pay"]["floor"] = 40000; given["titles"].update(exclude=[],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(given)); section(page,"Status"); section(page,"Apps"); comes(lambda:"So the picks do not know" in text(),False); expect("So the picks do not know" not in text(),"DAY-10 the settings arrived")
    # Today: the counts, the picks and the next steps in order.
    expect(box.locator(".jobway button").evaluate_all("l=>l.map(n=>n.lastChild.textContent)")==["18","9","6","3","1"],f"DAY-7 the counts: {box.locator('.jobway').inner_text()}")
    card = lambda name:box.locator(".day-card",has=page.get_by_role("heading",name=name,exact=True)); rows = box.locator(".jobline-pick"); expect(rows.count()==9 and "Greenhouse Coordinator" in rows.first.inner_text() and rows.first.inner_text().split("\n")[0]=="93" and rows.first.inner_text().endswith("new"),"DAY-1 the picks: "+text())
    card("What to do next").locator("summary").click()
    steps = [r.split("\n") for r in card("What to do next").locator(".day-row").all_inner_texts()]; expect([s[0] for s in steps]==["Send the form","Answer the offer","Prepare for the interview","Ask how it stands","Follow up"] and steps[0][-1]=="2 days late","DAY-6 the next steps: "+str(steps)); every("today")
    # DAY-3. One job, beside what Atlas knows of the owner. The whole posting on demand.
    expect(not box.locator(".jobpick").is_visible(),"VIEW-2 both on a phone"); rows.first.click(); comes(title,"Greenhouse Coordinator"); expect(active()=="pick title","DAY-11 the focus after starting: "+active())
    glance = box.locator(".jobglance").inner_text(); compare = box.locator(".jobcompare")
    expect(all(w in glance for w in ("$50,000 to $60,000 a year","compost","pruning")) and compare.get_attribute("open") is None and not box.locator(".jobfacts").is_visible(),"DAY-3 a phone first: "+glance)
    says("they can miss what it asks"); expect(comes(lambda:box.locator(".jobtext a").is_visible(),True),"DAY-3 the original is hidden")
    paint = lambda name:box.locator(".jobbar button",has_text=name).evaluate("b=>getComputedStyle(b).backgroundImage"); expect(paint("Get ready to apply")!=paint("I applied"),"DAY-3 the two buttons look alike")
    every("glance"); compare.locator("summary").click()
    for words in ("$50,000 to $60,000 a year","Up to $20,000 above your lowest","3 years asked","You have 2 years","Not on your resume: pruning","12 minutes away","close to the last job","asks for weekends","they can miss what it asks"): says(words)
    expect(not box.locator("pre").is_visible(),"the whole posting is open unasked"); box.locator(".jobtext summary").click(); expect("Keep the bench tidy." in box.locator("pre").inner_text() and box.locator(".jobtext a").get_attribute("rel")=="noopener noreferrer","DAY-3 the posting"); every("decide")
    # DAY-4. Applied: a day to follow up, said, and Undo.
    page.set_viewport_size(dict(width=1440,height=900)); key("a"); says("“Greenhouse Coordinator” is marked as applied. Your next step is to follow up on"); comes(title,EVIL); c = about(1)["decision"]; expect((c["status"],c["next_action"],c["next_action_at"][:10])==("applied","Follow up",page.evaluate("inWeek()")),f"DAY-4 applied: {c}")
    expect(title()==EVIL and "8 jobs worth your time" in text() and "1 decided today" in text() and active()=="pick title","the next pick: "+text()[:300]+active()); expect(comes(lambda:"The original address is not a safe web link" in text(),True) and not page.evaluate("window.ran") and not box.locator("img,script").count(),"DAY-9 a posting's text ran")
    press("Undo").click(); says("Undone."); expect(comes(title,"Greenhouse Coordinator")=="Greenhouse Coordinator" and about(1)["decision"] is None,f"DAY-4 undo: {title()} {about(1)}")
    # Later goes behind the others, and nothing is saved.
    key("l"); expect(comes(title,EVIL)==EVIL and about(1)["decision"] is None and "comes back after the others" in told(),"DAY-4 later: "+told())
    # Not interested, one press on a reason. X again puts the reasons away.
    key("x"); expect(active()=="why experience","DAY-11 the reasons are not reached: "+active()); every("why"); page.keyboard.press("x"); expect(not box.locator(".jobwhy").is_visible() and active()=="do X","the reasons stay: "+active()); page.keyboard.press("x")
    box.locator(".jobwhy").get_by_text("Pay too low",exact=True).click(); says("is out. Reason: "); expect(about(2)["decision"]["status"]=="passed","DAY-4 not interested"); says("Head Gardener"); view("Today").click(); box.get_by_text("Search rules and results",exact=True).click(); says("1, see why"); box.locator(".lookmore").click(); says("Jobs like one you refused for its pay"); says("1 left out"); box.locator(".lookmore").click()
    # An independent client changes the same stage with another reason before this request reaches Atlas.
    pick = box.locator(".jobline-pick",has_text="Head Gardener")
    pick.click()
    def other_first(route):
        given = route.request.post_data_json
        call(url,"job-search/decide",request_id="other-reason",posting=id(3),version=given["version"],
            change=json.dumps(dict(status="passed",reasons=["location"],day=day(0))))
        route.abort()
    page.route("**/job-search/decide",other_first,times=1)
    pressed("Not interested")
    box.locator(".jobwhy").get_by_text("Pay too low",exact=True).click()
    comes(lambda:page.evaluate("!jobs.busy"),True)
    expect("Reason: Pay too low" not in told() and press("Undo").count()==0,
        "Another device's refusal was reported as this one and could be undone: "+told())
    c = about(3)
    expect("Location or commute" in c["decision"]["notes"],"The independent refusal was lost")
    call(url,"job-search/undo",request_id="reset-other",posting=id(3),version=c["version"])
    page.evaluate("loadJobs()")
    view("Today").click(); pick.wait_for()
    prior = len(about(3)["history"])
    # A lost answer: the press can be repeated and counts once.
    box.locator(".jobline-pick",has_text="Head Gardener").click(); comes(title,"Head Gardener with a very long title "+"Unbroken"*9); page.route("**/job-search/decide",lambda r:(r.fetch(max_retries=2),r.abort())); page.route("**/job-search/postings/*",lambda r:r.abort()); pressed("Save"); says("Couldn’t confirm this change."); page.unroute("**/job-search/decide"); page.unroute("**/job-search/postings/*")
    press("Retry change").click(); says("is saved."); comes(title,"Seed Packer 4"); expect("Couldn’t confirm" not in told() and "is saved." in told() and press("Undo").count()==1,"DAY-10 a lost press is not settled: "+told())
    expect(comes(lambda:len(about(3)["history"]),prior+1)==prior+1,"DAY-4 a lost answer counts twice")
    # Another tab was first: said, and nothing overwritten.
    comes(title,"Seed Packer 4"); before = title(); call(url,"job-search/decide",request_id="t1",posting=id(4),version=about(4)["version"],change='{"status":"offer"}'); pressed("Save"); says("The page shows what Atlas holds now."); expect(before=="Seed Packer 4" and about(4)["decision"]["status"]=="offer","DAY-4 a conflict overwrites: "+before)
    # The first write takes effect, but its response is lost. Another client edits before refresh.
    latest = []
    def original_then_other(route):
        assert route.fetch().ok
        n = int(route.request.post_data_json["posting"],16)
        latest.append(n)
        call(url,"job-search/decide",request_id="later-"+str(n),posting=id(n),version=about(n)["version"],
            change=json.dumps(dict(status="shortlisted",note="Another note",day=day(0))))
        route.abort()
    page.route("**/job-search/decide",original_then_other,times=1)
    pressed("Save"); says("Couldn’t confirm this change.")
    press("Retry change").click(); says("The page shows the newer edit.")
    expect(press("Undo").count()==0 and "Another note" in about(latest[0])["decision"]["notes"],
        "Retry offered Undo for the later edit")
    # A competing edit during a lost Undo must never be reported as undone.
    pressed("Save"); says("is saved.")
    undone = []
    def undo_dropped(route):
        given = route.request.post_data_json
        n = int(given["posting"],16)
        undone.append(n)
        call(url,"job-search/decide",request_id="during-undo",posting=id(n),version=given["version"],
            change=json.dumps(dict(note="Keep this note",day=day(0))))
        route.abort()
    page.route("**/job-search/undo",undo_dropped,times=1)
    press("Undo").click(); says("Couldn’t confirm this change.")
    expect("Undone." not in told(),"a later edit was reported as an Undo")
    press("Retry change").click(); says("The page shows what Atlas holds now.")
    expect("Keep this note" in about(undone[0])["decision"]["notes"],"Retry erased a competing edit")
    # The connection drops: what was read stays, with its time.
    page.route("**/job-search/day*",lambda r:r.abort()); page.evaluate("loadJobs()"); says("Not updated. This was read at"); expect(bool(title()),"DAY-10 a lost connection empties the page"); page.unroute("**/job-search/day*"); press("Try again").click(); comes(lambda:"Not updated" in text(),False); expect("Not updated" not in text(),"DAY-10 coming back")
    # Typing and an open dialog keep the keys, and so does the switch for single keys.
    was = title(); key("Control+k"); page.keyboard.press("s"); page.keyboard.press("Escape"); page.evaluate("single=false"); box.locator(".picktitle").focus(); page.keyboard.press("s"); page.wait_for_timeout(300); expect(title()==was,"DAY-11 a key works where it should not"); page.evaluate("single=true")
    # A second press right after the first decides about nothing, and nor does one on a job that a new reading would have put there.
    n = lambda:sum(bool(about(i)["decision"]) for i in range(1,10)); before = n(); key("s"); comes(lambda:title()!=was,True); page.keyboard.press("s"); page.wait_for_timeout(300); expect(n()==before+1,f"DAY-4 a double press decides {n()-before} times")
    stays = title(); extra = dict(call(url,"job-search/day?day="+day(0)+"&since="+day(0)+"T00:00:00%2B00:00&size=99")["picks"][0],id=id(99),title="A better one",rank=99)
    def better(r): a = r.fetch(); g = a.json(); r.fulfill(response=a,json={**g,"picks":[extra,*g["picks"]],"waiting":g["waiting"]+1})
    more = f"Today{page.evaluate('jobs.data.waiting')+1}"; page.route("**/job-search/day*",better); page.evaluate("loadJobs()"); comes(lambda:more in view("Today").inner_text().replace("\n",""),True); expect(title()==stays,"a new pick takes the place of the one on the screen: "+title()); page.unroute("**/job-search/day*")
    # Undo that another tab was faster than is not called undone. One whose answer never came can be pressed again.
    key("s"); comes(lambda:press("Undo").count(),1); m = int(stays.split()[-1]); call(url,"job-search/decide",request_id="t2",posting=id(m),version=about(m)["version"],change='{"status":"interview"}'); press("Undo").click(); says("The page shows what Atlas holds now."); expect("Undone" not in told() and about(m)["decision"]["status"]=="interview","DAY-4 a refused undo: "+told())
    key("s"); comes(lambda:press("Undo").count(),1); page.route("**/job-search/undo",lambda r:r.abort()); press("Undo").click(); says("Couldn’t confirm this change."); page.unroute("**/job-search/undo"); press("Retry change").click(); says("Undone.")
    page.route("**/job-search/decide",lambda r:r.abort()); page.route("**/job-search/postings/*",lambda r:r.fulfill(status=404,json=dict(detail="No such posting"))); pressed("Save"); says("Couldn’t confirm this change."); expect("Not updated" not in text(),"DAY-10 a posting that is gone stops the page"); page.unroute("**/job-search/decide"); page.unroute("**/job-search/postings/*")
    # To the end of the list.
    while box.locator(".jobpick").count(): was = title(); key("s"); expect(comes(lambda:title()!=was and page.evaluate("!jobs.busy"),True),"a pick stays")
    says("You have decided about every job"); says("Nothing else is worth a look right now."); every("done")
    # DAY-10. Old records, weak ones only, and no list to open a job from.
    def old(r): a = r.fetch(); r.fulfill(response=a,json={**a.json(),"as_of":at(40),"newest":at(40),"picks":[],"decided":0,"waiting":0,"left_out":{},"way":dict(found=3,worth=0,applied=0,answered=0,offers=0)})
    page.route("**/job-search/day*",old); view("Today").click(); says("40 days ago, so some may be gone"); says("No job that waits for your decision has a rating"); page.unroute("**/job-search/day*")
    page.route("**/job-search/find",lambda r:r.abort()); page.evaluate("hunt.parts=hunt.data=null;loadJobs()"); comes(lambda:"40 days ago" in text(),False); box.get_by_role("button",name="Applied").first.click(); box.locator(".jobapp").first.click(); says("could not be read"); page.unroute("**/job-search/find"); page.evaluate("loadHunt(false,false,true)"); comes(lambda:page.evaluate("!!hunt.parts"),True)
    # DAY-5 and DAY-6. Applications, and the way back to them.
    view("Applied").click(); says("7 applications are open"); line = box.locator(".jobapp",has_text="Orchard Hand 32").inner_text(); expect("Interview by" in line and "Prepare for the interview tomorrow" in line,"DAY-5 a line: "+line); expect("Quiet for 20 days" in text() and "Send the form, 2 days late" in text(),"DAY-5 quiet: "+text())
    box.locator(".jobtwo details summary").click(); expect("Orchard Hand 34" in text(),"the ended ones"); every("applied"); row = box.locator(".jobapp",has_text="Orchard Hand 31"); row.focus(); page.keyboard.press("Enter"); hunt = page.locator("#hunt"); hunt.get_by_text("What the posting said").wait_for(); hunt.get_by_role("button",name="Back to Applied").click(); expect(box.locator(".jobapp").first.is_visible() and not hunt.is_visible() and active()=="job "+id(31),"DAY-5 the way back: "+active())
    # DAY-8. The list leaves out weak matches, says so, and shows them on a press.
    all_jobs(page); hunt.get_by_text("Show 3 weak matches too").click(); comes(lambda:hunt.get_by_text("Hide weak matches").count(),1); expect(hunt.get_by_text("18 postings").count()>0,"DAY-8 the weak matches: "+hunt.inner_text()[:500]); every("all")
    # A saved role stays available from a separate desktop browser.
    desktop = b.new_page(viewport=dict(width=1440,height=900))
    finds = []; desktop.on("request",lambda r:finds.append(r.url) if r.url.endswith("/job-search/find") else None)
    sign_in(desktop,url); section(desktop,"Apps")
    # Issue 236. The list that is not on the screen is not read, and one reading follows when it is opened.
    desktop.locator("#jobday").get_by_role("button",name="Saved",exact=False).first.wait_for(); desktop.wait_for_timeout(700); expect(not finds,f"LOAD: the hidden list was read: {finds}")
    all_jobs(desktop); desktop.locator("#hunt .post").first.wait_for(); desktop.wait_for_timeout(700); expect(len(finds)==1,f"LOAD: readings of the list: {len(finds)}"); desktop.locator(".jobviews").get_by_text("Today",exact=True).click()
    desktop.locator("#jobday").get_by_role("button",name="Saved",exact=False).first.click()
    result = desktop.locator("#hunt .post",has_text="Head Gardener")
    result.wait_for()
    expect("Saved" in result.inner_text(),"the saved role did not survive across devices")
    result.click()
    desktop.get_by_text("What the posting said",exact=True).wait_for()
    desktop.get_by_role("button",name="Get ready to apply",exact=True).click()
    desktop.get_by_role("heading",name="Apply: Head Gardener",exact=False).wait_for()
    expect(about(3)["decision"]["status"]=="shortlisted","preparation changed the application stage")
    desktop.get_by_role("button",name="I sent it",exact=True).dblclick()
    after = lambda:about(3)["decision"]
    expect(comes(lambda:after()["status"],"applied")=="applied","manual application did not save")
    expect(after()["next_action"]=="Follow up" and after()["next_action_at"][:10]==desktop.evaluate("inWeek()"),
        "the manual application did not set the next follow-up")
    expect(sum(h["what"][:2]==["shortlisted","applied"] and h["undone"] is None for h in about(3)["history"])==1,
        "the manual application recorded more than one change")
    # Issue 236. Apps opens the app used last, and reads nothing of another first.
    open_app(desktop,"Finance"); first = []; sign_in(desktop,url); desktop.on("request",lambda r:first.append(r.url) if "/job-search/" in r.url else None); section(desktop,"Apps"); desktop.locator("h2.app-name",has_text="Finance").wait_for(state="attached"); desktop.wait_for_timeout(700)
    expect(not first,f"LOAD: Job Search was read on the way to Finance: {first}")
    # LOAD: the first posting of a visit waits for the list. A second press opens it once, and leaving meanwhile is not undone.
    def visit():
        p = b.new_page(viewport=dict(width=390,height=844)); sign_in(p,url); section(p,"Apps"); p.locator(".jobviews button",has_text="Applied").click(); p.locator(".jobapp").first.wait_for()
        held = []; p.route("**/job-search/find",lambda r:held.append(r)); return p,held
    p,held = visit(); row = p.locator(".jobapp").first; row.click(); p.wait_for_timeout(150); row.click(); comes(lambda:(p.evaluate("1"),len(held))[1],2); held[0].continue_(); p.wait_for_timeout(300)
    expect("could not be read" not in p.locator("#jobday").inner_text(),"LOAD: a second press is told that the list could not be read"); held[1].continue_(); p.get_by_text("What the posting said",exact=True).wait_for(); p.locator("#hunt").get_by_role("button",name="Back to Applied").wait_for(); p.close()
    p,held = visit(); p.locator(".jobapp").first.click(); comes(lambda:(p.evaluate("1"),len(held))[1],1); p.locator(".jobviews button",has_text="Resumes").click(); held[0].continue_(); p.wait_for_timeout(500)
    expect(p.evaluate("jobs.view")=="resumes" and not p.locator("#hunt").is_visible(),"LOAD: a posting that was left opens anyway: "+p.evaluate("jobs.view")); p.close()
    desktop.close()
    # DAY-9. Nothing private in an address or kept by the browser, and gone after signing out.
    expect(not any(w in u for u in asked for w in ("Seed","Orchard",TOKEN)) and "Packer" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"DAY-9 what leaves the page"); page.click("#disconnect"); expect(page.evaluate("jobs.data===null&&!jobs.texts.size&&!jobDay.children.length"),"DAY-9 signing out")
    expect(not page.evaluate("window.ran") and not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-12 in the browser: all checks passed"); sys.exit(bool(problems))
