"""LinkedIn and Indeed, searched by words through JobSpy. JOB-10. Off unless ATLAS_JOBSPY=on beside ATLAS_JOB_FETCH=on.

JobSpy is outside code that makes its own requests, so it runs in a container of its own, by word_search_child.py. That
one has nothing of Atlas's: no settings, no sign-ins, no records and no network. Here are its one way out, the limits,
whose turn it is, and what a found row means as a posting. job_fetch.py judges and keeps it like any other. A search by words never shows what has gone.
"""
import json, math, os, re, socket, threading
import core, job_sources as sources
from adapters.jobsearch import posting
from adapters.jobsearch.posting import REMOTE, Job
from gate_relay import carry
from job_sources import Gone, Limit, Refused, Trouble, word

# The names the older app gives these sites, so that both apps give a posting the same ID.
SITES = {"jobspy-linkedin":"linkedin","jobspy-indeed":"indeed"}
LABELS = {"jobspy-linkedin":"LinkedIn","jobspy-indeed":"Indeed"}
GAP = 20*3600                     # seconds between two runs that ask a site: about once a day
REST = 86400                      # seconds a site is left alone after it refused, whatever wait it names
PAUSE = dict(linkedin=5.0,indeed=3.0)      # seconds between two requests
MOST = dict(linkedin=80,indeed=60)         # requests in one run
RESULTS = dict(linkedin=50,indeed=100)     # postings of one search, whatever the owner's list says
TIME = 720                        # seconds for one site in one run
ANSWER = 300                      # seconds for one search. Its pages each have a pause
IN_A_ROW = 3                      # postings that could not be read in full, one after another, before a site is left for the run
LINE = 6<<20                      # bytes in one answer of the program. Atlas has little memory
MOST_LEFT = 1000                  # postings of one search that the program says it could not read
CONNECT,LATE = 15,30              # seconds to open a connection, and that the program may be late
OVERLAP = 24                      # hours asked for again, so that nothing falls between two searches
SOCKET = "/words/search.sock"     # in the folder that atlas/compose.words.yaml shares with the program
HOST = dict(linkedin="www.linkedin.com",indeed="apis.indeed.com")
WHY = dict(refused=sources.SLOWED,limit="needs more requests than one run allows",moved="sent Atlas to another address",gone="there is no such page at this site",
    unreachable="could not be reached",unreadable="answer not readable",missing="JobSpy is not installed")
YEAR = dict(yearly=1,monthly=12,weekly=52,daily=260,hourly=2080)
EACH = dict(monthly=" a month",weekly=" a week",daily=" a day",hourly=" an hour")

def allowed(): return os.environ.get("ATLAS_JOBSPY")=="on"
def planned(searches):
    """[(name shown, site, its settings)] as in job_fetch, with only the searches meant for that site."""
    cfg = searches.get("jobspy") if allowed() else None
    if not cfg: return []
    out = []
    for site,name in SITES.items():
        mine = [dict(s,results=min(s["results_wanted"] or cfg["results_wanted"],RESULTS[name]),hours=s["hours_old"] or cfg["hours_old"]) for s in cfg["searches"] if name in (s["sites"] or cfg["sites"])]
        if mine: out.append((LABELS[site],site,dict(searches=mine)))
    return out
def key(s): return core.digest(json.dumps([s["term"],s["remote"],s["location"],s["distance"]]))[:16]

class Way:
    """The program's one way out. It has no network, so Atlas opens each connection for it, to its one site alone, and
    carries the bytes. They are sealed: the program checks the site's certificate itself. The program gets an end of a
    pair of sockets, never the connection to the site, which it could point elsewhere."""
    def __init__(self,name,most,until):
        self.host,self.most,self.until,self.open,self.lock,self.shut = HOST[name],most,until,[],threading.Lock(),False
        self.mine,self.theirs = socket.socketpair(); self.hold(self.mine)
        threading.Thread(target=self.serve,daemon=True).start()
    def hold(self,*sockets):
        with self.lock:
            if self.shut: raise OSError
            self.open.extend(sockets)
    def serve(self):
        """One byte asks for a connection. The answer is one byte, with the program's end of it when it could be opened."""
        try:
            while self.mine.recv(1):
                if self.most<=0 or sources.time.monotonic()>=self.until: self.mine.sendall(b"n"); continue
                self.most -= 1
                try: site = dial(self.host)
                except OSError: self.mine.sendall(b"n"); continue
                here,there = socket.socketpair()
                with there:
                    try: self.hold(site,here)
                    except OSError: site.close(); here.close(); return
                    for pair in ((site,here),(here,site)): threading.Thread(target=carry,args=pair,daemon=True).start()
                    socket.send_fds(self.mine,[b"y"],[there.fileno()])
        except OSError: pass      # closed
    def close(self):
        with self.lock: self.shut,found,self.open = True,self.open,[]
        for s in (*found,self.theirs):
            try: s.shutdown(socket.SHUT_RDWR)      # wakes whoever waits for it
            except OSError: pass
            s.close()
