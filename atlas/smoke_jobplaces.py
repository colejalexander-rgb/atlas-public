"""JOB-20 in Chromium: where Atlas looks. Employers looked up, added, paused and taken away, searches changed, and what is typed kept. Everything is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timezone
import job_records
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
PARTS = "button,summary,input,select"
SMALL = "[...document.querySelectorAll('"+",".join("#jobday "+p for p in PARTS.split(","))+"')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&!['INPUT','SELECT'].includes(n.tagName)&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline'&&!n.closest('.quiet')).map(n=>n.className||n.tagName)"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
EVIL = '<img src=x onerror="window.ran=1">'
LISTS = dict(companies=[*(dict(name=f"{w} Gardens",ats="lever",slug=w.lower()) for w in ("Fern","Moss","Ivy")),dict(name="Bulb Works",ats="workday",url="https://bulb.wd5.myworkdayjobs.com/Jobs",search=["seed packer"]),dict(name="Far Shed",ats="shedhire",slug="x"),dict(name="Unbroken"*12,ats="ashby",slug="u")],
    remote_boards=dict(himalayas=dict(searches=["plant care"]),remotive=dict(categories=["gardening"])),jobspy=dict(searches=[dict(term="seed packer",location="Exampleton, OH",distance=25)]))
LAST = [dict(name="Fern Gardens (lever)",ok=True,why=None,found=12),dict(name="Moss Gardens (lever)",ok=False,why="there is no such board at this site"),dict(name="Himalayas",ok=True,why=None,found=8)]

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True); now = lambda:call(url,"job-search/places"); names = lambda:[e["name"] for e in now()["employers"]]; active = lambda:page.evaluate("document.activeElement.key||document.activeElement.tagName")
    LINK,TITLES,TERM,TOWN = "Link to the employer’s jobs page","Titles to search for there, with commas between","Words to search for","Town and state"
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[:900]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"PLACE-12 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"PLACE-12 {name} {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"PLACE-12 {name} {width}: cut {page.evaluate(CUT)}"); picture(page,f"places-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    at = datetime.now(timezone.utc).isoformat(timespec="seconds"); one = {**dict.fromkeys(job_records.KINDS["postings"].model_fields),**dict(id="0"*12,source="a",external_id="1",company="Sample Gardens",title="Seed Packer",url="https://jobs.example.invalid/1",description="Seeds.",first_seen=at,last_seen=at,active=1)}; records = dict(postings=[one],decisions=[],passes=[],ratings=[],locals=[])
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at,parts=1,counts={k:len(v) for k,v in records.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(records)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    open_it = lambda:press("Where Atlas looks").click()
    # No lists yet: the first employer needs no file.
    sign_in(page,url); section(page,"Apps"); open_it(); says("None yet. Add one above"); expect(active()=="title","PLACE-12 the focus after opening: "+active()); press("Back").click()
    call(url,"job-search/searches",request_id="s",revision=0,searches=json.dumps(LISTS))
    open_it(); says("Employers, 6"); says("Atlas cannot read this site yet")
    # PLACE-1. A pretend last fetch.
    page.route("**/job-search/places",lambda r:(lambda a:r.fulfill(response=a,json={**(j := a.json()),"at":"2026-12-30T12:00:00+00:00","fetching":True,"employers":[{**e,"last":next((dict(ok=l["ok"],why=l["why"],found=l.get("found")) for l in LAST if l["name"].startswith(e["name"]+" (")),None)} for e in j["employers"]],"asked":{**j["asked"],"Himalayas":dict(ok=True,why=None,found=8)}}))(r.fetch()) if r.request.method=="GET" else r.continue_())
    press("Back").click(); open_it(); says("2 were not read:"); says("Lever · 12 postings listed"); says("Not read last time: there is no such board"); says("searched for seed packer"); says("seed packer, within 25 miles of Exampleton, OH"); says("Switched off on the PC, so these are not asked yet"); says("Himalayas: 8 postings found last time."); says("Remotive: gardening"); every("lists")
    # PLACE-7 and 9. Paused, gone on, taken away and back.
    press("Pause Fern Gardens").click(); says("Fern Gardens is paused."); says("Lever · Paused"); expect(not now()["employers"][0]["on"] and active()=="pause employers 0","PLACE-7 paused, focus "+active()); press("Undo").click(); says("That is undone."); expect(now()["employers"][0]["on"],"PLACE-9 the pause is not undone")
    before = now()["employers"]; press("Take away Ivy Gardens").click(); says("Taken away: Ivy Gardens."); expect("Ivy Gardens" not in names() and active()=="undo","PLACE-9 the focus after taking away: "+active()); press("Undo").click(); says("That is undone."); expect(now()["employers"]==before,"PLACE-9 not put back as it was")
    # PLACE-9. A double click takes one away, and two changes are undone one after the other.
    press("Take away Fern Gardens").dblclick(); says("Taken away: Fern Gardens."); page.wait_for_timeout(300); expect(len(names())==5,"PLACE-9 a double click took "+str(names())); press("Pause Moss Gardens").click(); says("Moss Gardens is paused."); press("Undo").click(); says("That is undone."); press("Undo").click(); comes(lambda:press("Undo").count(),0); expect(now()["employers"]==before and not press("Undo").count(),"PLACE-9 two steps back: "+str(names()))
    # PLACE-9. When the lists cannot be read again after a change, a press on an old row changes nothing.
    page.route("**/job-search/places",lambda r:r.abort() if r.request.method=="GET" else r.fallback()); press("Take away Fern Gardens").click(); says("could not be read again"); comes(lambda:"Not read again" in text(),True); page.unroute_all(); press("Take away Ivy Gardens").click(); says("changed elsewhere, so this was not saved"); expect(sorted(set(e["name"] for e in before)-set(names()))==["Fern Gardens"],"PLACE-9 a press on an old row took "+str(names()))
    press("Take away Ivy Gardens").dblclick(); says("Taken away: Ivy Gardens."); press("Pause Moss Gardens").click(); says("Moss Gardens is paused."); press("Undo").dblclick(); says("That is undone."); page.wait_for_timeout(300); expect("Ivy Gardens" not in names(),"PLACE-9 a double click on Undo"); call(url,"job-search/searches",request_id="r",revision=now()["revision"],searches=json.dumps(LISTS)); press("Back").click(); open_it(); says("Fern Gardens")
    # PLACE-4. While fetching is off the site is not asked, and the employer can be added all the same.
    press("Look it up").click(); says("Put the link in first."); field(LINK).fill("https://jobs.example.invalid/x"); field(LINK).press("Enter"); says("cannot tell from this link"); field(LINK).fill("https://jobs.lever.co/fern"); press("Look it up").click(); says("on your list already, as “Fern Gardens”"); expect(not field("Employer").is_visible(),"PLACE-5 a form for one that is held")
    field(LINK).fill("https://jobs.lever.co/orchard-hill"); press("Look it up").click(); says("Fetching is switched off, so Atlas did not ask the site. You can add it all the same."); expect(field("Employer").input_value()=="Orchard Hill" and not field(TITLES).is_visible() and active()=="place name","PLACE-4 the name "+active())
    # What was typed stays through a reading, a visit elsewhere and a second look. A link that was changed is looked up first.
    field("Employer").fill("My Orchard"); page.evaluate("loadPlaces()"); page.locator(".jobviews button",has_text="Applied").click(); page.locator(".jobviews button",has_text="Today").click(); open_it(); press("Look it up").click(); page.wait_for_timeout(300); expect(field("Employer").input_value()=="My Orchard","PLACE-12 typing is lost"); field(LINK).fill("https://jobs.lever.co/orchard"); press("Add to my list").click(); says("Press Look it up first."); field(LINK).fill("https://jobs.lever.co/orchard-hill")
    # PLACE-9. An answer that is lost counts once.
    page.route("**/job-search/places",lambda r:(r.fetch(max_retries=2),r.abort()) if r.request.method=="POST" else r.fallback()); press("Add to my list").click(); says("cannot count twice"); page.unroute_all(); press("Add to my list").click(); says("My Orchard is on your list. Atlas reads it at the next fetch."); expect(names().count("My Orchard")==1 and field(LINK).input_value()=="" and active()=="place link","PLACE-9 "+str(names())+active())
    # A Workday employer with words, as a site would answer.
    page.route("**/places/look",lambda r:r.fulfill(json=dict(site="Workday",words=True,name="Root",held=None,found=100,whole=False,why=None))); field(LINK).fill("https://root.wd1.myworkdayjobs.com/en-US/Careers"); press("Look it up").click(); says("Workday lists 100 postings or more there. Workday is read only in part"); every("found"); field("Employer").fill(EVIL); field(TITLES).fill("packer, , bulb  sorter,"); press("Add to my list").click(); says("searched for packer, bulb sorter"); expect(now()["employers"][-1]["words"]==["packer","bulb sorter"] and not page.evaluate("window.ran"),"PLACE-6 "+str(now()["employers"][-1]))
    # PLACE-8.
    press("Add this search").click(); says("The words are missing."); field(TERM).fill("bulb sorter"); press("Add this search").click(); says("The town is missing."); field(TOWN).fill("Exampleton, OH"); field("Miles around it").fill("x"); press("Add this search").click(); says("need a whole number"); box.get_by_role("combobox",name="Where",exact=True).select_option("remote"); expect(not field(TOWN).is_visible(),"PLACE-8 a place for remote work"); press("Add this search").click(); says("Added: bulb sorter."); expect(press("Undo").bounding_box()["width"]>40,"PLACE-9 Undo is not to be seen"); expect(active()=="place term" and now()["searches"][-1]["remote"],"PLACE-8 "+active()); field(TERM).fill("bulb sorter"); press("Add this search").click(); says("on your list already.")
    press("Take away bulb sorter, remote").click(); says("Taken away: bulb sorter, remote."); press("Take away seed packer, within 25 miles of Exampleton, OH").click(); says("The last one stays."); field("Words to search for at Himalayas").fill("orchard"); field("Words to search for at Himalayas").press("Enter"); comes(lambda:len(now()["words"]),2); expect([w["term"] for w in now()["words"]]==["plant care","orchard"],"PLACE-8 himalayas"); expect(press("Undo").count()==1,"PLACE-9 no way back"); every("changed")
    # PLACE-9. Changed elsewhere: nothing is overwritten, and Undo is not offered over it.
    field(TERM).fill("compost"); rev = now()["revision"]; call(url,"job-search/places",request_id="e",revision=rev,change=json.dumps(dict(do="word",term="hedge"))); press("Add this search").click(); says("changed elsewhere, so this was not saved"); says("hedge"); expect(field(TERM).input_value()=="compost" and not press("Undo").count() and now()["revision"]==rev+1,"PLACE-9 overwritten")
    # PLACE-11.
    page.click("#disconnect"); expect(page.evaluate("!seekin.box&&!seekin.fields&&!seekin.data") and not any(w in u for u in asked for w in ("orchard","compost","lever.co")) and "compost" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"PLACE-11 what stays behind"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-20 in the browser: all checks passed"); sys.exit(bool(problems))
