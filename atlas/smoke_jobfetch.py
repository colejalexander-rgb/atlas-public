"""JOB-07 in Chromium: switch off, not ready, fetch with a press, and a source that fails. Every job board is pretend and everything is made up."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request
from contextlib import contextmanager
from browser_case import TOKEN, browser, looks, picture, section, sideways, sign_in
import test_job_search as kept
from test_job_fetch import lists

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fetch button')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
CUT = "[...document.querySelectorAll('#fetch *')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline'&&getComputedStyle(n).display!=='list-item').map(n=>n.tagName)"
# The server's job boards are those of the tests. Nothing leaves this computer.
START = """import sys,httpx,uvicorn,app,job_sources as s,test_job_fetch as t
sites = t.Sites(); sites.broken = dict(lever=(500,b'',{})); s.TRANSPORT = httpx.MockTransport(sites); s.GAP = s.SLOW_GAP = 0.05
uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[1]),log_level='critical')"""

@contextmanager
def atlas(on):
    env = {k:v for k,v in os.environ.items() if k!="ATLAS_JOB_FETCH"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
        p = subprocess.Popen([sys.executable,"-B","-c",START,str(port)],env={**env,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":TOKEN,**({"ATLAS_JOB_FETCH":"on"} if on else {})},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(150):
                try: urllib.request.urlopen(url+"/v1/health").close(); break
                except OSError: time.sleep(.1)
            else: raise RuntimeError("Server did not start")
            yield url
        finally: p.terminate(); p.wait(timeout=10)

def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)

with browser() as b:
    errors = []
    def opened(url):
        page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
        sign_in(page,url); section(page,"Apps"); return page
    def every(page,name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"FETCH-8 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"FETCH-8 {name} {width}: too small"); expect(not page.evaluate(CUT),f"FETCH-8 {name} {width}: cut off {page.evaluate(CUT)}"); picture(page,f"fetch-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
    with atlas(False) as url:
        page = opened(url); card = page.locator("#fetch")
        card.get_by_text("The owner can switch this on, and HOST.md says how.").wait_for(); expect(not card.get_by_role("button").is_visible(),"FETCH-1 a button while off"); every(page,"off"); page.close()
    with atlas(True) as url:
        page = opened(url); card = page.locator("#fetch"); said = lambda t:card.get_by_text(t,exact=False).first.wait_for()
        said("Not ready. The Job Search settings are missing."); expect(not card.get_by_role("button").is_visible(),"FETCH-1 a button before anything is set")
        call(url,"job-search/settings",request_id="s",revision=0,settings=json.dumps(kept.own()))
        searches = lists(); searches["companies"].append(dict(name="Elsewhere",ats="icims",url="https://jobs.example.invalid"))
        call(url,"job-search/searches",request_id="t",revision=0,searches=json.dumps(searches))
        section(page,"Status"); section(page,"Apps"); said("Not fetched yet."); said("Reads 6 employers and 4 remote boards. Not read by Atlas yet: 1 employer on icims.")
        press = card.get_by_role("button",name="Fetch now"); press.focus(); page.keyboard.press("Enter")
        said("Last fetched "); said("9 new postings. 1 source failed and changed nothing:"); said("Demo Nursery (lever): refused with status 500")
        hunt = page.locator("#hunt"); hunt.get_by_text("9 postings").wait_for()
        expect("Atlas fetched these postings itself." in hunt.inner_text() and "Not rated" in hunt.inner_text(),"FETCH-8 the list after a fetch: "+hunt.inner_text()[:300])
        said("Fetch now can be used again at"); expect(press.get_attribute("aria-disabled")=="true","FETCH-7 the button just after a fetch"); every(page,"after")
        hunt.locator(".post").first.click(); hunt.get_by_text("Atlas fetched this posting, and only your rules have judged it.",exact=False).wait_for()
        expect(not card.is_visible(),"the card stays out of the way of an opened posting"); page.close()
        # A copy's date and a problem, both pretended: the list says Atlas also fetches only when it can.
        for problem,words in ((None,"Atlas also fetches new postings itself."),("The Job Search settings are missing","It does not update by itself.")):
            page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
            def changed(route,more):
                answer = route.fetch(); route.fulfill(response=answer,json={**answer.json(),**more})
            page.route("**/v1/job-search/find",lambda r:changed(r,dict(as_of="2026-12-29T09:00:00+00:00")))
            page.route("**/v1/job-search/fetch",(lambda said:lambda r:changed(r,dict(problem=said)))(problem))
            sign_in(page,url); section(page,"Apps"); page.locator("#hunt").get_by_text(words).wait_for()
            expect(("Atlas also fetches" in page.locator("#hunt").inner_text())==(problem is None),f"FETCH-8 what the list says with problem {problem}"); page.close()
    expect(not errors,"script errors: "+"; ".join(errors))

print("\n".join(problems) or "JOB-07 in the browser: all checks passed"); sys.exit(bool(problems))
