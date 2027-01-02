"""Shared setup for browser checks: a temporary Atlas on loopback and one signed-in page."""
import json, os, sqlite3, threading, time, urllib.error, urllib.request
from contextlib import contextmanager
from playwright.sync_api import sync_playwright
from acceptance import serve
from adapters.jobsearch import rating

TOKEN = "test-browser-case-owner-"*2
WIDTHS = (360,390,768,1440)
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

# A list looks like the boxes beside it, in every browser: same color, edge and height, with the page's own arrow.
LISTS = """()=>[...document.querySelectorAll('select')].filter(n=>n.checkVisibility()).flatMap(n=>{
 const box=document.createElement('input');box.className='field';n.after(box);const s=getComputedStyle(n),b=getComputedStyle(box),name='list '+(n.ariaLabel||n.labels?.[0]?.firstChild?.data||n.id).slice(0,40),high=Math.round(n.getBoundingClientRect().height),bad=[]
 for(const k of ['backgroundColor','color','borderTopColor'])if(s[k]!==b[k])bad.push(name+' '+k+' is '+s[k]+', a box has '+b[k])
 if(s.appearance!=='none')bad.push(name+' is drawn by the browser');if(s.backgroundImage==='none')bad.push(name+' has no arrow');if(high!==44)bad.push(name+' is '+high+' px high')
 box.remove();return bad})"""
@contextmanager
def server(folder,token=TOKEN,settings=None):
    """Atlas on a free port with its database in folder. Stopped on the way out. settings adds to its environment."""
    p,port = serve(folder,{**os.environ,"ATLAS_TICKETS":"off","ATLAS_DB":folder+"/test.db","ATLAS_OWNER_TOKEN":token,**(settings or {})},patient=True)
    try: yield f"http://127.0.0.1:{port}"
    finally: p.terminate(); p.wait(timeout=10)

@contextmanager
def browser(safari=False,whole=False):
    """whole keeps a left page frozen to come back to, as a real browser does and Playwright turns off. Chromium, or WebKit, which is the engine of Safari. WEBKIT_PATH names another copy than Playwright's own."""
    with sync_playwright() as pw:
        b = pw.webkit.launch(executable_path=os.getenv("WEBKIT_PATH")) if safari else pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"],ignore_default_args=["--disable-back-forward-cache"] if whole else None)
        try: yield b
        finally: b.close()

PATIENCE = 20      # seconds. GitHub's computers can stand still for longer than eight
# What is wrong on a page of Job Search: buttons and fields under 44 px, words that are cut off, and controls without a name.
SMALL = "[...document.querySelectorAll('#jobday button,#jobday summary,#jobday a,#jobday input,#jobday select,#hunt button,#hunt summary')].filter(n=>n.checkVisibility()&&(n.type==='checkbox'?n.closest('label'):n).getBoundingClientRect().height<43.5).map(n=>n.textContent||n.key)"
CUT = "[...document.querySelectorAll('#jobday *,#hunt *')].filter(n=>n.checkVisibility()&&!n.closest('.jobline')&&n.scrollWidth>n.clientWidth+1&&!['inline','list-item'].includes(getComputedStyle(n).display)&&!['INPUT','SELECT','svg'].includes(n.tagName)).map(n=>n.className||n.tagName)"
NAMELESS = "[...document.querySelectorAll('#jobday :is(input,select,textarea,button)')].filter(n=>n.checkVisibility()&&!n.labels?.length&&!n.ariaLabel&&!n.textContent.trim()).map(n=>n.key||n.tagName)"
def comes(read,want,seconds=PATIENCE):
    """What read gives, once it is what is wanted or the time is up. For a page that is still redrawing."""
    end = time.time()+seconds
    while (seen := read())!=want and time.time()<end: time.sleep(.05)
    return seen
def caught(page,requests,many):
    """How many requests a route has caught, once there are that many. Playwright hands them over only while it is asked something."""
    return comes(lambda:(page.evaluate("1"),len(requests))[1],many)

