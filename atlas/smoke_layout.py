"""Every section, at phone to desktop width, in both themes: it fits, it is readable, and the keyboard reaches it."""
import os, socket, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import TimeoutError, sync_playwright
from browser_case import tab

TOKEN = "test-layout-owner-secret-"*2
# Runs in the page. Returns what is wrong with the visible workspace.
CHECK = """(phone)=>{
 const bad=[], root=document.documentElement
 if(root.scrollWidth>innerWidth)bad.push('scrolls sideways: '+root.scrollWidth+' > '+innerWidth)
 const rgb=s=>{const m=s.match(/[\\d.]+/g).map(Number);return m.length<4?[...m,1]:m}
 const over=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1)
 const behind=n=>{const layers=[];for(;n;n=n.parentElement){const s=getComputedStyle(n);if(s.backgroundImage!=='none')return null;const c=rgb(s.backgroundColor);if(c[3])layers.push(c);if(c[3]===1)break}
  return layers.reverse().reduce((b,c)=>over(c,b),[255,255,255,1])}
 const light=c=>{const [r,g,b]=c.map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b}
 for(const n of document.querySelectorAll('body *')){
  const box=n.getBoundingClientRect(),s=getComputedStyle(n)
  if(!box.width||!box.height||s.visibility==='hidden')continue
  const text=[...n.childNodes].filter(x=>x.nodeType===3).map(x=>x.data).join('').trim(),name=n.tagName+' "'+(text||n.id).slice(0,40)+'"'
  if(box.right>innerWidth+1||box.left<-1)if(!n.closest('pre,svg'))bad.push(name+' leaves the screen')
  if(text&&!n.closest('svg')){
   const back=behind(n);if(back){const fore=over(rgb(s.color),back),[a,b]=[light(fore),light(back)].sort((x,y)=>y-x),ratio=(a+.05)/(b+.05)
    const large=parseFloat(s.fontSize)>=24||(parseFloat(s.fontSize)>=18.66&&s.fontWeight>=700)
    if(ratio<(large?3:4.5))bad.push(name+' contrast '+ratio.toFixed(2))}}
  // Tapping the words beside a tick box ticks it, so its label is what a finger has to hit.
  const target=n.type==='checkbox'&&n.closest('label')||n,tall=target.getBoundingClientRect().height
  if(phone&&n.matches('button,input,select,summary')&&tall<40)bad.push(name+' is only '+Math.round(tall)+' px high')
  if(n.matches('input,select')&&!n.labels.length&&!n.ariaLabel)bad.push(name+' has no label')
 }
 return [...new Set(bad)]
}"""
DNS = """()=>showLive({identity:{scopes:['read']},dns:{resolvers:[{name:'sample',fresh:true,state:'answering',blocking:'enabled',heard_at:0,
    days:[1,2,3,4,5,6,7,8,9].map(n=>({date:'day '+n,checks:1,answered_pct:100}))}]}})"""
# The status and the stop switch stay in reach, and the sections are where each width puts them.
PLACES = """()=>{
 const bad=[],at=s=>document.querySelector(s).getBoundingClientRect(),bar=at('#tabs'),stop=[...document.querySelectorAll('#controls button')].find(b=>b.textContent==='Stop all work')
 if(scrollY)bad.push('a new section does not start at the top')
 if(!at('#status').height||at('#status').top<0)bad.push('the status is not on the first screen')
 if(!stop||!stop.offsetParent||stop.getBoundingClientRect().bottom>innerHeight)bad.push('Stop all work is not on the first screen')
 if(innerWidth>=1100&&bar.right>at('#ws-content').left)bad.push('the menu is not left of the section')
 if(innerWidth<700){
  if(at('header').height>70)bad.push('the header takes more than one row: '+at('header').height)
  if(Math.abs(bar.bottom-innerHeight)>1)bad.push('the sections are not at the bottom')
  scrollTo(0,1e6);if(at('#ws-content').bottom>at('#tabs').top)bad.push('the bottom bar covers the end of the section');scrollTo(0,0)}
 return bad
}"""
FOCUS = """()=>{const n=document.activeElement,s=getComputedStyle(n),b=n.getBoundingClientRect();
 return {text:n.textContent.trim().slice(0,60)||n.id,tag:n.tagName,seen:s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=1,on:b.width>0}}"""

