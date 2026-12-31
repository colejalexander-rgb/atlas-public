"""JOB-14 in Chromium: which resume, answers to copy, I sent it, the posting as it read, and the follow-up. Every record is made up."""
import json, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
import job_records, test_job_search as kept
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday input,#jobday select,#jobday textarea,#jobday a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#jobday *')].filter(n=>n.offsetParent&&!['INPUT','TEXTAREA','SELECT'].includes(n.tagName)&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.className||n.tagName)"
at = lambda days:(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds"); id = lambda n:f"{n:012x}"
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
EVIL = '<img src=x onerror="window.ran=1">'
def one(n,**more): return blank("postings",**{**dict(id=id(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description="Seedlings, compost, pruning and price tags. Labelled trays, planting and a greenhouse.",first_seen=at(2),last_seen=at(1),active=1,link_status="ok"),**more})
def rated(n): return blank("ratings",id=id(n),passed=1,rank=90.0-n,rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1))
RECORDS = dict(passes=[],locals=[],postings=[one(1),one(2,title=EVIL,company=EVIL,description=EVIL,url="javascript:window.ran=1"),one(3,title="Grower "+"Unbroken"*9),one(4)],ratings=[rated(n) for n in (1,2,3)],
    decisions=[blank("decisions",id=id(4),status="applied",applied_at=at(20),updated_at=at(20))])

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844)); context.grant_permissions(["clipboard-read","clipboard-write"],origin=url); page = context.new_page(); errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True); title = lambda:box.locator(".jobtitle").inner_text(); clip = lambda:page.evaluate("navigator.clipboard.readText()")
    active = lambda:page.evaluate("document.activeElement.key||document.activeElement.textContent||document.activeElement.tagName"); about = lambda n:call(url,"job-search/apply/postings/"+id(n)); ready = lambda:comes(lambda:page.evaluate("jobEarly()"),False)
    def says(words): got = comes(lambda:words in text(),True); expect(got,f"not said: {words}: {text()[-900:]}")
    def every(name):
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"APPLY-9 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"APPLY-9 {name} {width}: too small {page.evaluate(SMALL)}"); expect(not page.evaluate(CUT),f"APPLY-9 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"apply-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    s = kept.own(); s["titles"].update(exclude=[],exclude_unless_in_lane=[]); call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(s))
    call(url,"job-search/import",request_id="i1",import_id="a",as_of=at(0),parts=1,counts={k:len(v) for k,v in RECORDS.items()}); call(url,"job-search/import/part",request_id="i2",import_id="a",part=1,records=json.dumps(RECORDS)); call(url,"job-search/import/finish",request_id="i3",import_id="a")
    # APPLY-1. The closest resume, why, and another choice.
    sign_in(page,url); section(page,"Apps"); press("Start deciding").click(); press("Get ready to apply").click(); says("The closest of your 3."); says("The posting asks for seedlings, compost, pruning and greenhouse, and this resume has them."); says("price tags (on Shop)"); expect(title()=="Apply: Seed Packer 1" and active()=="title" and box.get_by_role("combobox",name="Resume to send",exact=True).input_value()=="plants","APPLY-1 the page: "+title()+active())
    box.get_by_role("combobox",name="Resume to send",exact=True).select_option("shop"); says("Less close than Plants."); box.get_by_role("combobox",name="Resume to send",exact=True).select_option(label="Another one"); expect(field("Its name").is_visible() and active()=="resume name","APPLY-1 another name"); field("Its name").fill("Plants, short"); says("Atlas does not know what is in this one.")
    # APPLY-2 and 6. Own answers: none yet, typed, kept while the page reads, saved and copied.
    expect(text().count("No answer yet")==4 and not box.get_by_role("button",name="Copy the answer").count(),"APPLY-2 an empty answer can be copied"); every("steps")
    press("Change answers and wording").click(); expect(active()=="INPUT","APPLY-9 the focus on the form: "+active()); field("Answer").nth(1).fill("$60,000, open to talk"); call(url,"job-search/decide",request_id="x",posting=id(1),version=about(1)["version"],change='{"status":"shortlisted"}'); field("Answer").nth(1).focus(); page.evaluate("loadApply()"); comes(lambda:page.evaluate("applying.data.decision?.status"),"shortlisted")
    expect(page.evaluate("document.activeElement.value")=="$60,000, open to talk","APPLY-9 a reading takes the answer or the focus"); expect(field("Its name").input_value()=="Plants, short","APPLY-9 a reading takes the resume")
    press("Add a question").click(); page.keyboard.type("Do you have a car?"); field("Answer").nth(4).fill("password: hunter22x"); every("form"); press("Save").click(); says("Not saved. This looks like it holds a password"); field("Answer").nth(4).fill("Yes")
    box.get_by_role("button",name="Take out: Are you allowed").click(); page.route("**/apply/answers",lambda r:(r.fetch(max_retries=2),r.abort())); press("Save").click(); says("may be saved or not"); page.unroute("**/apply/answers"); press("Save").click(); says("Your answers are saved."); expect(active()=="change","APPLY-9 the focus after saving: "+active())
    d = call(url,"job-search/apply/answers"); expect(d["revision"]==1 and [a["question"] for a in d["answers"]][-1]=="Do you have a car?" and len(d["answers"])==4,"APPLY-6 what was saved: "+json.dumps(d))
    box.get_by_role("button",name="Copy the answer to: What pay do you expect?").click(); says("The answer is copied."); expect(clip()=="$60,000, open to talk","APPLY-2 copied: "+clip())
    page.evaluate("void(navigator.clipboard.writeText=()=>Promise.reject())"); box.get_by_role("button",name="Copy the answer to: Do you have a car?").click(); says("The text is marked"); expect(page.evaluate("getSelection().toString().trim()")=="Yes","APPLY-8 not marked: "+page.evaluate("getSelection().toString()"))
    # Another tab was first.
    press("Change answers and wording").click(); call(url,"job-search/apply/answers",request_id="y",revision=1,answers=json.dumps(dict(answers=[],note="Other"))); field("Answer").first.fill("Mine"); press("Save").click(); says("changed elsewhere"); expect(field("Answer").first.input_value()=="Mine" and call(url,"job-search/apply/answers")["answers"]==[],"APPLY-6 overwritten"); press("Leave as it was").click(); page.evaluate("loadApply()"); says("You have no answers here.")
    # APPLY-3 and 4. I sent it, Undo, and again.
    ready(); press("I sent it").click(); says("is marked as applied"); says("Your application"); a = about(1); expect(a["decision"]["status"]=="applied" and a["decision"]["resume_variant"]=="Plants, short" and a["copy"]["text"].startswith("Seedlings"),"APPLY-3 what was saved: "+json.dumps(a["decision"])); says("Plants, short")
    press("Undo").click(); says("Undone."); says("1. The resume"); expect(about(1)["decision"]["status"]=="shortlisted" and about(1)["copy"] is None,"APPLY-3 undo"); ready(); press("I sent it").click(); says("is marked as applied")
    call(url,"job-search/apply/answers",request_id="z",revision=2,answers=json.dumps(dict(answers=[dict(question="Why?",answer="Because")],note="Hello, {title} at {company} on {day}. {else}"))); page.evaluate("loadApply()"); comes(lambda:field("Follow-up note").input_value().startswith("Hello, Seed Packer 1 at Sample Gardens 1 on "),True); expect(field("Follow-up note").input_value().endswith("{else}"),"APPLY-5 the note: "+field("Follow-up note").input_value())
    box.get_by_text("The posting as it read when you applied",exact=True).click(); expect("Labelled trays" in box.locator("pre").inner_text(),"APPLY-4 the kept posting"); every("sent")
    # APPLY-5. The note as it was changed, and the next follow-up. A lost answer is asked, not guessed.
    field("Follow-up note").fill("My own note"); page.route("**/job-search/decide",lambda r:r.abort()); ready(); press("I sent the note").click(); says("was not saved. Press again."); page.unroute("**/job-search/decide"); expect(field("Follow-up note").input_value()=="My own note","APPLY-9 the note is gone"); ready(); press("I sent the note").click(); says("Noted. The next follow-up is on"); expect("Sent a follow-up." in about(1)["decision"]["notes"],"APPLY-5 the note: "+json.dumps(about(1)["decision"]))
    press("Back").click(); comes(lambda:"Seed Packer 1" not in title(),True)
    # The quiet application on Today leads here, and one from before has no copy.
    page.locator(".jobviews button",has_text="Today").click(); box.locator(".day-row",has_text="Ask how it stands").click(); says("The posting was not kept on the day you applied"); press("Back").click(); says("worth your time today")
    # APPLY-8. A hostile posting is text, and long words fit.
    box.locator(".day-row",has_text="onerror").click(); press("Get ready to apply").click(); says("not a safe web link"); expect(title()=="Apply: "+EVIL and not page.evaluate("window.ran") and not box.locator("img").count(),"APPLY-8 a hostile title"); every("hostile")
    # The posting page leads here and back.
    press("Open everything about it").click(); hunt = page.locator("#hunt"); hunt.get_by_role("button",name="Get ready to apply").click(); comes(lambda:title(),"Apply: "+EVIL); press("Back").click(); comes(lambda:hunt.get_by_text("What the posting said").count(),1); expect(hunt.get_by_text("What the posting said").count()==1,"the way back to the posting")
    # APPLY-7.
    page.click("#disconnect"); expect(page.evaluate("!applying.data&&!applying.form&&!applying.box") and not any("Because" in u or "note" in u for u in asked) and "Because" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"APPLY-7 what stays behind"); expect(not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-14 in the browser: all checks passed"); sys.exit(bool(problems))
