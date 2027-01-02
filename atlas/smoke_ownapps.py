"""Job Search and Finance together in Chromium: both hold the owner's own made-up records, and neither shows to another sign-in.
After signing out nothing that was read or typed is left, from any section or app."""
import json, re, sys, tempfile, time, urllib.request
import job_records
from browser_case import TOKEN, all_jobs, browser, comes, looks, picture, section, server, sideways, sign_in
from smoke_today import fill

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

# Every text and number that the page's own names lead to, shown or not, with the way there: what is held in memory, in a form or in a box out of the page.
LEAVES = """names=>{const seen=new Set(),out={},todo=Object.entries(names)
 while(todo.length){const [way,x]=todo.pop(),go=(k,v)=>todo.push([(way+'.'+k).slice(0,80),v])
  if(typeof x==='string'||typeof x==='number'){if(String(x).trim())out[x]??=way;continue}
  if(x===null||typeof x!=='object'&&typeof x!=='function'||seen.has(x)||x===window||x===document||x===document.body)continue
  seen.add(x)
  if(x instanceof Node){[...x.childNodes].forEach((n,i)=>go(i,n));if(x.nodeType===3)go('data',x.data);if('value' in x&&x.tagName!=='LI')go('value',x.value)}
  if(x instanceof Map)for(const [k,v] of x){go('key',k);go(k,v)}if(x instanceof Set)for(const v of x)go('has',v)
  for(const k of Object.keys(x)){go('called',k);try{go(k,x[k])}catch{}}}
 return out}"""
# Not of any person: names of fields, counts of what was asked, the time of a press, how far the page was scrolled, the drawing, folds with fixed names and the last word.
KEPT = re.compile(r"(.*\.called: .*|(.*\.)?(asks|checks|drawn|session|going|asking|listed|changeAsked|pushAsks|asked|compared|view|n|y): \d+|(shutAt|hidAt): [\d.]+|spin\..*|codeFolds\..*|wm\.0\.data: Disconnected)",re.S)
# Opens every fold in view and types in every box.
TYPE = """()=>{for(const n of document.querySelectorAll('#ws-content details'))if(n.checkVisibility())n.open=true
 for(const n of document.querySelectorAll('#ws-content input:not([type=checkbox],[type=file]),#ws-content textarea'))if(n.checkVisibility()&&!n.disabled){n.value=n.type==='number'?'77123':n.type==='date'?'2031-03-04':n.type==='datetime-local'?'2031-03-04T05:06':'zz typed';n.dispatchEvent(new Event('input',{bubbles:true}))}}"""
def leaves(page):
    cdp = page.context.new_cdp_session(page); names = cdp.send("Runtime.globalLexicalScopeNames")["names"]; cdp.detach()
    return page.evaluate(f"({LEAVES})({{{','.join(names)}}})")

def watched(page):
    """Waits until the page has asked for nothing for a moment. Playwright's own wait returns at once after the first load."""
    going = {}; last = [time.time()]
    def on(r):
        if not r.url.endswith("/v1/live"): going[r] = last[0] = time.time()      # a stream never finishes (LIVE-01)
    def off(r): going.pop(r,None); last[0] = time.time()
    page.on("request",on); page.on("requestfinished",off); page.on("requestfailed",off)
    def quiet(seconds=20):
        end = time.time()+seconds; last[0] = time.time()
        while time.time()<end:
            page.wait_for_timeout(50)
            if not going and time.time()-last[0]>.3: return
        raise TimeoutError("still waiting for "+", ".join(r.url for r in going))
    return quiet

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
            section(page,"Apps",app); app=="Job Search" and all_jobs(page); there(own); seen = whole()
            expect("Sample data." not in seen and not any(s in seen for s in SAMPLES.values()),f"{app}, turn {turn}: made-up records under the owner's"); expect(not page.get_by_text("Check sample workflows").is_visible(),f"{app}: the sample button is offered")
            expect(page.locator("#hunt").count()+page.locator("#fin").count()+page.locator("#gig").count()==1,f"{app}: two apps at once")
    expect(tag()=="Sandbox · Sample data, except GigCheck, Job Search and Finance","the line at the top: "+tag())
    for app in ("Job Search","Finance"):
        section(page,"Apps",app)
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"{app} {width} {theme} scrolls sideways"); picture(page,f"ownapps-{app.split()[0].lower()}-{width}-{theme}")
    # Coming back to Apps, and Refresh there, read the open app again. What is typed in the search and the month stay.
    page.set_viewport_size(dict(width=390,height=844))
    page.on("request",lambda r:reads.append(r.url)); reads = []; quiet = watched(page)
    for app,path in (("Finance","/v1/ledger/screen"),("Burble","/v1/burble")):
        section(page,"Apps",app); quiet(); reads.clear(); count = lambda:(page.wait_for_timeout(50),sum(u.endswith(path) for u in reads))[1]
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
    page.click("#disconnect"); sign_in(page,url); section(page,"Apps","Finance"); there("Paper shop"); section(page,"Apps","Job Search"); all_jobs(page); there("Lamp Tester"); held = []; page.route("**/v1/overview",lambda r:held.append(r))
    page.evaluate("t=>{document.querySelector('#token').value=t;document.querySelector('#connect').onclick()}",phone); page.wait_for_timeout(300); left = page.evaluate("[hunt.data,fin.data,gig.data,huntBox.children.length,finBox.children.length]")
    expect(left==[None,None,None,0,0] and not any(w in page.evaluate("document.querySelector('main').textContent") for w in OWN),f"a new sign-in keeps the owner's records: {left}"); [r.continue_() for r in held]; page.unroute("**/v1/overview"); page.locator("body.signed").wait_for()
    section(page,"Apps","Finance"); there("Calculated balance"); expect(not any(w in whole() for w in OWN),"a new sign-in sees the owner's records")
    # The owner again: both are read anew.
    page.click("#disconnect"); sign_in(page,url); section(page,"Apps","Finance"); there("Paper shop"); section(page,"Apps","Job Search"); all_jobs(page); there("Lamp Tester"); expect(tag().endswith("except Job Search and Finance"),"the line at the top after signing in again: "+tag()); expect(not errors,str(errors))
