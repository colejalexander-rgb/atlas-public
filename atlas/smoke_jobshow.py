"""JOB-32 in Chromium: where each fact comes from, the counts that open, and a Today that starts with a job on a phone. Every record is made up."""
import json, tempfile, urllib.request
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
    box = page.locator("#jobday"); text = lambda:box.inner_text(); peek = box.locator(".jobpeek"); strip = box.locator(".jobstrip"); rows = box.locator(".jobline-pick")
    def says(words): got = comes(lambda:words in text(),True); expect(got,f"not said: {words}: {text()[:900]}")
    sign_in(page,url)
    given = kept.own(); given["pay"]["floor"] = 40000; given["titles"].update(exclude=[],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(given))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    section(page,"Apps"); rows.first.wait_for()

    # SHOW-3. On a phone one button holds the counts, the limits and what to do next, and the first job is on the screen.
    first = rows.first.bounding_box(); expect(first["y"]+first["height"]<=844,f"SHOW-3 the first job is below the screen: {first}")
    expect(peek.is_visible() and not strip.is_visible() and not box.locator(".joblooks").is_visible() and not box.locator(".jobnext").is_visible(),"SHOW-3 not folded")
    expect(peek.bounding_box()["height"]<=72,f"SHOW-3 more than two lines: {peek.bounding_box()}")
    expect("to do now" in peek.inner_text() and "warn" in peek.get_attribute("class"),"SHOW-3 a due follow-up is not noticeable: "+peek.inner_text())
    picture(page,"show-phone-folded")
    peek.click(); expect(strip.is_visible() and box.locator(".jobnext").is_visible() and peek.get_attribute("aria-expanded")=="true","SHOW-3 it does not open")

    # SHOW-4. The note of a due follow-up, copied in one press. Nothing is sent.
    before = len(asked); box.get_by_role("button",name="Copy the note for Seed Packer 30",exact=True).click(); says("The note is copied. Atlas sends nothing.")
    note = page.evaluate("navigator.clipboard.readText()"); expect("Seed Packer 30" in note and "Sample Gardens 30" in note and "{" not in note,f"SHOW-4 the note: {note}")
    expect(not [a for a in asked[before:] if a[0]!="GET"],f"SHOW-4 something was sent: {asked[before:]}")
    for width,theme in looks(page,(320,390,768,1440)):
        expect(not sideways(page),f"SHOW {width} {theme} scrolls sideways")
        for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found or (what=="too small" and width>699),f"SHOW {width} {theme}: {what} {found[:5]}")
        expect(peek.is_visible()==(width<700),f"SHOW-3 the button at {width}")
        picture(page,f"show-open-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844)); peek.click(); expect(not strip.is_visible(),"SHOW-3 it does not close")

    # SHOW-2. Each count opens the jobs behind it.
    def count(name):
        box.locator(".jobviews button",has_text="Today").click()
        if not strip.is_visible(): peek.click()
        box.locator(".jobway button",has_text=name).click()
    count("held"); expect(comes(lambda:page.evaluate("jobs.view+' '+hunt.weak"),"all true")=="all true","SHOW-2 held")
    count("worth a look"); aside = box.locator(".jobaside"); aside.wait_for(); expect(aside.evaluate("n=>n.open") and "under your lowest pay" in aside.inner_text(),"SHOW-2 the left-out jobs: "+aside.inner_text())
    count("applied"); says("4 applications are open"); expect(box.locator(".jobapp").count()==4,"SHOW-2 applied")
    count("answered"); says("2 applications were answered"); box.get_by_role("button",name="Show all applications",exact=True).click(); says("4 applications are open")
    count("offer"); says("1 application had an offer")

    # SHOW-1. On the open job each fact says where it comes from.
    box.locator(".jobviews button",has_text="Today").click(); rows.first.wait_for()
    for title,pay in (("Greenhouse Coordinator","the job site’s own pay field"),("Seed Packer 2","the posting’s text")):
        box.locator(".jobline-pick",has_text=title).click(); says("Pay is from "+pay+"."); says("The drive is to Exampleton, from your list of towns."); says("The years were read from “")
        picture(page,f"show-sources-{title.split()[0].lower()}")
        box.locator(".jobback").click()
    page.set_viewport_size(dict(width=1440,height=900)); expect(strip.is_visible() and not peek.is_visible() and box.locator(".jobnext").is_visible(),"SHOW-3 a wide screen changed")
    expect(not errors,f"errors: {errors}")

if problems: raise SystemExit("\n".join(problems))
print("JOB-32 in the browser: all checks passed")
