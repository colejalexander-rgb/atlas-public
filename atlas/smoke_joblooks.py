"""JOB-27 in Chromium: the limits beside the jobs, what each rule left out, and lists that go on while they are scrolled. Every record is made up."""
import json, re, sqlite3, sys, tempfile, time, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_fetch as boards, test_job_search as kept
from browser_case import CUT, NAMELESS, SMALL, TOKEN, all_jobs, browser, comes, looks, picture, rated, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
EVIL = '<img src=x onerror="window.ran=1">'
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
MANY = 130
RECORDS = dict(passes=[],locals=[],postings=[blank("postings",id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n%7}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description=f"Pack seeds {n}. "*300,first_seen=at(1),last_seen=at(0),active=1) for n in range(1,MANY+5)],
    ratings=[blank("ratings",id=id(n),passed=1,rank=95-n/2,rule_components="{}",rule_verdict="maybe",rule_why='["close to the last job"]',rule_why_not='["asks for weekends"]',rule_gaps="[]",reasons="[]",scored_at=at(1),yoe=9 if n==MANY+1 else 2,sal_min=50000,sal_max=60000,commute_min=12,kw_hits="[]",kw_missing="[]") for n in range(1,MANY+2)],
    decisions=[blank("decisions",id=id(MANY+k),status="applied",applied_at=at(k+20),updated_at=at(k+20)) for k in (2,3,4)])
