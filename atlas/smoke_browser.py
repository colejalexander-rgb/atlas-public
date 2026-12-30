"""Optional Chromium browser smoke test; requires playwright and local Chromium."""
import json, re, os, shutil, sys, subprocess, tempfile, time, socket
from playwright.sync_api import sync_playwright
from browser_case import tab
HOST="atlas.example.ts.net"
def private_view(pw):
    """The phone's private page, with the Tailscale name and headers simulated."""
    import json, urllib.request
    with tempfile.TemporaryDirectory() as d:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        token="private-owner-"*3
        env={**os.environ,"ATLAS_DB":d+"/p.db","ATLAS_OWNER_TOKEN":token,"ATLAS_TS_HOST":HOST}
        p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    socket.create_connection(("127.0.0.1",port)).close()
                    break
                except OSError: time.sleep(.1)
            body=json.dumps(dict(name="phone",request_id="i",scopes=["read","task"])).encode()
            issue=urllib.request.Request(f"http://127.0.0.1:{port}/v1/identities",data=body,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            phone=json.load(urllib.request.urlopen(issue))["token"]
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),
                args=["--no-sandbox",f"--host-resolver-rules=MAP {HOST} 127.0.0.1"])
            page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,extra_http_headers={"X-Forwarded-Proto":"https"})
            page.goto(f"http://{HOST}:{port}/")
            for gone in ("nav","#demo-row","#view"): assert not page.locator(gone).is_visible(), gone+" is visible in private mode"
            page.locator("#token").fill(phone[:-1])
            page.locator("#show-token").click()
            assert page.locator("#token").get_attribute("type")=="text", "Show sign-in does not show it"
            page.locator("#connect").click()
            page.get_by_text("You entered 42 characters. ").wait_for()
            page.locator("#token").fill(phone[:20]+" "+phone[20:])
            page.locator("#connect").click()
            page.get_by_text("You entered 44 characters, with a space inside.").wait_for()
            for name,want in (("spellcheck","false"),("autocapitalize","none"),("autocorrect","off")): assert page.locator("#token").get_attribute(name)==want, name
            assert page.locator("#token").get_attribute("type")=="password" and page.locator("#token").input_value()=="", "A refused sign-in stays readable"
            # Copied on a phone, with a space in front and a line end after.
            page.locator("#token").fill("  "+phone+" \t")
            page.locator("#connect").click()
            page.locator("#tabs").get_by_text("Work",exact=True).click()
            page.get_by_text("Create sample task").wait_for()
            for text in ("Turn the light on","Restart the desktop","Practice: pretend to be the sensors","View recent events (owner)","List identities"): assert page.get_by_text(text,exact=True).count()==0, text
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Private page scrolls sideways"
            browser.close()
        finally:
            p.terminate()
            p.wait(timeout=10)

