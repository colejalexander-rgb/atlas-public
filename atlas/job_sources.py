"""Read public job boards: the sources of JOB-07, asked as the older Job Search app asks them.

The hosts are fixed here. An address is never taken from an answer, and no redirect is followed. One request goes out
at a time, with a pause between. Nothing here touches the database, and no problem repeats the address asked.
"""
import asyncio, contextlib, html, json, math, re, time, urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import httpx
import outside
from adapters.jobsearch import gate, posting
from adapters.jobsearch.posting import HYBRID, ONSITE, REMOTE, Job

CLIENT = "Mozilla/5.0 (compatible; job-reader/1.0)"
JSON = "application/json, application/rss+xml"
LARGEST = 12<<20                  # bytes in one answer. A large board sends every description at once
MOST_POSTINGS = 3000              # postings read from one answer
# Lists and groups in one answer or page. A few bytes of them take a lot of memory. A large board of MOST_POSTINGS postings
# holds some tens for each, so this is several times as many as any needs.
BRACKETS = 500_000
URL,EXTERNAL,SALARY = 1000,600,500      # characters of a link, of a site's own ID and of pay in words
LONGEST = 45                      # seconds for one request in all
MOST_SOURCE,MOST_RUN = 150,1000   # requests
SPARE = 6                         # requests that one full posting of job_sites.py may take
GAP,SLOW_GAP = 1.0,2.0            # seconds between two requests. Jobicy limits quick ones
ADZUNA,ADZUNA_GAP = "api.adzuna.com",2.6      # it allows 25 requests a minute (JOB-28)
# Workday (JOB-07 v4). Every employer there is behind one front door, so all of this is shared between them
WAITS = (5,10,20,30)              # seconds before the same thing is asked again when Workday names none
MOST_WAIT = 60                    # a longer named wait is not waited out
REST = 6*3600                     # seconds that Workday is left alone after it went on refusing, or longer when it names more
CHECKED = 30*86400                # and after it answered with a check for automated visitors. Atlas does not try to get past one (FETCH-15)
WARNED_GAP = 3.0                  # seconds between two Workday requests after it first said to slow down
KEPT = 90                         # seconds an unused connection to it is kept, which is longer than any wait
DRAIN,DRAINED = 3,64<<10          # seconds and bytes spent on what comes with a refusal, so that the connection can be kept
SLOW = 450                        # seconds one source may take of one run, so that a slow one leaves time for the others. Workday and the word searches have limits of their own
LATE = "answers too slowly"
WORKDAY_MOST,WORKDAY_TIME = 600,900      # requests and seconds Workday may take of one run, waits included
SLOWED = "the site asked Atlas to slow down"
RESTS = "Workday asked Atlas to slow down"      # said of the employers that were not asked because of it
CHECKS = "Workday checks for automated visitors, so Atlas leaves it alone"
DENIED = "the site refused Atlas, so Atlas leaves it alone for 30 days"      # an employer's own careers site (JOB-29)
HTML = 400_000                    # characters of a description that are read
WORKDAY = r"[a-z0-9-]+\.wd\d+\.myworkdayjobs\.com"
SLUG = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}"
TRANSPORT = None                  # tests put pretend sites here
BAD = (ValueError,TypeError,LookupError,AttributeError,OverflowError,RecursionError)      # what a posting of another shape raises

class Trouble(Exception):
    """A source did not give a usable answer. The words are shown to the owner."""
class Gone(Trouble): pass
class Moved(Trouble): pass
class Refused(Trouble):
    """Workday said to slow down and this employer is given up for the run."""
class Checked(Refused):
    """Workday answered with a check for automated visitors."""
class Denied(Trouble):
    """An employer's own site refused Atlas, or answered with a check."""
class Limit(Trouble):
    """A limit on requests or time is reached."""
class Late(Limit):
    """One source took too long. Only its own rest waits for the next run."""
class Dropped(Exception):
    """The site closed the connection that was kept for it."""
class Stopped(Limit):
    """Nothing more is asked in this run, so what was not read yet was not reached."""

