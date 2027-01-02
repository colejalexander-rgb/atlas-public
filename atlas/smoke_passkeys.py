"""SIGN-1 and SIGN-5 in Chromium, with a simulated Face ID. The private HTTPS address is answered by a local Atlas."""
import os, tempfile, urllib.error, urllib.request
from contextlib import contextmanager
from unittest.mock import patch
import browser_case as case

HOST = "atlas.example.ts.net"

def private(page,url):
    """Stands in for Tailscale Serve: HTTPS outside, plain HTTP to the loopback port inside."""
    def answer(route):
        q = route.request
        if q.url.endswith("/v1/live"): return route.abort()      # a stream never ends, and this stands in whole answers only (LIVE-01)
        headers = {k:v for k,v in q.headers.items() if k in ("authorization","content-type")}
        made = urllib.request.Request(url+q.url.removeprefix("https://"+HOST),data=q.post_data_buffer if q.method=="POST" else None,method=q.method,
                                      headers={**headers,"Host":HOST,"X-Forwarded-Proto":"https"})
        try: r = urllib.request.urlopen(made)
        except urllib.error.HTTPError as e: r = e
        route.fulfill(status=r.status,headers=dict(r.headers),body=r.read())
    page.route("https://"+HOST+"/**",answer)
@contextmanager
def person(b,url,width):
    """A browser on one device, whose owner looks at it when asked."""
    context = b.new_context(viewport={"width":width,"height":844})
    page = context.new_page(); private(page,url)
    page.errors = []; page.on("pageerror",lambda e:page.errors.append(str(e)))
    tools = context.new_cdp_session(page); tools.send("WebAuthn.enable")
    page.face = tools.send("WebAuthn.addVirtualAuthenticator",{"options":dict(protocol="ctap2",transport="internal",hasResidentKey=True,hasUserVerification=True,isUserVerified=True,automaticPresenceSimulation=True)})["authenticatorId"]
    page.tools = tools
    try: yield page
    finally: context.close()
def enter(page):
    page.click("#passkey-in"); page.get_by_text("Signed in to Atlas").wait_for()
def overview(url,key):
    asked = urllib.request.Request(url+"/v1/overview",headers={"Authorization":key,"Host":HOST,"X-Forwarded-Proto":"https"})
    try: return urllib.request.urlopen(asked).status
    except urllib.error.HTTPError as e: return e.code
def says(page,text): page.get_by_text(text).first.wait_for()

with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,ATLAS_TS_HOST=HOST,ATLAS_PASSKEYS="on"), case.server(d) as url, case.browser() as b:
    with person(b,url,1440) as pc, person(b,url,390) as phone:
        # The desktop signs in with the owner key once and adds itself.
        case.sign_in(pc,"https://"+HOST+"/"); case.section(pc,"Settings")
        says(pc,"No device is added yet."); pc.get_by_label("Name for this device").last.fill("Desktop")
        pc.get_by_role("button",name="Add this device").last.click(); says(pc,"This device is added.")
        pc.click("#disconnect"); enter(pc)
        # The phone needs only the short code.
        case.section(pc,"Settings"); pc.get_by_text("Make a code for another device").click()
        said = pc.get_by_text("Code: ").inner_text(); code = said.split("Code: ")[1][:11]
        phone.set_default_timeout(case.PATIENCE*1000); phone.goto("https://"+HOST+"/"); phone.locator("#passkey-in").wait_for()
        assert not case.sideways(phone); case.picture(phone,"passkey-sign-in")
        phone.get_by_text("Add this device").first.click(); phone.fill("#passkey-code","aaaaa-aaaaa"); phone.fill("#passkey-name","Phone")
        phone.click("#passkey-add"); says(phone,"This code is wrong, used or too old")
        phone.fill("#passkey-code",code.lower()); assert not case.sideways(phone); case.picture(phone,"passkey-add")
        phone.click("#passkey-add"); says(phone,"This device is added. Now press")
        enter(phone); case.section(phone,"Work"); phone.get_by_text("Create sample task").first.wait_for()
        assert not phone.locator("#passkey-in").is_visible()
        # A reload forgets the page's key. A face that does not match gets nowhere.
        phone.reload(); phone.locator("#passkey-in").wait_for()
        # Disconnect ends the sign-in at Atlas too, also when the first load had failed or was still under way.
        for trouble in ("none","busy","busy twice","under way"):
            used = []
            seen = lambda q: used.append(q.headers["authorization"]) if q.url.endswith("/overview") else None
            phone.on("request",seen); asked = []
            def hold(route): asked.append(route); route.fulfill(status=503,json={"detail":"Database busy"}) if trouble.startswith("busy") else None
            if trouble!="none": phone.route("**/v1/overview",hold)
            phone.click("#passkey-in")
            if trouble=="none": says(phone,"Signed in to Atlas")
            elif trouble.startswith("busy"):
                says(phone,"Database busy")
                if trouble=="busy twice":      # pressing again must not forget the first key
                    phone.click("#passkey-in"); assert case.comes(lambda:len(used)>1 or phone.wait_for_timeout(20),True); says(phone,"Database busy")
            else: assert case.comes(lambda:bool(asked) or phone.wait_for_timeout(20),True)
            assert overview(url,used[-1])==200,trouble
            with phone.expect_response("**/passkeys/sign-out"): phone.click("#disconnect")
            assert case.comes(lambda:[overview(url,k) for k in set(used)],[401]*len(set(used)))==[401]*len(set(used)),trouble
            phone.remove_listener("request",seen); phone.unroute("**/v1/overview")
            if trouble=="under way": asked[0].abort()
        phone.tools.send("WebAuthn.setUserVerified",dict(authenticatorId=phone.face,isUserVerified=False))
        phone.click("#passkey-in"); says(phone,"It was cancelled or took too long")
        phone.tools.send("WebAuthn.setUserVerified",dict(authenticatorId=phone.face,isUserVerified=True)); enter(phone)
        # Removed on the desktop, the phone is out at its next request.
        pc.click("#connect"); pc.get_by_text("Phone · added").wait_for()      # added elsewhere, shown at the next refresh
        for width,theme in case.looks(pc,(360,1440)):
            assert not case.sideways(pc),(width,theme); case.picture(pc,f"passkey-devices-{width}-{theme}")
        pc.get_by_text("Remove Phone").click(); says(pc,"Phone is removed and signed out.")
        phone.click("#connect"); says(phone,"This sign-in is no longer accepted")
        phone.click("#passkey-in"); says(phone,"This passkey was not accepted")
        assert not pc.errors and not phone.errors,(pc.errors,phone.errors)
with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,ATLAS_TS_HOST=HOST,ATLAS_PASSKEYS=""), case.server(d) as url, case.browser() as b:
    with person(b,url,390) as phone:
        case.sign_in(phone,"https://"+HOST+"/"); case.section(phone,"Settings")
        assert not phone.get_by_text("Devices that can sign in").count() and phone.locator("#passkey").is_hidden()
print("Passkeys: add, sign in, refuse, remove and switched off")
