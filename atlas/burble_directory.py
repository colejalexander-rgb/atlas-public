"""Load boards to pick from (BURBLE-05): a public directory of names and numbers, read when the owner asks for it.

Fourway Solutions keeps it. It states no terms, so no copy is in this repository: each Atlas reads the page for its own
owner. One fixed page is asked for, the same for everybody, and never Burble itself. The names were written by a
stranger and are only text. Only a number goes into an address, and the page of Atlas makes that one.
"""
import json, logging, os, re, ssl, threading
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import certifi, httpx
from fastapi import APIRouter, Header
import core, outside
from core import Request, authenticate, fail, store
from settings import database

router = APIRouter(prefix="/v1/burble/directory")
FROM = "https://www.fourway.org/dzlist.html"
CLIENT = "directory-reader/1.0"
BOARD = re.compile(r"https://dzm\.burblesoft\.com/(?:jmp|jumper_manifest_public)\?dz_id=([1-9][0-9]{0,15})")
LARGEST,LONGEST = 1<<20,20        # bytes of the page, and seconds for all of it
FRESH,AGAIN = 3600,60             # seconds without asking after a page that could be read, and after one that could not
LEAST,MOST,NAME = 50,5000,150     # drop zones in a list that can be true, and the letters of a name
TRANSPORT = None                  # tests put a pretend directory here
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)

_asking,_failed = threading.Lock(),{}      # {"at", "why"} of the last try, while it failed