def pause(v):
    """The seconds a Retry-After asks for, up to a day."""
    try: s = float(v) if v.strip().isdigit() else (parsedate_to_datetime(v)-datetime.now(timezone.utc)).total_seconds()
    except BAD: return 0
    return min(max(s,0),86400)

def sized(data):
    """The text or bytes, unless it holds far more lists and groups than any board."""
    a,b = (b"{",b"[") if isinstance(data,bytes) else ("{","[")
    if data.count(a)+data.count(b)>BRACKETS: raise ValueError("too many lists and groups")
    return data

class Web:
    """The requests of one run."""
    def __init__(self,seconds,slow=()):
        self.began = time.monotonic()      # with the source in hand
        self.until,self.run,self.source,self.bad,self.last = self.began+seconds,0,0,0,0.0
        self.broken = 0      # job pages of the source in hand that did not answer
        self.slow,self.asked = set(slow),{}      # who asked to be left alone, and for how many seconds
        self.gaps = {}      # the pause a site's robots.txt asks for, by its host
        self.warned,self.line,self.open = False,None,None      # has Workday said to slow down, the connection to it that is kept, and the host that last answered there
        self.share,self.spent,self.resume = 0,0.0,0.0      # Workday's requests and seconds, and when it may be asked again
        self.gave_up,self.named = False,None      # of the source in hand
    def next_source(self):
        self.source = self.bad = self.broken = 0; self.began = time.monotonic()
        self.gave_up,self.named = False,None
    def in_time(self):
        """Stop reading what is long, as a request would be stopped."""
        if time.monotonic()>self.until: raise Stopped("the run took too long")
    @contextlib.contextmanager
    def one(self):
        """One posting. One of another shape is left out and counted."""
        try: yield
        except BAD: self.bad += 1
    def rows(self,found):
        self.bad += max(0,len(found)-MOST_POSTINGS)
        return found[:MOST_POSTINGS]
    def ask(self,url,params=None,body=None,accept=JSON,**more):
        host = urllib.parse.urlsplit(url).hostname
        limit = "workday" if host.endswith(".myworkdayjobs.com") else host      # they all answer behind one front door
        if limit=="workday" and "check" in self.slow: raise Stopped(CHECKS)
        if limit in self.slow: raise Stopped(RESTS if limit=="workday" else SLOWED)
        for again in range(len(WAITS)+1):
            try:
                try: code,data,retry = self.send(url,params,body,host,limit=="workday",accept,**more)
                except Dropped: code,data,retry = self.send(url,params,body,host,True,accept)      # once more, with the usual pause and limits
            except Checked:
                self.asked["check"] = CHECKED; self.slow.add("check"); self.gave_up = True; raise
            except Trouble:
                if again: self.gave_up = True      # refused, and no later answer cleared it
                raise
            wanted = pause(retry) if code in (429,503) else 0
            if code!=429 and not wanted: break
            if limit!="workday":
                if wanted: self.asked[limit] = wanted
                self.slow.add(limit); raise Trouble(SLOWED)
            self.warned,self.named = True,wanted or self.named
            if wanted>MOST_WAIT or again==len(WAITS):
                self.asked[limit] = max(wanted,REST); self.slow.add(limit); self.gave_up = True
                raise Refused(SLOWED)
            self.resume = time.monotonic()+(wanted or WAITS[again])
        if code in (401,403) and host in self.gaps: raise Denied(DENIED)
        if code in (404,410): raise Gone("there is no such board at this site")
        if 300<=code<400: raise Moved("sent Atlas to another address")
        if code!=200: raise Trouble(f"refused with status {code}")
        return data
    def send(self,url,params,body,host,workday,accept,**more):
        """One request, when its turn comes and if the run's limits allow it."""
        now = time.monotonic()
        if now>self.until: raise Stopped("the run took too long")
        if not workday and now-self.began>SLOW: raise Late(LATE)
        if self.source>=MOST_SOURCE: raise Limit("needs more requests than one run allows")
        if self.run>=MOST_RUN: raise Stopped("needs more requests than one run allows")
        gap = max(SLOW_GAP if host=="jobicy.com" else ADZUNA_GAP if host==ADZUNA else WARNED_GAP if workday and self.warned else GAP,self.gaps.get(host,0))
        wait = max(0,self.last+gap-now,self.resume-now if workday else 0)
        if now+wait>self.until: raise Stopped("the run took too long")
        if workday and (self.share>=WORKDAY_MOST or self.spent+wait>=WORKDAY_TIME): raise Stopped("Workday employers had used their share of this run")
        time.sleep(wait)
        self.source += 1; self.run += 1
        if workday: self.share += 1
        try: return self.kept(host,url,params,body,accept) if workday else outside.wait(fetch(url,params,body,accept,**more),LONGEST)
        except TimeoutError: raise Trouble("no answer in time") from None
        except (httpx.HTTPError,httpx.InvalidURL,OSError,ValueError): raise Trouble("could not be reached") from None
        finally:
            self.last = time.monotonic()
            if workday: self.spent += self.last-now
    def kept(self,host,*asked):
        """One request over the connection that is kept for Workday, so that it does not meet a new one each time (FETCH-13)."""
        if not self.line: self.line = asyncio.new_event_loop(),client(limits=httpx.Limits(max_connections=1,max_keepalive_connections=1,keepalive_expiry=KEPT))
        loop,http = self.line; http.cookies.clear()
        again,self.open = self.open==host,None
        try: out = outside.wait(answer(http,*asked,rest=drained),LONGEST,loop)
        except (httpx.RemoteProtocolError,httpx.ReadError,httpx.WriteError):
            if again: raise Dropped from None
            raise
        self.open = host; return out
    def close(self):
        """The run is over, and so is its connection."""
        if not self.line: return
        (loop,http),self.line = self.line,None
        try:
            with contextlib.suppress(Exception): outside.wait(http.aclose(),LONGEST,loop)
        finally: outside.end(loop)
    def json(self,url,params=None,body=None):
        try: return json.loads(sized(self.ask(url,params,body)))
        except (ValueError,RecursionError): raise Trouble("answer not readable") from None