with tempfile.TemporaryDirectory() as d:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    token="test-browser-owner-secret-"*2
    env={**os.environ,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":token}
    p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        import urllib.request
        url=f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(url+"/v1/health").close()
                break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("Server did not start")
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
            # The system's setting picks the theme until the button is pressed. The choice then survives a reload.
            for system,other in (("light","dark"),("dark","light")):
                themed=browser.new_page(color_scheme=system); themed.goto(url)
                shown=lambda: "light" if themed.locator("body.light").count() else "dark"
                assert shown()==system, "The system theme is ignored"
                themed.locator("#theme").click(); assert shown()==other
                themed.reload(); assert shown()==other, "The chosen theme is forgotten"
                themed.close()
            # The old page saved a theme nobody chose, and a browser may refuse storage. Neither may break the button.
            for before in ("localStorage.relayTheme='dark'","Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})"):
                themed=browser.new_page(color_scheme="light"); themed.add_init_script(before); themed.goto(url)
                assert themed.locator("body.light").count()==1, "The system theme is ignored"
                themed.locator("#theme").click(); assert themed.locator("body.light").count()==0, "The theme button does nothing"
                themed.close()
            # A choice saved while this page was called Relay still counts, until another is made.
            themed=browser.new_page(color_scheme="light"); themed.goto(url); themed.evaluate("()=>{localStorage.relayThemeChoice='dark';localStorage.relayMenu='hidden'}"); themed.reload()
            assert themed.locator("body.light").count()==0 and themed.locator("body.nomenu").count()==1, "An older choice is forgotten"
            themed.locator("#theme").click(); themed.reload(); assert themed.locator("body.light").count()==1, "The older choice wins over the new one"
            themed.close()
            page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,color_scheme="dark")
            problems=[]
            page.on("console",lambda m:problems.append(m.text) if "Content Security Policy" in m.text else None)
            page.goto(url)
            # The practice pages use delegated buttons, so try navigation, the theme and one step.
            page.get_by_role("button",name="Task",exact=True).click()
            page.locator("[data-do=advance]").click()
            page.get_by_text("Duplicate found").first.wait_for()
            page.get_by_text("Reset demo").click()
            page.get_by_role("heading",name="Your workspace").wait_for()
            page.locator("#theme").click()
            assert page.locator("body.light").count()==1
            page.locator("#token").fill(token)
            page.locator("#connect").click()
            page.get_by_text("Authenticated simulation").wait_for()
            def go(name): tab(page,name).click()
            # Status comes first, and says unknown until something reports.
            page.locator("#status").get_by_text("No host has reported yet.").wait_for()
            assert not page.locator("#token").is_visible() and not page.locator("#show-token").is_visible()
            page.get_by_text("Send sample readings").click()
            # A healthy computer is no all-clear while the desktop has no reading.
            page.locator("#hosts").get_by_text("sample-computer",exact=False).wait_for()
            page.locator("#status").get_by_text("No current desktop reading for Windows, network",exact=False).wait_for()
            assert page.get_by_text("All reporting and healthy").count()==0
            go("Home")
            page.get_by_text("Practice: pretend to be the sensors").click()
            page.get_by_text("Windows is running",exact=True).click()
            page.locator("#status").get_by_text("No current desktop reading for network",exact=False).wait_for()
            page.get_by_text("Network is up",exact=True).click()
            page.get_by_text("All reporting and healthy").wait_for()
            # A confirmed desktop problem replaces the all-clear, and clears with the next good reading.
            for bad,seen,good in (("Network is down","Alert: Desktop network is down","Network is up"),("Windows is frozen","Alert: Desktop Windows is frozen","Windows is running")):
                page.get_by_text(bad,exact=True).click()
                page.locator("#status").get_by_text(seen,exact=True).wait_for()
                page.locator("#status").get_by_text("Needs attention",exact=True).wait_for()
                page.get_by_text(good,exact=True).click()
                page.get_by_text("All reporting and healthy").wait_for()
            go("Status")
            for size in ({"width":390,"height":844},{"width":1440,"height":900}):
                page.set_viewport_size(size)
                page.evaluate("scrollTo(0,0)")
                cards=page.locator("#hosts .host")
                assert cards.count() >= 2
                box=cards.first.bounding_box()
                assert box["y"]+100<size["height"], f"Host status is below the first screen at {size}"
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Status scrolls sideways"
            page.set_viewport_size({"width":390,"height":844})
            # Losing the server must clear the all-clear.
            page.route("**/v1/overview",lambda r:r.abort())
            page.evaluate("checkStatus()")
            page.locator("#status").get_by_text("nothing here is current",exact=False).wait_for()
            assert page.locator("#hosts .host").count()==0
            page.unroute("**/v1/overview")
            page.evaluate("checkStatus()")
            page.get_by_text("All reporting and healthy").wait_for()
            page.get_by_text("Stop all work").click()
            page.get_by_role("heading",name="All work is stopped").wait_for()
            page.get_by_text("Shown here only",exact=False).wait_for()
            page.get_by_text("Plan 8 hours off for sample-computer").click()
            page.get_by_text("Its silence is not reported",exact=False).wait_for()
            page.get_by_text("End planned shutdown of sample-computer").click()
            page.get_by_text("Plan 8 hours off for sample-computer").wait_for()
            go("Work")
            page.get_by_text("Task buttons are hidden while all work is stopped.").wait_for()
            assert page.get_by_text("Create sample task").count()==0, "A task button is offered while work is stopped"
            page.get_by_text("Resume work").click()
            page.get_by_text("Stop all work").wait_for()
            go("Apps")
            page.get_by_role("heading",name="Job Search",exact=True).wait_for()
            def every_app(page,*apps):
                for name,seen in apps:
                    page.locator("#apps").get_by_text(name,exact=True).click()
                    page.locator("#ws-content").get_by_text(seen).first.wait_for()
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name+" scrolls sideways"
            every_app(page,("GigCheck","Check an offer"),("Finance","No finance records are in Atlas yet."),("Burble","No drop zones are in Atlas yet."),("Job Search","Atlas holds no Job Search records yet."))
            assert not page.get_by_text("Check sample workflows").is_visible(), "Made-up sums are offered under the owner's records"
            # The owner's apps hold their own records, so the made-up ones and the button that checks them are used with another sign-in.
            ask=urllib.request.Request(url+"/v1/identities",data=json.dumps({"request_id":"sample-reader","name":"sample-reader","scopes":["read"]}).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with urllib.request.urlopen(ask) as answer: reader=json.load(answer)["token"]
            other=browser.new_page(viewport={"width":390,"height":844}); other.goto(url); other.locator("#token").fill(reader); other.locator("#connect").click(); other.get_by_text("Authenticated simulation").wait_for()
            tab(other,"Apps").click(); other.get_by_role("heading",name="Job Search",exact=True).wait_for()
            other.get_by_text("Check sample workflows").click()
            other.get_by_text("$92.71 spendable after reserve").wait_for(timeout=5000)
            other.get_by_text("Job Search · passed").wait_for(timeout=5000)
            every_app(other,("GigCheck","Finished shifts"),("Finance","Calculated balance"),("Job Search","Records Systems Analyst I"))
            other.close()
            sent=[]
            go("Work")
            def drop_first(route):
                sent.append(route.request.post_data)
                if len(sent)==1:
                    route.fetch()
                    route.abort()
                else:
                    route.continue_()
            page.route("**/v1/tasks",drop_first)
            page.get_by_text("Create sample task").click()
            page.locator("#ws-message").get_by_text("Atlas did not answer",exact=False).wait_for(timeout=4000)
            page.get_by_text("Create sample task").click()
            page.get_by_text("Record sample failure").first.wait_for(timeout=4000)
            assert len(sent)==2 and sent[0]==sent[1], "Retry changed the request"
            assert page.get_by_text("Record sample failure").count()==1
            page.get_by_text("Record sample failure").click()
            page.get_by_text("1 simulated attempt ·",exact=False).wait_for()   # Until the page redraws, both buttons still mean the first attempt.
            page.locator("#ws-content").get_by_text("Record sample pass").click()
            page.get_by_text("Accept reviewed result").click()
            page.get_by_text("1 accepted task · 2 simulated attempts").wait_for()
            page.get_by_text("Switch on claude").click()
            page.get_by_text("claude · on").wait_for()
            page.get_by_text("Switch off claude").click()
            page.get_by_text("claude · off").wait_for()
            # A real scripted worker: fails, retries, and its change is reviewed on the page.
            import json, sample_work
            if shutil.which("git"):
                def post(path,**body):
                    q=urllib.request.Request(url+"/v1/"+path,data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
                    return json.load(urllib.request.urlopen(q))
                robot=post("identities",request_id="robot",name="robot",scopes=["worker"])["token"]
                post("tasks",request_id="iso",id="isolated",title="One follow-up")
                repo=sample_work.make(d+"/repo")
                for rev in (1,3):
                    subprocess.run([sys.executable,"isolated.py","isolated",str(rev),"--base",url,"--repo",str(repo),"--protect","test_followup.py",
                        "--work",json.dumps([sys.executable,os.path.abspath("sample_work.py")]),"--test",json.dumps([sys.executable,"test_followup.py"])],
                        env={**os.environ,"ATLAS_WORKER_TOKEN":robot},check=True,stdout=subprocess.DEVNULL)
                page.locator("#connect").click()
                page.get_by_text("Show attempt 1: failed").click()
                page.get_by_text("AssertionError",exact=False).first.wait_for()
                page.get_by_text("Show attempt 2: passed").click()
                page.get_by_text("if request not in saved",exact=False).first.wait_for()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "A diff scrolls the page sideways"
                page.get_by_text("Accept reviewed result").click()
                page.get_by_text("2 accepted tasks · 4 simulated attempts").wait_for()
                wide_text="2 accepted tasks · 4 simulated attempts"
            else: wide_text="1 accepted task · 2 simulated attempts"
            go("Usage")
            page.get_by_text("Add a reading").click()
            page.get_by_label("Provider").select_option("claude")
            page.get_by_label("Subscription cost, $").fill("20")
            page.get_by_label("Paid from").fill("2026-01-01")
            page.get_by_label("Paid until").fill("2099-01-01")
            page.get_by_text("Save reading").click()
            card=page.locator(".host",has=page.get_by_role("heading",name="claude",exact=True))
            card.get_by_text("$20.00 for").wait_for()
            assert "Allowance left\nunknown" in card.inner_text(), card.inner_text()
            # One accepted feature was passed by the sample "claude" attempt.
            assert "Cost per accepted feature\n$20.00" in card.inner_text(), card.inner_text()
            go("Work")
            page.get_by_text("Create task that waits for the last one").click()
            page.get_by_text("0 of 5 attempts used",exact=False).wait_for()
            page.get_by_text("Cancel task").click()
            page.locator("#ws-content .item",has_text="Follow-on work").get_by_text("cancelled",exact=True).wait_for()
            # "The last one" is the task made last, whatever its random ID sorts as.
            for _ in range(3):
                known=page.evaluate("overview.tasks.length")
                page.get_by_text("Create sample task").click()
                page.wait_for_function("n=>overview.tasks.length===n+1",arg=known)
            newest=page.evaluate("overview.tasks.at(-1).id")
            page.get_by_text("Create task that waits for the last one").click()
            page.get_by_text("Waiting for "+newest,exact=False).wait_for()
            # A limited sign-in is made on the page, shown once and works.
            go("Records")
            page.get_by_text("Add a limited sign-in").click()
            page.get_by_label("Name",exact=True).fill("sample-tablet")
            page.get_by_text("read: see status and records").click()
            page.get_by_text("Create sign-in").click()
            page.get_by_text("Credential for sample-tablet",exact=False).wait_for()
            made=page.locator("#ws-content pre",has_text=re.compile(r"^\S{20,}$")).inner_text()
            tablet=browser.new_page(viewport={"width":390,"height":844})
            tablet.goto(url)
            tablet.locator("#token").fill(made)
            tablet.locator("#connect").click()
            tablet.get_by_text("Authenticated simulation").wait_for()
            assert tablet.get_by_text("Stop all work").count()==0, "A limited sign-in is offered an owner control"
            tablet.close()
            page.get_by_text("Hide it").click()
            assert page.get_by_text(made).count()==0, "The credential is still on the page"
            wide=browser.new_page(viewport={"width":1440,"height":900})
            wide.goto(url)
            wide.locator("#token").fill(token)
            wide.locator("#connect").click()
            wide.locator("#tabs").get_by_text("Work",exact=True).click()
            wide.get_by_text(wide_text).wait_for(timeout=5000)
            wide.locator("#tabs").get_by_text("Usage",exact=True).click()
            wide.get_by_text("Input unknown",exact=False).first.wait_for()
            wide.close()
            go("Home")
            assert page.get_by_text("Start the desktop",exact=True).count()==0, "A blocked action is offered"
            page.locator("#ws-content .item",has_text="Start").get_by_text("The desktop already answers.").wait_for()
            page.get_by_text("Windows is off",exact=True).click()
            page.get_by_text("Start the desktop",exact=True).click()
            page.get_by_text("Desktop: starting").wait_for(); page.get_by_text("Stop waiting for start").wait_for()
            assert page.get_by_text("Restart the desktop",exact=True).count()==0, "A second action is offered while one runs"
            page.locator("#disconnect").click()
            assert page.locator("#ws-content").inner_text()==""
            assert not problems, problems
            # An injected script must not run.
            assert page.evaluate("""()=>{const s=document.createElement('script');s.textContent='window.injected=1';document.body.append(s);return window.injected}""") is None
            browser.close()
            private_view(pw)
        print("Browser acceptance passed at 390px viewport")
    finally:
        p.terminate()
        p.wait(timeout=10)
