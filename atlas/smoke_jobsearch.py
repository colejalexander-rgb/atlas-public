"""JOB-05 in Chromium: find a posting, read it, page through the list, and lose the connection in between. Every record is made up."""
import json, sys, tempfile, urllib.request
import job_records
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = """[...document.querySelectorAll('#hunt button,#hunt input,#hunt select,#hunt summary,#hunt a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"""
NAMELESS = "[...document.querySelectorAll('#hunt input,#hunt select')].filter(n=>!n.labels.length).length"
CUT = "[...document.querySelectorAll('#hunt *')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline'&&!['INPUT','SELECT'].includes(n.tagName)).map(n=>n.className||n.tagName)"
EVIL = '<img src=x onerror="window.ran=1"><script>window.ran=1</script>'

def call(url,path,token=TOKEN,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
at = lambda day:f"2026-12-{day:02d}T18:00:00+00:00"
def blank(kind_,**given): return {**dict.fromkeys(job_records.KINDS[kind_].model_fields),**given}
def one(n,**more): return blank("postings",**{**dict(id=f"{n:012x}",source="a",external_id=str(n),company=f"Sample Gardens {n%7}",title=f"Seed Packer {n}",location=("Exampleton","Sampleville, a longer place name",None)[n%3],url=f"https://jobs.example.invalid/{n}",
    description="Pack seeds.\n\nKeep the bench tidy. "*20,first_seen=at(1+n%20),last_seen=at(22),active=1),**more})
def rated(n,**more): return blank("ratings",**{**dict(id=f"{n:012x}",passed=1,rank=float(n),rule_components="{}",rule_verdict="maybe",rule_why='["close to the last job"]',rule_why_not='["pay is not given"]',rule_gaps='["a forklift licence"]',reasons="[]",scored_at=at(21)),**more})
RECORDS = dict(postings=[one(n) for n in range(1,58)]+[one(90,title=EVIL,company=EVIL,location=EVIL,description=EVIL+"\nSecond line",url="javascript:window.ran=1",active=0,first_seen=at(27)),
        one(91,title="Head Gardener "+"with a very long title "*7+"Unbroken"*12,first_seen=at(26)),one(92,title="Bulb Sorter",url="https://name:word@jobs.example.invalid/92"),one(93,company="Demo Nursery",url="http://jobs.example.invalid/93",description=None)],
    decisions=[blank("decisions",id=f"{91:012x}",status="applied",applied_at=at(23),updated_at=at(24),notes="Called on Monday "+EVIL,next_action="Call again",next_action_at="2027-01-04"),blank("decisions",id=f"{5:012x}",status="passed",updated_at=at(24))],
    passes=[blank("passes",id=1,job_id=f"{5:012x}",reasons='["pay","schedule"]',note="Too far for that",created_at=at(24),active=1),blank("passes",id=2,company="Demo Nursery",reasons='["company"]',created_at=at(24),active=1)],
    ratings=[rated(n) for n in range(1,58)]+[rated(91,rank=88.4,sal_min=51000,sal_max=61234.5,sal_source="AI read of posting",components="{}",ai_fit=80,ai_verdict="apply",ai_summary="Good, near home.",ai_why='["knows bulbs"]',ai_scored_at=at(20),commute_min=12,yoe=2)],
    locals=[blank("locals",id=f"{92:012x}",passed=1,score=61,hourly_min=18.5,hourly_max=20,signals='["starts soon"]',reasons="[]",scored_at=at(21))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); asked = []; page.on("request",lambda r:asked.append(r.url)); sign_in(page,url)
    hunt = page.locator("#hunt"); text = lambda:hunt.inner_text(); rows = lambda:hunt.locator(".post").count(); tag = lambda:page.locator("header .tag").inner_text()
    def said(t): hunt.get_by_text(t,exact=False).first.wait_for()
    first = lambda:hunt.locator(".post b").first.inner_text()
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"LIST-7 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"LIST-7 {name} {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"LIST-7 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"jobs-{name}-{width}-{theme}")
        expect(not page.evaluate(NAMELESS),f"LIST-7 {name}: a field without a label"); page.set_viewport_size(dict(width=390,height=844))
    # Nothing brought over yet: that is said, and made-up postings do not stand in for it.
    section(page,"Apps"); said("Atlas holds no Job Search records yet"); expect("Records Systems Analyst" not in page.locator("#ws-content").inner_text() and tag()=="Sandbox · Sample data","LIST-5 an empty list: "+tag()); every("empty")
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(28),parts=1,counts={k:len(v) for k,v in RECORDS.items()})
    call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    # LIST-1 and LIST-3.
    section(page,"Status"); section(page,"Apps"); said("1 to 25 of 61 postings"); expect(tag().endswith("except Job Search"),"LIST-5 the header calls the records sample data: "+tag())
    expect("A copy of your records from Dec 28, 2026. It does not update by itself. The newest posting was found on Dec 27, 2026, so any of these may be gone by now." in text(),"LIST-3 the date of the copy: "+text()[:400])
    top = hunt.locator(".post").first.inner_text(); expect(top.startswith("Head Gardener") and all(w in top for w in ("$51,000 to $61,234.50 a year (AI read)","88 of 100, “apply”","Good, near home.","Applied · found Dec 26, 2026")),"LIST-1 the first row: "+top)
    second = hunt.locator(".post").nth(1).inner_text(); expect("Bulb Sorter" in second and "$18.50 to $20 an hour" in second and "61 of 100, local jobs" in second,"LIST-1 a local job: "+second)
    third = hunt.locator(".post").nth(2).inner_text(); expect("Seed Packer 57" in third and "Pay unknown" in third and "57 of 100, “maybe”" in third and "close to the last job" in third and "No decision yet" in third,"LIST-1 what is unknown: "+third); every("list")
    # LIST-6.
    hunt.get_by_text("Next 25").click(); said("26 to 50 of 61"); expect(page.evaluate("document.activeElement.className")=="post","LIST-7 the focus after turning the page"); hunt.get_by_text("Next 25").click(); said("51 to 61 of 61"); expect(rows()==11 and hunt.get_by_text("Next 25").is_disabled(),"LIST-6 the last page"); hunt.get_by_text("Previous 25").click(); said("26 to 50 of 61")
    # LIST-1. Order, status and search start at the first page again.
    hunt.get_by_label("Order").select_option(label="Newest found first"); said("1 to 25 of 61"); comes(first,EVIL)
    # LIST-4 and LIST-2.
    expect(first()==EVIL,"LIST-4 the title is not shown as it is: "+first()); hunt.locator(".post").first.click(); said("The original address is not a safe web link"); body = text()
    expect(body.count(EVIL)>=3 and "javascript:window.ran=1" in body and hunt.locator("a,img,script").count()==0,"LIST-4 what a posting says: "+body); expect("No longer listed. Last seen on Dec 22, 2026." in body and "The older app did not rate this posting." in body,"LIST-3 a posting that is gone: "+body)
    hunt.get_by_text("Back to the list").click(); expect(page.evaluate("document.activeElement.className")=="post" and hunt.locator(".post").first.is_visible(),"LIST-7 going back loses the place")
    hunt.get_by_label("Title, employer or place").fill("BULB sorter"); said("1 posting"); comes(rows,1); expect(first()=="Bulb Sorter","LIST-1 the search: "+text()); hunt.locator(".post").click(); said("not a safe web link"); expect(hunt.locator("a").count()==0,"LIST-2 a link with a name in it"); hunt.get_by_text("Back to the list").click()
    hunt.get_by_label("Title, employer or place").fill("nothing like it"); said("No posting matches"); hunt.get_by_label("Title, employer or place").fill(""); said("1 to 25 of 61")
    expect(hunt.locator("select").first.locator("option").all_inner_texts()==["Any status (61)","No decision yet (58)","Applied (1)","Not interested (1)","Hidden employer (1)"],f"LIST-1 the counts: {hunt.locator('select').first.locator('option').all_inner_texts()}")
    hunt.get_by_label("Your status").select_option("passed"); comes(first,"Seed Packer 5"); hunt.locator(".post").click(); said("Pay too low, Hours, travel or on-call"); expect("Too far for that" in text(),"LIST-2 the owner's own answer: "+text()); hunt.get_by_text("Back to the list").click()
    hunt.get_by_label("Your status").select_option("applied"); comes(rows,1); hunt.locator(".post").click(); said("What the posting said"); body = text(); link = hunt.locator("a")
    expect(all(w in body for w in ("Called on Monday "+EVIL,"Call again · 2027-01-04","knows bulbs","12 minutes","Made by the older app’s AI on Dec 20, 2026. Atlas has not rated it again.","Last seen listed on Dec 22, 2026. It may be gone by now.")),"LIST-2 the posting: "+body)
    expect(link.inner_text()=="Open the original at jobs.example.invalid" and [link.get_attribute(k) for k in ("href","target","rel","referrerpolicy")]==["https://jobs.example.invalid/91","_blank","noopener noreferrer","no-referrer"],"LIST-2 the link"); every("posting")
    expect(not page.evaluate("window.ran"),"LIST-4 something in a posting ran")
    # A redraw keeps the posting that is open.
    page.evaluate("refresh()"); page.wait_for_timeout(400); expect("What the posting said" in text(),"a refresh closes the posting"); page.set_viewport_size(dict(width=1440,height=900)); expect(hunt.locator(".post").first.is_visible() and hunt.locator(".posting").is_visible(),"on a desktop the list stays beside the posting"); page.set_viewport_size(dict(width=390,height=844)); hunt.get_by_text("Back to the list").click()
    # LIST-6. The connection drops, then comes back.
    page.route("**/v1/job-search/**",lambda r:r.abort()); hunt.get_by_label("Title, employer or place").fill("gardener"); said("Not updated. This was read at"); expect(rows()==1 and hunt.get_by_label("Title, employer or place").input_value()=="gardener","LIST-6 a lost connection empties the page"); hunt.locator(".post").click(); said("The posting could not be read. Atlas did not answer")
    page.unroute("**/v1/job-search/**"); hunt.locator(".posting").get_by_text("Try again").click(); said("What the posting said"); hunt.get_by_text("Back to the list").click(); hunt.get_by_text("Try again").click(); comes(lambda:"Not updated" in text(),False); expect("Not updated" not in text(),"LIST-6 coming back")
    # A late answer to an older search does not replace a newer one.
    hunt.get_by_label("Your status").select_option(""); held = []; page.route("**/v1/job-search/find",lambda r:held.append(r) if not held else r.continue_()); hunt.get_by_label("Title, employer or place").fill("bulb"); page.wait_for_timeout(700); hunt.get_by_label("Title, employer or place").fill("Demo Nursery"); comes(first,"Seed Packer 93"); held[0].continue_(); page.wait_for_timeout(400); page.unroute("**/v1/job-search/find"); expect(first()=="Seed Packer 93","LIST-6 an old answer replaces a new one: "+first())
    hunt.locator(".post").click(); said("The older app saved no text for this posting."); expect(hunt.locator("a").get_attribute("href")=="http://jobs.example.invalid/93","LIST-2 an http link"); hunt.get_by_text("Back to the list").click()
    # Whatever else an address says, it never becomes a link.
    for bad in ("JaVaScRiPt:alert(1)"," java\nscript:alert(1)","data:text/html,x","vbscript:x","file:///c:/x","//x.invalid","/x","blob:https://x.invalid/1","https:","",None): expect(page.evaluate("w=>original(w).querySelector('a')===null",bad),f"LIST-2 a link from {bad!r}")
    # By keyboard alone.
    hunt.get_by_label("Title, employer or place").focus(); reached = []
    for _ in range(4): page.keyboard.press("Tab"); reached.append(page.evaluate("document.activeElement.tagName+' '+document.activeElement.className"))
    expect(reached[:3]==["SELECT field","SELECT field","BUTTON post"],f"LIST-7 the keyboard reaches {reached}"); page.locator("#hunt .post").first.focus(); page.keyboard.press("Enter"); said("What the posting said"); expect(page.evaluate("document.activeElement.textContent")=="Back to the list","LIST-7 the focus after opening")
    # What the review found. These come in with a later copy: hourly pay made yearly, a link found closed, a posting that was dropped, a repeat of a decided one, and a reason that is no list.
    more = dict(postings=[one(101,title="Fern Waterer",link_status="closed"),one(102,title="Moss Trimmer"),one(103,title="Seed Packer again",duplicate_of=f"{91:012x}"),one(104,title="Pot Stacker")],decisions=[blank("decisions",id=f"{102:012x}",status="applied",updated_at=at(24))],
        passes=[blank("passes",id=9,job_id=f"{104:012x}",reasons="null",note="Kept words",created_at=at(24),active=1)],
        ratings=[rated(101,rank=95,sal_min=41600,sal_max=52000,sal_source="$20 - $25 per hour"),rated(102,passed=0,rank=0,components="{}",ai_fit=70,ai_verdict="apply",ai_summary="Good.",reasons='["asks for a license"]')])
    call(url,"job-search/import",request_id="j1",import_id="b",as_of=at(29),parts=1,counts={k:len(more.get(k,())) for k in RECORDS}); call(url,"job-search/import/part",request_id="j2",import_id="b",part=1,records=json.dumps(more)); call(url,"job-search/import/finish",request_id="j3",import_id="b")
    hunt.get_by_text("Back to the list").click()
    def look(words):
        hunt.get_by_label("Title, employer or place").fill(words); comes(rows,1); comes(lambda:words in first(),True); line = hunt.locator(".post").inner_text(); hunt.locator(".post").click(); said("What the posting said"); body = hunt.locator(".posting").inner_text(); hunt.get_by_text("Back to the list").click(); return line,body
    line,body = look("Fern Waterer"); expect("$41,600 to $52,000 a year, worked out from hourly pay. Posted as “$20 - $25 per hour”" in line and "Pay as posted\n$20 - $25 per hour" in body,"LIST-1 pay that was worked out: "+line+body); expect("its link was closed" in line and "found its link closed" in body,"LIST-3 a closed link in the list: "+line)
    line,body = look("Moss Trimmer"); expect("Dropped by the older app" in line and "asks for a license" in line and "of 100" not in line+body and "apply" not in line+body and "Why it was dropped" in body,"LIST-1 a dropped posting: "+line+body)
    line,body = look("Pot Stacker"); expect("Not interested" in line and "Kept words" in body,"LIST-2 a reason that is no list: "+body)
    line,body = look("Seed Packer again"); expect("Applied, on another copy of this posting" in line and "No decision yet" not in line+body,"LIST-1 a repeat of a decided posting: "+line)
    hunt.locator(".post").click(); hunt.get_by_text("Open the copy you decided about").click(); said("Head Gardener"); expect("Called on Monday" in text(),"LIST-2 the copy that was decided"); every("review"); hunt.get_by_text("Back to the list").click()
    # An answer that cannot be drawn says so.
    page.route("**/v1/job-search/postings/*",lambda r:r.fulfill(json={})); hunt.locator(".post").first.click(); said("The posting could not be read."); page.unroute("**/v1/job-search/postings/*"); hunt.get_by_text("Back to the list").click()
    # LIST-5.
    kept = page.evaluate("JSON.stringify([location.href,history.state,document.title,{...localStorage},{...sessionStorage},document.cookie])"); expect(not any(w in kept for w in ("Demo","Seed","bulb","job")),"LIST-5 kept in the browser: "+kept); expect(not any(w in u for u in asked for w in ("bulb","BULB","Demo","ardener")),"LIST-5 a search is in an address")
    page.click("#disconnect"); expect(page.evaluate("hunt.data===null&&!huntBox.children.length") and "Seed" not in page.locator("#workspace").inner_text() and tag()=="Sandbox · Sample data","LIST-5 signing out leaves records on the page")
    token = call(url,"identities",request_id="p",name="phone",scopes=["read"])["token"]; sign_in(page,url,token); section(page,"Apps","Job Search"); page.get_by_text("Sample data. Only the owner’s sign-in shows the real records.",exact=True).wait_for()
    expect("Records Systems Analyst I" in page.locator("#ws-content").inner_text() and not hunt.count(),"LIST-5 another sign-in does not see the made-up page"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Job Search finds, pages, opens and links postings safely and says that they are a copy, at 4 widths in 2 themes")
