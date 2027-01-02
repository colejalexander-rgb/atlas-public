"""LIVE-01 in Chromium: Status moves by itself, a change made elsewhere shows at once, and the stream ends at sign-out."""
import json, sys, tempfile, time, urllib.request
from datetime import date
from browser_case import CHECK, TOKEN, browser, comes, looks, network, picture, section, server, sign_in, tab

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(color_scheme="dark"); page.on("pageerror",lambda e:errors.append(str(e)))
    asked = []; page.on("request",lambda r:asked.append(r.url.split("/v1/")[-1]) if "/v1/" in r.url else None)
    sign_in(page,url)
    hide = "h=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}"
    box = page.locator("#live"); box.get_by_text("Live",exact=True).wait_for()
    memory = box.locator(".tile",has_text="Memory").locator("strong")
    expect(comes(lambda:memory.inner_text().endswith("%"),True),"no memory figure")
    points = lambda:len((box.locator("polyline").first.get_attribute("points") or "").split())
    first = points(); page.wait_for_timeout(2000)
    expect(points()-first>=4,f"fewer than two readings a second: {points()-first} in two seconds")
    # The live graphs have figures and times too.
    figures = box.locator(".tile",has_text="Memory").locator(".plot-side small").all_inner_texts()
    expect(len(figures)==3 and all(f.endswith("%") for f in figures) and figures[2]=="0%",f"live scale: {figures}")
    expect(box.locator(".tile",has_text="Memory").locator(".plot-axis small").all_inner_texts()==["1 min ago","now"],"no times under a live graph")
    # Disk reads and writes, where there is a drive to read.
    if page.evaluate("liveParts[3].seen.some(v=>v!=null)"):
        expect(box.locator(".tile",has_text="Disk writes").locator("strong").inner_text().endswith("B/s"),"no disk figure")
    # MON-13. Without the network program download and upload are unknown and the page says why. With it they come within two seconds.
    down,why = box.locator(".tile",has_text="Download").locator("strong"),box.locator(".live-net")
    expect(down.inner_text()=="unknown" and "not installed or not running" in why.inner_text(),"no word of the missing network program")
    began = time.time(); sent = network(url,every=1)
    expect(comes(lambda:down.inner_text().endswith("B/s"),True,8),"no download figure"); took = time.time()-began
    # Two readings a second apart, and a second for a busy computer.
    expect(took<3,f"the download took {took:.1f} s to show")
    expect(comes(why.is_visible,False)==False,"the word of the missing program stays")
    # Nothing is written while nothing happens, so nothing is read again, and what the program sends is no write.
    asked.clear(); page.wait_for_timeout(4000)
    expect(asked.count("overview")<=1,f"an idle page reads again and again: {asked}")
    for width,theme in looks(page):
        problems.extend(f"{width} {theme} with network: {x}" for x in page.evaluate(CHECK,width<700) if "live" in x.lower()); picture(page,f"live-network-{width}-{theme}")
    # With all seven live figures on a phone, a computer's card still starts on the first screen.
    page.set_viewport_size(dict(width=390,height=844)); page.evaluate("scrollTo(0,0)")
    top = page.evaluate("()=>{for(const p of liveParts)p.box.hidden=false;return document.querySelector('#hosts .host').getBoundingClientRect().top}")
    expect(top+100<844,f"with seven live figures the computer's card starts at {top:.0f} px of a phone")
    page.set_viewport_size(dict(width=1200,height=800))
    sent.set()
    expect(comes(down.inner_text,"unknown",8)=="unknown" and why.is_visible(),"the figure stays after the program stops")
    ask = urllib.request.Request(url+"/v1/controls/stop",json.dumps(dict(request_id=f"s-{time.time_ns()}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    began = time.time(); urllib.request.urlopen(ask,timeout=20).close()
    page.get_by_text("All work is stopped").first.wait_for(timeout=5000)
    expect(time.time()-began<5,"a change made elsewhere took as long as the old check")
    for width,theme in looks(page):
        problems.extend(f"{width} {theme}: {x}" for x in page.evaluate(CHECK,width<700) if "live" in x.lower()); picture(page,f"live-{width}-{theme}")
    page.set_viewport_size(dict(width=1200,height=800))
    def call(path,**body):
        r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=20) as a: return json.load(a)
    # LIVE-7. No open app reads again and again while nothing happens: a read that wrote would tell itself about it.
    for name in ("Job Search","Finance","Burble","Food","Shopping","Income experiments"):
        section(page,"Apps",name); page.wait_for_timeout(2500); asked.clear(); page.wait_for_timeout(4000)
        extra = [a for a in asked if not a.startswith("live")]
        expect(len(extra)==len(set(extra)) and len(extra)<=3,f"{name} reads again and again: {extra}")
    # LIVE-6. A change made elsewhere shows in the open app, and what is typed there stays.
    section(page,"Apps","Food"); food = page.locator("#food"); food.get_by_role("button",name="Fill my kitchen").click(); food.get_by_label("Find a food").wait_for()
    rice = lambda:food.get_by_role("button",name="I have: Rice",exact=True).get_attribute("aria-pressed")
    food.get_by_label("Find a food").fill("Ri"); expect(comes(rice,"false")=="false","no rice to have")
    other = next(f["id"] for f in call("food?today="+date.today().isoformat())["foods"] if f["name"]=="Rice")
    call("food/have",request_id=f"h-{time.time_ns()}",food=other,have=True,today=date.today().isoformat())
    expect(comes(rice,"true",8)=="true","the open app does not show a change made elsewhere")
    expect(food.get_by_label("Find a food").input_value()=="Ri" and page.evaluate("document.activeElement.value")=="Ri","reading again took what was typed or the place")
    # What changed while the page was not seen is there when it is back, as after a phone slept.
    page.evaluate(hide,True); page.wait_for_timeout(800); call("food/have",request_id=f"h-{time.time_ns()}",food=other,have=False,today=date.today().isoformat())
    page.evaluate(hide,False); expect(comes(rice,"false",10)=="false","the open app stays old after the page comes back")
    # A list that is drawn anew keeps the keyboard and what was folded open.
    def shift(n): call("gig/shifts",request_id=f"g-{n}-{time.time_ns()}",id=f"s-{n}-aaaaaaaaaaaaaaaa",day=date.today().isoformat(),start=None,platform="Spark",gross_cents=5000+n,miles100=1000,minutes=60)
    shift(1); section(page,"Apps","GigCheck"); gig = page.locator("#gig"); gig.get_by_text("Shifts",exact=True).click()
    adds = gig.locator("summary",has_text="How it adds up").first; adds.click(); page.wait_for_timeout(2500); adds.focus()
    rows = lambda:gig.locator("summary",has_text="How it adds up").count(); had = rows(); shift(2)
    expect(comes(lambda:rows()>had,True,8),"the new shift does not show"); page.wait_for_timeout(500)
    expect(page.evaluate("document.activeElement.textContent.startsWith('How it adds up')&&document.activeElement.parentElement.open"),"a list drawn anew drops the keyboard or folds shut")
    # Rows with buttons of the same words: a new row on top does not move the keyboard to another record.
    page.get_by_role("button",name="Remove the").last.focus()
    held = lambda:page.evaluate("[document.activeElement.tagName,document.activeElement.closest('details')?.textContent]"); was = held(); had = rows(); shift(3)
    expect(comes(lambda:rows()>had,True,8),"the third shift does not show"); page.wait_for_timeout(500)
    expect(was[0]=="BUTTON" and held()==was,f"the keyboard moved to another record: {was} {held()}")
    page.evaluate(hide,True); page.wait_for_timeout(1200); expect(page.evaluate("live.stream===null"),"the stream stays open on a hidden page")
    page.evaluate(hide,False); expect(comes(lambda:box.locator("small").first.inner_text(),"Live")=="Live","the stream does not come back")
    tab(page,"Today").click(); page.wait_for_timeout(800); expect(not box.is_visible(),"the live figures show outside Status")
    page.click("#disconnect"); page.wait_for_timeout(1500)
    expect(page.evaluate("live.stream===null"),"the stream outlives the sign-out")
    expect(not box.is_visible(),"the live figures stay after sign-out")
    expect(not errors,f"page errors: {errors}")
print("\n".join(problems) or "LIVE-01 browser checks passed"); sys.exit(bool(problems))
