"""Shared setup for browser checks: a temporary Atlas on loopback and one signed-in page."""
import os, socket, subprocess, sys, tempfile, time, urllib.request
from contextlib import contextmanager
from playwright.sync_api import sync_playwright

TOKEN = "test-browser-case-owner-"*2
WIDTHS = (360,390,768,1440)

@contextmanager
def server(folder,token=TOKEN,settings=None):
    """Atlas on a free port with its database in folder. Stopped on the way out. settings adds to its environment."""
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],
        env={**os.environ,"ATLAS_DB":folder+"/test.db","ATLAS_OWNER_TOKEN":token,**(settings or {})},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try: urllib.request.urlopen(url+"/v1/health").close(); break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("Server did not start")
        yield url
    finally: p.terminate(); p.wait(timeout=10)

@contextmanager
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
        try: yield b
        finally: b.close()

def comes(read,want,seconds=8):
    """What read gives, once it is what is wanted or the time is up. For a page that is still redrawing."""
    end = time.time()+seconds
    while (seen := read())!=want and time.time()<end: time.sleep(.05)
    return seen

def sign_in(page,url,token=TOKEN):
    page.set_default_timeout(8000); page.goto(url)
    page.fill("#token",token); page.click("#connect"); page.get_by_text("Signed in to Atlas").wait_for()

def looks(page,widths=WIDTHS):
    """Every width in both themes, as (width, theme)."""
    for width in widths:
        page.set_viewport_size({"width":width,"height":844})
        for theme in ("light","dark"):
            if page.locator("body.light").count()!=(theme=="light"): page.click("#theme")
            yield width,theme

def tab(page,name):
    """The button for a section. On a phone some of them are behind More."""
    button = page.locator("#tabs").get_by_text(name,exact=True)
    if not button.is_visible(): page.locator("#tabs .more").click()
    return button

def section(page,name,app=None):
    tab(page,name).click()
    if app: page.locator("#apps").get_by_text(app,exact=True).click()

def sideways(page): return page.evaluate("document.documentElement.scrollWidth>innerWidth")

def picture(page,name):
    """Saved only when ATLAS_SHOTS names a folder."""
    if folder := os.getenv("ATLAS_SHOTS"): page.screenshot(path=f"{folder}/{name}.png",full_page=True)
