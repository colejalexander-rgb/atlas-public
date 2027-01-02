"""FUEL-10 to FUEL-12 and FUEL-13 in Chromium: the Usage page and its fuel gauge, off, held, open, forecast and read-only."""
import json, re, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def post(url,path,**body):
    post.n += 1; q = urllib.request.Request(url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"f{post.n}")).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}); return json.load(urllib.request.urlopen(q))
post.n = 0
def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def card(page,name="claude"): return page.locator(".fuel",has=page.get_by_role("heading",name=name,exact=True))
def kept(page,name="claude"): return page.locator(".gauge",has=page.get_by_role("button",name="Save for "+name,include_hidden=True))
def unfold(page,title):
    for one in page.locator("summary",has_text=re.compile("^"+title+"$")).all():
        if one.evaluate("n=>!n.parentElement.open"): one.click()
def text(page,name="claude"): return card(page,name).inner_text()
def zooming(page,chart):
    """A stretch is picked on the graph, moved and reset, without the strip. The wheel zooms too, and a refresh keeps it."""
    reset = chart.get_by_role("button",name="Reset zoom",exact=True); spot = lambda: page.evaluate("JSON.stringify(codePick.win)")
    def drag(a,b):
        box = chart.locator(".stage svg").bounding_box(); y = box["y"]+box["height"]/2
        page.mouse.move(box["x"]+box["width"]*a,y); page.mouse.down(); page.mouse.move(box["x"]+box["width"]*b,y,steps=8); page.mouse.up()
    chart.locator(".stage").scroll_into_view_if_needed(); expect(not reset.count(),"LOC-01 Reset shows before any zoom")
    drag(.3,.7); picked = spot(); expect(picked!="null" and reset.count(),"LOC-01 a drag on the graph picks nothing")
    drag(.4,.8); moved = spot(); expect(moved!=picked and moved!="null" and json.loads(moved)[0]<json.loads(picked)[0],"LOC-01 a drag does not move along: "+picked+" "+moved)
    fresh(page); expect(spot()==moved and reset.count(),"LOC-01 a refresh loses the zoom")
    reset.click(); expect(spot()=="null" and not reset.count(),"LOC-01 Reset leaves it zoomed")
    page.evaluate("document.activeElement.blur()"); box = chart.locator(".stage svg").bounding_box(); page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2); page.mouse.wheel(0,-300); page.wait_for_timeout(300)
    expect(spot()=="null","LOC-01 the wheel catches a page being scrolled past")
    box = chart.locator(".stage svg").bounding_box(); x,y = box["x"]+box["width"]/2,box["y"]+box["height"]/2; page.mouse.click(x,y); page.mouse.wheel(0,-300); page.wait_for_timeout(300)
    # A button let go outside the graph moves nothing afterwards.
    held = spot(); bottom = box["y"]+box["height"]; page.mouse.move(x,bottom-2); page.mouse.down(); page.mouse.move(x,bottom+40); page.mouse.up(); page.mouse.move(x+200,y,steps=5); expect(spot()==held,"LOC-01 a drag goes on with no button held")
    expect(spot()!="null","LOC-01 the wheel does not zoom"); page.mouse.move(box["x"]+box["width"]/2+3,box["y"]+box["height"]/2); expect(chart.locator("p[aria-live].on").count()==1,"LOC-01 no text by the pointer")
    for _ in range(12): page.mouse.wheel(0,600); page.wait_for_timeout(60)
    expect(spot()=="null","LOC-01 the wheel does not zoom out")
def fresh(page): page.evaluate("refresh()"); page.wait_for_timeout(400)
# LOC-02: made-up work of two periods, put into what Atlas answers.
WORK = dict(week=[["2026-12-21",3,[["Claude Sonnet 5.6",3,900,800,300,90]]],
                  ["2026-12-28",41,[["Claude Opus 5.6",30,29555,24608,17566,4947],["GPT-6",1,270,259,191,11],["Unknown",2,14,2,0,12]]]],
            month=[["2026-12-01",44,[["Claude Opus 5.6",44,30000,24000,17000,4000]]]])
def with_work(route):
    answer = route.fetch(); body = answer.json(); log = body.get("usage_log")
    if log is not None: log["code"] = dict(log.get("code") or {},at=1_798_900_000,read=1_798_900_000,work=WORK)
    route.fulfill(response=answer,json=body)
