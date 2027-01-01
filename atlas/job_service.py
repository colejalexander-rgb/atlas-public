"""The employers that Atlas may not read at their own site, asked for at Adzuna instead. JOB-28. Off without a key of the owner's.

Adzuna is a job search service. It gives the owner a free key and allows its use for a personal job search. Workday answers
Atlas with a check for automated visitors, and Atlas leaves it alone (FETCH-15). So Adzuna is asked about those employers, by
name and about once a day. It sees their names, the key and the home's internet address, and nothing else of the owner's.
It gives only the start of a posting's text. job_fetch.py judges and keeps a posting like any other, and says so on it.
"""
import logging, os, re, urllib.parse
import core, job_sources as sources
from adapters.jobsearch import local, posting
from adapters.jobsearch.posting import Job
from job_sources import Trouble, number, plain, word

for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)      # at INFO they write each address, and the key is in it
SITE,LABEL = "adzuna","Adzuna"
HOST = sources.ADZUNA
GAP = 20*3600                     # seconds between two runs that ask it: about once a day
MOST = 65                         # requests in one run. A free key has about 250 a day, 1,000 a week and 2,500 a month
ROWS,PAGES,DAYS = 50,3,30         # postings on a page, pages of one employer, and how old a posting may be
START = local.ONLY_START
REFUSED = ("refused with status 401","refused with status 403")
LINK = re.compile(r"(www\.)?adzuna\.com")

def key(): return [os.environ.get(n,"").strip() for n in ("ATLAS_ADZUNA_ID","ATLAS_ADZUNA_KEY")]
def allowed(): return all(re.fullmatch(r"[0-9A-Za-z]{4,100}",k) for k in key())
def planned(searches):
    """[(name shown, site, its settings)] as in job_fetch. The Workday employers of the owner's own list that are not paused."""
    names = list(dict.fromkeys(e["name"] for e in searches["companies"] if e["enabled"] and sources.kind(e)=="workday")) if allowed() else []
    return [(LABEL,SITE,dict(employers=names))] if names else []

def same(name,said):
    """Whether the employer that Adzuna names is the one on the owner's list. A unit or parent of it counts when the shorter
    name has two words or more, as one word alone starts too many names."""
    a,b = posting.company_key(name),posting.company_key(said)
    return bool(a and b) and (a==b or " " in a and b.startswith(a+" ") or " " in b and a.startswith(b+" "))
def place(loc):
    """The town and state. Adzuna also names the county, which the rules do not know."""
    area = [word(a) for a in loc.get("area") or []]
    if len(area)<2 or area[0]!="US": return word(loc.get("display_name"))
    return area[1] if len(area)<4 else f"{area[-1]}, {area[1]}"
def made(row,name):
    id,link,pay = str(row["id"]),word(row.get("redirect_url")),{}
    u = urllib.parse.urlsplit(link)
    link = urllib.parse.urlunsplit(u._replace(query="&".join(p for p in u.query.split("&") if p and not p.startswith("utm_")),fragment=""))      # utm_source is the owner's ID
    if not re.fullmatch(r"\d{1,20}",id) or u.scheme!="https" or not LINK.fullmatch(u.netloc): raise ValueError
    low,high = number(row.get("salary_min")),number(row.get("salary_max"))
    # A guess of Adzuna's is no pay, and outside what the rules take for a year's pay it is a mistake.
    if str(row.get("salary_is_predicted"))=="0" and (low or high) and all(15000<=v<=600000 for v in (low,high) if v): pay = dict(salary_min=low,salary_max=high,salary_text=sources.pay_words(low,high))
    job = Job(SITE,id,name,plain(row.get("title")),link,place(row.get("location") or {}),plain(row.get("description")),sources.moment(row.get("created")),**pay)      # the owner's name for the employer, so that one job from two places is known as one
    if not job.title.strip(): raise ValueError
    return sources.known(job)

class Found(list):
    """The postings of one run. `cut` says why it stopped early, or None, and `seen` how many postings each employer had that was asked about."""
    def __init__(self,cfg,web):
        super().__init__(); self.cut,self.seen,ids = None,{},set()
        self.last = {n:t for n,t in cfg.get("asked",{}).items() if n in cfg["employers"]}
        names = sorted(cfg["employers"],key=lambda n:self.last.get(n,0))      # the longest not asked first, so that a limit never leaves the same ones out for long
        more,asked = [],0
        def page(name,n,**by):
            """Whether the page was full."""
            nonlocal asked
            if asked==MOST: raise sources.Limit("needs more requests than one run allows")
            asked += 1; id,secret = key()
            got = web.json(f"https://{HOST}/v1/api/jobs/us/search/{n}",dict(app_id=id,app_key=secret,results_per_page=ROWS,max_days_old=DAYS,sort_by="date",**by))
            rows = got.get("results") if isinstance(got,dict) else None
            if not isinstance(rows,list): raise Trouble("answer not readable")
            self.seen.setdefault(name,0)
            for row in web.rows(rows):
                with web.one():
                    if not same(name,word((row.get("company") or {}).get("display_name"))): continue
                    job = made(row,name)
                    if job.id not in ids: ids.add(job.id); self.append(job); self.seen[name] += 1
            return len(rows)>=ROWS
        try:
            failed,wrong = 0,None
            for name in names:
                self.last[name] = core.now()      # also when it fails, so that one name does not stay first for good
                try:
                    full = page(name,1,company=name)
                    if self.seen[name]: more += [(name,n) for n in range(2,PAGES+1)] if full else []
                    else: page(name,1,what_phrase=name)      # Adzuna may know it under a longer name
                except sources.Limit:
                    del self.last[name]; raise
                except Trouble as error:
                    if str(error) in (*REFUSED,sources.SLOWED) or failed==2: raise
                    failed,wrong = failed+1,error; self.cut = str(error)
            if wrong and not self.seen: raise wrong
            done = set()
            for name,n in sorted(more,key=lambda m:m[1]):      # the newest of all before the older ones of any
                if name not in done and not page(name,n,company=name): done.add(name)
        except Trouble as error:
            # What was read counts, and the rest comes at a later run.
            if not self.seen:
                if str(error) in REFUSED: raise Trouble("the key was refused") from None
                raise
            self.cut = str(error)
