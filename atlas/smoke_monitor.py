"""MON-6 in Chromium: Status with a week of made-up readings. Graphs, uptime, drive, copies, ranges and the services under them."""
import json, sqlite3, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from browser_case import CHECK, TOKEN, browser, looks, picture, section, server, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def post(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"m-{time.time_ns()}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    urllib.request.urlopen(ask,timeout=20).close()
def report(url,**payload):
    now = datetime.now(timezone.utc).isoformat()
    post(url,"status/report",reading=dict(id="sample-server",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,payload=dict(condition="up",**payload)))
def earlier(path):
    """A week of hours before now, as a reporter that had run that long would have left them."""
    with sqlite3.connect(path) as c:
        hour = int(time.time()//3600)
        for n in range(1,24*7):
            if 50<=n<55: continue     # a gap
            c.execute("""INSERT OR IGNORE INTO metric_hours(source,hour,cpu_sum,cpu_n,cpu_max,memory_sum,memory_n,memory_max,disk_max,down,simulated,temp_sum,temp_n,temp_max,restarts)
                VALUES('sample-server',?,?,1,?,?,1,?,23,0,1,?,1,?,0)""",(hour-n,10+n%9,40+n%9,55+n%4,60,45+n%6,60))
        for n in range(1,288):
            c.execute("""INSERT OR IGNORE INTO metric_slots VALUES('sample-server',?,?,1,?,?,1,?,?,1,?,23,0,1)""",(int(time.time()//300)-n,8+n%7,30,57,60,46+n%5,58))

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(color_scheme="dark"); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    report(url,cpu_pct=11,memory_pct=58,disk_pct=23,temp_c=52,uptime_s=1060000,power="mains",services=[dict(name="docker",state="running")],
        drive=dict(healthy=True,temp_c=38,transfer_errors=4,dropouts=0),backup=dict(result="success",completed_at=datetime.now(timezone.utc).isoformat()))
    earlier(d+"/test.db"); post(url,"services/sample")
    page.evaluate("checkStatus()")
    card = page.locator("#hosts .host",has_text="sample-server")
    card.locator(".plot svg").first.wait_for()
    expect(card.locator(".plot svg").count()==4,"four graphs")
    words = card.inner_text()
    for want in ("11%","58%","52 °C","23%","Drive temperature","38 °C","reports healthy","Transfer errors","on mains","docker","Uptime, last 30 days","restart"):
        expect(want in words,f"the card does not say {want}: {words}")
    # Pointing at a graph names the value there, and a gap is said to be one.
    plot = card.locator(".plot svg").first; box = plot.bounding_box()
    page.mouse.move(box["x"]+box["width"]-1,box["y"]+30); note = card.locator(".plot-note").first.inner_text()
    expect(":" in note and "%" in note,"pointing at a graph says nothing: "+note)
    page.get_by_role("button",name="7 days").click(); page.get_by_text("7 days ago").first.wait_for()
    expect(page.get_by_role("button",name="7 days").get_attribute("aria-pressed")=="true","the chosen range is not marked")
    expect(card.locator(".plot polyline").count()>4,"a gap of five hours does not break the lines")
    page.get_by_role("button",name="7 days").focus(); page.evaluate("checkStatus()"); page.wait_for_timeout(600)
    expect(page.evaluate("document.activeElement.textContent")=="7 days","a check takes the keyboard off the range")
    page.locator(".service",has_text="Sample GigCheck").wait_for()
    for width,theme in looks(page):
        problems.extend(f"{width} {theme}: {x}" for x in page.evaluate(CHECK,width<700)); picture(page,f"monitor-{width}-{theme}")
    # A history that cannot be loaded is said to be missing. The figures of now stay.
    page.route("**/v1/status/history*",lambda r:r.abort()); page.get_by_role("button",name="1 year").click(); page.wait_for_timeout(600)
    expect("History unavailable" in card.inner_text() and "11%" in card.inner_text(),"without a history: "+card.inner_text()[:200])
    page.unroute("**/v1/status/history*")
    page.click("#disconnect"); expect(page.locator("#hosts .host").count()==0 and not errors,f"something stays after signing out, or an error: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Status passed: graphs, ranges, uptime, drive and services at 4 widths in 2 themes")