# The directory's server leaves out the middle one of its certificates, which a browser would look up by itself. This is that
# one, public, by Sectigo, good until 2036. It only completes the chain: the chain still has to end at a root Atlas trusts.
MIDDLE = """-----BEGIN CERTIFICATE-----
MIIGTDCCBDSgAwIBAgIQOXpmzCdWNi4NqofKbqvjsTANBgkqhkiG9w0BAQwFADBf
MQswCQYDVQQGEwJHQjEYMBYGA1UEChMPU2VjdGlnbyBMaW1pdGVkMTYwNAYDVQQD
Ey1TZWN0aWdvIFB1YmxpYyBTZXJ2ZXIgQXV0aGVudGljYXRpb24gUm9vdCBSNDYw
HhcNMjEwMzIyMDAwMDAwWhcNMzYwMzIxMjM1OTU5WjBgMQswCQYDVQQGEwJHQjEY
MBYGA1UEChMPU2VjdGlnbyBMaW1pdGVkMTcwNQYDVQQDEy5TZWN0aWdvIFB1Ymxp
YyBTZXJ2ZXIgQXV0aGVudGljYXRpb24gQ0EgRFYgUjM2MIIBojANBgkqhkiG9w0B
AQEFAAOCAY8AMIIBigKCAYEAljZf2HIz7+SPUPQCQObZYcrxLTHYdf1ZtMRe7Yeq
RPSwygz16qJ9cAWtWNTcuICc++p8Dct7zNGxCpqmEtqifO7NvuB5dEVexXn9RFFH
12Hm+NtPRQgXIFjx6MSJcNWuVO3XGE57L1mHlcQYj+g4hny90aFh2SCZCDEVkAja
EMMfYPKuCjHuuF+bzHFb/9gV8P9+ekcHENF2nR1efGWSKwnfG5RawlkaQDpRtZTm
M64TIsv/r7cyFO4nSjs1jLdXYdz5q3a4L0NoabZfbdxVb+CUEHfB0bpulZQtH1Rv
38e/lIdP7OTTIlZh6OYL6NhxP8So0/sht/4J9mqIGxRFc0/pC8suja+wcIUna0HB
pXKfXTKpzgis+zmXDL06ASJf5E4A2/m+Hp6b84sfPAwQ766rI65mh50S0Di9E3Pn
2WcaJc+PILsBmYpgtmgWTR9eV9otfKRUBfzHUHcVgarub/XluEpRlTtZudU5xbFN
xx/DgMrXLUAPaI60fZ6wA+PTAgMBAAGjggGBMIIBfTAfBgNVHSMEGDAWgBRWc1hk
lfmSGrASKgRieaFAFYghSTAdBgNVHQ4EFgQUaMASFhgOr872h6YyV6NGUV3LBycw
DgYDVR0PAQH/BAQDAgGGMBIGA1UdEwEB/wQIMAYBAf8CAQAwHQYDVR0lBBYwFAYI
KwYBBQUHAwEGCCsGAQUFBwMCMBsGA1UdIAQUMBIwBgYEVR0gADAIBgZngQwBAgEw
VAYDVR0fBE0wSzBJoEegRYZDaHR0cDovL2NybC5zZWN0aWdvLmNvbS9TZWN0aWdv
UHVibGljU2VydmVyQXV0aGVudGljYXRpb25Sb290UjQ2LmNybDCBhAYIKwYBBQUH
AQEEeDB2ME8GCCsGAQUFBzAChkNodHRwOi8vY3J0LnNlY3RpZ28uY29tL1NlY3Rp
Z29QdWJsaWNTZXJ2ZXJBdXRoZW50aWNhdGlvblJvb3RSNDYucDdjMCMGCCsGAQUF
BzABhhdodHRwOi8vb2NzcC5zZWN0aWdvLmNvbTANBgkqhkiG9w0BAQwFAAOCAgEA
YtOC9Fy+TqECFw40IospI92kLGgoSZGPOSQXMBqmsGWZUQ7rux7cj1du6d9rD6C8
ze1B2eQjkrGkIL/OF1s7vSmgYVafsRoZd/IHUrkoQvX8FZwUsmPu7amgBfaY3g+d
q1x0jNGKb6I6Bzdl6LgMD9qxp+3i7GQOnd9J8LFSietY6Z4jUBzVoOoz8iAU84OF
h2HhAuiPw1ai0VnY38RTI+8kepGWVfGxfBWzwH9uIjeooIeaosVFvE8cmYUB4TSH
5dUyD0jHct2+8ceKEtIoFU/FfHq/mDaVnvcDCZXtIgitdMFQdMZaVehmObyhRdDD
4NQCs0gaI9AAgFj4L9QtkARzhQLNyRf87Kln+YU0lgCGr9HLg3rGO8q+Y4ppLsOd
unQZ6ZxPNGIfOApbPVf5hCe58EZwiWdHIMn9lPP6+F404y8NNugbQixBber+x536
WrZhFZLjEkhp7fFXf9r32rNPfb74X/U90Bdy4lzp3+X1ukh1BuMxA/EEhDoTOS3l
7ABvc7BYSQubQ2490OcdkIzUh3ZwDrakMVrbaTxUM2p24N6dB+ns2zptWCva6jzW
r8IWKIMxzxLPv5Kt3ePKcUdvkBU/smqujSczTzzSjIoR5QqQA6lN1ZRSnuHIWCvh
JEltkYnTAH41QJ6SAWO66GrrUESwN/cgZzL4JLEqz1Y=
-----END CERTIFICATE-----
"""

class Trouble(Exception):
    """The directory gave no usable list. The words are shown to the owner."""

# ─── Reading the page ────────────────────────────────────────────────────────
class Rows(HTMLParser):
    """(text, links) of each table row. A page may leave out the end of a cell or a row."""
    def __init__(self): super().__init__(convert_charrefs=True); self.rows,self.all = [],[]
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.rows.append(([],[]))
        elif tag in ("td","th") and self.rows: self.rows[-1][0].append("")
        elif tag=="a" and self.rows: self.rows[-1][1].append(dict(attrs).get("href") or "")
    def handle_data(self,data):
        self.all.append(data)
        if self.rows and self.rows[-1][0]: self.rows[-1][0][-1] += data