def dial(host): site = socket.create_connection((host,443),CONNECT); site.settimeout(None); return site

class Program:
    """JobSpy, running apart for one site in one run. What it says is taken like a page from a stranger."""
    def __init__(self,site,web):
        self.site,self.name,self.web,self.asked,self.over = site,SITES[site],web,0,None; self.failed,self.unread = 0,False
        seconds,most = min(TIME,web.until-sources.time.monotonic()),min(MOST[self.name],sources.MOST_RUN-web.run)
        self.most,self.until = most,sources.time.monotonic()+seconds; self.line = socket.socket(socket.AF_UNIX); self.way = Way(self.name,most,self.until)
        try:
            self.line.settimeout(CONNECT); self.line.connect(SOCKET); self.line.settimeout(None)
            socket.send_fds(self.line,[b"w"],[self.way.theirs.fileno()]); self.said = self.line.makefile("rb")
        except OSError: self.line.close(); self.way.close(); raise Trouble("the program for LinkedIn and Indeed is not running") from None
        self.way.theirs.close()
        try: said = self.ask(dict(site=self.name,gap=PAUSE[self.name],most=most,seconds=seconds))
        except Trouble: self.close(); raise
        if said["end"]!="ok": self.close(); raise Trouble(WHY.get(said["end"],WHY["unreadable"]))
    def ask(self,task):
        """The program's answer to one task. One that takes too long, says too much or answers oddly is left."""
        timer = threading.Timer(min(ANSWER,max(1,self.until+LATE-sources.time.monotonic())),self.hang_up); timer.start()
        try:
            self.line.sendall(json.dumps(task).encode()+b"\n")
            line = self.said.readline(LINE)
            said = self.agreed(json.loads(line)) if line.endswith(b"\n") else None
        except (OSError,ValueError,RecursionError): said = None
        finally: timer.cancel()
        if said is None:
            # What it asked is unknown, so the site counts as asked.
            self.over = "unreadable"; self.count(self.asked+1); self.close(); raise Trouble("JobSpy stopped without an answer")
        self.over = said.get("over"); self.count(said.get("asked",0))
        if self.over=="refused": self.web.asked[self.site] = REST
        return said
    def agreed(self,said):
        """The answer if it has the agreed shape, or None. Its postings are looked at one by one later, in made()."""
        if not isinstance(said,dict) or not isinstance(said.get("end"),str) or not isinstance(said.get("over"),(str,type(None))): return None
        asked,left = said.get("asked",0),said.get("left",0)
        if type(asked) is not int or type(left) is not int or not 0<=left<=MOST_LEFT or "asked" in said and not self.asked<=asked<=self.most: return None
        return said if isinstance(said.get("jobs",[]),list) and isinstance(said.get("job",{}),dict) else None
    def count(self,asked):
        self.web.source += asked-self.asked; self.web.run += asked-self.asked; self.asked = asked
    def hang_up(self):
        try: self.line.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    def close(self):
        """The other side ends the program as soon as the line is gone."""
        self.hang_up(); self.said.close(); self.line.close(); self.way.close()
    def full(self,job):
        """The posting with its full text."""
        if self.over: raise (Refused if self.over=="refused" else Limit)(WHY.get(self.over,WHY["unreadable"]))
        try: said = self.ask(dict(full=job.external_id.removeprefix("li-")))
        except Trouble as error: raise Limit(str(error)) from None
        if said["end"]=="gone": self.failed = 0; raise Gone(WHY["gone"])
        if self.over: return self.full(job)      # says why
        text = sources.plain(said["job"]["description"]) if said["end"]=="ok" else ""
        if not text:      # left out and counted, and its search is asked as far back again
            self.failed += 1; self.unread = True
            if self.failed==IN_A_ROW: self.over = said["end"] if said["end"]!="ok" else "unreadable"; return self.full(job)
            raise ValueError
        self.failed,pay = 0,paid(said["job"])
        return Job(**{**{k:v for k,v in vars(job).items() if k!="cut"},**pay,"description":text})