class Pinned(httpx.AsyncBaseTransport):
    """Connects to one of the addresses that were checked, so that the name is not looked up again. The certificate is still
    checked against the name, and the Host header names it. Cookies stay with the name, as the client keeps the request."""
    def __init__(self,at,inner): self.at,self.inner = at,inner
    async def handle_async_request(self,request):
        name = request.url.raw_host.decode("ascii")
        for address in self.at:
            sent = httpx.Request(request.method,request.url.copy_with(host=address),headers=request.headers,stream=request.stream,extensions={**request.extensions,"sni_hostname":name})
            try: return await self.inner.handle_async_request(sent)
            except (httpx.ConnectError,httpx.ConnectTimeout):
                if address==self.at[-1]: raise
    async def aclose(self): await self.inner.aclose()
def client(cookies=None,limits=httpx.Limits(),at=None):
    """What asks. It says honestly what it is, takes no proxy from the environment and follows no redirect."""
    return httpx.AsyncClient(headers={"User-Agent":CLIENT,"Accept-Encoding":"identity"},follow_redirects=False,trust_env=False,cookies=cookies,timeout=httpx.Timeout(30,connect=10),limits=limits,transport=TRANSPORT or (Pinned(at,httpx.AsyncHTTPTransport(trust_env=False)) if at else None))
async def fetch(url,params,body,accept,visit=None,form=None,guard=False,at=None):
    """answer() over a connection of its own. Cookies are kept only in the visit that a reader gives, and that is over
    with its board."""
    async with client(visit and visit.cookies,at=at) as http: return await answer(http,url,params,body,accept,visit,form,guard=guard)
