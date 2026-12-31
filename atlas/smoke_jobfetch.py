"""JOB-07, JOB-08 and JOB-09 in Chromium: switch off, not ready, fetch with a press, a source that fails, the ratings and the comparison with the older app.
Every job board is pretend and everything is made up."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from browser_case import job_settings, TOKEN, all_jobs, browser, looks, picture, section, sideways, sign_in
import job_records, test_job_search as kept
from test_job_fetch import lists

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fetch button,#fetch summary')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#fetch *')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline'&&getComputedStyle(n).display!=='list-item').map(n=>n.tagName)"
# The server's job boards are those of the tests. Nothing leaves this computer.
START = """import sys,httpx,uvicorn,app,storage,job_sources as s,test_job_fetch as t
sites = t.Sites(); sites.broken = dict(lever=(500,b'',{})); s.TRANSPORT = httpx.MockTransport(sites); s.GAP = s.SLOW_GAP = 0.05; storage.READ_WAIT = storage.WRITE_WAIT
uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[1]),log_level='critical')"""

@contextmanager
def atlas(on):
    env = {k:v for k,v in os.environ.items() if k!="ATLAS_JOB_FETCH"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
        p = subprocess.Popen([sys.executable,"-B","-c",START,str(port)],env={**env,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":TOKEN,**({"ATLAS_JOB_FETCH":"on"} if on else {})},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(150):
                try: urllib.request.urlopen(url+"/v1/health").close(); break
                except OSError: time.sleep(.1)
            else: raise RuntimeError("Server did not start")
            yield url
        finally: p.terminate(); p.wait(timeout=10)

def older(url,since):
    """The older app's copy: three postings Atlas's boards never list, seen as Atlas began to look. One is on a site Atlas
    does not read. Atlas has not read the other two boards since then, so they are not compared."""
    at = lambda s:(datetime.fromisoformat(since)+timedelta(seconds=s)).isoformat(timespec="seconds")
    blank = lambda kind,**given:{**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
    posts = [blank("postings",id=f"{n:012x}",source=source,external_id=external,company=company,title=title,location="Exampleton, OH",description="Pack seeds.",url=f"https://jobs.example.invalid/{n}",
        dedupe_key=f"{company}|{title}".lower(),first_seen=at(0),last_seen=at(0),active=1) for n,source,external,company,title in ((1,"greenhouse","samplegardens:77","Sample Gardens","Bulb Sorter"),(2,"othersite","x:2","Elsewhere","Gardener "+"Unbroken"*14),
        (3,"lever","demonursery:L9","Demo Nursery","Tray Washer"))]
    rows = dict(postings=posts,ratings=[blank("ratings",id=p["id"],passed=1,rank=70.0,reasons="[]",scored_at=at(0)) for p in posts])
    call(url,"job-search/import",request_id="c1",import_id="c",as_of=at(3),parts=1,counts=dict(postings=3,decisions=0,passes=0,ratings=3,locals=0))
    call(url,"job-search/import/part",request_id="c2",import_id="c",part=1,records=json.dumps(rows)); call(url,"job-search/import/finish",request_id="c3",import_id="c")
def call(url,path,get=False,**body):
    r = urllib.request.Request(url+"/v1/"+path,None if get else json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)

with browser() as b:
    errors = []
    def opened(url):
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
        sign_in(page,url); section(page,"Apps"); job_settings(page,"Fetching"); return page
    def every(page,name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"FETCH-8 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"FETCH-8 {name} {width}: too small"); expect(not page.evaluate(CUT),f"FETCH-8 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"fetch-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    with atlas(False) as url:
        page = opened(url); card = page.locator("#fetch")
        card.get_by_text("The owner can switch this on, and HOST.md says how.").wait_for(); expect(not card.get_by_role("button").is_visible(),"FETCH-1 a button while off"); every(page,"off"); page.close()
    with atlas(True) as url:
        page = opened(url); card = page.locator("#fetch"); said = lambda t:card.get_by_text(t,exact=False).first.wait_for()
        said("Not ready. The Job Search settings are missing."); expect(not card.get_by_role("button").is_visible(),"FETCH-1 a button before anything is set")
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own()))
        searches = lists(); searches["companies"].append(dict(name="Elsewhere",ats="othersite",url="https://jobs.example.invalid"))
        call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(searches))
        section(page,"Status"); section(page,"Apps"); said("Not fetched yet."); said("Reads 6 employers and 4 remote boards. Not read by Atlas yet: 1 employer on othersite.")
        press = card.get_by_role("button",name="Fetch now"); press.focus(); page.keyboard.press("Enter")
        said("Last fetched "); said("9 new postings. 1 source failed and changed nothing:"); said("Demo Nursery (lever): refused with status 500"); said("Fetch now can be used again at"); expect(press.get_attribute("aria-disabled")=="true","FETCH-7 the button just after a fetch"); every(page,"after")
        all_jobs(page); hunt = page.locator("#hunt"); hunt.get_by_text("9 postings").wait_for()
        expect("Atlas fetched these postings itself, or you added them." in hunt.text_content() and "rated by Atlas with the older app’s rules" in hunt.inner_text() and "Not rated" not in hunt.inner_text(),"RATE-3 the list after a fetch: "+hunt.inner_text()[:300])
        hunt.locator(".post").first.click(); hunt.get_by_text("Atlas rated it on ",exact=False).wait_for(); picture(page,"fetch-rated-390")
        expect(not card.is_visible(),"the card stays out of the way of an opened posting"); hunt.get_by_text("Back to the list").click()
        def wordless(route):
            answer = route.fetch(); given = answer.json(); route.fulfill(response=answer,json=dict(given,posting=dict(given["posting"],text="")))
        page.route("**/v1/job-search/postings/*",wordless); hunt.locator(".post").first.click(); hunt.get_by_text("Atlas got no text for this posting.").wait_for()
        hunt.get_by_text("Back to the list").click(); page.unroute("**/v1/job-search/postings/*")
        # MATCH-4. While fetching is on the newest come first, and the owner's own pick stays.
        order = hunt.get_by_label("Order"); expect(order.input_value()=="newest","MATCH-4 the order while fetching: "+order.input_value()); expect("rated by Atlas" in hunt.inner_text(),"MATCH-4 the ratings in the newest order")
        order.select_option("best"); section(page,"Status"); section(page,"Apps"); hunt.get_by_text("9 postings").wait_for(); page.wait_for_timeout(300); expect(order.input_value()=="best","MATCH-4 the pick is lost: "+order.input_value())
        # MATCH-3. No copy yet, then one that is a moment old.
        job_settings(page,"Fetching"); said("Compared with your older app"); said("The older app has sent no copy yet, so there is nothing to compare.")
        older(url,call(url,"job-search/compare",get=True)["since"]); section(page,"Status"); section(page,"Apps")
        said("Too early to tell. 0 days covered so far, and it takes 3."); said("1 on a site Atlas does not read"); said("2 more are not compared: Atlas has not read their job boards while"); every(page,"early")
        expect("Tray Washer" not in card.inner_text() and "Bulb Sorter" not in card.inner_text(),"MATCH-2 a posting of a board that was not read is listed as missed")
        card.locator("summary").click(); missed = card.locator(".post"); expect(missed.count()==1,"MATCH-3 the missed postings"); every(page,"early-open")
        missed.first.focus(); page.evaluate("seek.versus={...seek.versus,days:1};drawCompare()"); expect(page.evaluate("document.activeElement.className")=="post" and card.locator("details[open]").count()==1,"MATCH-3 the keyboard is lost when the card changes")
        missed.first.click(); hunt.get_by_text("What the posting said").wait_for(); expect(not card.is_visible(),"MATCH-3 the card beside an opened posting"); hunt.get_by_text("Back to Settings").click()
        expect(card.locator(".post").first.is_visible(),"MATCH-3 the list of missed postings closes itself")
        page.close()
        # A copy's date and a problem, both pretended: the list says Atlas also fetches only when it can.
        for problem,words in ((None,"Atlas also fetches new postings itself."),("The Job Search settings are missing","It does not update by itself.")):
            page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
            def changed(route,more):
                answer = route.fetch(); route.fulfill(response=answer,json={**answer.json(),**more})
            page.route("**/v1/job-search/find",lambda r:changed(r,dict(as_of="2026-12-29T09:00:00+00:00")))
            page.route("**/v1/job-search/fetch",(lambda said:lambda r:changed(r,dict(problem=said)))(problem))
            sign_in(page,url); section(page,"Apps"); all_jobs(page); page.locator("#hunt summary",has_text="About this list").click(); page.locator("#hunt").get_by_text(words).wait_for()
            expect(("Atlas also fetches" in page.locator("#hunt").inner_text())==(problem is None),f"FETCH-8 what the list says with problem {problem}"); page.close()
    # RATE-2. Settings without a rating part: fetching goes on, and the card and the posting say why nothing is rated.
    with atlas(True) as url:
        bare = kept.own(); del bare["rating"]
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(bare)); call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(lists()))
        page = opened(url); card = page.locator("#fetch"); why = "The settings have no rating part, so no posting is rated."   # the card adds that ratings made before stay
        card.get_by_text(why).wait_for(); card.get_by_role("button",name="Fetch now").click(); card.get_by_text("Last fetched ",exact=False).wait_for(); every(page,"unrated")
        all_jobs(page); hunt = page.locator("#hunt"); hunt.locator(".post").first.wait_for(); expect("Not rated yet" in hunt.inner_text(),"RATE-2 the list without a rating part")
        hunt.locator(".post").first.click(); hunt.get_by_text("Not rated. Atlas fetched this posting. "+why).wait_for(); page.close()
    # MATCH-3. Every state of the card, from answers made up here.
    with atlas(True) as url:
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own())); call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(lists()))
        now = datetime.now(timezone.utc); ago = lambda **d:(now-timedelta(**d)).isoformat(timespec="seconds")
        missed = [dict(id=f"{n:012x}",title=f"Seed Packer {n}",company="Sample Gardens",source="greenhouse",why=why) for n,why in enumerate(("board","site","employer","local"),1)]
        base = dict(since=ago(days=5),days=4.2,copy_as_of=ago(hours=1),both=41,only_atlas=9,only_older=60,not_read=0,missed=missed,why=dict(site=30,employer=10,local=15,board=5),problem=None)
        answer = [base]
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/v1/job-search/compare",lambda r:r.fulfill(json=answer[0]) if answer[0] else r.abort())
        sign_in(page,url); section(page,"Apps"); job_settings(page,"Fetching"); card = page.locator("#fetch"); said = lambda t:card.get_by_text(t,exact=False).first.wait_for()
        said("Covers 4.2 days, from "); said("to the older app’s last copy."); said("What only the older app found, newest 4 of 60"); card.locator("summary").click(); said("Employer not on your list"); every(page,"missed")
        def shows(given,*words,name):
            answer[0] = given; section(page,"Status"); section(page,"Apps")
            for t in words: said(t)
            every(page,name)
        shows(dict(base,only_older=0,missed=[],why=dict(site=0,employer=0,local=0,board=0)),"Atlas missed nothing that the older app found.",name="none")
        expect(not card.locator("summary").count(),"MATCH-3 a list with nothing in it")
        shows(dict(base,only_older=0,not_read=26,missed=[],why=dict(site=0,employer=0,local=0,board=0)),"26 more are not compared","Atlas missed nothing on the job boards it has read.",name="unread")
        shows(dict(base,copy_as_of=ago(days=3),problem="The list of employers and searches is missing"),"The older app has sent nothing since ","The list of employers and searches is missing.",name="stale")
        shows(dict(base,both=0,only_atlas=0,only_older=0,missed=[]),"Neither app has found a new posting in that time.",name="nothing")
        shows(None,"Not updated. This could not be read again.",name="lost")
        card.get_by_role("button",name="Try again").click(); said("Not updated. This could not be read again."); expect("Neither app has found a new posting" in card.inner_text(),"MATCH-3 a failed retry throws away what was read")
        answer[0] = base; card.get_by_role("button",name="Try again").click(); said("What only the older app found"); expect("could not be read" not in card.inner_text(),"MATCH-3 coming back")
        shows(dict(base,copy_as_of=ago(days=6),since=ago(days=5),days=0,both=0,only_atlas=0,only_older=0,missed=[]),"Too early to tell.",name="before")
        expect("Neither app" not in card.inner_text(),"MATCH-3 nothing is said of a time no copy covers")
        # Signing out forgets the card and the order that was picked.
        page.locator("#fetch").wait_for(); page.evaluate("forgetHunt()"); expect(page.evaluate("!seek.versus&&!hunt.picked&&!fetchBox.children.length"),"MATCH-4 sign-out keeps the card or the order")
        page.close()
    # FETCH-10. Employers only partly read are said on the card, which lists no failure for them.
    with atlas(True) as url:
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own())); call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(lists()))
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
        part = dict(ok=True,why="the site asked Atlas to slow down",added=0,found=30,closed=0,waiting=14,skipped=0)
        last = dict(at="2026-12-30T12:00:00+00:00",added=0,sources=[dict(part,name="Alder Parks (workday)"),dict(part,name="Birch Parks (workday)"),dict(name="Remotive",ok=True,why="asked a short time ago",added=0),*(dict(name=f"{n} Parks (workday)",ok=True,why=why,added=0,asked=False,before=before) for n,why,before in (("Cedar","asked in the last day",dict(ok=False,why="there is no such board at this site",at="2026-12-29T12:00:00+00:00")),("Damson","Workday asked Atlas to slow down",dict(ok=True,why=None,found=3,waiting=2,at="2026-12-29T12:00:00+00:00")),("Elm","Workday asked Atlas to slow down",None)))])
        def partly(route):
            answer = route.fetch(); route.fulfill(response=answer,json={**answer.json(),"last":last})
        page.route("**/v1/job-search/fetch",partly); sign_in(page,url); section(page,"Apps"); job_settings(page,"Fetching"); card = page.locator("#fetch")
        card.get_by_text("2 sources only partly read: the site asked Atlas to slow down. 1 Workday employer not asked this time: asked in the last day. 2 Workday employers not asked this time: Workday asked Atlas to slow down. 30 postings left for a later fetch.",exact=False).wait_for()      # and FETCH-14
        said = card.inner_text(); expect("1 source failed" in said and "Cedar Parks (workday): there is no such board at this site, asked " in said and said.count(" Parks")==1,"FETCH-10 and 14 which employers are called failed: "+said); every(page,"partly"); page.close()
    # A card opened while a run goes on is asked for at once, not after the run.
    with atlas(True) as url:
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own())); call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(lists()))
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
        def running(route):
            answer = route.fetch(); route.fulfill(response=answer,json={**answer.json(),"running":True})
        page.route("**/v1/job-search/fetch",running); sign_in(page,url); section(page,"Apps"); job_settings(page,"Fetching")
        page.locator("#fetch").get_by_text("The older app has sent no copy yet").wait_for(); page.unroute_all(behavior="ignoreErrors"); page.close()      # the page asks every 3 seconds while a run goes on
    expect(not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-07 and JOB-08 in the browser: all checks passed"); sys.exit(bool(problems))