class Found:
    """The postings of one site, search by search, so that those of one are read in full before the next is asked. After
    the last one, `cut` says why it stopped early, or None."""
    def __init__(self,site,cfg,web,home,details):
        self.site,self.cfg,self.web,self.home,self.details,self.cut,self.program = site,cfg,web,home,details,None,None
    def full(self,job): return self.program.full(job)
    def __iter__(self):
        if self.site in self.web.slow: raise Trouble(sources.SLOWED)
        tried,whole = self.cfg["tried"],self.cfg["whole"]
        self.program,read,failed = Program(self.site,self.web),False,0
        try:
            # The search that waited longest comes first, so that a refusal or a limit never leaves the same ones out.
            for s in sorted(self.cfg["searches"],key=lambda s:tried.get(key(s),0)):
                begun,k = core.now(),key(s)
                hours = min(s["hours"],math.ceil(max(0,begun-whole[k])/3600)+OVERLAP) if k in whole else s["hours"]
                before,asked,self.program.unread = tried.get(k),self.program.asked,False
                tried[k] = begun
                try: said = self.program.ask({**{n:s[n] for n in ("term","remote","location","distance","results")},"hours":hours})
                except Trouble as error: self.cut = str(error); break
                rows = said.get("jobs") if isinstance(said.get("jobs"),list) else []
                self.web.bad += said.get("left",0)
                for row in rows[:s["results"]]:
                    with self.web.one():
                        job = made(self.site,row,s,self.home)
                        if not job.description and self.site=="jobspy-linkedin": self.details[job.id] = None
                        yield job
                end = said["end"] if said["end"]!="ok" else self.program.over      # also refused while a posting of this search was read in full
                # What a limit cut off comes first next time. Not the run's first search: one too large must not stay in front for good.
                if end=="limit" and (asked or not self.program.asked):
                    if before is None: del tried[k]
                    else: tried[k] = before
                read = read or not end or bool(rows)
                if not end:
                    # One cut off at the most postings counts as full: otherwise the same ones would fill it every day.
                    if not self.program.unread: whole[k] = begun
                    failed = 0; continue
                self.cut,failed = WHY.get(end,WHY["unreadable"]),failed+1
                if self.program.over or end=="unreachable" or failed==2: break
            if not read: raise Trouble(self.cut)
        finally: self.program.close()

def paid(row):
    """Pay for a year, whatever the site pays by. Another currency is no pay that the rules can judge."""
    by,low,high = row.get("interval"),sources.number(row.get("min_amount")),sources.number(row.get("max_amount"))
    if by not in YEAR or row.get("currency") not in ("USD",None) or not (low or high): return {}
    # Outside what the rules take for a year's pay it is a mistake or in thousands. They read the posting's own text then.
    if not all(15000<=v*YEAR[by]<=600000 for v in (low,high) if v): return {}
    each = lambda v:f"${v:,.2f}".removesuffix(".00")
    said = f"{each(low)}-{each(high)}" if low and high and low!=high else each(low or high)
    return dict(salary_min=low and low*YEAR[by],salary_max=high and high*YEAR[by],salary_text=said+EACH.get(by,""))
def link(v): return v if word(v).startswith("https://") and len(v)<=sources.URL else ""
def made(site,row,s,home):
    """A row of JobSpy as the older app reads it."""
    id = word(row.get("id"))
    if not re.fullmatch(r"li-\d{1,30}" if site=="jobspy-linkedin" else r"in-[0-9a-zA-Z]{1,60}",id): raise ValueError
    where = s["remote"] and s["location"]
    job = Job(site,id,word(row.get("company")),word(row.get("title")),link(row.get("job_url_direct")) or link(row.get("job_url")),word(row.get("location")),sources.plain(row.get("description")),
        sources.moment(row.get("date_posted")),REMOTE if row.get("is_remote") is True else None,home_search=bool(where) and home in posting.loose_states(where),**paid(row))
    if not job.title.strip(): raise ValueError
    return sources.known(job)