async def answer(http,url,params,body,accept,visit=None,form=None,rest=None,guard=False):
    """(status, bytes of a good answer, Retry-After). rest reads what comes with any other."""
    got = bytearray()
    async with http.stream("GET" if body is None and form is None else "POST",url,params=params,json=body,data=form,headers={"Accept":accept}) as r:
        if visit: visit.cookies = httpx.Cookies(http.cookies); visit.to = r.headers.get("location","")
        # A check for automated visitors, at an employer's own site (JOB-29). Atlas does not try to get past one.
        if guard and (r.status_code==202 or r.headers.get("cf-mitigated","").strip().lower()=="challenge" or r.headers.get("x-amzn-waf-action")): raise Denied(DENIED)
        if r.status_code!=200:
            if rest:      # Workday
                if r.headers.get("cf-mitigated","").strip().lower()=="challenge": raise Checked(CHECKS)
                await rest(r)
            return r.status_code,b"",r.headers.get("retry-after","")
        if r.headers.get("content-encoding","identity")!="identity": raise Trouble("answer not readable")   # a small packed answer can unpack to a huge one
        async for part in r.aiter_raw():
            got += part
            if len(got)>LARGEST: raise Trouble("answer too large")
    return r.status_code,bytes(got),r.headers.get("retry-after","")
async def drained(r):
    """Read what comes with a refusal, as only a connection that is read to the end can be used again. Whatever goes wrong here,
    the refusal itself is known."""
    size = 0
    with contextlib.suppress(httpx.HTTPError,OSError,TimeoutError):
        async with asyncio.timeout(DRAIN),contextlib.aclosing(r.aiter_raw()) as parts:
            async for part in parts:
                size += len(part)
                if size>DRAINED: break

# ---- Text and numbers from strangers
def word(v): return v if isinstance(v,str) else ""
def number(v):
    if isinstance(v,bool): return None
    try: n = float(v)
    except (TypeError,ValueError,OverflowError): return None
    return n if math.isfinite(n) and 0<n<1e9 else None
def plain(markup):
    """HTML as text with its paragraphs. No pattern here can be made to run for long."""
    s = html.unescape(word(markup)[:HTML])      # some sites escape twice
    s = re.sub(r"(?i)<\s*li\b[^<>]*>","\n- ",re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|p)\b[^<>]*>","\n",s))
    s = posting.closed(html.unescape(re.sub(r"<[^<>]*>"," ",s)))
    return re.sub(r"\n\s*\n+","\n\n",re.sub(r"[ \t\r\f\v]+"," ",s)).strip()
def moment(v):
    """A time as a site writes it, in ISO 8601, or None."""
    try:
        if isinstance(v,(int,float)) or word(v).isdigit(): return datetime.fromtimestamp(int(v),timezone.utc).isoformat()
        if "," in word(v): return parsedate_to_datetime(v).astimezone(timezone.utc).isoformat()
        return datetime.fromisoformat(v.replace("Z","+00:00")).isoformat()
    except (ValueError,TypeError,AttributeError,OverflowError,OSError): return None
PERIOD = re.compile(r"(?:per[- ])?(?:(\d{1,2}(?:\.\d)?) )?(semi[- ]?|bi[- ]?)?(hour|dai|day|week|month|year|annu)")
IN_A_YEAR = {("","hour"):2080,("","dai"):260,("","day"):260,("","week"):52,("bi","week"):26,("","month"):12,("semi","month"):24,("","year"):1,("","annu"):1}
def yearly(low,high,period,currency=None,hour=2080):
    """Pay by the year. The rules judge dollars a year, so a period Atlas does not know or another currency gives none: a wrong
    figure would drop the posting. Where no period is named the figures stay as they are. hour=1 leaves pay by the hour as the site
    gives it, which the rules know as such."""
    said = word(period).strip().lower(); m = PERIOD.match(said)
    times = IN_A_YEAR.get(((m[2] or "").strip(" -"),m[3])) if m else None if said else 1
    if not times or word(currency).strip().upper() not in ("","USD"): return None,None
    if m: times = hour if m[3]=="hour" else times/(float(m[1] or 1) or 1)      # "2 WEEK" is every two weeks
    return tuple(n*times if (n := number(v)) else None for v in (low,high))
