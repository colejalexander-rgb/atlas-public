"""JOB-18 in Chromium: an interview, what to get ready for it, the thank-you, and an offer beside what goes out each month. Every record is made up."""
import contextlib, io, json, os, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
import job_records, ledger_import, ledger_settings, test_job_search as kept
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, unfold

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday input,#jobday select,#jobday textarea,#jobday a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&!['INPUT','TEXTAREA','SELECT'].includes(n.tagName)&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
NAMELESS = "[...document.querySelectorAll('#jobday input,#jobday select,#jobday textarea')].filter(n=>!n.labels.length).length"
now = datetime.now(timezone.utc); at = lambda days:(now-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"; day = lambda n:(datetime.now()+timedelta(days=n)).strftime("%Y-%m-%d")
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
EVIL = '<img src=x onerror="window.ran=1">'
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Seedlings, compost, pruning and price tags in a greenhouse.",salary_min=62000,salary_max=64500,first_seen=at(20),last_seen=at(1),active=1,link_status="ok"),**more})
def sent(n,status="applied",**more): return blank("decisions",**{**dict(id=id(n),status=status,applied_at=at(9),updated_at=at(9),resume_variant="plants"),**more})
RECORDS = dict(passes=[],locals=[],ratings=[],postings=[one(1),one(2,title=EVIL,company=EVIL),one(3,title="Grower "+"Unbroken"*9,company="Petal Yard"),one(4)],decisions=[sent(1),sent(2),sent(3),sent(4)])
def told(url,n,**given):
    d = call(url,f"job-search/talks/postings/{id(n)}?day={day(0)}"); call(url,"job-search/talks/save",request_id=f"t{n}{d['revision']}",posting=id(n),version=d["version"],revision=d["revision"],day=day(0),told=json.dumps(dict(dict(talks=d["talks"],offer=d["offer"]),**given)))

with tempfile.TemporaryDirectory() as folder, server(folder) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844)); context.grant_permissions(["clipboard-read","clipboard-write"],origin=url); page = context.new_page(); errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True); clip = lambda:page.evaluate("navigator.clipboard.readText()"); active = lambda:page.evaluate("document.activeElement.key||document.activeElement.tagName")
    read = lambda n:call(url,f"job-search/talks/postings/{id(n)}?day={day(0)}"); decided = lambda n:call(url,"job-search/apply/postings/"+id(n))["decision"]
    def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-1500:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"TALK-12 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(NAMELESS),f"TALK-12 {name}: a field without a label")
            for what,script in (("too small",SMALL),("cut",CUT)): got = page.evaluate(script); expect(not got,f"TALK-12 {name} {width}: {what} {got}")
            picture(page,f"talk-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    def go(n): page.evaluate(f"openApply('{id(n)}')"); comes(lambda:page.evaluate("applying.data?.id"),id(n))
    s = kept.own(); s["titles"].update(exclude=[],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    sign_in(page,url); section(page,"Apps"); unfold(page); comes(lambda:press("Applied").count() or box.locator(".jobviews").count(),1); go(1); says("Did they answer?")
    # TALK-1 to 3. An interview, typed, kept through a reading, lost once and counted once.
    press("Add an interview").click(); expect(active()=="INPUT","TALK-12 the focus on the form: "+active()); press("Save").click(); says("Put in the day first."); field("Day").fill(day(1)); field("Time, on your clock").fill("10:00"); field("How many minutes").fill("x"); press("Save").click(); says("Minutes are a whole number"); field("How many minutes").fill("45"); field("With whom").fill("Ms Fern")
    call(url,"job-search/decide",request_id="n",posting=id(1),version=read(1)["version"],change=json.dumps(dict(note="Seen",day=now.strftime("%Y-%m-%d")))); field("With whom").focus(); page.evaluate("loadApply()"); comes(lambda:"Seen" in page.evaluate("applying.data.decision.notes||''"),True); expect(page.evaluate("document.activeElement.value")=="Ms Fern","TALK-12 a reading takes the typing or the focus"); field("Your notes").fill(EVIL); every("form")
    press("Save").click(); says("changed elsewhere"); page.route("**/talks/save",lambda r:(r.fetch(max_retries=2),r.abort())); press("Save").click(); says("may be saved or not"); page.unroute("**/talks/save"); press("Save").click(); says("The interview is saved."); expect("could not be read again" not in text(),"a plain save says it was not read"); d = read(1); expect(len(d["talks"])==1 and d["revision"]==1,"TALK-10 saved more than once: "+json.dumps(d["talks"]))
    says("Video call · "); says("at 10:00 AM, tomorrow"); says("45 minutes, with Ms Fern"); expect(decided(1)["status"]=="interview" and decided(1)["next_action"]=="Interview at 10:00 AM","TALK-2 "+json.dumps(decided(1))); expect(not page.evaluate("window.ran"),"TALK-12 a note ran")
    row = page.evaluate("jobStep({id:'x',title:'T',company:'C',kind:'after',days:-1,status:'interview',next_action:'Interview'}).textContent"); expect("Say how your interview went" in row and "yesterday" in row,"TALK-3 Today after the day: "+row)
    line = lambda **a:page.evaluate("a=>{const r=jobRow({id:'x',title:'T',company:'C',status:'interview',open:true,quiet:false,silent:2,next_day:'2026-01-02',days:-2,events:[{status:'applied',at:new Date().toISOString(),sure:true}],...a});return [r.querySelector('em').textContent,r.className]}",a)
    got = [line(next_action="Interview",talk=True),line(next_action="First day",status="offer",accepted=True),line(next_action="Call Ms Fern")]; expect(got==[["Say how it went","jobapp hot"],["Offer","jobapp on"],["Call Ms Fern, 2 days late","jobapp hot"]],"TALK-3 and 9 Applied after the day: "+str(got))
    # TALK-4 and 5.
    says("The posting names these."); says("On the resume you sent. No story yet."); says("The posting pays up to $64,500 a year."); press("Change stories and questions").click(); field("What happened, in a few words").first.fill("The wet summer"); field("How you tell it").first.fill("I saved the seedlings."); every("stories"); press("Save").click(); says("Your stories and wording are saved."); says("Tell: The wet summer."); every("ready")
    # Today has the interview, and the day after asks how it went.
    page.locator(".jobviews button",has_text="Today").click(); says("Interview at 10:00 AM"); says("tomorrow"); told(url,3,talks=[dict(day=day(-1),time="",kind="phone",minutes=None,who="",where="",notes="")]); call(url,"job-search/decide",request_id="b",posting=id(3),version=read(3)["version"],change=json.dumps(dict(next_action="Phone screen",next_action_at=day(-1))))
    go(3); says("Say thank you"); says("Phone screen · "); says("yesterday"); expect("on "+datetime.strptime(day(-1),"%Y-%m-%d").strftime("%b ").strip() in field("The thank-you note").input_value(),"TALK-8 the day: "+field("The thank-you note").input_value()); field("The thank-you note").fill("Thanks, all"); press("Copy the thank-you note").click(); says("The thank-you note is copied."); expect(clip()=="Thanks, all","TALK-8 copied "+clip()); every("thanks"); comes(lambda:page.evaluate("jobEarly()"),False); press("I sent it").click(); says("Noted."); expect("Sent a thank-you." in decided(3)["notes"],"TALK-8 the note in the history")
    # TALK-10. Another tab saves an interview and an offer while one is typed here. All three stay, and so does typing whose place is gone.
    go(2); press("Add an interview").click(); field("Day").fill(day(4)); field("With whom").fill("Mr Moss"); extra = dict(day=day(3),time="",kind="phone",minutes=None,who="Other tab",where="",notes=""); given = dict(pay=50000,per="year",hours=40,extra=0,costs=0,share=75,start="",answer_by="",accepted=False,notes=""); told(url,2,talks=[extra],offer=given)
    press("Save").click(); says("save it beside that"); press("Save").click(); says("The interview is saved."); now2 = read(2); expect([t["who"] for t in now2["talks"]]==["Other tab","Mr Moss"] and now2["offer"]["pay"]==50000,"TALK-10 what the other tab saved is gone: "+json.dumps([now2["talks"],now2["offer"]]))
    box.get_by_role("button",name="Change: Video call").click(); field("Your notes").fill("Typed"); told(url,2,talks=[extra]); page.evaluate("loadApply()"); says("An interview that is not saved"); expect(field("Your notes").input_value()=="Typed","TALK-10 the typing is gone with its row"); go(4); go(2); expect(field("Your notes").input_value()=="Typed","TALK-10 the typing is gone after another application")
    press("Save").click(); says("changed or taken out elsewhere"); press("Leave as it was").click(); expect(comes(lambda:"Mr Moss" in text(),False)==False,"TALK-10 leaving shows what the other tab saved"); expect(len(read(2)["talks"])==1,"TALK-10 leaving saves nothing"); told(url,2,talks=[],offer=None)
    # An offer accepted elsewhere stays accepted, and a form stays with its own interview when another comes before it.
    told(url,2,talks=[dict(extra,day=day(5),who="Alpha")],offer=given); go(4); go(2); press("Change the offer").click(); field("Your notes").fill("Mine"); told(url,2,offer=dict(given,accepted=True)); press("Save").click(); says("put yours in its place"); press("Save").click(); says("The offer is saved."); expect(read(2)["offer"]["accepted"] and read(2)["offer"]["notes"]=="Mine","TALK-10 the form takes back what was accepted elsewhere")
    box.get_by_role("button",name="Change: Phone screen").click(); field("Your notes").fill("For Alpha"); told(url,2,talks=[dict(extra,who="Earlier"),dict(extra,day=day(5),who="Alpha")]); page.evaluate("loadApply()"); says("with Earlier"); expect(field("Your notes").input_value()=="For Alpha" and field("With whom").input_value()=="Alpha","TALK-10 the form stands in another row")
    told(url,2,talks=[dict(extra,who="Earlier")]); press("Take it out").click(); says("The interview is not there any more."); expect([t["who"] for t in read(2)["talks"]]==["Earlier"],"TALK-10 taking out what is gone"); told(url,2,talks=[],offer=None)
    # An interview is over once its time has passed. Coming back to the page shows it.
    first = datetime.now()-timedelta(minutes=2)
    if first.day==(first+timedelta(minutes=2)).day:
        told(url,2,talks=[dict(extra,day=day(0),time=first.strftime("%H:%M"),minutes=1440)]); go(4); go(2); says("Get ready"); told(url,2,talks=[dict(extra,day=day(0),time=first.strftime("%H:%M"),minutes=1)]); page.evaluate("loadApply()"); says("Say thank you"); told(url,2,talks=[])
    page.route("**/ledger/screen",lambda r:r.abort()); told(url,2,offer=given); go(4); go(2); says("Finance could not be read"); page.unroute("**/ledger/screen"); page.locator(".jobviews button",has_text="Today").click(); go(2); says("Finance holds no records yet"); told(url,2,talks=[],offer=None)
    # TALK-6 and 7. Finance has nothing, then has records.
    go(4); press("Add an offer").click(); field("Pay, $").fill("a lot"); press("Save").click(); says("Pay is not a number."); field("Pay, $").fill("$66,000"); field("You pay for insurance each month, $").fill("140"); field("Answer by").fill(day(2)); every("offer-form"); press("Save").click(); says("The offer is saved."); says("$66,000 a year"); says("about $3,985"); says("Finance holds no records yet"); expect((decided(4)["status"],decided(4)["next_action"],decided(4)["next_action_at"])==("offer","Answer the offer",day(2)),"TALK-3 the offer's step"); says("an interview at Sample Gardens 1 tomorrow")
    told(url,2,offer=dict(pay=30,per="hour",hours=40,extra=0,costs=0,share=75,start="",answer_by="",accepted=False,notes=EVIL)); page.evaluate("loadApply()"); says("$62,400 a year, $3,600 less."); expect(not page.evaluate("window.ran") and not box.locator("img").count(),"TALK-12 a hostile title")
    # The figure is the one that Finance shows: 2,500 of rent and nothing else.
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; copy = Path(folder)/"copy"; copy.mkdir(); rows = {}; last = datetime.now().date()
    for n in range(200):
        on = last-timedelta(days=n)
        if on.day==5 or n%7==0: rows[f"t{n}"] = dict(id=f"t{n}",accountId="a",amount="2500.00" if on.day==5 else "1.00",date=str(on),description="Paper room" if on.day==5 else "Paper shop",counterparty="Paper room" if on.day==5 else "Paper shop",category="uncategorized",status="posted")
    room = dict(id="r",name="Room",amount=2500,kind="housing",everyMonths=1,dueDay=5,decision="keep",match="paper room"); account = dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="9000.00",available="9000.00",balanceDate=str(last),source="feed")
    for name,data in {"finance-data":dict(accounts=dict(a=account),transactions=rows,manualLoans={},lastSync=f"{last}T01:00:00.000Z"),"analysis-settings":dict(runway=dict(monthlyIncome=0,everydayMonthly=0,items=[room])),"budget-settings":{}}.items(): (copy/(name+".json")).write_text(json.dumps(data),encoding="utf8")
    said = io.StringIO()
    with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): codes = ledger_import.main([str(copy),"--url",url]),ledger_settings.main([str(Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"),"--url",url])
    expect(codes==(0,0),"the finance records: "+said.getvalue()); page.evaluate("talking.money=null;applying.seen='';void loadApply()"); says("$2,500"); says("As Finance has it"); says("about $1,485"); every("offer")
    section(page,"Apps","Finance"); expect(comes(lambda:"Each month $2,500.00 goes out" in page.locator("#fin").inner_text(),True),"TALK-6 Finance has another figure"); section(page,"Apps","Job Search"); go(4)
    box.locator("summary",has_text="Ask for more time").click(); press("Copy the note that asks for time").click(); expect(comes(lambda:"two more days" in clip(),True) and "{" not in clip(),"TALK-8 more time: "+clip())
    # TALK-9.
    comes(lambda:page.evaluate("jobEarly()"),False); press("I said no").click(); says("is withdrawn."); expect(decided(4)["status"]=="withdrawn","TALK-9 no"); box.locator(".jobtold button").click(); says("Undone."); expect(decided(4)["status"]=="offer","TALK-9 undone"); comes(lambda:page.evaluate("jobEarly()"),False); press("I accepted").click(); says("You accepted “"); expect(decided(4)["next_action"]=="First day" and read(4)["offer"]["accepted"] and comes(lambda:press("I said no").count(),0)==0,"TALK-9 yes"); press("I have not accepted it").click(); says("It is an open offer again."); expect(decided(4)["next_action"]=="Answer the offer" and comes(lambda:press("I said no").count(),1)==1,"TALK-9 taken back")
    # TALK-11.
    page.click("#disconnect"); expect(page.evaluate("Object.keys(talking).length")==0 and not any(w in u for u in asked for w in ("Fern","66000","wet")) and not any(w in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])") for w in ("Fern","66000","wet")),"TALK-11 outlives the sign-in"); expect(not errors,"page errors: "+str(errors[:3]))

print("\n".join(problems) or "JOB-18 in the browser: all checks passed"); sys.exit(bool(problems))
