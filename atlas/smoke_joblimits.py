"""JOB-13 in Chromium: the owner's limits, tried, saved, taken back, and kept while they are typed. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday input')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&n.tagName!=='INPUT'&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
def one(n): return blank("postings",id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Pack seeds.",first_seen=at(2),last_seen=at(1),active=1,link_status="ok")
def rated(n,**more): return blank("ratings",id=id(n),passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1),**more)
RECORDS = dict(passes=[],locals=[],decisions=[],postings=[one(n) for n in range(1,9)],ratings=[*(rated(n,sal_max=52000) for n in (1,2)),rated(3,sal_max=70000),rated(4,yoe=4),rated(5,commute_min=44),*(rated(n) for n in (6,7,8))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_role("textbox",name=name,exact=True); now = lambda:call(url,"job-search/limits")
    bar = lambda:box.locator(".limitbar").inner_text(); active = lambda:page.evaluate("document.activeElement.key||document.activeElement.textContent||document.activeElement.tagName")
    def says(words): got = comes(lambda:words in text(),True); expect(got,f"not said: {words}: {text()[-700:]}")
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    # No settings yet: said, and nothing to fill in.
    sign_in(page,url); section(page,"Apps"); press("Your limits").click(); says("says how to save them the first time"); expect(not box.locator("input").count(),"fields without settings"); press("Back").click(); says("worth your time today")
    call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own())); press("Your limits").click(); says("6 of 8 jobs waiting for your decision stay. Left out: 1 by years, 1 by drive."); expect(active()=="title","LIM-9 the focus after opening: "+active())
    expect(field("Your lowest, $").input_value()=="50,000" and field("Furthest, minutes").input_value()=="40" and field("You have, years").input_value()=="2" and box.locator(".chips").first.inner_text().replace("×","").split()==["senior","staff","head","manager","night","driver"] and "1 more rule for titles is a pattern" in text(),"LIM-1 what is shown: "+text())
    # LIM-5. Tried while typing, and nothing saved.
    field("Your lowest, $").fill("55000"); says("4 of 8 jobs waiting for your decision stay. Left out: 2 by pay, 1 by years, 1 by drive."); expect(now()["revision"]==1,"trying saved something")
    # LIM-9. What is typed stays when the page reads again, and when the owner looks at another view.
    field("Your lowest, $").focus(); page.evaluate("loadJobs()"); page.evaluate("loadLimits()"); page.wait_for_timeout(500); expect(field("Your lowest, $").input_value()=="55000" and page.evaluate("document.activeElement.value")=="55000","LIM-9 a reading takes the field away")
    press("Applied").click(); press("Today").click(); press("Your limits").click(); expect(field("Your lowest, $").input_value()=="55000","LIM-9 what was typed is gone after another view")
    # Words: one press takes one away, and the comma parts them.
    press("Take away night").click(); expect(active().startswith("driver"),"LIM-9 the focus after taking a word away: "+active()); field("Add a word").fill("part-time, Night, manager"); page.keyboard.press("Enter"); expect(box.locator(".chips").first.locator("button").count()==7,"the words: "+box.locator(".chips").first.inner_text())
    box.get_by_text("shop, 3 titles",exact=True).click(); field("Add a title to shop").fill("cashier"); box.get_by_role("button",name="Add a title to shop").click(); says("shop, 4 titles")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"LIM-9 {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"LIM-9 {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"LIM-9 {width}: cut off {page.evaluate(CUT)}"); picture(page,f"limits-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844))
    # LIM-6. Contradictions are said and not saved.
    field("The most asked, years").fill("x"); says("“The most asked” needs a whole number."); press("Save").click(); expect(page.evaluate("document.activeElement.value")=="x" and now()["revision"]==1,"LIM-6 a letter as a number"); field("The most asked, years").fill("4")
    field("Near, minutes").fill("30"); says("must get longer"); press("Save").click(); says("Not saved. The three drives"); expect(now()["revision"]==1,"LIM-6 saved"); field("Near, minutes").fill("10")
    # Saved: a word that was typed and not added yet counts, and the picks follow.
    field("Add a word").fill("evening"); press("Save").click(); says("Saved. The picks follow"); says("5 of 8 jobs"); l = now(); expect(l["revision"]==2 and l["limits"]["pay_floor"]==55000 and set(l["limits"]["leave_out"])=={"senior","staff","head","manager","driver","part-time","night","evening"} and "cashier" in l["limits"]["look_for"]["shop"],"LIM-2 what was saved: "+json.dumps(l))
    press("Back").click(); box.locator("details summary").click(); says("3 jobs left out because of your limits"); press("Change your limits").click()
    # LIM-7. Taken back, with an answer that is lost on the way: it counts once.
    page.route("**/job-search/limits",lambda r:(r.fetch(max_retries=2),r.abort()) if r.request.method=="POST" else r.continue_()); press("Undo").click(); says("may be saved or not"); page.unroute("**/job-search/limits"); press("Undo").click(); says("Undone."); l = now(); expect(l["revision"]==3 and l["limits"]["pay_floor"]==50000 and "night" in l["limits"]["leave_out"],"LIM-7 undo: "+json.dumps(l))
    # LIM-6. Another tab was first.
    field("Your lowest, $").fill("51000"); call(url,"job-search/limits",request_id="t",revision=3,limits=json.dumps({**l["limits"],"commute_max":50})); press("Save").click(); says("changed elsewhere"); expect(field("Your lowest, $").input_value()=="51000" and now()["limits"]["pay_floor"]==50000,"LIM-6 overwritten"); press("Put back").click(); expect(field("Furthest, minutes").input_value()=="50" and field("Your lowest, $").input_value()=="50,000","LIM-6 put back")
    page.route("**/job-search/limits/try",lambda r:r.abort()); field("Your lowest, $").fill("52000"); says("is not known, because Atlas did not answer"); page.unroute("**/job-search/limits/try")
    # LIM-8.
    page.click("#disconnect"); expect(page.evaluate("!lim.data&&!lim.draft&&!jobDay.children.length") and not any("5000" in u for u in asked) and "cashier" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"LIM-8 what stays behind"); expect(not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-13 in the browser: all checks passed"); sys.exit(bool(problems))