def network(url,every=.5,token=TOKEN):
    """What the network program would send from this computer, with made-up counts that keep rising. Set the answer to end it."""
    ended = threading.Event()
    def send():
        n = 0
        while not ended.wait(every):
            n += 1
            up = float(open("/proc/uptime").read().split()[0])
            ask = urllib.request.Request(url+"/v1/live/network",json.dumps(dict(uptime_s=up,cards=dict(enp0=[n*10**6,n*10**5]))).encode(),{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with urllib.request.urlopen(ask,timeout=20): pass
    threading.Thread(target=send,daemon=True).start()
    return ended

def read_news(url,token):
    """Close what is new (NEWS-01), so that a check sees the screen as it is every other day."""
    def post(path,**body):
        ask = urllib.request.Request(url+"/v1/whats-new/"+path,json.dumps(dict(body,request_id=f"news-{time.time_ns()}")).encode(),{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(ask,timeout=PATIENCE) as r: return json.load(r)
    try:
        if entries := post("look")["entries"]: post("close",upto=entries[0]["id"])
    except urllib.error.HTTPError as e:
        if e.code not in (401,403): raise     # a sign-in that is not the owner's is shown nothing
def sign_in(page,url,token=TOKEN,to="Status",news=False):
    """Signed in, with one section open. Atlas itself opens on Today (to=None). What is new is closed, unless the check is about it."""
    if not news and url.startswith("http://127.0.0.1"): read_news(url,token)
    page.set_default_timeout(PATIENCE*1000); page.goto(url)
    page.fill("#token",token); page.click("#connect"); page.get_by_text("Signed in to Atlas").wait_for()
    if to: tab(page,to).click()

def looks(page,widths=WIDTHS):
    """Every width in both themes, as (width, theme)."""
    for width in widths:
        page.set_viewport_size({"width":width,"height":844})
        for theme in ("light","dark"):
            if page.locator("body.light").count()!=(theme=="light"): page.evaluate("does.theme()")      # its button is behind the menu in an app
            yield width,theme

def tab(page,name):
    """The button for a section. On a phone some of them are behind More."""
    button = page.locator("#tabs").get_by_text(name,exact=True)
    if not button.is_visible(): page.click("#menu" if page.locator("#menu").is_visible() else "#tabs .more")
    return button

def section(page,name,app=None):
    tab(page,name).click()
    if app: open_app(page,app)

def open_app(page,name):
    """Another app, from the list under the name of the open one (FRAME-01)."""
    page.locator("#apps").wait_for(state="attached")
    if not page.locator("#apps").is_visible(): page.click("#apps-open")
    page.locator("#apps").get_by_text(name,exact=True).click()

def sign_out(page):
    """In an app on a wide window it is behind the Atlas menu."""
    if not page.locator("#disconnect").is_visible(): page.click("#menu")
    page.click("#disconnect")

def all_jobs(page):
    """Job Search's list of every posting. Jobs opens on the picks once it holds any, and holds the switch to this list."""
    page.locator(".jobviews button",has_text="Jobs").click(); every = page.locator(".jobswitch").get_by_text("All jobs",exact=True)
    if every.is_visible(): every.click()

SETTINGS = {"What you want":("Your limits","Drive to each town","Local jobs","Hidden employers"),
    "Where to look":("Searches","Employers","Fetching"),"Applying":("Answers for applying","Drafting")}
def job_settings(page,part):
    """One part of Job Search's settings, by its name. It is opened in its group."""
    page.locator(".jobviews").get_by_text("Settings",exact=True).click()
    page.locator(".jobsetnav b").get_by_text(next(g for g,parts in SETTINGS.items() if part in parts),exact=True).click()
    page.get_by_role("button",name=("Open: " if part=="Fetching" else "Change: ")+part,exact=True).click()

def rated(folder):
    """Say that the stored scores are rated, so that the look of every minute does not rate them again in the middle of a check (JOB-30)."""
    c = sqlite3.connect(folder+"/test.db")
    with c:
        done,row = c.execute("SELECT finished FROM job_import WHERE one=2").fetchone(),c.execute("SELECT data FROM job_fetch").fetchone()
        c.execute("INSERT OR REPLACE INTO job_fetch VALUES(1,?)",(json.dumps(dict(json.loads(row[0]) if row else {},scale=[rating.SCALE,done and done[0]])),))
    c.close()

# Every fold of Development, opened to read what it holds and then closed again as it was.
def unfold(page):
    page.evaluate("window.wasShut=[...document.querySelectorAll('#ws-content details:is(.fold,.change):not([open])')].map(n=>{n.open=true;return n.firstChild.textContent})"); page.wait_for_timeout(100)
def refold(page):   # by its words, as the page may have been drawn anew in between
    page.evaluate("document.querySelectorAll('#ws-content details:is(.fold,.change)[open]').forEach(n=>{if(window.wasShut?.includes(n.firstChild.textContent))n.open=false})"); page.wait_for_timeout(100)

def sideways(page): return page.evaluate("document.documentElement.scrollWidth>innerWidth")

def picture(page,name):
    """Saved only when ATLAS_SHOTS names a folder."""
    if folder := os.getenv("ATLAS_SHOTS"): page.screenshot(path=f"{folder}/{name}.png",full_page=True)
