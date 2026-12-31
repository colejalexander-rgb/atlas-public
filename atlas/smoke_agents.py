"""Agents by topic: every topic has a place, one card says what an agent does and what stops it, and the rest opens beside it. ORBIT-01, ORB-8 and ORB-9."""
import sys, tempfile
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in
from smoke_today import ask, fill

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def give(url,id,**more):
    a = next(x for x in ask(url,"overview")["crew"] if x["id"]==id)
    ask(url,f"crew/{id}/change",revision=a["revision"],**{**{k:a[k] for k in ("name","duty","part","provider","fallback","share_pct","topic")},**more})

with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    topic = lambda name:page.locator(".topic",has=page.get_by_role("heading",name=name)); card = lambda name:page.locator(".agent-card",has=page.get_by_role("button",name=name,exact=True)); talk = lambda:page.locator(".talk").inner_text(); names = lambda:page.locator(".agent-card button").all_inner_texts()
    fresh = lambda:page.evaluate("checkStatus()")
    # ORB-8: without any agent each topic still has its place, Recipes too, although it has no app.
    sign_in(page,url,to="Agents"); topic("Recipes").wait_for()
    expect(page.locator(".topic h3").all_inner_texts()==["Development","Finance","Job Search","Recipes","GigCheck","Burble","Income experiments"] and page.locator(".topic").all_inner_texts()[3].endswith("Not configured"),f"the topics: {page.locator('.topic').all_inner_texts()}")
    leases,keys = fill(url); fresh(); card("Scout").wait_for()
    # A name decides nothing. The owner's choice does.
    expect(comes(lambda:topic("Unassigned").locator(".agent-card").count(),3)==3 and "Not configured" in topic("Finance").inner_text(),"an agent called Ledger is put under a topic by its name")
    page.get_by_text("Add or change an agent").click(); page.get_by_label("Which agent").select_option("scout"); page.get_by_label("What it works on").select_option("job-search"); page.get_by_text("Save agent").click(); expect(comes(lambda:topic("Job Search").locator(".agent-card").count(),1)==1,"the chosen topic is not kept"); give(url,"builder",topic="recipes"); fresh()
    expect(comes(lambda:topic("Recipes").locator(".agent-card").count(),1)==1 and topic("Unassigned").locator("button").all_inner_texts()==["Ledger"],"a topic chosen elsewhere")
    # ORB-9: everything that matters without opening anything, and who can change what stops it.
    said = lambda name:card(name).inner_text()
    expect(all(w in said("Scout") for w in ("Working","Does sample work","Sort the new postings, since","Took “Sort the new postings”","Hand in “Sort the new postings”")),"what a working agent shows: "+said("Scout")); expect(all(w in said("Ledger") for w in ("Off","Not working","It is switched off. You can change this.")),"an agent that is off: "+said("Ledger"))
    # A job's time runs out and nothing else changes. The list and the agent beside it say the same.
    def late(r): a = r.fetch(); o = a.json(); [l.update(expired=True,expires_epoch=l["started_epoch"]+1) for l in o["pool"]["leases"]]; r.fulfill(response=a,json=o)
    card("Scout").click(position=dict(x=200,y=60)); expect(comes(lambda:"Working" in talk(),True) is True,"the chosen agent works: "+talk()); page.route("**/v1/overview*",late); fresh()
    expect(comes(lambda:"No answer" in said("Scout") and "No answer" in talk(),True) is True,"the list and the agent beside it disagree: "+said("Scout")+talk()); page.unroute("**/v1/overview*"); fresh(); expect(comes(lambda:"Working" in talk(),True) is True,"it stays without an answer")
    ask(url,"workers/finish",keys["ann"],lease_id=leases[0],outcome="passed",evidence="Sample",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)); fresh(); expect(comes(lambda:"Needs you" in said("Scout"),True) is True and "Try 1 of “Sort the new postings” passed" in said("Scout") and "Waits for you" in said("Scout") and "Stopped by" not in said("Scout"),"a finished job: "+said("Scout"))
    ask(url,"workers/finish",keys["ben"],lease_id=leases[1],outcome="failed",evidence="The list stays empty",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=1)); claude = next(p for p in ask(url,"overview")["providers"] if p["name"]=="claude"); ask(url,"providers/claude/switch",revision=claude["revision"],enabled=False); fresh()
    expect(comes(lambda:"Waiting" in said("Builder"),True) is True and all(w in said("Builder") for w in ("claude: switched off","You can change this","Start “Add the filter list” when it may")),"a waiting agent: "+said("Builder"))
    # Finding: by state, by topic, and by the words of an agent, a feature or a task.
    page.get_by_label("State",exact=True).select_option("off"); expect(names()==["Ledger"],f"by state: {names()}"); page.get_by_label("State",exact=True).select_option(""); page.get_by_label("Topic",exact=True).select_option("recipes"); expect(names()==["Builder"] and page.locator(".topic").count()==1,f"by topic: {names()}"); page.get_by_label("Topic",exact=True).select_option("")
    find = page.get_by_label("Agent, feature or task"); find.fill("filter LIST"); expect(names()==["Builder"],f"by task: {names()}"); page.evaluate("checkStatus()"); page.wait_for_timeout(300); expect(find.input_value()=="filter LIST" and names()==["Builder"] and page.evaluate("document.activeElement===sieve.text"),"a check wipes the search"); find.fill("nobody"); expect("No agent fits" in page.locator(".topics").inner_text(),"nothing found is not said"); find.fill("")
    # The rest opens beside the list: runs, what they ran on, limits and messages.
    card("Builder").click(position=dict(x=200,y=60)); expect(all(w in talk() for w in ("Topic","Recipes","Limit","Runs, 1","Open jobs","Talks with")),"the agent beside the list: "+talk()); page.get_by_text("Runs, 1").click(); expect(all(w in talk() for w in ("The list stays empty","ran on claude","commit bbbb")),"a run: "+talk())
    fresh(); page.wait_for_timeout(300); expect("The list stays empty" in talk(),"a check closes the runs"); expect(page.locator(".agent-card.here").count()==1,"the chosen agent is not marked")
    # The keyboard stays on the runs when a check brings news. A part that cannot be read is said, and a long name does not widen the page.
    page.locator(".talk summary",has_text="Runs").focus(); ask(url,"tasks",id="new",title="One more",agent="builder"); fresh(); expect(comes(lambda:"One more" in talk(),True) is True and page.evaluate("document.activeElement.textContent").startswith("Runs"),"a check takes the keyboard off the runs")
    page.route("**/v1/features",lambda r:r.abort()); fresh(); expect(comes(lambda:page.get_by_text("The features could not be read",exact=False).is_visible(),True) is True,"unread features are not said"); page.unroute("**/v1/features"); fresh(); expect(comes(lambda:page.get_by_text("The features could not be read",exact=False).is_visible(),False) is False,"it stays said")
    give(url,"ledger",name="L"*80,duty="d"*300); fresh(); card("L"*80).wait_for()
    page.get_by_text("Map of messages").click(); expect(page.locator(".who").count()==5 and not page.locator(".topics").is_visible() and "Builder" in talk(),"the map forgets the choice"); page.get_by_text("By topic").click(); expect(not page.locator(".map").is_visible() and names()!=[],"no way back to the list")
    for width,theme in looks(page,(320,390,768,840,1024,1150,1440)):
        page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"topics-{width}-{theme}")
        small = page.evaluate("[...document.querySelectorAll('.crew button,.views button,.agent-find .field')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"); expect(not small,f"{width}: too small {small}")
        beside = page.evaluate("document.querySelector('.talk').getBoundingClientRect().left>document.querySelector('.topics').getBoundingClientRect().right"); expect(beside==(width>=1150),f"{width}: the agent stands {'beside' if beside else 'below'}")
    # On a phone the agent is below the list. Choosing goes there and Back returns to its card.
    page.set_viewport_size(dict(width=390,height=844)); page.locator(".topics").get_by_role("button",name="Scout",exact=True).focus(); page.keyboard.press("Enter"); expect(page.evaluate("document.activeElement.textContent")=="Scout" and page.evaluate("document.activeElement.tagName")=="H3","choosing does not go to the agent"); page.get_by_text("Back to the list").click(); expect(page.evaluate("document.activeElement.key")=="scout","no way back to the card")
    # What cannot be read is said, and nothing stays after signing out.
    page.route("**/v1/**",lambda r:r.abort()); fresh(); expect(comes(lambda:page.locator(".agent-card").count(),0)==0,"offline an old list stays"); page.unroute("**/v1/**"); fresh(); card("Scout").wait_for()
    page.click("#disconnect"); expect(page.evaluate("!topicBox.children.length&&!talkBox.children.length&&sieve.text.value===''&&!crew.topics.length"),"something stays after signing out")
    guest = ask(url,"identities",name="guest",scopes=["read"])["token"]; sign_in(page,url,guest,to="Agents"); card("Builder").wait_for(); expect("The owner can change this" in said("Builder") and not page.get_by_text("Add or change an agent").count(),"another sign-in: "+said("Builder"))
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Agents: every topic, what each one does, what stops it and who can change that, 7 widths in 2 themes")
