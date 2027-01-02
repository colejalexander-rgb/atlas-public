"""MON-6 in Chromium: Status with a week of made-up readings. Graphs, uptime, drive, copies, ranges and the services under them."""
import json, sqlite3, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from browser_case import CHECK, TOKEN, browser, comes, looks, network, picture, section, server, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def post(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"m-{time.time_ns()}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    urllib.request.urlopen(ask,timeout=20).close()
def report(url,**payload):
    now = datetime.now(timezone.utc).isoformat()
    post(url,"status/report",reading=dict(id="sample-server",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,payload=dict(condition="up",**payload)))
def usage(step):
    """Made-up totals of three services. One of them is busy between two readings."""
    unit = lambda name,cpu,mb:dict(name=name,cpu_us=cpu,memory=mb*1000000,disk=cpu//4)
    box = dict(unit("docker-"+"e"*64+".scope",0,40),program="words",net=step*90000)
    return dict(at=1000+60*step,cores=4,busy_us=step*60000000,memory_used=3000000000,disk_total=step*12000000,net_total=step*600000,units=[box,unit("docker.service",step*2400000,120),unit("tailscaled.service",step*1200000,60),
        unit("sample-busy.service",step*36000000,900),unit("system-a-service-with-a-very-long-name-that-must-wrap-somewhere.service",0,5)])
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
    report(url,cpu_pct=11,memory_pct=58,disk_pct=23,temp_c=52,uptime_s=int(float(open("/proc/uptime").read().split()[0])),power="mains",services=[dict(name="docker",state="running")],
        usage=usage(0),drive=dict(healthy=True,temp_c=38,transfer_errors=4,dropouts=0),backup=dict(result="success",completed_at=datetime.now(timezone.utc).isoformat()))
    earlier(d+"/test.db"); post(url,"services/sample")
    page.evaluate("checkStatus()")
    card = page.locator("#hosts .host",has_text="sample-server")
    card.locator(".plot svg").first.wait_for()
    expect(card.locator(".plot svg").count()==4,"four graphs")
    words = card.inner_text()
    for want in ("11%","58%","52 °C","23%","Drive temperature","38 °C","reports healthy","Transfer errors","on mains","docker","Uptime, last 30 days","restart"):
        expect(want in words,f"the card does not say {want}: {words}")
    # Pointing at a graph names the value there, and a gap is said to be one.
    plot = card.locator(".plot svg").first; plot.scroll_into_view_if_needed(); box = plot.bounding_box()
    page.mouse.move(box["x"]+box["width"]-1,box["y"]+30); note = card.locator(".plot-note").first.inner_text()
    expect(":" in note and "%" in note,"pointing at a graph says nothing: "+note)
    # Every graph has figures at its side, fitted to what it shows, and times under it.
    tiles = card.locator(".tile")
    side = lambda n:tiles.nth(n).locator(".plot-side small").all_inner_texts()
    under = lambda:card.locator(".tile").first.locator(".plot-axis small").all_text_contents()
    expect([side(n) for n in range(4)]==[["15%","7.5%","0%"],["60%","30%","0%"],["55°","50°","45°"],["25%","12.5%","0%"]],f"scales: {[side(n) for n in range(4)]}")
    expect(len(under())==3 and under()[2]=="now" and ":" in under()[0],f"times of a day: {under()}")
    # Level, negative, very high and full figures, and a single reading above the line.
    got = page.evaluate("[[[0],'%'],[[100],'%'],[[50],' °C'],[[52],' °C'],[[-40],' °C'],[[999.9],' °C']].map(a=>plotScale(...a))")
    expect(got==[[0,10],[0,100],[45,55],[50,60],[-45,-35],[995,1005]],f"edge scales: {got}")
    expect(tiles.nth(2).locator(".plot-note").inner_text().endswith("off scale"),"a reading above the top is not said")
    # MON-9. The last minutes come from what Atlas itself reads, with the drives' work in place of how full they are.
    held = card.locator("svg[aria-label^='10 minutes']")
    page.get_by_role("button",name="10 minutes").click(); held.first.wait_for(timeout=30000)
    names = lambda:card.locator(".tile>small:first-child").all_inner_texts()
    expect(names()[:3]==["CPU","Memory","Temperature"] and names()[3:]==["Disk reads","Disk writes","Download","Upload"],f"tiles of ten minutes: {names()}")
    expect(card.locator(".tile",has_text="Disk writes").locator("strong").inner_text().endswith("B/s"),"no speed of the writes")
    # MON-13. Without the network program download and upload are unknown, never zero, and say why.
    down = card.locator(".tile",has_text="Download")
    expect(down.locator("strong").inner_text()=="unknown" and "not installed or not running" in down.inner_text() and down.locator(".plot svg").count()==0,"without the program: "+down.inner_text())
    sent = network(url); page.wait_for_timeout(11000)
    expect(comes(lambda:down.locator("strong").inner_text().endswith("B/s"),True),"no download after the program sends: "+down.inner_text())
    for width,theme in looks(page):
        problems.extend(f"{width} {theme}: {x}" for x in page.evaluate(CHECK,width<700)); picture(page,f"monitor-minutes-{width}-{theme}")
    page.set_viewport_size(dict(width=1200,height=800))
    sent.set()
    said = page.evaluate("[[0,'B/s'],[1500,'B/s'],[12340000,'B/s']].map(a=>figure(...a))+' '+plotScale([3],'B/s')+' '+speed(1250000,true)")
    expect(said=="0 B/s,1.5 KB/s,12 MB/s 0,100000 1.25M",f"speeds: {said}")
    page.get_by_role("button",name="1 hour").click(); card.locator("svg[aria-label^='1 hour']").first.wait_for()
    # Figures of this computer are never drawn as another one's.
    now = datetime.now(timezone.utc).isoformat()
    post(url,"status/report",reading=dict(id="sample-other",kind="host",mode="active",last_attempt="success",last_attempt_at=now,last_success_at=now,max_age_minutes=5,payload=dict(condition="up",cpu_pct=1,uptime_s=5)))
    page.evaluate("checkStatus()"); other = page.locator("#hosts .host",has_text="sample-other")
    other.get_by_text("Only for the computer Atlas runs on").first.wait_for()
    expect(other.locator(".plot svg").count()==0,"another computer is drawn with this one's figures")
    post(url,"status/sample-other/remove"); page.evaluate("checkStatus()")
    page.get_by_role("button",name="12 hours").click(); card.locator("svg[aria-label^='12 hours']").first.wait_for()
    expect(card.locator(".plot polyline").count()>=4 and side(0)[0]=="15%","12 hours draws nothing")
    page.get_by_role("button",name="7 days").click(); card.locator("svg[aria-label^='7 days']").first.wait_for()
    expect(":" not in under()[0],f"times of a week: {under()}")
    expect(page.get_by_role("button",name="7 days").get_attribute("aria-pressed")=="true","the chosen range is not marked")
    expect(card.locator(".plot polyline").count()>4,"a gap of five hours does not break the lines")
    page.get_by_role("button",name="7 days").focus(); page.evaluate("checkStatus()"); page.wait_for_timeout(600)
    expect(page.evaluate("document.activeElement.ariaLabel")=="7 days","a check takes the keyboard off the range")
    page.locator(".service",has_text="Sample GigCheck").wait_for()
    page.mouse.move(0,0)      # a button under the pointer changes colour slowly, which the contrast check would catch half way
    for width,theme in looks(page):
        problems.extend(f"{width} {theme}: {x}" for x in page.evaluate(CHECK,width<700)); picture(page,f"monitor-{width}-{theme}")
        rows = page.locator("#hosts>.spans button").evaluate_all("bs=>new Set(bs.map(b=>b.offsetTop)).size")
        expect(rows==1,f"{width}: the ranges take {rows} rows")
    # SERV-06. Largest first, with Everything else, and a row opens its history and stays open.
    uses = page.locator("#hosts-use .use"); rows = uses.locator(".use-row>summary")
    expect(rows.first.inner_text().startswith("sample-busy") and uses.inner_text().count("unknown")>=5,"one reading: "+uses.inner_text()[:300])
    report(url,usage=usage(1),uptime_s=int(float(open("/proc/uptime").read().split()[0]))); page.evaluate("checkStatus()")
    expect(comes(lambda:"15%" in rows.first.inner_text(),True),"no share of the busy service: "+uses.inner_text()[:300])
    for want in ("Everything else","Whole computer","25%","3 GB","cannot be told apart"):
        expect(want in uses.inner_text(),f"the table does not say {want}")
    rows.first.click(); uses.locator("svg[aria-label^='7 days']").first.wait_for(timeout=15000)
    expect(uses.locator(".use-row[open] .tile").count()==4 and uses.locator(".use-row[open] .plot svg").count()>=3,"a row does not show its graphs")
    for want in ("Disk","Network","KB/s"): expect(want in uses.inner_text(),f"the table does not say {want}")
    rows.first.focus(); page.evaluate("checkStatus()"); page.wait_for_timeout(600)
    expect(uses.locator(".use-row[open]").count()==1 and page.evaluate("document.activeElement.parentElement.className")=="use-row","a new reading closes the row or takes the keyboard")
    uses.get_by_role("button",name="Largest processor first").focus(); page.keyboard.press("Enter")
    expect("sample-busy" in rows.first.inner_text() and page.evaluate("document.activeElement.ariaLabel")=="Largest processor first","the sort takes the keyboard")
    page.mouse.move(0,0); page.wait_for_timeout(600)
    for width,theme in looks(page):
        problems.extend(f"{width} {theme} use: {x}" for x in page.evaluate(CHECK,width<700)); picture(page,f"use-{width}-{theme}")
    # A computer that stops sending them is said to, never shown as zero.
    report(url,cpu_pct=11,uptime_s=int(float(open("/proc/uptime").read().split()[0]))); page.evaluate("checkStatus()")
    expect(comes(lambda:"does not send these figures" in uses.inner_text() and rows.count()==0,True),"an old program: "+uses.inner_text()[:300])
    # A history that cannot be loaded is said to be missing. The figures of now stay.
    page.route("**/v1/status/history*",lambda r:r.abort()); page.get_by_role("button",name="1 year").click(); page.wait_for_timeout(600)
    expect("History unavailable" in card.inner_text() and "11%" in card.inner_text(),"without a history: "+card.inner_text()[:200])
    page.unroute("**/v1/status/history*")
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("refresh().catch(notCurrent)")
    expect(comes(lambda:"nothing here is current" in page.locator("#hosts-use").inner_text() and rows.count()==0,True),"an old table stays when Atlas cannot be reached")
    page.unroute("**/v1/**"); page.evaluate("checkStatus()")
    page.click("#disconnect"); expect(page.locator("#hosts .host").count()==0 and page.locator("#hosts-use .use").count()==0 and not errors,f"something stays after signing out, or an error: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Status passed: graphs, ranges, uptime, drive and services at 4 widths in 2 themes")
