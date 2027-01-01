"""JOB-30 in Chromium: the sum behind the score ring. Every record is made up."""
import json, os, sqlite3, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import CUT, NAMELESS, SMALL, TOKEN, all_jobs, browser, comes, looks, picture, rated, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
EVIL = '<img src=x onerror="window.ran=1">'
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
TEXT = "Pack and label seeds for the spring orders. Work with compost and seedlings in the greenhouse. Keep the benches tidy. Minimum of 3 years of experience. Some on-call weeks and overtime at planting time. " + EVIL
def job(n,title,**more): return blank("postings",**{**dict(id=id(n),source="a",external_id=str(n),company="Sample Gardens" if n!=2 else "Sample Clinic",title=title,location="Exampleton, OH",url=f"https://jobs.example.invalid/{n}",description=TEXT,first_seen=at(1),last_seen=at(0),active=1),**more})
def scored(n,rank,**more): return blank("ratings",**{**dict(id=id(n),passed=1,eligible=1,rank=rank,rule_components='{"scale": 2}',rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1),yoe=3,family="plants",
    salary_lane="compromise",sal_min=52000,sal_max=58000,loc_weight=.8,loc_note="on-site in Exampleton, ~20 min drive (town estimate, verify site)",commute_min=20,work_mode="on-site",kw_hits="[]",kw_missing="[]"),**more})
RECORDS = dict(passes=[],locals=[],decisions=[],postings=[job(1,"Seed Packer"),job(2,"Nursery Helper"),job(3,"Bulb Sorter",description=None)],
    ratings=[scored(1,90.0,gaps='["No forklift ticket","Pay is under your floor"]',why_not='["Heavy lifting all day"]'),scored(2,89.0),scored(3,12.0,components='{"skill_fit":72,"actionable":58,"compensation":55}',ai_fit=70,ai_verdict="maybe",ai_scored_at=at(2),rule_components=None,rule_verdict=None)])
