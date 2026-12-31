"""JOB-17 in Chromium: a job that is listed again is offered and says so, and its closed posting leads to it. Every record is made up."""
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
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="greenhouse",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Seedlings.",first_seen=at(40),last_seen=at(1),active=1,link_status="ok"),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=id(n),passed=1,rank=80.0,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1),family="grounds",kw_missing='["pruning"]'),**more})
def bring(url,name,when,**records):
    records = {k:records.get(k,[]) for k in ("postings","decisions","passes","ratings","locals")}
    call(url,"job-search/import",request_id=name+"1",import_id=name,as_of=when,parts=1,counts={k:len(v) for k,v in records.items()}); call(url,"job-search/import/part",request_id=name+"2",import_id=name,part=1,records=json.dumps(records)); call(url,"job-search/import/finish",request_id=name+"3",import_id=name,update=True)

with tempfile.TemporaryDirectory() as folder, server(folder) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); box = page.locator("#jobday"); main = page.locator("#hunt")
    def says(where,words): expect(comes(lambda:words in where.inner_text(),True),f"not said: {words}: {where.inner_text()[-700:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"AGAIN-3 {name} {width} {theme} scrolls sideways")
            for what,script in (("too small",SMALL),("cut",CUT)): got = page.evaluate(script); expect(not got,f"AGAIN-3 {name} {width}: {what} {got}")
            picture(page,f"again-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    bring(url,"a",at(1),postings=[one(1,active=0,first_seen=at(60),last_seen=at(30)),one(2,company="Sample Gardens 1",title="Seed Packer 1",duplicate_of=id(1),first_seen=at(3))],ratings=[rated(1),rated(2)])
    sign_in(page,url); section(page,"Apps"); page.locator(".jobviews button",has_text="Decide").click(); says(box,"listed again, first found"); every("pick")
    box.get_by_role("button",name="Open everything about it").click(); says(main,"Listed again: an earlier posting of this job was first found on"); main.get_by_role("button",name="Open the posting this one repeats").click(); says(main,"This job has another posting, which has not closed."); main.get_by_role("button",name="Open the posting that has not closed").click(); says(main,"Listed again: an earlier")
    expect(main.get_by_text("listed again",exact=False).count()>=2,"AGAIN-3 the list does not say it"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-17 in the browser: all checks passed"); sys.exit(bool(problems))
