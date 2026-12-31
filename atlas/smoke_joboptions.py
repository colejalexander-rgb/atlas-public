"""JOB-26 in Chromium: the drives to towns, local jobs and hidden employers under Settings. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timezone
import job_records, test_job_search as kept
from browser_case import CUT, NAMELESS, SMALL, TOKEN, browser, comes, job_settings, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
EVIL = '<img src=x onerror="document.title=1">'
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
PLACES = [("Newtown, OH","Sample Gardens"),("Newtown, OH","Demo Lamps"),("Oldtown, OH",EVIL),("Exampleton, OH","Sample Gardens"),("Exampleton, OH","Birch Parks")]
RECORDS = dict(passes=[],locals=[],decisions=[],postings=[blank("postings",id=f"{n:012x}",source="a",external_id=str(n),company=c,title=f"Seed Packer {n}",location=p,url=f"https://jobs.example.invalid/{n}",description="Pack seeds.",first_seen=NOW,last_seen=NOW,active=1,dedupe_key=f"k{n}") for n,(p,c) in enumerate(PLACES,1)],
    ratings=[blank("ratings",id=f"{n:012x}",passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=NOW) for n in range(1,6)])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    box = page.locator("#jobday"); part = box.locator(".jobsetpane"); text = lambda:part.inner_text(); press = lambda name:part.get_by_role("button",name=name,exact=True); field = lambda name:part.locator("input").and_(part.get_by_label(name,exact=True)); active = lambda:page.evaluate("document.activeElement.key||document.activeElement.tagName")
    held = lambda:call(url,"job-search/options"); names = lambda:[e["name"] for e in call(url,"job-search/hidden")["employers"]]
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-700:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440,1920)):
            where = f"OPT-10 {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
            for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found}")
            picture(page,f"options-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=1440,height=900))
    sign_in(page,url); section(page,"Apps"); job_settings(page,"Drive to each town"); says("The Job Search settings are missing"); s = kept.own(); del s["local"]; call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=NOW,parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    # OPT-1, 2 and 7. Towns: the missing ones, a change, a wrong one, Undo, a lost answer and a change elsewhere.
    job_settings(page,"Local jobs"); job_settings(page,"Drive to each town"); says("8 towns on your list"); expect(press("Newtown, 2 jobs").count()==1 and press("Oldtown, 1 job").count()==1,"OPT-2 the missing towns: "+text()[:500]); every("towns")
    press("Newtown, 2 jobs").click(); expect(active()=="field minutes" and field("Town").input_value()=="Newtown","OPT-2 one press: "+active()); press("Add the town").click(); says("needs whole minutes"); field("Minutes, one way").fill("18"); page.keyboard.press("Enter"); expect(active()=="field town","OPT-10 the focus after adding: "+active())
    field("Minutes to Exampleton").fill("x"); press("Save").click(); says("“Exampleton” needs whole minutes"); expect(active()=="town Exampleton","OPT-8 the field at fault"); field("Minutes to Exampleton").fill("33"); press("Take away Farsample").click(); expect(active().startswith("town "),"OPT-10 the focus after taking away: "+active())
    job_settings(page,"Searches"); job_settings(page,"Drive to each town"); expect(field("Minutes to Exampleton").input_value()=="33","OPT-10 what is typed in another part"); press("Save").click(); says("Saved. It counts from the next fetch."); t = held()["towns"]; expect((t["Newtown"],t["Exampleton"],"Farsample" in t)==(18,33,False),f"OPT-1 what is saved: {t}"); says("8 towns on your list"); expect(press("Newtown, 2 jobs").count()==0,"OPT-2 a town that was added is still missing")
    press("Undo").click(); says("Undone."); expect(held()["towns"]==s["commute"]["towns"],"OPT-7 Undo")
    page.route("**/job-search/options/towns",lambda r:(r.fetch(max_retries=2),r.abort())); field("Minutes to Exampleton").fill("21"); press("Save").click(); says("may be saved or not"); page.unroute("**/job-search/options/towns"); rev = held()["revision"]; press("Save").click(); says("Saved. It counts"); expect(held()["revision"]==rev,"OPT-7 a lost press counted twice")
    field("Minutes to Exampleton").fill("22"); call(url,"job-search/options/towns",request_id="e",revision=held()["revision"],value=json.dumps(dict(towns=dict(Exampleton=5),unlisted_is_far=True))); press("Save").click(); says("changed elsewhere"); expect(field("Minutes to Exampleton").input_value()=="22" and held()["towns"]==dict(Exampleton=5),"OPT-7 a change elsewhere"); press("Put back").click(); expect(comes(lambda:field("Minutes to Exampleton").input_value(),"5")=="5","OPT-7 Put back")
    # A Save and an Undo whose answers were lost, each with a look at another part before the next press.
    lose = lambda:page.route("**/job-search/options/towns",lambda r:(r.fetch(max_retries=2),r.abort())); found = lambda:page.unroute("**/job-search/options/towns"); away = lambda:(job_settings(page,"Searches"),job_settings(page,"Drive to each town"))
    lose(); field("Minutes to Exampleton").fill("33"); press("Save").click(); says("may be saved or not"); found(); rev = held()["revision"]; away(); says("Your earlier press was saved after all."); expect(press("Save").get_attribute("aria-disabled")=="true" and held()["revision"]==rev,"OPT-7 a lost Save, looked at again")
    lose(); press("Undo").click(); says("may be saved or not"); found(); away(); says("Your earlier press was kept after all."); expect(field("Minutes to Exampleton").input_value()=="5" and held()["towns"]==dict(Exampleton=5),"OPT-7 a lost Undo, looked at again")
    page.route("**/job-search/options/towns",lambda r:r.abort()); field("Minutes to Exampleton").fill("34"); press("Save").click(); says("may be saved or not"); found(); away(); press("Save").click(); says("Saved. It counts"); expect(held()["towns"]==dict(Exampleton=34),"OPT-7 a Save that never came"); page.route("**/job-search/options/towns",lambda r:r.abort()); press("Undo").click(); says("may be saved or not"); found(); away(); press("Undo").click(); says("Undone."); expect(held()["towns"]==dict(Exampleton=5),"OPT-7 an Undo that never came")
    # OPT-3, 4 and 7. A local part is started, and the limits that were typed meanwhile can still be saved.
    job_settings(page,"Your limits"); comes(field("Your lowest, $").count,1); field("Your lowest, $").fill("51000")
    job_settings(page,"Local jobs"); says("Atlas looks for no local jobs yet"); field("Your lowest, $ an hour").fill("16"); press("Save").click(); says("“Good pay” needs a number"); field("Good pay, $ an hour").fill("18.50"); field("Another kind of work").fill("Shops"); page.keyboard.press("Enter"); expect(active()=="field Add a title to Shops","OPT-10 the focus in a new kind: "+active())
    press("Save").click(); says("needs at least one title"); field("Add a title to Shops").fill("shop helper, till"); page.keyboard.press("Enter"); field("Add a word").fill("night"); field("Another kind of work").fill("Farms"); field("Add a title to Shops").fill("stock hand"); press("Add a kind").click(); expect(field("Add a title to Shops").input_value()=="stock hand","OPT-10 a typed title is gone when a kind is added"); field("Add a title to Shops").fill(""); part.get_by_role("button",name="Take this kind away").last.click(); field("Add an employer").fill("Acme, "+EVIL); every("local"); press("Save").click(); says("Saved. It counts"); l = held()["local"]
    expect(l==dict(hourly_floor=16,hourly_good=18.5,commute_max=40,part_time=True,kinds=dict(Shops=dict(titles=["shop helper","till"],on=True)),leave_out=["night"],companies=["Acme, "+EVIL]),f"OPT-3 what is saved: {l}"); expect("looks for no local jobs yet" not in text() and field("Good pay, $ an hour").input_value()=="18.50","OPT-3 the page after it")
    part.get_by_text("Shops, 2 titles").click(); field("Look for these").uncheck(); says("Shops, 2 titles, switched off"); press("Save").click(); says("Saved. It counts"); expect(held()["local"]["kinds"]["Shops"]["on"] is False,"OPT-3 a kind that is off")
    job_settings(page,"Your limits"); press("Save").click(); says("Saved. The picks follow these limits now."); expect(call(url,"job-search/limits")["limits"]["pay_floor"]==51000,"OPT-7 limits beside another save"); job_settings(page,"Local jobs"); press("Undo").click(); says("Undone."); expect(held()["local"]["kinds"]["Shops"]["on"],"OPT-7 Undo after the limits were saved")
    # OPT-6. Hidden employers.
    job_settings(page,"Hidden employers"); says("No employer is hidden."); field("Employer to hide").fill("sample gardens"); page.keyboard.press("Enter"); says("“sample gardens” is hidden."); says("2 jobs of the list"); press("Hide").click(); expect(active()=="field hide","OPT-10 nothing typed"); field("Employer to hide").fill(EVIL); press("Hide").click(); says("is hidden."); comes(lambda:len(names()),2); every("hidden")
    press("Show sample gardens again").click(); says("“sample gardens” is shown again."); expect(names()==[EVIL] and active()!="BODY","OPT-6 shown again: "+active()); press("Undo").click(); says("“sample gardens” is hidden."); expect(len(names())==2,"OPT-6 Undo")
    page.route("**/job-search/hidden",lambda r:(r.fetch(max_retries=2),r.abort()) if r.request.method=="POST" else r.continue_()); press("Show sample gardens again").click(); says("stands below as Atlas holds it now"); expect(names()==[EVIL] and part.locator(".placeline").count()==1,"OPT-7 a lost press"); page.unroute("**/job-search/hidden")
    field("Employer to hide").fill("Sample Gardens"); press("Hide").click(); says("“Sample Gardens” is hidden."); expect(len(names())==2,"OPT-7 the press after a lost one does nothing"); press("Show Sample Gardens again").click(); says("“Sample Gardens” is shown again."); expect(names()==[EVIL],"OPT-7 the same press later does nothing")
    # A part that is opened for the first time while something typed elsewhere stands on older settings.
    page.evaluate("()=>{forgetOptions();setting.part=''}"); job_settings(page,"Drive to each town"); comes(field("Minutes to Exampleton").count,1); field("Minutes to Exampleton").fill("9"); call(url,"job-search/options/towns",request_id="f",revision=held()["revision"],value=json.dumps(dict(towns=dict(Exampleton=6),unlisted_is_far=True))); job_settings(page,"Local jobs"); says("Kinds of work")
    job_settings(page,"Drive to each town"); expect(field("Minutes to Exampleton").input_value()=="9","OPT-7 what is typed stays"); press("Save").click(); says("changed elsewhere"); press("Put back").click(); expect(comes(lambda:field("Minutes to Exampleton").input_value(),"6")=="6","OPT-7 Put back shows what Atlas holds")
    expect(page.title()!="1" and not part.locator("img").count(),"OPT-9 words went in as more than text")
    # A phone: the parts one by one, and nothing stays after signing out.
    page.set_viewport_size(dict(width=390,height=844)); job_settings(page,"Drive to each town"); expect(box.locator(".jobsetpane .jobtitle").inner_text()=="Drive to each town","a phone")
    page.click("#disconnect"); expect(page.evaluate("!opt.data&&!Object.keys(opt.parts).length&&!hid.box&&!document.querySelector('.townline')"),"OPT-9 something stays after signing out"); expect(not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-26 in the browser: all checks passed"); sys.exit(bool(problems))
