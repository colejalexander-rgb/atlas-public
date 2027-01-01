"""JOB-32 in Chromium: where each fact comes from, the counts that open, and a Today that shows a job and a due follow-up on a phone. Every record is made up."""
import json, sqlite3, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import CUT, NAMELESS, SMALL, TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
now = datetime.now(timezone.utc); at = lambda days:(now-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Pack seeds and keep the bench tidy. Requires 2 years of experience in a greenhouse.",salary_min=50000,salary_max=58000,first_seen=at(1),last_seen=at(0),active=1),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=id(n),passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why='["close to the last job"]',rule_why_not="[]",rule_gaps="[]",reasons="[]",yoe=2,commute_min=20,work_mode="onsite",scored_at=at(1)),**more})
def went(n,status,days,**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(days),updated_at=at(days)),**more})
day = lambda days:(datetime.now()+timedelta(days=days)).strftime("%Y-%m-%d")
RECORDS = dict(passes=[],locals=[],
    postings=[one(1,title="Greenhouse Coordinator"),one(2,salary_min=None,salary_max=None,description="Pay is $52,000 to $60,000 a year. Requires 2 years of experience in a greenhouse."),*(one(n) for n in range(3,7)),
        one(7,salary_min=30000,salary_max=31000),one(8,title="Nursery Lead"),*(one(n) for n in range(30,34))],
    ratings=[rated(1),rated(2,sal_min=52000,sal_max=60000,sal_source="$52,000 to $60,000"),*(rated(n) for n in range(3,7)),rated(7,sal_min=30000,sal_max=31000),rated(8,sal_max=30000)],
    decisions=[went(30,"applied",20,next_action="Follow up",next_action_at=day(-2)),went(31,"applied",15),went(32,"interview",12,updated_at=at(2),next_action="Prepare for the interview",next_action_at=day(1)),went(33,"offer",26,updated_at=at(1))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844),permissions=["clipboard-read","clipboard-write"]); page = context.new_page()
    errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append((r.method,r.url)))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); way = box.locator(".jobway"); rules = box.get_by_text("Search rules and results",exact=True); rows = box.locator(".jobline-pick")
    def says(words): got = comes(lambda:words in text(),True); expect(got,f"not said: {words}: {text()[:900]}")
    sign_in(page,url)
    given = kept.own(); given["pay"]["floor"] = 40000; given["titles"].update(exclude=[],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(given))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    section(page,"Apps"); rows.first.wait_for()

    # SHOW-3. On a phone the first job and the due follow-up are on the screen, and the counts and limits are one press away (JOB-23).
    def above(n): r = n.bounding_box(); return bool(r) and r["y"]+r["height"]<=page.locator("#tabs").bounding_box()["y"]
    expect(above(rows.first),f"SHOW-3 the first job is below the screen: {rows.first.bounding_box()}")
    copy = box.get_by_role("button",name="Copy the note for Seed Packer 30",exact=True); expect(copy.is_visible() and above(copy),"SHOW-3 the due follow-up is not in sight")
    expect(not way.is_visible() and rules.is_visible(),"SHOW-3 the counts are not folded")
    picture(page,"show-phone-folded")
    rules.click(); expect(way.is_visible() and box.locator(".joblooks").is_visible(),"SHOW-3 it does not open")

    # SHOW-4. The note of a due follow-up, copied in one press. Nothing is sent.
    expect(box.locator(".jobsift select").evaluate_all("l=>l.map(n=>n.ariaLabel)")==["Sort by","Type of role","Industry"],"the lists have no name")
    before = len(asked); box.get_by_role("button",name="Copy the note for Seed Packer 30",exact=True).click(); says("The note is copied. Atlas sends nothing.")
    note = page.evaluate("navigator.clipboard.readText()"); expect("Seed Packer 30" in note and "Sample Gardens 30" in note and "{" not in note,f"SHOW-4 the note: {note}")
    expect(not [a for a in asked[before:] if a[0]!="GET"],f"SHOW-4 something was sent: {asked[before:]}")
    for width,theme in looks(page,(320,390,768,1440)):
        expect(not sideways(page),f"SHOW {width} {theme} scrolls sideways")
        for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found or (what=="too small" and width>699),f"SHOW {width} {theme}: {what} {found[:5]}")
        picture(page,f"show-open-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844)); rules.click(); expect(not way.is_visible(),"SHOW-3 it does not close")

    # SHOW-2. Each count opens the jobs behind it.
    def count(name):
        box.locator(".jobviews button",has_text="Today").click()
        if not way.is_visible(): rules.click()
        box.locator(".jobway button",has_text=name).click()
    count("held"); expect(comes(lambda:page.evaluate("jobs.view+' '+hunt.weak"),"all true")=="all true","SHOW-2 held")
    box.locator(".jobviews button",has_text="Today").click(); box.get_by_role("button",name="Saved").click(); comes(lambda:page.evaluate("!!hunt.saved"),True); count("held"); expect(comes(lambda:page.evaluate("!!hunt.saved"),False) is False,"SHOW-2 held after Saved")
    count("worth a look"); aside = box.locator(".jobaside"); aside.wait_for(); expect(aside.bounding_box()["y"]<rows.first.bounding_box()["y"],"SHOW-2 the left-out jobs are under the endless list"); expect(aside.evaluate("n=>n.open") and "under your lowest pay" in aside.inner_text(),"SHOW-2 the left-out jobs: "+aside.inner_text())
    count("applied"); says("4 applications are open"); expect(box.locator(".jobapp").count()==4,"SHOW-2 applied")
    count("answered"); says("2 applications were answered"); box.get_by_role("button",name="Show all applications",exact=True).click(); says("4 applications are open")
    count("offer"); says("1 application had an offer")

    # SHOW-1. On the open job each fact says where it comes from.
    box.locator(".jobviews button",has_text="Today").click(); rows.first.wait_for()
    for title,pay in (("Greenhouse Coordinator","the job site’s own pay field"),("Seed Packer 2","the posting’s text")):
        box.locator(".jobline-pick",has_text=title).click(); compare = box.get_by_text("Compare requirements",exact=True); (compare.click() if not box.locator(".jobcompare").evaluate("n=>n.open") else None); says("Pay is from "+pay+"."); says("The drive is to Exampleton, from your list of towns."); says("The years were read from “")
        picture(page,f"show-sources-{title.split()[0].lower()}")
        box.locator(".jobback").click()
    page.set_viewport_size(dict(width=1440,height=900)); expect(rules.is_visible() and copy.is_visible(),"SHOW-3 a wide screen")
    # On a wide screen the words of what was just done lie over the empty part of the strip: nothing below moves, and no button is covered.
    page.reload(); sign_in(page,url); section(page,"Apps"); rows.first.wait_for(); copy.wait_for(); page.wait_for_timeout(500); top = lambda:box.locator(".jobdesk").bounding_box()["y"]; stood = top()
    copy.click(); says("The note is copied"); expect(top()==stood,f"the page moved: {stood} to {top()}")
    covered = page.evaluate("(()=>{const m=document.querySelector('#jobday .jobtold').getBoundingClientRect();return [...document.querySelectorAll('#jobday .jobbody :is(button,summary)')].filter(b=>{const r=b.getBoundingClientRect();return r.width&&r.left<m.right&&r.right>m.left&&r.top<m.bottom&&r.bottom>m.top}).map(b=>b.textContent)})()"); expect(not covered,f"the words cover {covered}")
    rules.click(); held = box.locator(".jobway button").first; held.focus(); page.keyboard.press("Tab"); page.keyboard.press("Shift+Tab"); expect(held.evaluate("n=>getComputedStyle(n).outlineOffset")=="-2px","the focus outline of a count is cut off")
    expect(not errors,f"errors: {errors}")

# SHOW-3 and 4 with three follow-ups due, all with long names, and one with an interview to come.
LONG = "Seed Packer and Propagation Assistant for the Northern Glasshouses and Outdoor Beds"
many = dict(RECORDS,postings=[*RECORDS["postings"],*(one(n,title=f"{LONG} {n}",company=f"The Sample Gardens and Nursery Cooperative of Exampleton {n}") for n in (40,41,42,43))],
    decisions=[went(n,"applied" if n<42 else "recruiter_screen" if n==42 else "interview",20,next_action="Follow up",next_action_at=day(-2)) for n in (40,41,42,43)])
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); box = page.locator("#jobday"); rows = box.locator(".jobline-pick")
    sign_in(page,url)
    call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(given))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in many.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(many)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    with sqlite3.connect(d+"/test.db") as c: c.execute("INSERT INTO job_talks VALUES(?,1,?,'[]',0)",(id(43),json.dumps(dict(talks=[dict(kind="video",day=day(3),time=None,minutes=None,who="",where="",notes="")],offer=None))))
    section(page,"Apps"); rows.first.wait_for(); page.wait_for_timeout(500); bar = page.locator("#tabs").bounding_box()["y"]
    shown = box.locator(".jobsteps>.jobfollow"); expect(shown.count()==1 and shown.locator("button").last.is_visible(),"SHOW-3 one due follow-up in sight")
    r = rows.first.bounding_box(); expect(r["y"]+r["height"]<=bar,f"SHOW-3 three due follow-ups push the first job off the screen: {r}, bar at {bar}")
    picture(page,"show-phone-three-due")
    box.locator(".jobsteps summary").click(); expect(box.locator(".jobfollow").count()==3,f"SHOW-4 notes at open stages, none before an interview to come: {box.locator('.jobfollow').count()}")

if problems: raise SystemExit("\n".join(problems))
print("JOB-32 in the browser: all checks passed")