def working(page,url):
    page.route("**/v1/overview*",with_work); fresh(page); section(page,"Development")
    tile = page.locator(".dev-tiles button",has_text="Work and usage"); expect("41 merged" in tile.inner_text(),"WORK-5 the tile says nothing: "+tile.inner_text()); tile.click()
    work = page.locator(".lc.work"); words = work.inner_text()
    expect(all(x in words for x in ("Anthropic","OpenAI","Provider unknown","tokens unknown","41 pull requests merged","so far")),"WORK-5 the week: "+words)
    work.locator("summary",has_text="Claude Opus 5.6").click(); fresh(page)
    expect("4,947" in work.inner_text() or "4947" in work.inner_text(),"WORK-5 a model's rest is not behind a press, or a refresh closes it")
    work.get_by_role("button",name="Earlier",exact=True).click(); expect("Claude Sonnet 5.6" in work.inner_text() and "so far" not in work.inner_text().split("Tokens are")[0].split("\n")[0],"WORK-5 the week before")
    work.get_by_role("button",name="Months",exact=True).click(); expect("44 pull requests merged" in work.inner_text(),"WORK-5 the month")
    work.get_by_role("button",name="Weeks",exact=True).click()
    for width,theme in looks(page,(390,1440)): expect(not sideways(page),f"WORK-5 sideways at {width} {theme}"); picture(page,f"work-{width}-{theme}")
    tile.click(); page.unroute("**/v1/overview*")

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); section(page,"Development"); now = time.time()
    opener = page.locator(".dev-tiles button",has_text="Lines of code"); opener.click()
    plot = page.get_by_role("img",name="Lines of code from",exact=False); last = page.locator(".lc p[aria-live]").inner_text(); plot.focus(); page.keyboard.press("Home")
    expect(" lines" in last and page.locator(".lc p[aria-live]").inner_text()!=last,"LOC-01 the chart cannot be read by keyboard: "+last)
    chart = page.locator(".lc"); figure = lambda: chart.locator(".big").inner_text()
    options = chart.get_by_role("button",name="Options",exact=True); expect(not chart.get_by_role("button",name="Merges",exact=True).count(),"LOC-01 the options are not behind one press"); options.click()
    if chart.get_by_role("button",name="Models",exact=True).count(): chart.get_by_role("button",name="Models",exact=True).click()
    expect(not chart.get_by_role("button",name="Models",exact=True).count() or "retained" in chart.inner_text(),"LOC-01 missing credit breakdown")
    if chart.get_by_role("button",name="Areas",exact=True).count(): chart.get_by_role("button",name="Areas",exact=True).click()
    # A row of the legend hides its part, and "only" leaves it alone. Every view draws.
    whole = figure(); chart.locator(".chip .only").first.click(); expect(figure()!=whole or chart.locator(".chip").count()==1,"LOC-01 only changes nothing")
    chart.get_by_role("button",name="Code only",exact=True).click()
    for view in ("Total","Share","Lanes","Daily","Stacked"): chart.get_by_role("button",name=view,exact=True).click(); expect(not sideways(page),f"LOC-01 {view} scrolls sideways")
    expect(not sideways(page),"LOC-01 the chart scrolls sideways")
    for span in ("24 hours","3 days","7 days","30 days","All"): chart.get_by_role("button",name=span,exact=True).click(); expect(chart.get_by_role("button",name=span,exact=True).get_attribute("aria-pressed")=="true",f"LOC-01 range {span}")
    options.click(); zooming(page,chart)
    for width,theme in looks(page,(390,1440)): expect(not sideways(page),f"LOC-01 sideways at {width} {theme}"); picture(page,f"lines-{width}-{theme}")
    page.set_viewport_size(dict(width=1440,height=900)); page.evaluate("does.theme()") if page.locator("body.light").count() else None
    working(page,url)
    page.set_viewport_size(dict(width=1440,height=900)); page.evaluate("does.theme()") if page.locator("body.light").count() else None
    section(page,"Usage")
    # FUEL-13: the first screen of a phone answers what is left and whether it lasts, for both, with nothing opened.
    page.set_viewport_size(dict(width=390,height=844))
    for name in ("claude","codex"):
        box = card(page,name).locator(".state").bounding_box(); expect(box and box["y"]+box["height"]<844-70,f"FUEL-13 {name} is below the first screen: {box}")
    page.set_viewport_size(dict(width=1440,height=900)); expect(not page.get_by_label("Provider",exact=True).is_visible(),"FUEL-13 the forms are folded")
    unfold(page,"Add or change")
    page.get_by_text("Compare local CLI usage", exact=True).click()
    report = dict(session=[dict(agent="codex",period="hidden-id",inputTokens=42,cacheReadTokens=9,outputTokens=0)])
    page.get_by_label("Choose a local report").set_input_files(dict(name="sample.json",mimeType="application/json",buffer=json.dumps(report).encode()))
    page.get_by_text("Input 42 · Cache reads 9",exact=False).wait_for()
    expect("hidden-id" not in page.locator("body").inner_text(),"session id leaked")
    page.get_by_text("Clear preview",exact=True).click()
    expect("Input 42 · Cache reads 9" not in page.locator("body").inner_text(),"preview survived clear")
    # FUEL-10: off, it claims nothing. Unknown is never zero.
    t = text(page); expect("The gauge is off and holds nothing back" in t and "Left: unknown" in t and "Reset time unknown" in t and "No reading of what is left yet" in t and "0%" not in t,"the gauge when off: "+t)
    unfold(page,"Details of the gauge"); t = text(page); expect("a guess until 5" in t and "You use in a day" not in t,"the details: "+t)
    expect("Agents may not start" in t and "Switched off under Work, Providers." in t,"FUEL-13 a switched-off provider: "+t)
    for name in ("claude","codex"): post(url,f"providers/{name}/switch",revision=1,enabled=True)
    fresh(page); t = text(page); expect("Agents may start" in t and "Switched off" not in t,"FUEL-13 a provider that is on: "+t)
    # FUEL-13: whatever else holds AI jobs is said on the card too.
    def held(words): fresh(page); t = text(page); expect("Agents may not start" in t and words in t,f"FUEL-13 not said: {words}: {t}")
    over = lambda: page.request.get(url+"/v1/overview",headers={"Authorization":"Bearer "+TOKEN}).json()
    post(url,"controls/stop"); held("All work is stopped."); post(url,"controls/resume",revision=over()["controls"]["revision"])
    post(url,"providers/claude/pause",reason="quota",detail="Made-up limit"); held("You have to resume it")
    post(url,"providers/claude/resume",revision=next(p for p in over()["providers"] if p["name"]=="claude")["revision"])
    post(url,"controls/heavy",revision=over()["controls"]["heavy"]["revision"],paused=True); held("Heavy jobs are paused"); post(url,"controls/heavy",revision=over()["controls"]["heavy"]["revision"],paused=False)
    for mode,words in (("gaming","while Gaming is on"),("maintenance","Only maintenance starts now.")): post(url,"modes",revision=over()["modes"]["revision"],mode=mode); held(words)
    post(url,"modes",revision=over()["modes"]["revision"],mode="normal"); fresh(page); expect("Agents may start" in text(page),"FUEL-13 a hold that ended stays: "+text(page))
    # FUEL-11: switched on without a reading, agents wait and it says why.
    page.get_by_text("Switch on the gauge for claude").click(); page.get_by_text("Switch off the gauge for claude").wait_for(); t = text(page); expect("Agents may not start" in t and "Nobody has read the weekly allowance yet" in t and "after a new reading" in t and card(page).locator(".week-bar").count()==0,"on without a reading: "+t)
    expect("The gauge is off" in text(page,"codex"),"the other gauge changed too")
    post(url,"costs/reading",provider="claude",observed_at=iso(now-60),allowance_left_pct=70,resets_at=iso(now+5*86400)); fresh(page); t = text(page)
    expect("Agents may use 30% of the week now" in t and "70% left" in t and "Kept for you now\n40%" in t and "Read 1 minute ago" in t and "Not enough readings yet" in t,"an open gauge: "+t)
    w = [card(page).locator(".week-bar ."+k).evaluate("n=>n.getBoundingClientRect().width/n.parentElement.clientWidth*100") for k in ("kept","usable")]; expect(abs(w[0]-40)<1 and abs(w[1]-30)<1 and "agents may use 30%" in card(page).locator(".week-bar").get_attribute("aria-label"),f"the bar differs from the figures: {w}")
    # Settings: a refusal says why beside the button and keeps what was typed.
    page.get_by_text("What is kept for you on claude").click(); early = kept(page).get_by_label("More than 3 days"); early.fill(""); page.get_by_text("Save for claude").click(); kept(page).get_by_text("a number from 0 to 100",exact=False).wait_for()
    early.fill("10"); page.get_by_text("Save for claude").click(); kept(page).get_by_text("cannot grow",exact=False).wait_for(); expect(early.input_value()=="10","a refusal loses what was typed"); early.focus()
    early.fill("65"); page.get_by_text("Save for claude").click(); card(page).get_by_text("Agents may not start").wait_for(); t = text(page); expect("65% is kept for the owner" in t and "at the earliest" in t,"held by the amount kept: "+t)
    # A forecast from readings: 10% a day by the owner's own use. The page repeats Atlas's figures.
    for k,left in ((3,100),(2,90),(1,80)): post(url,"costs/reading",provider="codex",observed_at=iso(now-k*86400),allowance_left_pct=left,resets_at=iso(now+3.5*86400))
    post(url,"costs/reading",provider="codex",observed_at=iso(now-30),allowance_left_pct=20,resets_at=iso(now+3.5*86400)); page.get_by_text("Switch on the gauge for codex").click(); page.get_by_text("Switch off the gauge for codex").wait_for()
    f = next(f for f in page.request.get(url+"/v1/overview",headers={"Authorization":"Bearer "+TOKEN}).json()["fuel"] if f["provider"]=="codex"); t = text(page,"codex")
    unfold(page,"Details of the gauge"); t = text(page,"codex"); expect(f["runs_out_at_epoch"] and "Runs out" in t and str(round(f["owner_pct_per_day"],1)).removesuffix(".0")+"%" in t and str(round(f["left_at_reset_pct"],1)).removesuffix(".0")+"%" in t,f"the forecast: {t}")
    # A check brings the figures up to date and leaves typing and the keyboard alone, and so does another button.
    early.fill("55"); page.get_by_text("Add a reading").click(); page.get_by_label("Allowance left").fill("33"); post(url,"costs/reading",provider="claude",observed_at=iso(time.time()-1),allowance_left_pct=20,resets_at=iso(now+5*86400)); early.focus(); page.evaluate("checkStatus()"); card(page).get_by_text("20% left",exact=True).wait_for(); expect(early.input_value()=="55" and early.evaluate("n=>n===document.activeElement"),"a check loses what is typed, or the keyboard")
    page.get_by_text("Switch off the gauge for codex").focus(); page.keyboard.press("Enter"); page.get_by_text("Switch on the gauge for codex").wait_for(); page.wait_for_timeout(300); expect(early.input_value()=="55" and page.get_by_label("Allowance left").input_value()=="33","another button loses what is typed"); expect(page.evaluate("document.activeElement.textContent")=="Switch on the gauge for codex","a press of the switch loses the keyboard")
    t = text(page,"codex"); expect("The gauge is off" in t and "Kept" not in t and "may use" not in t and card(page,"codex").locator(".week-bar .kept,.week-bar .usable").count()==0,"off with a fresh reading, it still claims to hold: "+t)
    post(url,"fuel/codex",revision=3,enabled=True,keep_early=40,keep_middle=20,keep_last=5); page.get_by_text("Switch on the gauge for codex").click(); kept(page,"codex").get_by_text("Refresh first",exact=False).wait_for(); page.evaluate("checkStatus()"); page.get_by_text("Switch off the gauge for codex").wait_for(); expect(kept(page,"codex").get_by_text("Refresh first",exact=False).count()==0,"a refusal outlives its cause")
    post(url,"costs/reading",provider="claude",observed_at=iso(time.time()),allowance_left_pct=70,resets_at=iso(now+5*86400)); page.get_by_label("Allowance left").fill(""); page.get_by_text("Add a reading").click(); early.fill("65"); page.evaluate("checkStatus()"); card(page).get_by_text("70% left",exact=True).wait_for()
    unfold(page,"Details of the gauge"); page.route("**/v1/overview",lambda r:r.abort()); page.evaluate("checkStatus()"); card(page).get_by_text("Atlas cannot be reached",exact=False).wait_for(); expect("Agents may" not in text(page) and "A job counts as" not in text(page),"old figures stay while offline"); page.unroute("**/v1/overview"); page.evaluate("checkStatus()"); card(page).get_by_text("Agents may not start").wait_for()
    page.set_viewport_size(dict(width=390,height=844)); page.evaluate("document.querySelectorAll('.fuel details').forEach(d=>d.open=false);scrollTo(0,0)")
    for name in ("claude","codex"):
        box = card(page,name).get_by_text("Resets ",exact=False).first.bounding_box(); expect(box and box["y"]+box["height"]<844-70,f"FUEL-13 with readings, whether {name} lasts is below the first screen: {box}")
    for width,theme in looks(page): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"fuel-{width}-{theme}")
    # FUEL-12: the five-hour limit, typed in here, holds work until it resets.
    early.fill("40"); page.get_by_text("Save for claude").click(); card(page).get_by_text("Agents may use",exact=False).first.wait_for()
    page.get_by_text("Add a reading").click(); page.get_by_label("Five-hour limit left").fill("5"); page.get_by_label("Five-hour limit resets at").fill(page.evaluate("(()=>{const d=new Date(Date.now()+2*36e5);return new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,16)})()")); page.get_by_text("Save reading").focus(); page.keyboard.press("Enter"); card(page).get_by_text("The five-hour limit is nearly used up",exact=False).wait_for(); expect("70% left" in text(page),"a partial reading erases the week"); page.wait_for_timeout(300); expect(page.evaluate("document.activeElement.textContent")=="Add a reading","saving a reading loses the keyboard")
    # A sign-in that can only read sees the figures and no controls.
    phone = b.new_page(); phone.on("pageerror",lambda e:errors.append(str(e))); sign_in(phone,url,post(url,"identities",name="phone",scopes=["read"])["token"]); section(phone,"Usage"); card(phone).wait_for(); expect("Agents may not start" in text(phone) and card(phone).locator("button,input").count()==0 and not phone.get_by_text("Add or change",exact=True).count(),"a read-only sign-in is offered the settings")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The fuel gauge passed at 4 widths, 2 themes, off, held, open and read-only")