def dropped(folder):
    """What a fetch would have kept of postings that the rules dropped."""
    about = lambda n,town,title="Seed Packer":json.dumps(dict(title=f"{title} {n}",company="Demo Nursery",location=town,url="javascript:window.ran=1" if title==EVIL else f"https://jobs.example.invalid/d/{n}"))
    rows = [*((f"f{n}","family",None) for n in range(900)),*((f"p{n:03}","pay",about(n,"Exampleton, OH")) for n in range(60)),*((f"t{n}","town",about(n,"Newtown, OH")) for n in range(5)),("t9","town",about(9,"Oldtown, OH")),("x1","title",about(1,"Exampleton, OH",EVIL)),("u1",None,None)]
    c = sqlite3.connect(folder+"/test.db")
    with c: c.executemany("INSERT INTO job_dropped(id,at,why,about) VALUES(?,?,?,?)",[(i,time.time(),why,a) for i,why,a in rows])
    c.close()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    # These checks hold readings back and count them, so the page is not told of writes (LIVE-01).
    page.route("**/v1/live",lambda r:r.abort())
    box = page.locator("#jobday"); hunt = page.locator("#hunt"); text = lambda:box.inner_text(); press = lambda name,root=None:(root or box).get_by_role("button",name=name,exact=True); tab = lambda name:box.locator(".jobviews button",has_text=name)
    picks = box.locator(".jobline-pick"); posts = hunt.locator(".post"); title = lambda:page.evaluate("document.activeElement.textContent"); rule = lambda name:box.locator(".lookrule",has=page.locator("b",has_text=re.compile(f"^{name}$"))); y = lambda:page.evaluate("scrollY")
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[:900]}")
    def key(k): comes(lambda:page.evaluate("jobEarly()"),False); page.keyboard.press(k)
    def down(rows,all_):
        """Scroll until all of a list is there, and say how many parts that took."""
        for n in range(60):
            if rows.count()==all_: return n
            page.evaluate("scrollTo(0,document.documentElement.scrollHeight)"); page.wait_for_timeout(120)
        return None
    def every(name):
        size = page.viewport_size
        for width,theme in looks(page,(320,390,768,1440,1920)):
            where = f"LOOK-11 {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
            for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found[:5]}")
            picture(page,f"looks-{name}-{width}-{theme}")
        page.set_viewport_size(size)
    sign_in(page,url); s = kept.own(); s["titles"].update(exclude=[r"\bhead\b",r"\bnight\b",r"\bcook|chef\b"],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s)); call(url,"job-search/searches",request_id="w",revision=0,searches=json.dumps(boards.only("greenhouse","lever","jobicy")))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a"); dropped(d); rated(d)
    # LOOK-1. What is looked for, above the jobs, each a press from where it is changed.
    section(page,"Apps"); says(f"{MANY} jobs worth your time"); box.get_by_text("Search rules and results",exact=True).click(); tiles = box.locator(".looktiles button"); comes(tiles.count,6); got = tiles.all_inner_texts(); expect(len(got)==6 and all(w in " ".join(got) for w in ("seed packer","$50,000 or more","Up to 40 min or remote","Up to 3 years","2 employers, 1 search","68, see why")),f"LOOK-1 the tiles: {got}")
    for name,head in (("Pay","Your limits"),("Reads","Employers")): box.locator(".looktiles button",has_text=name).click(); expect(comes(lambda:box.locator(".jobsetpane .jobtitle").inner_text(),head)==head,"LOOK-1 to "+head); tab("Jobs").click(); picks.first.wait_for()
    expect(picks.count()==25,f"LOOK-6 read at first: {picks.count()}"); every("today")
    # LOOK-2 to 5. Every rule, its number, its jobs and the towns.
    box.locator(".lookmore").click(); says("What decides which jobs you see"); expect(box.locator(".lookrule").count()==12,"LOOK-2 the rules"); expect("900 other titles" in rule("Titles you look for").inner_text() and "60 left out" in rule("Pay").inner_text() and "At least $50,000 a year." in rule("Pay").inner_text() and "1 left out" in rule("Years of experience").inner_text() and "none left out" in rule("Licenses").inner_text() and "settings file" in rule("Licenses").inner_text(),"LOOK-2 the numbers: "+box.locator(".lookrules").inner_text())
    says("1 job that an earlier fetch left out has no reason yet"); expect("head, night" in rule("Words that leave a title out").inner_text() and "1 more rule" in rule("Words that leave a title out").inner_text(),"LOOK-2 the words"); every("rules")
    rule("Pay").locator(".lookcount").click(); jobs = rule("Pay").locator(".lookjob"); comes(jobs.count,25); part = jobs.count(); jobs.nth(part-1).scroll_into_view_if_needed(); expect(comes(jobs.count,60)==60 or (jobs.last.scroll_into_view_if_needed(),comes(jobs.count,60))[1]==60,f"LOOK-4 the list goes on: {jobs.count()}"); expect(len(set(jobs.locator("b").all_inner_texts()))==60,"LOOK-4 a job twice"); link = jobs.first.locator("a"); expect(link.get_attribute("rel")=="noopener noreferrer" and link.get_attribute("href").startswith("https://jobs.example.invalid/d/"),"LOOK-4 the link")
    rule("Words that leave a title out").locator(".lookcount").click(); says("The original address is not a safe web link"); expect(not box.locator("img").count() and not page.evaluate("window.ran"),"LOOK-10 what a posting says ran"); rule("Pay").locator(".lookcount").click(); expect(jobs.count()==0,"LOOK-4 putting it away")
    rule("Years of experience").locator(".lookcount").click(); rule("Years of experience").locator(".post").click(); hunt.get_by_text("What the posting said").wait_for(); hunt.get_by_role("button",name="Back to your picks").click(); comes(lambda:box.locator(".lookrules").is_visible(),True); expect(box.locator(".lookrules").is_visible(),"LOOK-8 the rules close")
    row = rule("Years of experience").locator(".post"); row.focus(); comes(lambda:page.evaluate("jobEarly()"),False); page.keyboard.press("s"); page.wait_for_timeout(300); expect(not page.evaluate("jobs.busy") and "is saved" not in text(),"LOOK-4 a key on a job in the rules decides about another")
    press("Newtown, 5 jobs").click(); expect(comes(lambda:page.evaluate("[document.activeElement.key,[...document.querySelectorAll('.townadd input')].map(n=>n.value).join()].join()"),"field minutes,Newtown,")=="field minutes,Newtown,","LOOK-5 the town in the form: "+page.evaluate("document.activeElement.key||''")); page.keyboard.type("15"); press("Add the town").click(); press("Save").click(); says("Saved. It counts from the next fetch.")
    tab("Jobs").click(); comes(lambda:press("Newtown, 5 jobs").count(),0); expect(press("Newtown, 5 jobs").count()==0 and press("Oldtown, 1 job").count()==1,"LOOK-5 an added town is still missing"); box.locator(".lookmore").click(); expect(not box.locator(".lookrules").is_visible(),"LOOK-2 closing")
    # LOOK-6 and 8 on a wide page: reading more moves nothing, and the next job follows.
    picks.nth(3).click(); comes(title,"Seed Packer 4"); box.locator(".jobtext summary").wait_for(); page.evaluate("document.querySelector('.jobpick').scrollTop=150"); before = page.evaluate("document.querySelector('.jobpick').scrollTop"); del asked[:]; took = down(picks,MANY); expect(took is not None and len([u for u in asked if "/day?" in u])<=6 and all("size=25" in u for u in asked if "/day?" in u),f"LOOK-6 to the end: {picks.count()} {asked}")
    says(f"That is all {MANY}."); expect(len(set(picks.locator("b").all_inner_texts()))==MANY and [int(t.split()[-1]) for t in picks.locator("b").all_inner_texts()]==list(range(1,MANY+1)),"LOOK-6 the order, or a job twice"); pane = box.locator(".jobpick").bounding_box(); expect(title()=="Seed Packer 4" and before>0 and page.evaluate("document.querySelector('.jobpick').scrollTop")==before and 0<=pane["y"]<200 and pane["y"]+pane["height"]<=901,f"LOOK-8 the open job moved: {title()} {before} {pane}")
    picks.nth(89).click(); comes(title,"Seed Packer 90"); was = y(); key("s"); expect(comes(title,"Seed Packer 91")=="Seed Packer 91","LOOK-8 the next job: "+title()); comes(lambda:page.evaluate("jobs.busy"),False); expect(abs(y()-was)<200 and picks.count()==MANY-1,f"LOOK-8 the place after a decision: {was} {y()} {picks.count()}"); key("l"); expect(comes(title,"Seed Packer 92")=="Seed Packer 92","LOOK-8 after Later: "+title())
    press("Open everything about it").click(); hunt.get_by_text("What the posting said").wait_for(); hunt.get_by_role("button",name="Back to your picks").click(); expect(comes(lambda:"Seed Packer 92" in title(),True) and comes(lambda:abs(y()-was)<300,True),f"LOOK-8 back from everything: {title()} {was} {y()}")
    # LOOK-8 on a phone.
    page.set_viewport_size(dict(width=390,height=844)); press("All picks").click(); comes(lambda:picks.first.is_visible(),True); picks.nth(60).scroll_into_view_if_needed(); page.wait_for_timeout(200); was = y(); name = picks.nth(60).locator("b").inner_text(); picks.nth(60).click(); expect(comes(title,name)==name and box.locator(".picktitle").bounding_box()["y"]<500 and not box.locator(".joblooks").is_visible(),"VIEW-2 the job on a phone: "+title()); press("All picks").click(); expect(comes(lambda:abs(y()-was)<3,True),f"LOOK-8 back on a phone: {was} {y()}")
    # LOOK-9. A part that cannot be read, with the keyboard too. Then the list has changed elsewhere.
    page.evaluate("scrollTo(0,0);jobs.size=25;loadJobs()"); comes(picks.count,25); page.route("**/job-search/day*",lambda r:r.abort()); page.evaluate("scrollTo(0,document.documentElement.scrollHeight)"); says("The rest could not be read."); expect(picks.count()==25,"LOOK-9 what was there"); page.unroute("**/job-search/day*"); press("Try again").focus(); page.keyboard.press("Enter"); expect(comes(lambda:picks.count()>=50,True),"LOOK-9 trying again")
    change = lambda n:call(url,"job-search/decide",request_id=f"d{n}",posting=id(n),version=call(url,"job-search/postings/"+id(n))["change"]["version"],change='{"status":"shortlisted"}')
    change(2); change(3); comes(picks.count,picks.count()); left = MANY-3; down(picks,left); names = picks.locator("b").all_inner_texts(); expect(len(names)==left==len(set(names)) and "Seed Packer 2" not in names,f"LOOK-6 a list that changed meanwhile: {len(names)} {len(set(names))}")
    # Ratings that change meanwhile: two jobs trade places, with the same number and the same last row.
    def rank(n,r): c = sqlite3.connect(d+"/test.db"); c.execute("UPDATE job_ratings SET rank=? WHERE id=?",(r,id(n))); c.commit(); c.close()
    page.evaluate("scrollTo(0,0);jobs.size=25;loadJobs()"); comes(picks.count,25); rank(6,70); rank(50,92); down(picks,left); names = picks.locator("b").all_inner_texts(); expect(len(names)==left==len(set(names)),f"LOOK-6 two that traded places: {len(names)} {len(set(names))}"); rank(6,92); rank(50,70)
    # The last one that is read, decided about before more is there. Save, then Later.
    for press_,says_ in (("Save","is saved"),("Later","comes back after")):
        page.route("**/job-search/day*start=25*",lambda r:r.abort()); page.evaluate("scrollTo(0,0);jobs.later=[];jobs.size=25;loadJobs()"); comes(picks.count,25); page.evaluate("loadJobs()"); page.wait_for_timeout(300); last = picks.nth(24).locator("b").inner_text(); every_ = call(url,f"job-search/day?day={datetime.now():%Y-%m-%d}&since={datetime.now():%Y-%m-%d}T00:00:00%2B00:00&size=40")["picks"]; then = every_[25]["title"]
        picks.nth(24).click(); comes(title,last); comes(lambda:page.evaluate("jobEarly()"),False); press(press_).click(); says(says_); expect(comes(title,then)==then,f"LOOK-8 after the last one that was read, {press_}: {title()} and not {then}"); page.unroute("**/job-search/day*start=25*"); press("All picks").click()
    left -= 1; slow = lambda r:(page.wait_for_timeout(700),r.continue_())
    def last_of(route):
        """Opens the last of 25 that are read, while more cannot be."""
        page.route("**/job-search/day*start=25*",lambda r:r.abort()); page.evaluate("scrollTo(0,0);jobs.later=[];jobs.size=25;loadJobs()"); comes(picks.count,25); page.evaluate("loadJobs()"); page.wait_for_timeout(300); then = call(url,f"job-search/day?day={datetime.now():%Y-%m-%d}&since={datetime.now():%Y-%m-%d}T00:00:00%2B00:00&size=40")["picks"]; last = picks.nth(24).locator("b").inner_text()
        picks.nth(24).click(); comes(title,last); comes(lambda:page.evaluate("jobEarly()"),False); page.unroute("**/job-search/day*start=25*"); page.route("**/job-search/day*",route); return then
    # Another one opened while the list is read stays open.
    last_of(slow); press("Later").click(); press("All picks").click(); name = picks.nth(2).locator("b").inner_text(); picks.nth(2).click(); page.wait_for_timeout(2500); expect(box.locator(".picktitle").inner_text()==name,f"LOOK-8 a late reading takes the open job away: {box.locator('.picktitle').inner_text()} and not {name}"); page.unroute("**/job-search/day*"); press("All picks").click()
    # Saved, but the list cannot be read right after: the place comes back with it.
    then = last_of(lambda r:r.abort()); press("Save").click(); says("Not updated."); page.unroute("**/job-search/day*"); press("Try again").click(); expect(comes(lambda:box.locator(".picktitle").inner_text(),then[25]["title"])==then[25]["title"],f"LOOK-8 after a failed reading: {box.locator('.picktitle').inner_text()}"); left -= 1; press("All picks").click()
    # An answer that takes other jobs away too skips none.
    then = last_of(lambda r:r.continue_()); gone = then[24]["company"]; want = next(p["title"] for p in then[25:] if p["company"]!=gone); press("Not interested").click(); press("Not this company, hide it").click(); expect(comes(lambda:box.locator(".picktitle").inner_text(),want)==want,f"LOOK-8 after hiding an employer: {box.locator('.picktitle').inner_text()} and not {want}"); page.unroute("**/job-search/day*"); press("All picks").click(); page.evaluate("jobs.later=[]")
    # LOOK-7 and 8 in All jobs.
    page.set_viewport_size(dict(width=1440,height=900)); all_jobs(page); hunt.get_by_text(f"{MANY+4} postings").wait_for(); expect(box.locator(".looktiles").is_visible(),"LOOK-1 in All jobs"); every("all"); took = down(posts,MANY+4); expect(took is not None and len(set(hunt.locator(".post b").all_inner_texts()))==MANY+4,f"LOOK-7 to the end: {posts.count()}"); expect(hunt.get_by_role("button",name="Next").count()==0,"LOOK-7 pages")
    posts.nth(70).scroll_into_view_if_needed(); page.wait_for_timeout(100); top = posts.nth(70).bounding_box()["y"]; posts.nth(70).click(); hunt.get_by_text("What the posting said").wait_for(); expect(abs(posts.nth(70).bounding_box()["y"]-top)<3 and hunt.locator(".posting").bounding_box()["y"]<200,f"LOOK-8 the row moved: {top} {posts.nth(70).bounding_box()}"); hunt.get_by_role("button",name="Back to the list").click(); expect(abs(posts.nth(70).bounding_box()["y"]-top)<3,"LOOK-8 the row after closing")
    page.set_viewport_size(dict(width=390,height=844)); posts.nth(70).scroll_into_view_if_needed(); page.wait_for_timeout(200); was = y(); posts.nth(70).click(); hunt.get_by_text("What the posting said").wait_for(); expect(not box.locator(".joblooks").is_visible() and hunt.get_by_role("button",name="Back to the list").bounding_box()["y"]<400,"LOOK-8 a posting on a phone"); hunt.get_by_role("button",name="Back to the list").click(); expect(comes(lambda:abs(y()-was)<3,True),f"LOOK-8 All jobs on a phone: {was} {y()}")
    hunt.get_by_label("Title, employer or place").fill("packer 1"); many = sum("1" in f"{n} {n%7}" for n in range(1,MANY+5)); hunt.get_by_text(f"{many} postings").wait_for(); expect(comes(posts.count,25)==25,f"LOOK-7 a search begins at the top: {posts.count()}")
    # What is looked for cannot be read: said, and the jobs stay.
    tab("Jobs").click(); page.evaluate("loadJobs()"); page.route("**/job-search/looks",lambda r:r.abort()); page.evaluate("look.data=null;loadLooks()"); says("What Atlas looks for could not be read."); expect(picks.count()>0,"LOOK-1 the jobs go too"); page.unroute("**/job-search/looks"); press("Try again").click(); says("$50,000 or more")
    # LOOK-10.
    expect(not any(w in u for u in asked for w in ("Seed","Newtown","Nursery",TOKEN)) and not any(w in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])") for w in ("Packer","Newtown")),"LOOK-10 what leaves the page"); page.click("#disconnect"); expect(page.evaluate("look.data===null&&jobs.data===null"),"LOOK-10 signing out"); expect(not page.evaluate("window.ran") and not errors,"script errors: "+"; ".join(errors))
print("\n".join(problems) or "JOB-27 in the browser: all checks passed"); sys.exit(bool(problems))