def serve(d):
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],
        env={**os.environ,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":TOKEN},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try: urllib.request.urlopen(url+"/v1/health").close(); return p,url
        except OSError: time.sleep(.1)
    p.terminate(); raise RuntimeError("Server did not start")

def lands(page,test):
    """Whether the keyboard gets where test says. The page puts it back once the refresh after an action is done, so wait for that."""
    try: page.wait_for_function("()=>{const n=document.activeElement;return "+test+"}"); return True
    except TimeoutError: return False

found = []
def note(where,problems): found.extend(f"{where}: {x}" for x in problems)
with tempfile.TemporaryDirectory() as d:
    server,url = serve(d)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
            page = browser.new_page(viewport={"width":390,"height":844},color_scheme="dark")
            errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
            page.set_default_timeout(8000); page.goto(url)
            for theme in ("dark","light"):
                note(f"{theme} signed out",page.evaluate(CHECK,True)); page.click("#theme")
            # Sign in and move around without a mouse.
            page.focus("#token"); page.keyboard.type(TOKEN); page.keyboard.press("Tab"); page.keyboard.press("Enter")
            page.get_by_text("Authenticated simulation").wait_for()
            reached,first = {},None
            page.evaluate("document.activeElement.blur()")
            for _ in range(60):   # Tab passes through the page itself once, then starts again at the top.
                page.keyboard.press("Tab"); f = page.evaluate(FOCUS)
                if f["tag"]=="BODY": continue
                if f["text"]==first: break
                first = first or f["text"]; reached[f["text"]] = f
            for want in ("Stop all work","Status","Work","More","Send sample readings","Disconnect"):
                if want not in reached: found.append(f"keyboard never reaches {want}: {list(reached)}")
            note("keyboard",[f"no visible focus on {t}" for t,f in reached.items() if not f["seen"]])
            def press(name): tab(page,name).focus(); page.keyboard.press("Enter")
            page.get_by_text("Send sample readings").press("Enter"); page.locator("#hosts").get_by_text("sample-computer").wait_for()
            press("Work"); page.get_by_text("Create sample task").press("Enter"); page.get_by_text("Record sample pass").press("Enter")
            page.get_by_text("Accept reviewed result").wait_for()
            if not lands(page,"n!==document.body"): found.append("keyboard: focus is lost after an action")
            press("Development"); page.get_by_text("Choose the projects").press("Enter"); page.get_by_text("Add sample changes").press("Enter"); page.locator(".change summary",has_text="Remember the last filter").press("Enter"); page.get_by_text("Add the JOB-02 sample").press("Enter"); page.locator("#ws-content summary",has_text="JOB-02").press("Enter"); page.get_by_text("What blocks completion").wait_for()
            press("Services"); page.get_by_text("Add sample services").press("Enter"); page.locator(".service summary",has_text="Sample GigCheck").press("Enter"); page.get_by_text("History of Sample GigCheck").press("Enter"); page.get_by_text("Day by day (UTC)").wait_for(); page.get_by_text("Add or change a service").press("Enter")
            press("Apps"); page.locator("#apps").wait_for()
            if page.evaluate(FOCUS)["text"]!="More": found.append("keyboard: focus leaves the section button after choosing it")
            # The DNS box is redrawn at every check. Older days that are open stay open, with the keyboard still on them.
            press("Network"); page.evaluate(DNS); page.locator("summary",has_text="Older days of sample").press("Enter"); page.get_by_text("day 9",exact=True).wait_for(); page.wait_for_timeout(50); page.evaluate(DNS)
            page.set_viewport_size({"width":390,"height":300})   # short, so the summary is well out of view
            page.evaluate("scrollTo(0,document.body.scrollHeight)"); before = page.evaluate("scrollY"); page.evaluate(DNS)
            if not before or page.evaluate("scrollY")!=before: found.append("a check scrolls the page while the older DNS days are read")
            if not page.get_by_text("day 9",exact=True).is_visible(): found.append("a check closes the older DNS days")
            if page.evaluate(FOCUS)["text"]!="Older days of sample": found.append("keyboard: a check takes focus from the older DNS days")
            for width in (320,390,768,1440):
                page.set_viewport_size({"width":width,"height":844})
                for theme in ("light","dark"):
                    if page.locator("body.light").count()!=(theme=="light"): page.click("#theme")
                    for name in ("Status","Services","Work","Agents","Development","Usage","Apps","Home","Network","Records"):
                        tab(page,name).click()
                        note(f"{width} {theme} {name}",page.evaluate(PLACES))
                        for app in ("Job Search","GigCheck","Finance","Burble") if name=="Apps" else (None,):
                            if app: page.locator("#apps").get_by_text(app,exact=True).click()
                            if name=="Usage" and not page.get_by_label("Provider",exact=True).is_visible(): page.get_by_text("Add a reading").click()
                            note(f"{width} {theme} {app or name}",page.evaluate(CHECK,width<700))
            # The letters of another system are wider. A long computer name still fits on the smallest phone.
            page.set_viewport_size({"width":320,"height":844}); tab(page,"Status").click(); page.evaluate("document.body.style.letterSpacing='1px'")
            note("320 wider letters",page.evaluate(CHECK,True)); page.evaluate("document.body.style.letterSpacing=''")
            # On a phone, More opens the other sections and Escape or a tap elsewhere closes it.
            page.set_viewport_size({"width":390,"height":844}); more,hidden = page.locator("#tabs .more"),page.locator("#tabs").get_by_text("Usage",exact=True)
            tab(page,"Status").click(); more.click(); note("More",page.evaluate(CHECK,True)); hidden.wait_for()
            page.keyboard.press("Escape"); hidden.wait_for(state="hidden")
            if page.evaluate(FOCUS)["text"]!="More": found.append("keyboard: closing More loses the focus")
            more.click(); hidden.focus(); page.evaluate("refresh()"); page.wait_for_timeout(300)
            if page.evaluate(FOCUS)["text"]!="Usage" or not hidden.is_visible(): found.append("A refresh closes More or moves the focus")
            page.locator("#status").click(); hidden.wait_for(state="hidden")
            # A 390 px phone at 200% zoom: every section can still be tapped.
            page.set_viewport_size({"width":195,"height":422}); more.click()
            if page.evaluate("[...document.querySelectorAll('#tabs button')].some(b=>b.getBoundingClientRect().right>innerWidth)"): found.append("The bottom bar leaves the screen at 200% zoom")
            # On a desktop the menu can be hidden, and stays hidden after a reload.
            page.set_viewport_size({"width":1440,"height":844}); page.click("#menu"); hidden.wait_for(state="hidden"); note("no menu",page.evaluate(CHECK,False))
            page.get_by_text("Stop all work").press("Enter"); page.get_by_text("Resume work").wait_for()
            if not lands(page,"n.textContent.trim()==='Show menu'"): found.append("keyboard: focus is lost with the menu hidden")
            note("stopped",page.evaluate(CHECK,False)); page.get_by_text("Resume work").click(); page.get_by_text("Stop all work").wait_for()
            page.reload(); page.fill("#token",TOKEN); page.click("#connect"); page.get_by_text("Authenticated simulation").wait_for()
            if hidden.is_visible(): found.append("The hidden menu came back after a reload")
            page.get_by_text("Show menu").click(); hidden.wait_for()
            note("page",errors)
    finally: server.terminate(); server.wait()
if found: print("\n".join(found[:60])); sys.exit(f"{len(found)} layout problems")
print("Layout passed at 4 widths, 2 themes and every section, with keyboard use")