PICTURES = os.environ.get("SCORE_PICTURES")

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    box = page.locator("#jobday"); hunt = page.locator("#hunt"); ring = box.locator(".jobpick .scorebutton"); sums = box.locator(".jobpick .jobhow"); picks = box.locator(".jobline-pick")
    sign_in(page,url); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own()))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    total = call(url,"job-search/score/"+id(1))["total"]      # the first one's saved score is today's sum, the second's is not
    c = sqlite3.connect(d+"/test.db")
    with c: c.execute("UPDATE job_ratings SET rank=? WHERE id=?",(total,id(1))); c.execute("UPDATE job_ratings SET rank=? WHERE id=?",(total-1,id(2))); c.execute("UPDATE job_ratings SET rank=? WHERE id=?",(12,id(3)))
    c.close(); rated(d)
    section(page,"Apps"); picks.first.wait_for()
    def choose(name): picks.filter(has_text=name).click(); comes(lambda:box.locator(".picktitle").inner_text(),name); page.wait_for_timeout(400)
    choose("Seed Packer"); expect(ring.get_attribute("aria-expanded")=="false" and not sums.is_visible(),"SCORE-1 closed at first")
    ring.focus(); page.keyboard.press("Enter"); sums.locator("table").wait_for(); said = sums.inner_text()
    expect(ring.get_attribute("aria-expanded")=="true" and all(w in said for w in ("Your chance of being hired","What they ask for","Similar work and skills","Facts that do not count","Pay","Growth","Hours and steadiness","Place","on-call","Total")),"SCORE-2: "+said)
    points = [float(t.replace("−","-")) for t in sums.locator("tr:is(.part,.cut) td:last-child").all_inner_texts()]; shown = float(sums.locator(".total td").inner_text()); expect(abs(sum(points)-shown)<.01 and shown==total and "saved on" not in said,f"SCORE-2 the sum: {points} {shown} {total}")
    expect(not page.evaluate("window.ran") and not box.locator("img").count(),"SCORE-5 what a posting says ran")
    for width,theme in looks(page,(320,390,768,1440,1920)):
        comes(lambda:sums.is_visible(),True); expect(sums.is_visible() and not sideways(page),f"SCORE-5 {width} {theme} scrolls sideways or is closed")
        for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"SCORE-5 {width} {theme} {what} {found[:5]}")
        picture(page,f"score-{width}-{theme}")
    page.set_viewport_size(dict(width=1440,height=900))
    sums.locator("table").click(); ring.focus(); page.keyboard.press("Enter"); expect(not sums.is_visible(),"SCORE-1 closing")
    page.keyboard.press("Enter"); sums.locator("table").wait_for(); page.keyboard.press("Escape"); expect(not sums.is_visible() and page.evaluate("document.activeElement.key")=="score "+id(1),"SCORE-1 Escape")
    choose("Nursery Helper"); ring.click(); sums.locator("table").wait_for(); expect("With today’s settings" in sums.inner_text(),"SCORE-3: "+sums.inner_text())
    choose("Bulb Sorter"); ring.click(); sums.locator("table").wait_for(); said = sums.inner_text(); expect("old score" in said and "older app’s AI" in said and "72" in said and "Total" not in said and "Adds" not in said,"SCORE-4: "+said)
    # SCORE-2 and 5. The verdict in words, a row's pay and drive, the order and the type of role.
    choose("Seed Packer"); said = box.locator(".jobpick").inner_text(); expect("older app’s AI, not counted" in said and "No forklift ticket" in said and "under your floor" not in said,"SCORE-9: "+said[:600])
    choose("Seed Packer"); expect(any(w in box.locator(".jobhead").inner_text() for w in ("Strong chance","Possible","Long shot")),"SCORE-2 the verdict: "+box.locator(".jobhead").inner_text())
    expect("a year · 20 min drive" in picks.first.inner_text(),"SCORE-5 pay and drive: "+picks.first.inner_text())
    sort = box.get_by_label("Sort by"); role = box.get_by_label("Type of role"); sort.select_option("pay"); role.select_option(label="Other"); expect(comes(lambda:"No job of this type" in box.inner_text(),True),"SCORE-5 the filter: "+box.inner_text()[:300])
    role.select_option(label="All types"); sort.select_option("best"); comes(picks.count,3)
    # SCORE-8. The industry is a guess from the employer's name, and Unknown is a choice of its own.
    trade = box.get_by_label("Industry"); choose("Seed Packer"); expect("Industry unknown" in box.locator(".jobpick .jobhead").inner_text(),"SCORE-8 unknown: "+box.locator(".jobpick .jobhead").inner_text())
    trade.select_option(label="Health care"); expect(comes(picks.count,1)==1 and comes(lambda:"Industry, as a guess: Health care" in box.locator(".jobpick .jobhead").inner_text(),True),"SCORE-8 the filter: "+box.inner_text()[:300])
    trade.select_option(label="Unknown"); expect(comes(picks.count,2)==2,"SCORE-8 Unknown: "+box.inner_text()[:300])
    trade.select_option(label="Retail"); expect(comes(lambda:"No job of this industry" in box.inner_text(),True),"SCORE-8 none: "+box.inner_text()[:300])
    for width in (390,1440): page.set_viewport_size(dict(width=width,height=900)); expect(not sideways(page),f"SCORE-8 {width} scrolls sideways"); picture(page,f"industry-{width}")
    trade.select_option(label="All industries"); comes(picks.count,3); choose("Bulb Sorter")
    box.locator(".jobtext").get_by_role("button",name="Open everything about it").click(); hunt.get_by_text("What the posting said").wait_for(); hunt.locator(".scorebutton").click(); hunt.locator(".jobhow table").wait_for(); expect(not sideways(page),"SCORE-1 in All jobs"); expect("Industry unknown" in hunt.inner_text(),"SCORE-8 on the open posting")
    hunt.get_by_role("button",name="Back to").click(); all_jobs(page); many_of = hunt.locator(".job-row"); hunt.get_by_label("Industry").select_option(label="Health care"); expect(comes(many_of.count,1)==1,f"SCORE-8 in All jobs: {many_of.count()}")
    if PICTURES:      # the list with its three controls, and the sum open beside or above it
        for name,size in (("phone",(390,844)),("desktop",(1440,1150))):
            shot = b.new_page(viewport=dict(width=size[0],height=size[1]),device_scale_factor=2); sign_in(shot,url); section(shot,"Apps"); day = shot.locator("#jobday"); day.locator(".jobline-pick").filter(has_text="Seed Packer").click()
            day.locator(".jobpick .scorebutton").click(); day.locator(".jobpick .jobhow table").wait_for(); shot.wait_for_timeout(500)
            if name=="desktop": shot.evaluate("scrollTo(0,0)"); shot.screenshot(path=f"{PICTURES}/{name}.png")
            else:      # a phone shows the list or the job, so both are put side by side
                shot.evaluate("document.querySelector('.jobpick .jobhead').scrollIntoView();scrollBy(0,-90)"); shot.screenshot(path=f"{PICTURES}/phone-sum.png")
                day.get_by_role("button",name="All picks").click(); day.locator(".jobsift").wait_for(); shot.evaluate("document.querySelector('.joblist').scrollIntoView();scrollBy(0,-70)"); shot.wait_for_timeout(500); shot.screenshot(path=f"{PICTURES}/phone-list.png")
            shot.close()
    expect(not errors,f"errors on the page: {errors}")

print("\n".join(problems) or "smoke_jobscore passed"); sys.exit(bool(problems))