def pay_words(low,high):
    if low and high and low!=high: return f"${low:,.0f}-${high:,.0f}"
    return f"${low or high:,.0f}" if low or high else None
def known(job): job.id; return job      # an ID that cannot be made fails here, with its own posting
def mode(v): return {"remote":REMOTE,"hybrid":HYBRID,"onsite":ONSITE,"on-site":ONSITE,"on_site":ONSITE}.get(word(v).lower())

# ---- Company boards. Each gives (postings, whether the board was read in full, {posting ID: where its full text is})
def greenhouse(e,web):
    slug,out = e["slug"],[]
    for j in web.rows(web.json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",dict(content="true"))["jobs"]):
        with web.one(): out.append(known(Job("greenhouse",f"{slug}:{j['id']}",e["name"],word(j.get("title")),word(j.get("absolute_url")),word((j.get("location") or {}).get("name")),plain(j.get("content")),
            j.get("first_published") or j.get("updated_at"))))
    return out,True,{}
def lever(e,web):
    slug,host = e["slug"],"api.eu.lever.co" if e.get("region")=="eu" else "api.lever.co"
    out = []
    for j in web.rows(web.json(f"https://{host}/v0/postings/{slug}",dict(mode="json"))):
        with web.one():
            cats,pay = j.get("categories") or {},j.get("salaryRange") or {}
            parts = [word(j.get("descriptionPlain")),*(f"{word(x.get('text'))}\n{plain(x.get('content'))}" for x in j.get("lists") or []),word(j.get("additionalPlain"))]
            low,high = number(pay.get("min")),number(pay.get("max"))
            said = f"{word(pay.get('currency'))} {pay_words(low,high).replace('$','')} {word(pay.get('interval'))}".strip() if low or high else None
            low,high = yearly(low,high,pay.get("interval"),pay.get("currency"),hour=1)
            out.append(known(Job("lever",f"{slug}:{j['id']}",e["name"],word(j.get("text")),word(j.get("hostedUrl")),"; ".join(filter(None,map(word,cats.get("allLocations") or [cats.get("location")]))),
                "\n\n".join(filter(None,parts)).strip(),moment(j["createdAt"]/1000) if type(j.get("createdAt")) in (int,float) else None,mode(j.get("workplaceType")),low,high,said)))
    return out,True,{}
def ashby(e,web):
    slug = e["slug"]
    out = []
    for j in web.rows(web.json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}",dict(includeCompensation="true"))["jobs"]):
        with web.one():
            if j.get("isListed") is False: continue
            pay,low,high = j.get("compensation") or {},None,None
            for c in pay.get("summaryComponents") or []:
                if c.get("compensationType")=="Salary" and any(found := yearly(c.get("minValue"),c.get("maxValue"),c.get("interval"),c.get("currencyCode"),hour=1)): low,high = found
            places = [word(j.get("location")),*(word(x.get("location")) for x in j.get("secondaryLocations") or [])]
            out.append(known(Job("ashby",f"{slug}:{j['id']}",e["name"],word(j.get("title")),word(j.get("jobUrl") or j.get("applyUrl")),"; ".join(filter(None,places)),
                word(j.get("descriptionPlain")) or plain(j.get("descriptionHtml")),moment(j.get("publishedAt")),mode(j.get("workplaceType")) or (REMOTE if j.get("isRemote") else None),
                low,high,word(pay.get("compensationTierSummary") or pay.get("scrapeableCompensationSalarySummary")) or None)))
    return out,True,{}
def smartrecruiters(e,web):
    slug,out,details,offset = e["slug"],[],{},0
    api = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
    while True:
        data = web.json(api,dict(limit=100,offset=offset)); found = data.get("content") or []
        if not offset: total = data.get("totalFound")
        for j in web.rows(found):
            with web.one():
                loc,id = j.get("location") or {},str(j["id"])
                job = Job("smartrecruiters",f"{slug}:{id}",e["name"],word(j.get("name")),f"https://jobs.smartrecruiters.com/{slug}/{urllib.parse.quote(id,safe='')}",
                    word(loc.get("fullLocation")) or ", ".join(filter(None,(word(loc.get(k)) for k in ("city","region","country")))),
                    posted_at=moment(j.get("releasedDate")),work_mode_hint=REMOTE if loc.get("remote") else HYBRID if loc.get("hybrid") else None)
                out.append(known(job))
                if re.fullmatch(SLUG,id): details[job.id] = f"{api}/{id}"
        offset += len(found)
        counted = type(total) is int
        if not found or not counted or offset>=total or offset>=1000: return out,counted and len({j.id for j in out})>=total,details
def workable(e,web):
    slug,out,details,token = e["slug"],[],{},None
    for _ in range(20):
        data = web.json(f"https://apply.workable.com/api/v3/accounts/{slug}/jobs",body=dict(query="",location=[],department=[],worktype=[],remote=[],**(dict(token=token) if token else {})))
        if not token: total = data.get("total")
        for j in web.rows(data.get("results") or []):
            with web.one():
                loc,id = j.get("location") or {},str(j["shortcode"])
                if not re.fullmatch(SLUG,id): raise ValueError
                job = Job("workable",f"{slug}:{id}",e["name"],word(j.get("title")),f"https://apply.workable.com/{slug}/j/{id}/",", ".join(filter(None,(word(loc.get(k)) for k in ("city","region","country")))),
                    posted_at=moment(j.get("published")),work_mode_hint=mode(j.get("workplace")) or (REMOTE if j.get("remote") else None))
                out.append(known(job)); details[job.id] = f"https://apply.workable.com/api/v2/accounts/{slug}/jobs/{id}"
        if not (token := data.get("nextPage")): return out,type(total) is int and len({j.id for j in out})>=total,details
    return out,False,details

def workday_board(url):
    """(host, tenant, site) of a Workday careers address, or None."""
    u = urllib.parse.urlsplit(url if "://" in url else "https://"+url)
    parts = [p for p in u.path.split("/") if p]
    if parts and re.fullmatch(r"[a-z]{2}-[A-Z]{2}",parts[0]): parts = parts[1:]      # a language, such as en-US
    if u.scheme!="https" or not re.fullmatch(WORKDAY,u.netloc) or not parts or not re.fullmatch(SLUG,parts[0]): return None
    return u.netloc,u.netloc.split(".")[0],parts[0]
def posted_ago(text):
    text = word(text).lower(); m = re.search(r"(\d{1,4})\+?\s+days?",text)
    days = 0 if "today" in text else 1 if "yesterday" in text else int(m[1]) if m else None
    return None if days is None else (datetime.now(timezone.utc)-timedelta(days=days)).date().isoformat()
def workday(e,web):
    host,tenant,site = workday_board(e["url"])
    seen,out,details,total = set(),[],{},None
    terms = e.get("search") or [""]
    for term in terms:
        for page in range(e.get("max_pages",5)):
            data = web.json(f"https://{host}/wday/cxs/{tenant}/{site}/jobs",body=dict(appliedFacets={},limit=20,offset=page*20,searchText=term))
            found = data.get("jobPostings") or []
            if not page: total = data.get("total")
            for j in web.rows(found):
                with web.one():
                    path = word(j.get("externalPath"))
                    if not path or path in seen: continue
                    if not re.fullmatch(r"/[^?#\\\s]{1,500}",path) or ".." in path: raise ValueError
                    seen.add(path)
                    loc = word(j.get("locationsText"))
                    if re.fullmatch(r"\d+\s+Locations",loc.strip(),re.I): loc = ""      # the places are only in the full posting
                    job = Job("workday",f"{tenant}:{path}",e["name"],word(j.get("title")),f"https://{host}/{site}{path}",loc,posted_at=posted_ago(j.get("postedOn")),
                        work_mode_hint=REMOTE if "remote" in (word(j.get("remoteType")) or loc).lower() else None)
                    out.append(known(job)); details[job.id] = f"https://{host}/wday/cxs/{tenant}/{site}{path}"
            if len(found)<20: break
    # Words leave postings out, and fewer than the board counts is half a board. Neither shows what has gone.
    return out,not any(t.strip() for t in terms) and type(total) is int and len(seen)>=total,details

def kind(e):
    """Which reader an employer needs. Its `ats` is the name its postings are kept under, which can be the owner's own."""
    return e.get("system") or e["ats"]
def full(job,at,web,by=None):
    """The posting with its full text, read where the list said it is."""
    return FULL[by or job.source](job,at,web) if (by or job.source) in FULL else filled(job,web.json(at))
def filled(job,data):
    """The posting with what its full page says."""
    more = dict(vars(job)); more.pop("cut")
    if job.source=="smartrecruiters":
        parts = ((data.get("jobAd") or {}).get("sections") or {}).values()
        more["description"] = "\n\n".join(f"{word(s.get('title'))}\n{plain(s.get('text'))}" for s in parts if isinstance(s,dict)).strip()
    elif job.source=="workable":
        more["description"] = "\n\n".join(plain(data.get(k)) for k in ("description","requirements","benefits") if data.get(k))
    else:
        info = data.get("jobPostingInfo") or {}
        more["description"] = plain(info.get("jobDescription"))
        if word(info.get("location")): more["location"] = "; ".join([info["location"],*map(word,info.get("additionalLocations") or [])])
        kind = word(info.get("remoteType")).lower()
        more["work_mode_hint"] = REMOTE if "remote" in kind else HYBRID if "hybrid" in kind else ONSITE if "on" in kind and "site" in kind else job.work_mode_hint
        more["posted_at"] = job.posted_at or moment(info.get("startDate"))
    return Job(**more)
def placed(job,place):
    """A board's own town says where its jobs are when the posting names no state."""
    loc = job.location.strip()
    if not place or "remote" in loc.lower() or posting.states_in(loc): return job
    job.location = f"{loc} ({place})" if loc else place
    return job

# ---- Remote boards. Only postings open to the US are kept
def open_to(where):
    if re.search(r"\b(us|usa|u\.s\.?a?\.?|united states|north america|worldwide|anywhere)\b",where,re.I): return True
    return bool(re.search(r"\bamericas\b",where,re.I)) and not re.search(r"\b(latin america|latam|south america)\b",where,re.I)
def away(source,id,company,title,url,where,markup,posted,low=None,high=None,said=None):
    where = re.sub(r"\s+"," ",where.strip(" ,;"))
    return Job(source,id,html.unescape(company),html.unescape(title),url,"Remote - "+(where or "Anywhere"),plain(markup),moment(posted),REMOTE,low,high,said or pay_words(low,high))
def once(jobs): return list({j.id:j for j in jobs}.values())

def himalayas(cfg,web):
    out = []
    for term in cfg["searches"]:
        for page in range(1,cfg.get("pages",2)+1):
            rows = web.json("https://himalayas.app/jobs/api/search",dict(q=term,country="US",page=page)).get("jobs") or []
            for x in web.rows(rows):
                with web.one():
                    id = word(x.get("guid") or x.get("applicationLink"))
                    names = [word(n) for n in x.get("locationRestrictions") or [] if word(n)]
                    us = [n for n in names if open_to(n)]
                    where = f"{us[0]} (+{len(names)-1} other countries)" if len(names)>3 and us else ", ".join(names)
                    if not id or where and not open_to(where): continue
                    out.append(known(away("himalayas",id.rstrip("/").split("/jobs/")[-1]+"@"+word(x.get("companySlug")),word(x.get("companyName")),word(x.get("title")),
                        word(x.get("applicationLink")) or id,where,x.get("description"),x.get("pubDate"),*yearly(x.get("minSalary"),x.get("maxSalary"),x.get("salaryPeriod"),x.get("currency")))))
            if len(rows)<20: break
    return once(out)
def jobicy(cfg,web):
    out = []
    for more in [{},*({"industry":i} for i in cfg.get("industries") or [])]:
        for x in web.rows(web.json("https://jobicy.com/api/v2/remote-jobs",dict(count=50 if more else 100,geo="usa",**more)).get("jobs") or []):
            with web.one():
                id,where = str(x.get("id") or ""),word(x.get("jobGeo"))
                if not id or where and not open_to(where): continue
                out.append(known(away("jobicy",id,word(x.get("companyName")),word(x.get("jobTitle")),word(x.get("url")),where,x.get("jobDescription"),x.get("pubDate"),
                    *yearly(x.get("salaryMin") or x.get("annualSalaryMin"),x.get("salaryMax") or x.get("annualSalaryMax"),x.get("salaryPeriod"),x.get("salaryCurrency")))))
    return once(out)
def remotive(cfg,web):
    out = []
    for category in cfg["categories"]:
        for x in web.rows(web.json("https://remotive.com/api/remote-jobs",dict(category=category)).get("jobs") or []):
            with web.one():
                id,where,pay = str(x.get("id") or ""),word(x.get("candidate_required_location")),word(x.get("salary")).strip()[:500]
                if not id or where and not open_to(where): continue
                low,high,_ = gate.parse_salary(pay) if pay else (None,None,None)
                out.append(known(away("remotive",id,word(x.get("company_name")),word(x.get("title")),word(x.get("url")),where,x.get("description"),x.get("publication_date"),low,high,pay or None)))
    return once(out)
def weworkremotely(cfg,web):
    out = []
    for category in cfg["categories"]:
        text = web.ask(f"https://weworkremotely.com/categories/{category}.rss").decode("utf-8","replace")
        if "<rss" not in text[:1000]: raise ValueError
        for item in (part.split("</item>")[0] for part in web.rows(text.split("<item>",MOST_POSTINGS+1)[1:])):
            with web.one():
                def tag(name):
                    start,end = item.find(f"<{name}>"),item.find(f"</{name}>")
                    v = item[start+len(name)+2:end].strip() if 0<=start<end else ""
                    return html.unescape(v[9:-3] if v.startswith("<![CDATA[") else v).strip()
                link = tag("link") or tag("guid")
                where = ", ".join(filter(None,map(tag,("region","state","country"))))
                if not link or where and not open_to(where): continue
                company,_,title = tag("title").partition(": ")
                if not title: company,title = "",tag("title")
                out.append(known(away("weworkremotely",link.rstrip("/").rsplit("/",1)[-1],company.strip(),title.strip(),link,where,tag("description"),tag("pubDate"))))
    return once(out)

COMPANY = dict(greenhouse=greenhouse,lever=lever,ashby=ashby,smartrecruiters=smartrecruiters,workable=workable,workday=workday)
REMOTE_BOARDS = dict(himalayas=himalayas,jobicy=jobicy,remotive=remotive,weworkremotely=weworkremotely)
LABELS = dict(himalayas="Himalayas",jobicy="Jobicy",remotive="Remotive",weworkremotely="We Work Remotely")
FULL,SCOPE,CHECK = {},{},{}      # what job_sites.py adds: how a full posting is read, scope() and the check of an address
def readable(e):
    """A list saved before Atlas read this site can hold an address that no board there has."""
    try: return kind(e) in COMPANY and not (kind(e) in CHECK and CHECK[kind(e)](e))
    except ValueError: return False
def alone(e,companies):
    """Whether the scope of this employer holds no other employer's postings. Otherwise a full read of one shows nothing
    about the other's."""
    if kind(e) not in CHECK: return True
    start,others = scope(e)[1],[]
    for o in companies:
        if o["ats"]==e["ats"]:
            with contextlib.suppress(ValueError,TypeError): others.append(scope(o)[1])      # one without an address has none
    return sum(o.startswith(start) or start.startswith(o) for o in others)<2
def scope(e):
    """(column, the start of its values) of the postings one company board gave."""
    if kind(e) in SCOPE: return SCOPE[kind(e)](e)
    if e["ats"]!="workday": return "external_id",e["slug"]+":"
    host,_,site = workday_board(e["url"])
    return "url",f"https://{host}/{site}/"
