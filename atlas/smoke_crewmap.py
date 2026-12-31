"""MAP-6 to MAP-9 and CREW-7 to CREW-9 in Chromium: the agent map on a real loop's messages, when crowded, late, offline and read-only."""
import os, sys, tempfile, time
from acceptance import OWNER
from browser_case import browser, comes, looks, picture, section, sideways, sign_in
import agents, loop

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def who(page,name): return page.locator(".who",has=page.get_by_text(name,exact=True))
def count(page,one,other): return page.locator(f".count[aria-label^='{one} and {other}'],.count[aria-label^='{other} and {one}']")
def talk(page): return page.locator(".talk").inner_text()
def drawn(page):
    """Wait until the page has slid beside the menu after a change of width, and the map stands at its new width."""
    page.evaluate("Promise.allSettled(document.querySelector('main').getAnimations().map(a=>a.finished))"); comes(lambda:page.evaluate("crew.wide===crewMap.clientWidth"),True); page.wait_for_timeout(60)
def ready(page): page.locator(".who").first.wait_for()
# Do any two names or numbers cover each other, or leave the map?
OVERLAP = """()=>{const m=document.querySelector('.map').getBoundingClientRect(),all=[...document.querySelectorAll('.who,.count span')].map(n=>[n.textContent,n.getBoundingClientRect()]),bad=[]
 all.forEach(([t,a],i)=>{if(a.left<m.left||a.right>m.right||a.top<m.top||a.bottom>m.bottom)bad.push(t+' leaves the map');all.slice(i+1).forEach(([u,b])=>{if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)bad.push(t+' covers '+u)})});return bad}"""

# Does a line pass behind a name that it does not belong to? Touching its corner is allowed.
HIDDEN = """()=>{const bad=[],{nodes,links}=crew.data,{at,ends,chip}=spots(nodes,crew.wide);for(const l of links){const [a,b]=l.between.map(id=>ends[id]);for(const n of nodes)if(!l.between.includes(n.id))for(let t=0;t<=1;t+=.01){const x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,[p,q]=at[n.id];if(Math.abs(x-p)<chip/2-12&&Math.abs(y-q)<30){bad.push(l.between.join()+' behind '+n.id);break}}}return bad}"""

def work(g):
    """Three agents and a loop that has done two jobs, then an experiment that is on hold and an agent that is off."""
    g.s.ok("providers/codex/switch",dict(revision=1,enabled=True))
    for id,part,provider,duty in (("builder","staff","claude","Writes the change a job asks for."),("fixer","staff","codex","Corrects what the checker sends back."),("checker","staff","codex","Reads every result before the owner does."),("contest","experiment","claude","Tries the same job in two ways."),("idle","staff","claude","Keeps notes.")):
        g.s.ok("crew",dict(id=id,name=id.title(),duty=duty,part=part,provider=provider,fallback="codex" if id=="builder" else None))
        if id!="idle": g.s.ok(f"crew/{id}/switch",dict(revision=1,enabled=True))
    for id,agent in (("one","builder"),("two","fixer")): g.s.ok("tasks",dict(id=id,title="Stop duplicate reminders",agent=agent,needs_review=True,retry_wait=1))
    look = g.s.ok("identities",dict(name="loop",scopes=["read"]))["token"]; end = time.time()+60
    loop.Loop(loop.Atlas(g.s.base,look),str(g.repo),g.worker,g.reviewer,["ok","corrected"],"checker",say=lambda t:None).run(until=lambda:time.time()>end or all(t["review"]=="approved" for t in g.s.ok("overview")["tasks"]),idle=.3)
    return look

