"""JOB-23 in Chromium: the picks beside the open one, and Job Search's settings in one place. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import CUT, NAMELESS, SETTINGS, SMALL, TOKEN, all_jobs, browser, comes, job_settings, looks, picture, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
GROUPS = ("What you want","Where to look","Applying")
PARTS = tuple(p for parts in SETTINGS.values() for p in parts)
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
RECORDS = dict(passes=[],locals=[],postings=[blank("postings",id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Pack seeds. "*200,first_seen=at(1),last_seen=at(0),active=1) for n in range(1,5)],
    ratings=[blank("ratings",id=id(n),passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why='["close to the last job"]',rule_why_not='["asks for weekends"]',rule_gaps="[]",reasons="[]",scored_at=at(1),yoe=2,sal_min=50000,sal_max=60000,commute_min=12,kw_hits='["compost"]',kw_missing='["pruning"]') for n in range(1,4)],
    decisions=[blank("decisions",id=id(4),status="applied",applied_at=at(3),updated_at=at(3))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    # Today forgets its opened pick at midnight, which is the page's own time. So the browser is told it is about noon.
    noon = f"Etc/GMT{datetime.now(timezone.utc).hour-12:+d}"
    page = b.new_page(viewport=dict(width=1440,height=900),timezone_id=noon); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True); tab = lambda name:box.locator(".jobviews button",has_text=name)
    active = lambda:page.evaluate("document.activeElement.key||document.activeElement.tagName"); picks = box.locator(".jobline-pick"); pick = box.locator(".jobpick"); side = box.locator(".jobside"); head = lambda:box.locator(".jobsetpane .jobtitle").inner_text(); shown = lambda:page.evaluate("[...document.querySelectorAll('.jobsetpane :is(input,select,textarea)')].filter(n=>n.checkVisibility()).length")
    title = lambda:page.evaluate("document.activeElement.textContent"); head_is = lambda name:comes(lambda:title()==name,True)
    now = lambda:box.locator(".jobviews [aria-current=true]").evaluate_all("l=>l.map(n=>n.firstChild.data)")
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[:700]}")
    def key(k): comes(lambda:page.evaluate("jobEarly()"),False); page.keyboard.press(k)
    def every(name):
        size = page.viewport_size
        for width,theme in looks(page,(320,390,768,1440,1920)):
            where = f"VIEW-11 {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
            for what,look in (("too small",SMALL),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found}")
            picture(page,f"jobset-{name}-{width}-{theme}")
        page.set_viewport_size(size)
    # VIEW-9. Nothing held yet: the settings can be opened all the same.
    sign_in(page,url); section(page,"Apps"); page.locator("#hunt").get_by_text("Atlas holds no Job Search records yet",exact=False).wait_for(); page.locator("#hunt").get_by_role("button",name="Open Settings").click(); comes(head,"Fetching"); expect(head()=="Fetching","VIEW-9 the way to the settings: "+head()); job_settings(page,"Employers"); says("Add an employer")
    # Its first reading fails: it says so, and can be asked again.
    page.evaluate("()=>{forgetFetch();drawJobs()}"); page.route("**/job-search/fetch",lambda r:r.abort()); job_settings(page,"Fetching"); says("could not be read"); page.unroute("**/job-search/fetch"); press("Try again").click(); says("Off. Atlas asks no job board anything"); expect(head_is("Fetching"),"VIEW-11 the focus after trying again: "+title())
    all_jobs(page); page.locator("#hunt").get_by_role("button",name="Add a job").click(); expect(head_is("Add a job"),"VIEW-9 adding a job while there is none: "+text()); press("Back").click(); job_settings(page,"Employers"); page.evaluate("loadJobs()"); page.wait_for_timeout(300); expect(head()=="Employers" and now()==["Settings"],"VIEW-9 a reading closes the settings")
    s = kept.own(); s["titles"].update(exclude=[],exclude_unless_in_lane=[]); s["pay"]["floor"] = 40000; call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    page.evaluate("loadJobs()"); says("Jobs"); expect(head()=="Employers","VIEW-9 the first postings close the settings")
    # The list notices by itself that a fetch has ended.
    all_jobs(page); page.evaluate("()=>{const f={...seek.data,running:true};hunt.data=null;drawHunt();takeFetch(f)}"); expect(comes(lambda:page.locator("#hunt .post").count(),4,10)==4,"VIEW-6 the list misses the end of a fetch"); job_settings(page,"Employers")
    # VIEW-1 and VIEW-2 on a desktop: side by side, and one press on another pick.
    tab("Jobs").click(); expect(box.locator(".jobviews button").evaluate_all("l=>l.map(n=>n.firstChild.data)")==["Jobs","Applied","Resumes","Settings"] and [n.split(" · ")[0] for n in box.locator(".jobswitch button").all_inner_texts()]==["Picked","All jobs","Saved"],"VIEW-1 the tabs and the switch"); comes(picks.count,3)
    expect(pick.is_visible() and side.is_visible() and not press("All picks").is_visible() and picks.nth(0).get_attribute("aria-current")=="true","VIEW-2 side by side")
    high = page.evaluate("[...document.querySelectorAll('.jobbar button,.jobfacts dd')].reduce((n,x)=>Math.max(n,x.getBoundingClientRect().bottom),0)-document.querySelector('.jobviews').getBoundingClientRect().bottom"); expect(high<800,f"VIEW-3 the buttons and the comparison take {high} px")
    picks.nth(1).click(); expect(pick.locator(".picktitle").inner_text()=="Seed Packer 2" and active()=="pick title" and picks.nth(1).get_attribute("aria-current")=="true" and now()==["Jobs"],"VIEW-2 another pick: "+active()); every("today")
    # VIEW-3. The keys work beside the list too, without opening a pick first.
    tab("Applied").click(); tab("Jobs").click(); key("l"); says("comes back after the others"); expect(picks.count()==3 and "later" in picks.nth(1).inner_text(),"VIEW-3 Later in the list: "+side.inner_text())
    key("s"); says("is saved."); expect(comes(picks.count,2)==2,"VIEW-3 a key beside the list"); press("Undo").click(); says("Undone."); comes(picks.count,3)
    # Another pick is opened while a press is saved: it stays. The next pick has the focus, and what is said covers no button.
    picks.nth(0).click(); key("s"); says("is saved."); comes(picks.count,2); expect(comes(title,pick.locator(".picktitle").inner_text())==pick.locator(".picktitle").inner_text(),"VIEW-11 the focus after a key: "+title())
    over = page.evaluate("(()=>{const m=document.querySelector('#jobday .jobtold').getBoundingClientRect();return [...document.querySelectorAll('.jobstrip button')].filter(b=>b.getBoundingClientRect().width&&b.getBoundingClientRect().left<m.right&&b.getBoundingClientRect().top<m.bottom).length})()"); expect(not over,"VIEW-11 the words cover a button"); press("Undo").click(); says("Undone."); comes(picks.count,3)
    slow = []; page.route("**/job-search/decide",lambda r:slow.append(r)); picks.nth(0).click(); key("s"); says("Saving…"); comes(lambda:page.evaluate("1") and len(slow),1); name = picks.nth(2).locator("b").inner_text(); picks.nth(2).click(); slow[0].continue_(); says("is saved."); comes(picks.count,2); expect(pick.locator(".picktitle").inner_text()==name,"VIEW-2 the opened pick gives way"); page.unroute("**/job-search/decide"); press("Undo").click(); says("Undone."); comes(picks.count,3)
    picks.nth(0).click(); picks.nth(1).focus(); comes(lambda:page.evaluate("jobEarly()"),False); page.keyboard.press("s"); page.wait_for_timeout(300); expect(picks.count()==3 and "Saving" not in text(),"VIEW-3 a key on another row")
    # VIEW-2 on a phone: one of the two.
    tab("Jobs").click(); page.set_viewport_size(dict(width=390,height=844)); expect(side.is_visible() and not pick.is_visible(),"VIEW-2 a phone shows both"); before = call(url,"job-search/postings/"+id(1))["change"]["version"]; page.keyboard.press("s"); page.wait_for_timeout(400); expect(picks.count()==3 and call(url,"job-search/postings/"+id(1))["change"]["version"]==before,"VIEW-3 a key decides about a pick that is not shown")
    picks.nth(2).click(); expect(pick.is_visible() and not side.is_visible() and now()==["Jobs"],"VIEW-2 the pick on a phone"); every("pick"); expect(page.evaluate("document.querySelector('.picktitle').getBoundingClientRect().top")>=0,"VIEW-2 the title is above the window"); press("All picks").click(); expect(side.is_visible() and not pick.is_visible() and active().startswith("pick "),"VIEW-2 the way back: "+active())
    picks.nth(1).click(); name = title(); press("Open everything about it").click(); page.locator("#hunt").get_by_role("button",name="Back to your picks").click(); expect(head_is(name) and page.evaluate("document.activeElement.getBoundingClientRect().top")>=0,"VIEW-11 back from everything about it: "+title()); press("All picks").click()
    press("Add a job").click(); expect(now()==["Jobs"],f"VIEW-1 the tab of adding a job: {now()}"); press("Back").click()
    # VIEW-4 and VIEW-5.
    press("Fetching is off").click(); comes(head,"Fetching"); expect(head()=="Fetching" and now()==["Settings"],"VIEW-4 the way to the fetching"); tab("Applied").click(); says("What gets answers"); says("0 of 1 application"); every("applied")
    # VIEW-6. The list starts with the jobs.
    all_jobs(page); hunt = page.locator("#hunt"); hunt.locator(".post").first.wait_for(); expect("A copy of your records" not in hunt.inner_text(),"VIEW-6 the list begins with an explanation"); hunt.get_by_text("About this list").click(); expect("A copy of your records" in hunt.inner_text(),"VIEW-6 where the list comes from"); every("all")
    page.route("**/job-search/find",lambda r:r.abort()); page.evaluate("loadHunt()"); hunt.get_by_text("Not updated.",exact=False).wait_for(); page.unroute("**/job-search/find"); hunt.get_by_role("button",name="Try again").click()
    # VIEW-7. Three groups, on a phone one after another and on a desktop beside each other. A group says what is held and shows no field.
    tab("Settings").click(); nav = box.locator(".jobsetnav button"); rows = box.locator(".jobsetrow"); lines = lambda:box.locator(".jobsethead small").all_inner_texts(); to = lambda name:job_settings(page,name)
    expect([n.split("\n")[0] for n in nav.all_inner_texts()][:len(GROUPS)]==list(GROUPS) and active()=="settings" and not box.locator(".jobsetpane").is_visible(),"VIEW-7 the groups on a phone: "+active()); every("list")
    for group,parts in SETTINGS.items():
        tab("Settings").click(); nav.filter(has=page.locator("b",has_text=group)).click(); expect(head()==group and active()=="title" and not nav.first.is_visible(),f"VIEW-7 {group}: {head()} {active()}")
        expect(comes(lambda:rows.count()==len(parts) and "Reading…" not in lines() and all(lines()),True),f"VIEW-7 {group}: what is held: {lines()}"); expect(not shown(),f"VIEW-7 {group} shows {shown()} fields before a press"); page.wait_for_timeout(300); every(group.split()[-1])
    for part in PARTS:
        job_settings(page,part); expect(head()==part and not nav.first.is_visible(),f"VIEW-7 {part}: {head()}"); page.wait_for_timeout(300); every(part.split()[-1].lower())
    press("All settings").click(); expect(nav.first.is_visible() and active()=="settings","VIEW-7 the way back: "+active())
    page.set_viewport_size(dict(width=1440,height=900)); expect(nav.first.is_visible() and head()=="What you want" and rows.count()==4 and not shown(),"VIEW-7 a desktop shows an empty page")
    # VIEW-8. What is typed stays, in both places.
    to("Your limits"); comes(lambda:field("Your lowest, $").count(),1); field("Your lowest, $").fill("55000"); to("Drive to each town"); tab("Jobs").click(); to("Your limits"); expect(field("Your lowest, $").input_value()=="55000","VIEW-8 a typed limit is gone")
    to("Answers for applying"); comes(lambda:field("Answer").count()>0,True); field("Answer").first.fill("Yes, I am"); to("Fetching"); to("Answers for applying"); comes(lambda:field("Answer").count()>0,True); expect(field("Answer").first.input_value()=="Yes, I am","VIEW-8 a typed answer is gone")
    # What is typed while Atlas is asked again stays, and the form is not taken to a page that is not shown.
    wait = []; page.route("**/job-search/apply/**",lambda r:wait.append(r) if r.request.method=="GET" else r.continue_())
    to("Fetching"); page.evaluate("()=>{applying.form=null}"); to("Answers for applying"); says("Reading your answers"); comes(lambda:page.evaluate("1") and len(wait),1); wait.pop().continue_(); comes(lambda:field("Answer").count()>0,True)
    to("Fetching"); to("Answers for applying"); comes(lambda:page.evaluate("1") and len(wait),1); field("Answer").first.fill("Yes, I am"); wait.pop().continue_(); page.wait_for_timeout(300); expect(field("Answer").first.input_value()=="Yes, I am" and active()!="BODY","VIEW-8 a late answer takes what was typed")
    tab("Jobs").click(); press("Get ready to apply").click(); comes(lambda:page.evaluate("1") and len(wait),1); job_settings(page,"Answers for applying"); wait.pop().continue_(); page.wait_for_timeout(300); expect(field("Answer").count()>0 and field("Answer").first.input_value()=="Yes, I am","VIEW-8 a page out of sight takes the form"); page.unroute("**/job-search/apply/**")
    tab("Jobs").click(); press("Get ready to apply").click(); says("Answers they usually ask for") if not comes(lambda:field("Answer").count()>0,True) else None; expect(field("Answer").count()>0 and field("Answer").first.input_value()=="Yes, I am","VIEW-8 the page for applying has another text")
    job_settings(page,"Answers for applying"); comes(lambda:field("Answer").count()>0,True); press("Save").click(); says("Your answers are saved."); page.route("**/job-search/apply/answers",lambda r:r.abort() if r.request.method=="GET" else r.continue_()); press("Save").click(); says("They could not be read again yet"); expect(active()!="BODY","VIEW-8 the focus after a save that is not read again"); page.unroute("**/job-search/apply/answers"); press("Try again").click(); comes(lambda:field("Answer").count()>0,True); expect(call(url,"job-search/apply/answers")["answers"][0]["answer"]=="Yes, I am" and active()!="BODY","VIEW-8 saving: "+active())
    tab("Jobs").click(); press("Get ready to apply").click(); says("Yes, I am"); expect(not field("Answer").count(),"VIEW-8 a form nobody typed in stays open")
    # A read that began before a save and answers after it does not bring the old answer back.
    to("Answers for applying"); comes(lambda:field("Answer").count()>0,True); tab("Jobs").click()
    late = []; page.route("**/job-search/apply/answers",lambda r:late.append((r,r.fetch())) if r.request.method=="GET" and not late else r.continue_())
    to("Fetching"); to("Answers for applying"); comes(lambda:page.evaluate("1") and len(late),1); field("Answer").first.fill("Yes, since Monday"); press("Save").click(); says("Your answers are saved."); late[0][0].fulfill(response=late[0][1]); page.wait_for_timeout(500)
    expect(field("Answer").first.input_value()=="Yes, since Monday","VIEW-8 a late answer brings back what was there: "+field("Answer").first.input_value()); page.unroute("**/job-search/apply/answers")
    # VIEW-10. Tickets that wait are said with the other things to do, and lead to the Agents page.
    tab("Jobs").click(); page.evaluate("()=>{owning.data={owner:{...(owning.data?.owner||{}),waiting:2}};drawJobs()}"); expect(press("2 tickets wait for you").is_visible() and tab("Settings").inner_text()=="Settings","VIEW-10 the tickets")
    sign_out(page); expect(page.evaluate("!setting.box&&!jobs.part&&!jobDay.children.length&&!applying.form"),"something stays after signing out"); expect(not errors,"script errors: "+"; ".join(errors))

# The first job that is added opens the page to apply from, although Atlas held none.
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    s = kept.own(); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s)); page = b.new_page(viewport=dict(width=390,height=844)); box = page.locator("#jobday")
    sign_in(page,url); section(page,"Apps"); page.locator("#hunt").get_by_role("button",name="Add a job").click()
    for k,v in (("Title","Fern Keeper"),("Employer","Sample Gardens")): box.get_by_label(k,exact=True).fill(v)
    box.get_by_role("button",name="Save this job").click(); expect(comes(lambda:"“Fern Keeper” is saved." in box.inner_text() and "Apply: Fern Keeper" in box.inner_text(),True),"VIEW-9 the first job: "+box.inner_text()[:300])

print("\n".join(problems) or "JOB-23 in the browser: all checks passed"); sys.exit(bool(problems))