# Nothing that was read or typed is left anywhere in the page after signing out, whatever section or app it belongs to.
with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
    fill(url); call(url,"ledger/import",records=json.dumps(LEDGER)); call(url,"gig/shifts",id="s",day="2026-12-20",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
    wishes = dict(minimumCeilingFt=8000,maximumWindKt=18,maximumPrecipChance=30,minimumVisibilitySm=5)
    call(url,"burble/import",replace=True,places=json.dumps([dict(name="ZZ field",dzId=1,lat=12.5,lon=-30.2)]),settings=json.dumps(dict(homeLat=12.3456,homeLon=-30.4567,maxDistanceMi=175,preferences=wishes,boards=[],hiddenDzIds=[],dzOverrides={})))
    call(url,"memory",revision=1,project="ZZNOTE",note="zz private note"); call(url,"services",id="zz-service",name="ZZ service",group="Apps",address=None,host="zz-host"); call(url,"services/sample"); call(url,"features/walkthrough",step="start")
    clean = b.new_page(); quiet = watched(clean); clean.set_default_timeout(8000); clean.goto(url); quiet(); before = leaves(clean); expect(len(before)>300,f"the check sees only {len(before)} things")
    sign_in(clean,url,to=None); clean.locator(".hero h1").wait_for()
    for name in clean.evaluate("tabs"):
        section(clean,name); quiet()
        clean.evaluate("document.querySelectorAll('#settings details').forEach(d=>d.open=true)")
        for button in ("History of ZZ service","List identities","View recent events (owner)","View denied requests (owner)"):
            if clean.get_by_text(button,exact=True).count() and clean.get_by_text(button,exact=True).first.is_visible(): clean.get_by_text(button,exact=True).first.click()
        clean.evaluate(TYPE)
    seen = set()
    for app in clean.evaluate("[...document.querySelectorAll('#apps button')].map(n=>n.textContent)"):
        section(clean,"Apps",app); quiet(); views = clean.locator("#ws-content [role=group]:not(#apps):visible button"); names = views.all_inner_texts()
        for view in names or [None]:
            if view and views.get_by_text(view,exact=True).count(): views.get_by_text(view,exact=True).first.click(); quiet()
            clean.evaluate(TYPE); seen.add((app,view))
    expect({("Income experiments","Surplus auctions"),("Job Search","All jobs"),("Burble","Settings"),("Food","Kitchen"),("GigCheck","Shifts")}<=seen,f"not every view of the apps was opened: {seen}")
    clean.click("#dock-open"); quiet(); clean.keyboard.press("Escape"); section(clean,"Agents"); clean.get_by_label("Agent, feature or task").fill("s"); clean.locator(".agent-card button").first.click(); clean.click("#search"); clean.fill("#find-text","zz"); clean.locator("#found .hit").first.wait_for(); clean.click("#find-close")
    quiet(); expect("zz private note" in leaves(clean),"the check does not see the records"); clean.wait_for_timeout(600); clean.click("#disconnect"); clean.locator("#token").wait_for(); clean.wait_for_timeout(300); left = [f"{way}: {x[:60]}" for x,way in leaves(clean).items() if x not in before]; left = [x for x in left if not KEPT.fullmatch(x)]
    expect(not left,f"signing out leaves {len(left)} things in the page: {sorted(left)[:60]}"); clean.close()
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Job Search, GigCheck and Finance each show the owner's own records, and only to the owner. Signing out leaves nothing")
