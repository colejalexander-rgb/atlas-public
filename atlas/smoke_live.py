"""LIVE-01 in Chromium: Status moves by itself, a change made elsewhere shows at once, and the stream ends at sign-out."""
import json, sys, tempfile, time, urllib.request
from browser_case import CHECK, TOKEN, browser, comes, looks, picture, server, sign_in, tab

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(color_scheme="dark"); page.on("pageerror",lambda e:errors.append(str(e)))
    asked = []; page.on("request",lambda r:asked.append(r.url.split("/v1/")[-1]) if "/v1/" in r.url else None)
    sign_in(page,url)
    box = page.locator("#live"); box.get_by_text("Live",exact=True).wait_for()
    memory = box.locator(".tile",has_text="Memory").locator("strong")
    expect(comes(lambda:memory.inner_text().endswith("%"),True),"no memory figure")
    points = lambda:len((box.locator("polyline").first.get_attribute("points") or "").split())
    first = points(); page.wait_for_timeout(2000)
    expect(points()-first>=4,f"fewer than two readings a second: {points()-first} in two seconds")
    # Nothing is written while nothing happens, so nothing is read again.
    asked.clear(); page.wait_for_timeout(4000)
    expect(asked.count("overview")<=1,f"an idle page reads again and again: {asked}")
    ask = urllib.request.Request(url+"/v1/controls/stop",json.dumps(dict(request_id=f"s-{time.time_ns()}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    began = time.time(); urllib.request.urlopen(ask,timeout=20).close()
    page.get_by_text("All work is stopped").first.wait_for(timeout=5000)
    expect(time.time()-began<5,"a change made elsewhere took as long as the old check")
    for width,theme in looks(page):
        problems.extend(f"{width} {theme}: {x}" for x in page.evaluate(CHECK,width<700) if "live" in x.lower()); picture(page,f"live-{width}-{theme}")
    page.set_viewport_size(dict(width=1200,height=800))
    hide = "h=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}"
    page.evaluate(hide,True); page.wait_for_timeout(1200); expect(page.evaluate("live.stream===null"),"the stream stays open on a hidden page")
    page.evaluate(hide,False); expect(comes(lambda:box.locator("small").first.inner_text(),"Live"),"the stream does not come back")
    tab(page,"Today").click(); page.wait_for_timeout(800); expect(not box.is_visible(),"the live figures show outside Status")
    page.click("#disconnect"); page.wait_for_timeout(1500)
    expect(page.evaluate("live.stream===null"),"the stream outlives the sign-out")
    expect(not box.is_visible(),"the live figures stay after sign-out")
    expect(not errors,f"page errors: {errors}")
print("\n".join(problems) or "LIVE-01 browser checks passed"); sys.exit(bool(problems))
