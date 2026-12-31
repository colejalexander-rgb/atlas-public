"""LinkedIn and Indeed, searched by words through JobSpy. JOB-10. Off unless ATLAS_JOBSPY=on beside ATLAS_JOB_FETCH=on.

JobSpy is outside code that makes its own requests, so it runs in a container of its own, by word_search_child.py. That
one has nothing of Atlas's: no settings, no sign-ins, no records and no network. word_search_way.py is the line to it and
its one way out. Here are the limits, whose turn it is, and what a found row means as a posting. job_fetch.py judges and
keeps it like any other. A search by words never shows what has gone.
"""
import json, math, os, re, subprocess, sys, threading
from pathlib import Path
import core, job_sources as sources
from adapters.jobsearch import posting
from adapters.jobsearch.posting import REMOTE, Job
from job_sources import Gone, Limit, Refused, Trouble, word
from word_search_way import LINE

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
MOST_SAID = 16<<20                # bytes of all its answers in one run
BRACKETS = 20_000                 # lists and groups in one answer
TEXT,WORDS = 50_000,500           # characters of a description, and of a title, company or place, that are kept
MOST_LEFT = 1000                  # postings of one search that the program says it could not read
CONNECT,LATE = 15,30              # seconds until the line stands, and that an answer may be late
OVERLAP = 24                      # hours asked for again, so that nothing falls between two searches
SOCKET = "/words/search.sock"     # in the folder that atlas/compose.words.yaml shares with the program
WAY = [sys.executable,"-I","-B",str(Path(__file__).with_name("word_search_way.py"))]
NEEDED = ("PATH","SYSTEMROOT","TEMP","TMP")
ABSENT = "the program for LinkedIn and Indeed is not running"
WHY = dict(refused=sources.SLOWED,limit="needs more requests than one run allows",time="took more time than one run allows",much="sent more than one run allows",moved="sent Atlas to another address",gone="there is no such page at this site",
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

class Program:
    """JobSpy, running apart for one site in one run. What it says is taken like a page from a stranger, and reaches Atlas only
    through the small process of word_search_way.py, which can be killed whatever the program does to it."""
    def __init__(self,site,web):
        self.site,self.name,self.web,self.asked,self.over = site,SITES[site],web,0,None; self.failed,self.unread,self.opened,self.taken = 0,False,0,0
        seconds,self.most = min(TIME,web.until-sources.time.monotonic()),min(MOST[self.name],sources.MOST_RUN-web.run); self.until = sources.time.monotonic()+seconds
        try: self.run = subprocess.Popen([*WAY,SOCKET,self.name,str(self.most),str(seconds)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={k:v for k in NEEDED if (v := os.environ.get(k))})
        except OSError: raise Trouble(ABSENT) from None
        try:
            if self.within(CONNECT,lambda:self.run.stdout.readline(9))!=b"ready\n": raise Trouble(ABSENT)
            said = self.ask(dict(site=self.name,gap=PAUSE[self.name],most=self.most,seconds=seconds))
            if said["end"]!="ok": raise Trouble(WHY.get(said["end"],WHY["unreadable"]))
        except BaseException: self.close(); raise
    def within(self,seconds,work):
        """What work gives, or None when that took longer. The process is dead then, so nothing here waits for it."""
        timer = threading.Timer(seconds,self.run.kill); timer.start()
        try: return work()
        except (OSError,ValueError,RecursionError): return None
        finally: timer.cancel()
    def ask(self,task):
        """The program's answer to one task. One that takes too long, says too much or answers oddly is left."""
        left = self.until-sources.time.monotonic()
        if left<=0 or self.taken>=MOST_SAID: self.over = "time" if left<=0 else "much"; return dict(end=self.over)
        said = self.within(min(ANSWER,left+LATE),lambda:self.exchange(task))
        if said is None:
            # What it asked is unknown, so the site counts as asked.
            self.over = "unreadable"; self.count(self.asked+1); self.close(); raise Trouble("JobSpy stopped without an answer")
        self.over = said.get("over"); self.count(said.get("asked",0))
        if self.over=="refused": self.web.asked[self.site] = REST
        return said
    def exchange(self,task):
        self.run.stdin.write(json.dumps(task).encode()+b"\n"); self.run.stdin.flush()
        self.opened = int(self.run.stdout.readline(9)); line = self.run.stdout.readline(LINE); self.taken += len(line)
        # Few bytes can stand for a lot of memory when they are all brackets.
        if not line.endswith(b"\n") or line.count(b"{")+line.count(b"[")>BRACKETS: return None
        return self.agreed(json.loads(line))
    def agreed(self,said):
        """The answer if it has the agreed shape, or None. Its postings are looked at one by one later, in made()."""
        if not isinstance(said,dict) or not isinstance(said.get("end"),str) or not isinstance(said.get("over"),(str,type(None))): return None
        asked,left = said.get("asked",0),said.get("left",0)
        if type(asked) is not int or type(left) is not int or not 0<=left<=MOST_LEFT or not 0<=asked<=self.most: return None
        return said if isinstance(said.get("jobs",[]),list) and isinstance(said.get("job",{}),dict) else None
    def count(self,asked):
        """What it says it asked, or the connections Atlas opened for it, whichever is more."""
        asked = max(asked,self.opened,self.asked); self.web.source += asked-self.asked; self.web.run += asked-self.asked; self.asked = asked
    def close(self):
        """The other side ends the program as soon as the line is gone."""
        self.run.kill(); self.run.wait()
        for pipe in (self.run.stdin,self.run.stdout):
            try: pipe.close()
            except OSError: pass      # what was still to be written to a stopped process
    def full(self,job):
        """The posting with its full text."""
        if self.over: raise (Refused if self.over=="refused" else Limit)(WHY.get(self.over,WHY["unreadable"]))
        try: said = self.ask(dict(full=job.external_id.removeprefix("li-")))
        except Trouble as error: raise Limit(str(error)) from None
        if said["end"]=="gone": self.failed = 0; raise Gone(WHY["gone"])
        if self.over: return self.full(job)      # says why
        text = sources.plain(word(said.get("job",{}).get("description"))[:TEXT]) if said["end"]=="ok" else ""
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
        self.later,self.closing = [],False      # postings the reader wants to have again at the end, while the program still runs, and whether that has begun
    def full(self,job): return self.program.full(job)
    def __iter__(self):
        if self.site in self.web.slow: raise Trouble(sources.SLOWED)
        tried,whole = self.cfg["tried"],self.cfg["whole"]
        before_all = dict(whole); self.program,read,failed = Program(self.site,self.web),False,0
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
                if end in ("limit","time","much") and (asked or not self.program.asked):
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
            if self.later:
                self.closing,self.program.unread = True,False
                yield from self.later
                if self.program.over or self.program.unread: whole.clear(); whole.update(before_all)      # asked as far back again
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
    part = lambda name:word(row.get(name))[:WORDS]
    job = Job(site,id,part("company"),part("title"),link(row.get("job_url_direct")) or link(row.get("job_url")),part("location"),sources.plain(word(row.get("description"))[:TEXT]),
        sources.moment(row.get("date_posted")),REMOTE if row.get("is_remote") is True else None,home_search=bool(where) and home in posting.loose_states(where),**paid(row))
    if not job.title.strip(): raise ValueError
    return sources.known(job)
