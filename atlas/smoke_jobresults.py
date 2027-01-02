"""JOB-19 in Chromium: what gets answers, with few applications and with enough, and what the owner's reasons and good jobs say. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
EVIL = '<img src=x onerror="window.ran=1">'
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="greenhouse",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Seedlings.",first_seen=at(40),last_seen=at(1),active=1,link_status="ok"),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=id(n),passed=1,rank=80.0,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1),family="grounds",kw_missing='["pruning"]'),**more})
def sent(n,status="applied",**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(39-n),updated_at=at(20),resume_variant="plants" if n%3 else EVIL),**more})
def bring(url,name,when,**records):
    records = {k:records.get(k,[]) for k in ("postings","decisions","passes","ratings","locals")}
    call(url,"job-search/import",request_id=name+"1",import_id=name,as_of=when,parts=1,counts={k:len(v) for k,v in records.items()}); call(url,"job-search/import/part",request_id=name+"2",import_id=name,part=1,records=json.dumps(records)); call(url,"job-search/import/finish",request_id=name+"3",import_id=name,update=True)

with tempfile.TemporaryDirectory() as folder, server(folder) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); title = lambda:box.locator(".jobresults > p").first.inner_text()
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-900:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"RESULT-9 {name} {width} {theme} scrolls sideways")
            for what,script in (("too small",SMALL),("cut",CUT)): got = page.evaluate(script); expect(not got,f"RESULT-9 {name} {width}: {what} {got}")
            picture(page,f"results-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    def go(): box.locator(".jobviews button",has_text="Applied").click()
    # Nothing sent, then three, then twenty.
    bring(url,"a",at(3),postings=[one(1)]); sign_in(page,url); section(page,"Apps"); go(); says("After you apply, this shows which applications were answered"); expect(title()=="Nothing to add up yet","RESULT-9 empty: "+title())
    bring(url,"b",at(2),postings=[one(n) for n in range(1,4)],decisions=[sent(1,"rejected"),sent(2),sent(3)]); page.locator(".jobviews button",has_text="Jobs").click(); go(); says("That is few, so read these as hints."); expect(comes(title,"1 of 3 applications were answered")=="1 of 3 applications were answered","RESULT-3 few: "+title()); says("1 of 3 answered"); expect("Unbroken" not in text() and not page.evaluate("window.ran") and not box.locator("img").count(),"a hostile name"); every("few")
    people = range(1,21); own = lambda n:n<=10
    bring(url,"c",at(1),postings=[one(n,source="greenhouse" if own(n) else "jobspy-linkedin") for n in range(1,31)],decisions=[sent(n,"interview" if own(n) and n%3 else "applied") for n in people],ratings=[rated(n) for n in range(1,31)],
        passes=[blank("passes",id=n,job_id=id(20+n),company=f"Sample Gardens {20+n}",title="x",reasons='["pay"]' if n<4 else '["schedule"]',created_at=at(5),active=1) for n in range(1,6)])
    page.locator(".jobviews button",has_text="Jobs").click(); go(); comes(title,"Employers’ own sites: answered most"); expect(title()=="Employers’ own sites: answered most","RESULT-3 a claim: "+title()); [says(w) for w in ("7 of 10 answered, 7 interviews","0 of 10 answered","7 of 20 applications were answered. 7 applications reached an interview. A no counts as an answer too.","Pay too low: 3 jobs","Hours, travel or on-call: 2 jobs","pruning: 30 jobs","Of 30 good matches","What good jobs keep asking","sent from","10 still waiting","The last 7 days")]; expect("That is few" not in text(),"RESULT-3 twenty are no hint"); every("full")
    box.locator(".gaplist button").first.click(); expect(comes(lambda:page.locator("#hunt").get_by_role("heading",name="Seed Packer",exact=False).first.is_visible(),True),"ROLE-7 a job behind a gap does not open"); go()
    press("Change your limits").click(); head = lambda:box.locator(".jobsetpane .jobtitle").inner_text(); comes(head,"Your limits"); expect(head()=="Your limits","RESULT-5 the way to the limits"); go()
    # A lost connection keeps what was read, and says so.
    page.route("**/job-search/results*",lambda r:r.abort()); page.evaluate("loadResults()"); says("Not updated."); expect("7 of 10 answered" in text(),"RESULT-9 lost data"); page.unroute("**/job-search/results*"); press("Try again").click(); expect(comes(lambda:"Not updated." in text(),False)==False,"RESULT-9 another try"); says("applications are open")
    page.click("#disconnect"); expect(page.evaluate("!outcome.data&&!outcome.box") and not any("plants" in u or "pruning" in u for u in asked) and "pruning" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"RESULT-8 outlives the sign-in"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-19 in the browser: all checks passed"); sys.exit(bool(problems))