with tempfile.TemporaryDirectory() as d, browser() as b:
    g = agents.Stage(d)
    try:
        url = g.s.base; errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url,OWNER)
        section(page,"Agents"); page.get_by_text("No agent is set up yet.",exact=False).wait_for(); page.get_by_text("Map of messages").click()
        # CREW-7: the owner adds one here. It is off, chosen and has the keyboard. A refusal keeps what was typed.
        def save(): page.get_by_text("Save agent").focus(); page.keyboard.press("Enter")
        def revision(): return page.evaluate("crew.data.nodes.find(n=>n.id==='fixer').agent.revision")   # what a press of the switch would send
        page.get_by_text("Add or change an agent").click(); save(); page.locator(".settings").get_by_text("Give the agent a name",exact=False).wait_for(); page.get_by_label("Agent name").fill("Note keeper"); page.get_by_label("What it does").fill("Keeps notes."); page.get_by_label("AI provider").select_option("codex"); page.get_by_label("Second choice, when").select_option("codex")
        page.evaluate("checkStatus()"); page.wait_for_timeout(300); save(); page.locator(".settings").get_by_text("The fallback must be another provider").wait_for(); expect(page.get_by_label("Agent name").input_value()=="Note keeper" and page.get_by_label("What it does").input_value()=="Keeps notes.","a check or a refusal wipes what was typed")
        page.get_by_label("Second choice, when").select_option("claude"); page.get_by_label("Share of the week").fill("150"); save(); page.locator(".settings").get_by_text("a number from 0 to 100",exact=False).wait_for(); page.get_by_label("Share of the week").press_sequentially("1-2"); page.get_by_label("What it does").press("Enter"); save(); page.wait_for_timeout(200); expect(who(page,"Note keeper").count()==0,"a share that is not a number is accepted")
        page.get_by_label("Agent name").fill("ghp_"+"a"*36); page.get_by_label("Share of the week").fill("1"); save(); page.locator(".settings").get_by_text("Not accepted. name",exact=False).wait_for(); page.get_by_label("Agent name").fill("Note  keeper"); page.get_by_label("Share of the week").fill("12.5"); save(); who(page,"Note keeper").wait_for(); page.wait_for_timeout(200)
        expect("off" in who(page,"Note keeper").inner_text() and all(w in talk(page) for w in ("Note keeper is switched off","12.5%","codex","Switch on Note keeper")) and page.evaluate("document.activeElement.key")=="note-keeper","a new agent: "+talk(page))
        look = work(g); page.evaluate("loadAgents()"); ready(page); m = g.s.ok("crew/map")
        # MAP-6: everybody is there, with a line and a number for each pair.
        names = page.locator(".who b").all_inner_texts(); expect(sorted(names)==sorted(n["name"] for n in m["nodes"]),f"who is on the map: {names}")
        expect(page.locator(".line").count()==len(m["links"])==page.locator(".count").count()>=5,"a line or its number is missing")
        expect(sorted(int(t) for t in page.locator(".count").all_inner_texts())==sorted(l["messages"] for l in m["links"]),"a number differs from the record")
        expect("ready · claude" in who(page,"Builder").inner_text() and "off" in who(page,"Idle").inner_text() and "waiting" in who(page,"Contest").inner_text(),"a name hides whether it may work: "+who(page,"Contest").inner_text())
        expect("Only the pretend AI has run so far" in page.locator("#ws-content").inner_text(),"it does not say that this is simulated")
        expect(not page.evaluate(HIDDEN),f"a line runs behind a third name: {page.evaluate(HIDDEN)}")
        # MAP-7: an agent, by keyboard.
        who(page,"Builder").focus(); page.keyboard.press("Enter"); t = talk(page)
        expect(all(w in t for w in ("Writes the change","ready · claude","First choice","claude × 2","main staff","Talks with","Checker · 3 messages")),"what an agent shows: "+t)
        expect(page.evaluate("document.activeElement.key")=="builder" and who(page,"Builder").get_attribute("aria-pressed")=="true","choosing an agent on a wide screen moves the keyboard")
        page.get_by_text("Switch off Builder").click(); page.get_by_text("Switch on Builder").wait_for(); expect("off" in who(page,"Builder").inner_text() and "Builder is switched off" in talk(page),"the switch does not show"); 
        page.get_by_text("Switch on Builder").focus(); page.keyboard.press("Enter"); page.get_by_text("Switch off Builder").wait_for(); page.wait_for_timeout(300); expect(page.evaluate("document.activeElement.textContent")=="Switch off Builder","a press of the switch loses the keyboard: "+page.evaluate("document.activeElement.textContent.slice(0,40)"))
        g.s.ok("crew/idle/switch",dict(revision=1,enabled=True)); page.evaluate("loadAgents()"); page.wait_for_timeout(300); expect("ready" in who(page,"Idle").inner_text() and page.evaluate("document.activeElement.textContent")=="Switch off Builder","news from a check takes the keyboard off the switch"); g.s.ok("crew/idle/switch",dict(revision=2,enabled=False)); page.evaluate("loadAgents()")
        who(page,"Contest").click(); expect("spare only" in talk(page) and "Nobody in this period." in talk(page),"an experiment: "+talk(page)); who(page,"Cole").click(); expect("You accept finished work" in talk(page) and "Switch" not in talk(page),"Cole: "+talk(page))
        # MAP-8: a pair, by its number, from the list and along its line.
        count(page,"Builder","Checker").click(); page.get_by_text("3 messages · last 7 days",exact=False).wait_for(); rows = page.locator(".talk .item"); kinds = [rows.nth(i).locator("b").inner_text() for i in range(rows.count())]
        expect(kinds==["Result","Asked for changes","Result"],f"newest first: {kinds}"); expect("Checker → Builder" in rows.nth(1).inner_text() and "one · try 1" in rows.nth(1).inner_text(),"who, to whom and which job: "+rows.nth(1).inner_text())
        picture(page,"agents-talk")
        page.locator(".talk").get_by_text("About Checker").click(); page.locator(".talk").get_by_text("Cole · ",exact=False).click(); page.locator(".talk").get_by_text("Approved").first.wait_for(); expect("Checker and Cole" in talk(page) or "Cole and Checker" in talk(page),"a pair from the list")
        spot = page.evaluate("""()=>{for(const l of document.querySelectorAll('.line')){const b=l.getBoundingClientRect();for(let t=.1;t<.9;t+=.05){const w=l.offsetWidth*t,a=l.style.transform.match(/\\((.*)rad/)[1],m=document.querySelector('.map').getBoundingClientRect(),x=m.left+1+parseFloat(l.style.left)+Math.cos(a)*w,y=m.top+1+parseFloat(l.style.top)+10+Math.sin(a)*w;if(document.elementFromPoint(x,y)===l&&!l.classList.contains('on'))return [x,y]}}}""")
        before = page.locator(".talk h3").first.inner_text(); expect(spot,"no line can be pressed") ; page.mouse.click(*spot); expect(page.locator(".talk h3").first.inner_text()!=before and " and " in page.locator(".talk h3").first.inner_text(),"a press on a line does nothing")
        # MAP-9: a check with nothing new leaves everything alone. New messages come in, with the keyboard where it was.
        count(page,"Builder","Atlas").click(); page.locator(".talk .item").first.wait_for(); page.evaluate("document.querySelector('.talk .item').kept=1;loadAgents()"); page.wait_for_timeout(300); expect(page.evaluate("document.querySelector('.talk .item').kept")==1,"a check redraws what did not change")
        t = next(t for t in g.s.ok("overview")["tasks"] if t["id"]=="one"); g.s.ok("tasks/one/accept",dict(revision=t["revision"])); count(page,"Builder","Checker").click(); page.locator(".talk").get_by_text("About Builder").focus(); page.evaluate("loadAgents()"); count(page,"Builder","Cole").wait_for()
        expect(page.evaluate("document.activeElement.textContent")=="About Builder" and "3 messages" in talk(page),"new messages move the keyboard or the choice")
        # Another period, or coming back to the section, never shows the old numbers while Atlas is slow.
        who(page,"Builder").click(); held = []; page.route("**/crew/map*",lambda r:held.append(r)); page.get_by_label("Period").select_option("Last 30 days"); page.wait_for_timeout(150)
        expect(page.locator(".count,.line").count()==0 and page.locator(".who").count()==8 and "Loading" in talk(page) and "Loading" in page.locator("#ws-content").inner_text(),"old numbers stand under a new period"); held.pop().continue_(); page.locator(".count").first.wait_for()
        section(page,"Work"); section(page,"Agents"); page.wait_for_timeout(150); expect(page.locator(".who,.talk").count()==0,"coming back shows an old map"); held.pop().continue_(); page.locator(".count").first.wait_for(); page.unroute("**/crew/map*"); expect("Builder" in talk(page),"coming back forgets the choice")
        count(page,"Builder","Checker").click()
        page.get_by_label("Period").select_option("Last year"); page.get_by_text("last year",exact=False).last.wait_for(); page.get_by_label("Period").select_option("Last 7 days"); page.get_by_text("3 messages · last 7 days",exact=False).wait_for()
        # CREW-8: another provider is one choice and one press. The messages stay, and the switch does not move.
        who(page,"Builder").click(); page.get_by_text("Change Builder").click(); expect(page.evaluate("document.activeElement.labels[0].firstChild.data")=="AI provider" and page.get_by_label("What it does").input_value()=="Writes the change a job asks for." and page.get_by_label("Second choice, when").input_value()=="codex","the present settings are not filled in")
        page.get_by_label("Second choice, when").select_option(""); page.get_by_label("AI provider").select_option("codex"); save(); page.locator(".who",has_text="ready · codex",has=page.get_by_text("Builder",exact=True)).wait_for(); expect("claude × 2" in talk(page) and "Checker · 3 messages" in talk(page) and "none, it waits" in talk(page),"a move to another provider loses something: "+talk(page))
        page.get_by_text("Change Contest").count() or who(page,"Contest").click(); page.get_by_text("Change Contest").click(); expect(page.get_by_label("Share of the week").is_disabled(),"an experiment is offered a share"); page.get_by_label("Agent name").fill("Race"); save(); who(page,"Race").wait_for(); expect("spare only" in talk(page),"a renamed experiment: "+talk(page))
        # Moving to the second choice swaps the two.
        who(page,"Fixer").click(); page.get_by_text("Change Fixer").click(); page.get_by_label("Second choice, when").select_option("claude"); page.get_by_label("AI provider").select_option("claude"); expect(page.get_by_label("Second choice, when").input_value()=="codex","the second choice does not swap")
        # CREW-9: news about any agent keeps what is typed, and says when the same agent changed. Undo loads the new settings.
        page.get_by_label("What it does").fill("Half typed"); fixer = next(n["agent"] for n in g.s.ok("crew/map")["nodes"] if n["id"]=="fixer"); g.s.ok("crew/idle/switch",dict(revision=3,enabled=True)); page.evaluate("loadAgents()"); page.wait_for_timeout(300)
        expect(page.get_by_label("What it does").input_value()=="Half typed" and "elsewhere" not in page.locator(".settings").inner_text(),"news about another agent wipes the form"); page.locator(".talk").get_by_text("Switch off Fixer").click(); page.get_by_text("Switch on Fixer").wait_for(); expect(page.get_by_label("What it does").input_value()=="Half typed","its own switch wipes the form")
        g.s.ok("crew/fixer/change",dict(revision=fixer["revision"]+1,name="Fixer",duty="From elsewhere",part="staff",provider="codex",fallback=None,share_pct=0)); save(); page.locator(".settings").get_by_text("This agent changed",exact=False).wait_for(); page.evaluate("loadAgents()"); page.get_by_text("Fixer was changed elsewhere",exact=False).wait_for(); expect(page.get_by_label("What it does").input_value()=="Half typed","a refusal loses the text")
        page.get_by_text("Undo my typing",exact=True).click(); expect(page.get_by_label("What it does").input_value()=="From elsewhere" and page.get_by_label("AI provider").input_value()=="codex","undo does not load the new settings"); was = revision(); save(); expect(comes(revision,was+1)==was+1,"the page never shows the saved agent"); page.get_by_text("Switch on Fixer").click(); page.get_by_text("Switch off Fixer").wait_for(); g.s.ok("crew/idle/switch",dict(revision=4,enabled=False))
        count(page,"Builder","Checker").click(); page.locator(".talk .item").first.wait_for()
        for width,theme in looks(page):
            drawn(page); expect(not sideways(page),f"{width} {theme} scrolls sideways"); bad = page.evaluate(OVERLAP); expect(not bad,f"{width} {theme}: {bad[:4]}"); picture(page,f"agents-{width}-{theme}")
        # On a phone the messages are below the map: choosing goes there, and there is a way back.
        page.set_viewport_size(dict(width=390,height=844)); page.wait_for_timeout(100); who(page,"Checker").click(); expect(page.evaluate("document.activeElement.textContent")=="Checker" and page.locator(".talk h3").first.evaluate("n=>n.getBoundingClientRect().top<400"),"a phone does not go to what was chosen")
        page.get_by_text("Back to the map").click(); expect(page.evaluate("document.activeElement.key")=="checker" and who(page,"Checker").evaluate("n=>{const b=n.getBoundingClientRect();return b.top>=0&&b.bottom<innerHeight}"),"no way back to the map")
        # Late answers: the messages of the first pair must never stand under the title of the second.
        held = []; page.set_viewport_size(dict(width=1440,height=900)); page.wait_for_timeout(100); page.route("**/crew/messages*",lambda r:held.append(r)); count(page,"Builder","Checker").click(); page.wait_for_timeout(200); count(page,"Fixer","Checker").click(); page.wait_for_timeout(200)
        held[1].continue_(); page.locator(".talk .item").first.wait_for(); held[0].continue_(); page.wait_for_timeout(300); expect("Fixer" in page.locator(".talk .item").first.inner_text() and "Builder" not in talk(page),"a late answer shows another pair: "+talk(page)[:200]); page.unroute("**/crew/messages*")
        page.route("**/crew/messages*",lambda r:r.abort()); count(page,"Builder","Checker").click(); page.get_by_text("The messages are unavailable.",exact=False).wait_for(); expect(page.locator(".talk .item").count()==0,"old messages stay when they cannot be read"); page.unroute("**/crew/messages*"); page.evaluate("loadAgents()"); page.locator(".talk .item").first.wait_for()
        page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); page.locator("#ws-content p:visible",has_text="Atlas cannot be reached").wait_for(); expect(page.locator(".who,.talk").count()==0,"the map stays while offline"); page.unroute("**/v1/**"); page.evaluate("checkStatus()"); page.locator(".talk .item").first.wait_for(); expect("Builder" in page.locator(".talk h3").first.inner_text(),"the choice is lost after being offline")
        # Made-up answers: 30 agents that all talk, words that look like code, and 250 messages.
        def agent(i): return dict(id=f"a{i}",revision=1,name=f"Agent number {i} with a long name",duty="x",part="staff" if i<20 else "experiment",provider="claude",fallback=None,share_pct=0,enabled=i%3>0,may_start=i%3==1,runs_on="claude",why="x",jobs={})
        nodes = [dict(id="@cole",name="Cole",kind="owner",agent=None),dict(id="@atlas",name="Atlas",kind="atlas",agent=None),*[dict(id=f"a{i}",name=agent(i)["name"],kind="agent",agent=agent(i)) for i in range(30)]]; nodes[2]["name"] = "<img src=x onerror=window.bad=1>"
        links = [dict(between=sorted([f"a{i}",o]),messages=1500 if i==3 else i+1,last_at_epoch=1767000000) for i in range(30) for o in ("@atlas","a5","@cole") if o!=f"a{i}"]
        page.route("**/crew/map*",lambda r:r.fulfill(json=dict(simulated=True,days=7,nodes=nodes,links=links)))
        lines = [dict(id=f"t/{n}/job",at_epoch=1767000000-n,sender="@atlas",receiver="a3",kind="job",task="t",title="t",attempt=n,provider="claude",text="<b onclick=1>"+"long"*80) for n in range(250)]
        def answer(r): skip = int(r.request.url.split("skip=")[1]); r.fulfill(json=dict(simulated=True,days=7,total=250,messages=lines[skip:skip+100],more=250>skip+100))
        page.route("**/crew/messages*",answer); page.evaluate("loadAgents()"); page.get_by_text("Agent number 7 with",exact=False).first.wait_for()
        for width,theme in looks(page):
            drawn(page); bad = page.evaluate(OVERLAP); bad += page.evaluate(HIDDEN); expect(not sideways(page) and not bad,f"30 agents at {width} {theme}: {bad[:4]}"); picture(page,f"agents-many-{width}-{theme}")
        expect("too full for" in page.locator("#ws-content").inner_text(),"numbers are left off without saying so")
        page.locator(".who",has_text="Agent number 3 ").click(); page.locator(".talk").get_by_text("Atlas · 1,500",exact=False).or_(page.locator(".talk").get_by_text("Atlas · 1500",exact=False)).click(); page.get_by_text("Show older messages").wait_for(); expect(page.locator(".talk .item").count()==100,"the first hundred")
        page.get_by_text("Show older messages").click(); page.locator(".talk .item").nth(199).wait_for(); links[9]["messages"] = 1501; page.evaluate("loadAgents()"); page.wait_for_timeout(400); expect(page.locator(".talk .item").count()==200,"a check closes the older messages")
        page.get_by_text("Show older messages").focus(); page.keyboard.press("Enter"); page.locator(".talk .item").nth(249).wait_for(); expect(page.evaluate("document.activeElement.textContent").startswith("About "),"the last older messages send the keyboard back to the top"); expect(page.get_by_text("Show older messages").count()==0,"older messages are offered when there are none")
        expect(page.locator("#ws-content img,.talk b[onclick]").count()==0 and page.evaluate("window.bad") is None,"an agent's words are drawn as code"); expect(not sideways(page),"a long word widens the page")
        # A sign-in that can only read sees everything but the switch, and nothing is left after signing out.
        phone = b.new_page(); phone.on("pageerror",lambda e:errors.append(str(e))); sign_in(phone,url,look); section(phone,"Agents"); phone.get_by_text("Map of messages").click(); ready(phone); who(phone,"Builder").click(); expect(phone.get_by_text("Add or change an agent").count()==0 and "Change " not in talk(phone) and "Switch o" not in talk(phone) and "Talks with" in talk(phone),"a read-only sign-in is offered the switch")
        phone.click("#disconnect"); expect(phone.locator("#ws-content").inner_text()=="" and phone.evaluate("crew.data===null&&crew.talk===null&&!talkBox.children.length"),"something stays after signing out")
        expect(not errors,str(errors))
    finally: g.s.stop()
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The agent map passed at 4 widths, 2 themes, crowded, late, offline and read-only")
