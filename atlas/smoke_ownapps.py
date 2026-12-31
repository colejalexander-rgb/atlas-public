"""Job Search and Finance together in Chromium: both hold the owner's own made-up records, and neither shows to another sign-in."""
import json, sys, tempfile, urllib.request
import job_records
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps({"request_id":path.replace("/","-"),**body}).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
AT = "2026-12-20T18:00:00+00:00"
POSTING = {**dict.fromkeys(job_records.Posting.model_fields),**dict(id="0"*11+"1",source="a",external_id="1",company="Sample Lamps",title="Lamp Tester",first_seen=AT,last_seen=AT,active=1)}
LEDGER = {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1200.50",balanceDate="2026-12-20")},
    transactions={"t":dict(id="t",accountId="a",amount="42.10",date="2026-12-20",description="Paper shop",status="posted")})}
OWN = ("Lamp Tester","Paper shop","$1,200.50")
SAMPLES = {"Job Search":"Records Systems Analyst I","GigCheck":"Finished shifts","Finance":"Calculated balance"}

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"job-search/import",import_id="a",as_of=AT,parts=1,counts=dict(postings=1,decisions=0,passes=0,ratings=0,locals=0)); call(url,"job-search/import/part",import_id="a",part=1,records=json.dumps(dict(postings=[POSTING]))); call(url,"job-search/import/finish",import_id="a")
    call(url,"ledger/import",records=json.dumps(LEDGER)); call(url,"gig/shifts",id="s",day="2026-12-20",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
    phone = call(url,"identities",name="phone",scopes=["read"])["token"]
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    whole = lambda:page.locator("#ws-content").inner_text(); tag = lambda:page.locator("header .tag").inner_text(); there = lambda t:page.locator("#ws-content").get_by_text(t,exact=False).first.wait_for()
    sign_in(page,url)
    # There and back, twice: each app shows its own records only, and is never called sample data.
    for turn in range(2):
        for app,own in (("Job Search","Lamp Tester"),("Finance","Paper shop"),("GigCheck","Your own records, kept in Atlas")):
            section(page,"Apps",app); there(own); seen = whole()
            expect("Sample data." not in seen and not any(s in seen for s in SAMPLES.values()),f"{app}, turn {turn}: made-up records under the owner's"); expect(not page.get_by_text("Check sample workflows").is_visible(),f"{app}: the sample button is offered")
            expect(page.locator("#hunt").count()+page.locator("#fin").count()+page.locator("#gig").count()==1,f"{app}: two apps at once")
    expect(tag()=="Sandbox · Sample data, except GigCheck, Job Search and Finance","the line at the top: "+tag())
    for app in ("Job Search","Finance"):
        section(page,"Apps",app)
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"{app} {width} {theme} scrolls sideways"); picture(page,f"ownapps-{app.split()[0].lower()}-{width}-{theme}")
    # Coming back to Apps, and Refresh there, read the open app again. What is typed in the search and the month stay.
    page.set_viewport_size(dict(width=390,height=844))
    page.on("request",lambda r:reads.append(r.url)); reads = []
    for app,path in (("Finance","/v1/ledger/screen"),("Burble","/v1/burble")):
        section(page,"Apps",app); page.wait_for_load_state("networkidle"); reads.clear(); count = lambda:(page.wait_for_timeout(50),sum(u.endswith(path) for u in reads))[1]
        if app=="Finance": page.locator("#fin input[type=search]").fill("Paper")
        for how in (lambda:(section(page,"Status"),section(page,"Apps")),lambda:page.click("#connect")):
            before = count(); how(); expect(comes(count,before+1)==before+1,f"{app} is not read again")
        if app=="Finance":
            call(url,"ledger/import",records=json.dumps({**LEDGER,"finance-data":{**LEDGER["finance-data"],"transactions":{**LEDGER["finance-data"]["transactions"],"u":dict(id="u",accountId="a",amount="7.00",date="2026-12-21",description="Paper kite",status="posted")}}}),replace=True,request_id="newer")
            section(page,"Status"); section(page,"Apps"); there("Paper kite"); expect(page.locator("#fin input[type=search]").input_value()=="Paper","coming back to Finance loses the search")
    # Signing out clears both, before anyone else signs in.
    page.click("#disconnect"); held = page.evaluate("[hunt.data,fin.data,fin.files,gig.data,huntBox.children.length,finBox.children.length,gigBox.children.length]")
    expect(held==[None,None,None,None,0,0,0] and not any(w in page.evaluate("document.querySelector('main').textContent") for w in OWN) and tag()=="Sandbox · Sample data",f"signing out leaves records: {held} {tag()}")
    asked = []; page.on("request",lambda r:asked.append(r.url)); page.set_viewport_size(dict(width=390,height=844)); sign_in(page,url,phone)
    for app,sample in SAMPLES.items():
        section(page,"Apps",app); there(sample); seen = whole(); expect("Sample data. Only the owner’s sign-in shows the real records." in seen and not any(w in seen for w in OWN),f"another sign-in, {app}: {seen[:200]}")
    expect(page.get_by_text("Check sample workflows").is_visible() and tag()=="Sandbox · Sample data","another sign-in: "+tag()); expect(not any(w in u for u in asked for w in ("ledger","job-search","/gig")),f"another sign-in asks for the owner's records: {asked}")
    # Another sign-in put in the place of the owner's, without signing out first, and its answer slow.
    page.click("#disconnect"); sign_in(page,url); section(page,"Apps","Finance"); there("Paper shop"); section(page,"Apps","Job Search"); there("Lamp Tester"); held = []; page.route("**/v1/overview",lambda r:held.append(r))
    page.evaluate("t=>{document.querySelector('#token').value=t;document.querySelector('#connect').onclick()}",phone); page.wait_for_timeout(300); left = page.evaluate("[hunt.data,fin.data,gig.data,huntBox.children.length,finBox.children.length]")
    expect(left==[None,None,None,0,0] and not any(w in page.evaluate("document.querySelector('main').textContent") for w in OWN),f"a new sign-in keeps the owner's records: {left}"); [r.continue_() for r in held]; page.unroute("**/v1/overview"); page.locator("body.signed").wait_for()
    section(page,"Apps","Finance"); there("Calculated balance"); expect(not any(w in whole() for w in OWN),"a new sign-in sees the owner's records")
    # The owner again: both are read anew.
    page.click("#disconnect"); sign_in(page,url); section(page,"Apps","Finance"); there("Paper shop"); section(page,"Apps","Job Search"); there("Lamp Tester"); expect(tag().endswith("except Job Search and Finance"),"the line at the top after signing in again: "+tag()); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Job Search, GigCheck and Finance each show the owner's own records, and only to the owner")