def read(page):
    """(the day the page says it was made or None, [[number, name]]) by name. A row counts only with one link to a board."""
    try: text = page.decode("utf-8")
    except UnicodeDecodeError: text = page.decode("cp1252","replace")
    p = Rows(); p.feed(text); p.close(); out = {}
    for cells,links in p.rows:
        m = BOARD.fullmatch(links[0].strip()) if len(links)==1 else None
        name = " ".join("".join(x if x.isprintable() else " " for x in cells[0]).split())[:NAME].strip() if cells else ""
        if m and name and int(m[1])<2**53: out.setdefault(int(m[1]),name)
    if not LEAST<=len(out)<=MOST: raise Trouble("the page no longer looks like a whole list of load boards")
    day = re.search(r"VERSION:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})(?![0-9])"," ".join(p.all))
    try: day = date.fromisoformat(day[1]).isoformat()
    except (TypeError,ValueError): day = None      # none is given, or there is no such day
    return day,sorted(([id,name] for id,name in out.items()),key=lambda r:(r[1].casefold(),r[0]))

# ─── The one request ─────────────────────────────────────────────────────────
def trust():
    """The usual checks of a certificate and its name, with the missing middle one at hand."""
    c = ssl.create_default_context(cafile=certifi.where()); c.load_verify_locations(cadata=MIDDLE)
    c.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN      # from Python 3.13 on, the middle one would else count as a root
    return c
async def ask():
    async with httpx.AsyncClient(headers={"User-Agent":CLIENT,"Accept":"text/html","Accept-Encoding":"identity"},verify=trust(),trust_env=False,follow_redirects=False,timeout=LONGEST,transport=TRANSPORT) as http, http.stream("GET",FROM) as r:
        if r.is_redirect: raise Trouble("it sent Atlas to another address")
        if r.status_code!=200: raise Trouble(f"it answered with status {r.status_code}")
        if r.headers.get("content-encoding","identity")!="identity": raise Trouble("its answer could not be read")      # a small packed answer can unpack to a huge one
        got = bytearray()
        async for part in r.aiter_raw():
            got += part
            if len(got)>LARGEST: raise Trouble("its page is too large")
        return bytes(got)

# ─── What is kept ────────────────────────────────────────────────────────────
def file(): return Path(database()).with_name("burble-directory.json")
def held():
    """dict(at, day, rows), or None. A damaged file means that the owner asks again."""
    try:
        d = json.loads(file().read_text("utf-8")); rows = d["rows"]
        whole = isinstance(d["at"],(int,float)) and (d["day"] is None or isinstance(d["day"],str)) and isinstance(rows,list) and all(type(id) is int and isinstance(name,str) for id,name in rows)
        return dict(at=d["at"],day=d["day"],rows=rows) if whole else None
    except (OSError,ValueError,LookupError,TypeError,RecursionError): return None
def keep(new):
    beside = file().with_suffix(".new")
    try: beside.write_text(json.dumps(new),"utf-8"); os.replace(beside,file())
    finally: beside.unlink(missing_ok=True)
def get():
    """The list, asked for now unless the last try was a moment ago. The one held stays unless the new one is whole."""
    now,have = core.now(),held()
    if have and 0<=now-have["at"]<FRESH: return have      # a request that is sent twice asks once
    if _failed and 0<=now-_failed["at"]<AGAIN: raise Trouble(_failed["why"]+". Wait a minute before the next try")
    try:
        day,rows = read(outside.wait(ask(),LONGEST))
        if have and len(rows)<len(have["rows"])/2: raise Trouble("it lists far fewer drop zones than the list Atlas has")
    except TimeoutError: why = "it did not answer in time"
    except (httpx.HTTPError,OSError): why = "it could not be reached, or its certificate could not be checked"
    except Trouble as error: why = str(error)
    else:
        new = dict(at=now,day=day,rows=rows)
        try: keep(new); _failed.clear(); return new
        except OSError: why = "the list could not be kept on this computer"
    _failed.update(at=now,why=why); raise Trouble(why)

@router.get("")
def show(authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner")
    return held() or dict(at=None,day=None,rows=[])
@router.post("")
def fetch(req:Request,authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner")      # the database is free while the directory answers
    if not _asking.acquire(blocking=False): fail(503,"Atlas is asking for the directory already")
    try: return get()
    except Trouble as error: fail(503,f"The directory was not read: {error}")
    finally: _asking.release()
