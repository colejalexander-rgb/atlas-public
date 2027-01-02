"""JOB-33 in Chromium: titles that could be added, put into the limits only by a press and kept only by Save. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import CUT, NAMELESS, SMALL, TOKEN, browser, comes, looks, picture, rated, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
EVIL = '<img src=x onerror="window.ran=1">'
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}

def one(n,title,company): return blank("postings",id=id(n),source="a",external_id=str(n),company=company,title=title,location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Seedlings.",first_seen=at(1),last_seen=at(0),active=1)
POSTINGS = [one(1,"Fern Tender","Sample Gardens"),one(2,"Fern Tender","Demo Nursery"),one(3,"Bark Tender",EVIL),one(4,"Bark Tender",  "Demo Nursery")]
RECORDS = dict(passes=[],locals=[],decisions=[],postings=POSTINGS,ratings=[blank("ratings",id=id(n),passed=1,rank=80-n,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1),yoe=1,
    kw_hits=json.dumps(["seedlings","compost","pruning"]),kw_missing='["irrigation"]') for n in range(1,5)])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/v1/live",lambda r:r.abort())
    box = page.locator("#jobday"); text = lambda:box.inner_text(); roles = box.locator(".jobroles"); tab = lambda name:box.locator(".jobviews button",has_text=name)
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[:1200]}")
    def every(name):
        size = page.viewport_size
        for width,theme in looks(page,(320,390,768,1440)):
            where = f"ROLE-8 {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
            for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found[:5]}")
            picture(page,f"roles-{name}-{width}-{theme}")
        page.set_viewport_size(size)
    sign_in(page,url); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own()))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a"); rated(d)
    call(url,"job-search/record",request_id="r",revision=0,entries=json.dumps(dict(entries=[dict(kind="work",title="Grower",checked=True,lines=[dict(text="Mixed compost for the beds",checked=True)])])))
    held = lambda:call(url,"job-search/limits")["limits"]["look_for"]
    section(page,"Apps"); tab("Jobs").wait_for(); box.get_by_text("Search rules and results",exact=True).click()
    expect(comes(lambda:roles.locator("summary").inner_text(),"Titles you could add (2)")=="Titles you could add (2)","ROLE-1 the count: "+roles.locator("summary").inner_text()); roles.locator("summary").click()
    for w in ("fern tender","2 postings. Asked and not in your resumes: irrigation (2)","compost: your record says “Mixed compost for the beds”","pruning: no checked line of your record says it"): says(w)
    expect(not box.locator("img").count() and not page.evaluate("window.ran"),"a hostile title"); every("roles")
    # ROLE-4. The press changes nothing until Save.
    before = held(); box.get_by_label("Kind of work for fern tender").select_option("grounds"); box.locator(".jobrole",has_text="fern tender").get_by_role("button",name="Add to titles searched").click()
    says("“fern tender” is added to grounds. Press Save to keep it, or Put back."); expect(held()==before,"ROLE-4 saved without Save"); expect(box.get_by_role("button",name="Take away fern tender").is_visible(),"ROLE-4 not in the form"); every("added")
    held_up = []; hold = lambda r:held_up.append(r) if r.request.method=="POST" else r.continue_(); page.route("**/v1/job-search/limits",hold)
    box.locator(".limitbar").get_by_role("button",name="Save").click(); expect(comes(lambda:len(held_up),1)==1,"ROLE-4 no save")
    # A press while the save is under way goes in after it, and is not said to be saved.
    tab("Jobs").click(); box.locator(".jobrole",has_text="bark tender").get_by_role("button",name="Add to titles searched").click(); held_up[0].continue_()
    says("Saved. The picks follow these limits now. “bark tender” is added to plants. Press Save to keep it"); expect("fern tender" in held()["grounds"],"ROLE-4 not saved"); expect("bark tender" not in held()["plants"],"ROLE-4 saved without Save"); page.unroute("**/v1/job-search/limits",hold)
    box.locator(".limitbar").get_by_role("button",name="Put back").click()
    tab("Jobs").click(); expect(comes(lambda:roles.locator("summary").inner_text(),"Titles you could add (1)")=="Titles you could add (1)","ROLE-4 a saved title stays")
    page.route("**/job-search/roles",lambda r:r.abort()); page.evaluate("loadRoles()"); says("Not updated."); expect("bark tender" in text(),"ROLE-8 lost data"); page.unroute("**/job-search/roles")
    sign_out(page); expect(page.evaluate("!roles.data&&!roles.box"),"ROLE-8 outlives the sign-in"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-33 in the browser: all checks passed"); sys.exit(bool(problems))
