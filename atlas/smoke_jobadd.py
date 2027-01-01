"""JOB-16 in Chromium: a job added by its link and by typing it, one that is held already, and going on to apply. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timezone
import job_records, test_job_search as kept
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, unfold

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday input,#jobday select,#jobday textarea,#jobday a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&!['INPUT','TEXTAREA','SELECT'].includes(n.tagName)&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
at = datetime.now(timezone.utc).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
EVIL = '<img src=x onerror="window.ran=1">'
RECORDS = dict(postings=[blank("postings",id=id(1),source="a",external_id="1",company="Sample Gardens",title="Seed Packer",url="https://jobs.example.invalid/1",description="Seedlings.",first_seen=at,last_seen=at,active=1)],decisions=[],passes=[],ratings=[],locals=[])
READ = dict(title="Fern Keeper",company="Fern Co",location="Exampleton, OH",mode="hybrid",pay="$45,000-$52,000",text="Seedlings, compost and\r\npruning in a greenhouse.")

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_role("combobox",name=name,exact=True) if name=="Where it is done" else box.get_by_label(name,exact=True); title = lambda:box.locator(".jobtitle").inner_text()
    LINK,PLACE,PAY,SAYS = "Link to the job","Place, if it says one","Pay, as it is written","What the posting says"
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-700:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"ADD-8 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"ADD-8 {name} {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"ADD-8 {name} {width}: cut {page.evaluate(CUT)}"); picture(page,f"add-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    held = lambda:call(url,"job-search")["counts"]["postings"]
    s = kept.own(); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at,parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    sign_in(page,url); section(page,"Apps"); unfold(page); press("Add a job").click(); expect(title()=="Add a job" and page.evaluate("document.activeElement.className")=="jobtitle","ADD-8 the focus on the page"); every("empty")
    # ADD-1. While fetching is off nothing is asked, and other sites are typed. Then a pretend answer, which leaves what was typed alone.
    press("Read the link").click(); says("Put the link in first."); field(LINK).fill("http://a.example.invalid"); press("Read the link").click(); says("starts with https://"); field(LINK).fill("https://a.example.invalid/1"); field(LINK).press("Enter"); says("cannot read this site")
    field(LINK).fill("https://boards.greenhouse.io/fern/jobs/1"); press("Read the link").click(); says("Fetching is switched off"); field("Employer").fill("My own name for it")
    page.route("**/add/read",lambda r:r.fulfill(json=dict(job=READ,why=None))); press("Read the link").click(); says("Read. Check it, then save it. What you typed stays: employer."); expect((field("Title").input_value(),field("Employer").input_value(),field(PAY).input_value())==("Fern Keeper","My own name for it","$45,000-$52,000"),"ADD-1 what was filled in"); every("read")
    # A second link takes the place of what the first one filled in, and one that cannot be read leaves none of it.
    page.unroute("**/add/read"); page.route("**/add/read",lambda r:r.fulfill(json=dict(job=dict(title="Moss Keeper",company="Moss Co",location="",mode="",pay="",text="Moss."),why=None))); press("Read the link").click(); comes(lambda:field("Title").input_value(),"Moss Keeper")
    expect([field(n).input_value() for n in ("Title","Employer",PLACE,"Where it is done",PAY,SAYS)]==["Moss Keeper","My own name for it","","","","Moss."],"ADD-1 two jobs are mixed")
    page.unroute("**/add/read"); page.route("**/add/read",lambda r:r.fulfill(json=dict(job=None,why="It may be closed"))); press("Read the link").click(); says("It may be closed."); expect([field(n).input_value() for n in ("Title","Employer",SAYS)]==["","My own name for it",""],"ADD-1 the job before stays")
    page.unroute("**/add/read"); page.route("**/add/read",lambda r:r.fulfill(json=dict(job=READ,why=None))); press("Read the link").click(); says("What you typed stays"); expect(field("Where it is done").input_value()=="hybrid","ADD-1 where it is done")
    # Typing stays through a reading of the page and a visit to another view.
    page.evaluate("loadJobs()"); page.locator(".jobviews button",has_text="Today").click(); page.locator(".jobviews button",has_text="All jobs").click(); page.locator("#hunt").get_by_role("button",name="Add a job").click(); expect(field("Title").input_value()=="Fern Keeper","ADD-6 typing is lost")
    # ADD-6. A lost answer counts once.
    before = held(); page.route("**/job-search/add",lambda r:(r.fetch(max_retries=2),r.abort())); press("Save this job").click(); says("Atlas did not answer"); page.unroute("**/job-search/add"); press("Save this job").click(); says("“Fern Keeper” is saved."); comes(title,"Apply: Fern Keeper"); expect(title()=="Apply: Fern Keeper" and held()==before+1,f"ADD-6 {title()} {held()}"); says("The closest of your 3."); every("saved")
    press("Back").click(); page.locator("#hunt").get_by_role("button",name="Back to the list").click(); add = page.locator("#hunt").get_by_role("button",name="Add a job"); comes(add.count,1); add.click(); expect(field("Title").input_value()=="","the form starts empty again")
    # ADD-2. Typing alone, and what is missing.
    press("Save this job").click(); says("The title is missing."); field("Title").fill(EVIL); press("Save this job").click(); says("The employer is missing."); field("Employer").fill("Unbroken"*12); field(SAYS).fill(EVIL); press("Save this job").click(); comes(title,"Apply: "+EVIL); expect(title()=="Apply: "+EVIL and not page.evaluate("window.ran") and not box.locator("img").count(),"ADD-8 a hostile title"); every("hostile")
    # ADD-3. One that is held is opened.
    page.locator(".jobviews button",has_text="Today").click(); press("Add a job").click(); field(LINK).fill("https://jobs.example.invalid/1?utm_source=mail"); field("Title").fill("seed packer"); field("Employer").fill("Sample Gardens, as I know it"); n = held(); press("Save this job").click(); hunt = page.locator("#hunt")
    expect(comes(lambda:"Atlas holds this job already" in hunt.inner_text() and "What the posting said" in hunt.inner_text(),True) and held()==n,"ADD-3 a held job: "+hunt.inner_text()[:500]); expect("Seed Packer" in hunt.inner_text(),"ADD-3 the job that is held")
    page.locator(".jobviews button",has_text="Today").click(); press("Add a job").click(); expect(field("Title").input_value()=="seed packer","ADD-6 typing is lost with a held job"); press("Empty the form").click(); expect(field("Title").input_value()+field(LINK).input_value()=="" and page.evaluate("document.activeElement.key")=="add url","ADD-6 the form is emptied")
    # ADD-7.
    page.locator(".jobviews button",has_text="Today").click(); press("Add a job").click(); field("Title").fill("Zebra"); page.click("#disconnect"); expect(page.evaluate("!adding.box&&!adding.fields") and not any("Zebra" in u or "Fern" in u for u in asked) and "Zebra" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"ADD-7 typing outlives the sign-in"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-16 in the browser: all checks passed"); sys.exit(bool(problems))
