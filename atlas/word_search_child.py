"""One word search site, read through JobSpy in a container of its own. JOB-10. word_search.py asks it and holds the limits.

`serve` waits for Atlas on a socket in the folder they share, and starts this program afresh for each call. The program
gets one line of JSON per task on standard input and answers each with one line. It has no network. Atlas opens each
connection for it, through a second socket that it is given (word_search_way.py). JobSpy makes its own requests, so its
one way out is replaced here: one site, https only, no redirect, a pause between requests, a limit on their number, size
and time, and nothing more after the site refuses. JobSpy itself would ask a refused request again three times. What a
site or JobSpy says in words is never passed on.
"""
import contextlib, json, logging, os, re, select, signal, socket, subprocess, sys, time
from urllib.parse import urljoin, urlsplit

HOST = dict(linkedin="www.linkedin.com",indeed="apis.indeed.com")
LARGEST,LONGEST = 12<<20,40      # bytes and seconds of one answer
REFUSED = (401,403,429,999)      # 999 is LinkedIn's own
SIGN_IN = ("/authwall","/login","/signup","/checkpoint","/uas/")      # the pages a site sends whom it refuses to
POSTING = re.compile(r"/jobs/view/(?:[^/]*-)?(\d+)/?")
KEPT = ("id","title","company","location","date_posted","job_url","job_url_direct","is_remote","description","min_amount","max_amount","currency","interval")

TEXT = 50_000      # characters of one posting's description
LINE = 1_900_000      # bytes in one answer. Atlas takes no more than 2 MB
BRACKETS = 15_000      # in one answer. Atlas takes no more than 20,000
NEEDED = ("PATH","TEMP","TMP")      # all that the program gets of its surroundings

class Shut(Exception): pass

def taken(r):
    """The answer's bytes as they come, or None when it is too large or too slow."""
    got,end = bytearray(),time.monotonic()+LONGEST
    while part := r.raw.read1(1<<16,decode_content=True):
        got += part
        if len(got)>LARGEST or time.monotonic()>end: return None
    return bytes(got)

class Door:
    """Every request of JobSpy goes through here."""
    def __init__(self,site,gap,most,seconds):
        self.host,self.gap,self.most,self.until = HOST[site],gap,most,time.monotonic()+seconds
        self.asked,self.last,self.over,self.why,self.remote = 0,0.0,None,None,False
    def shut(self,why,over=False):
        self.why = why
        if over: self.over = why      # nothing more is asked
        raise Shut(why)
    def request(self,session,method,url,again=False,**more):
        if self.over: self.shut(self.over)
        to = urlsplit(url)
        if to.scheme!="https" or to.netloc!=self.host: self.shut("moved")
        now = time.monotonic(); wait = max(0,self.last+self.gap-now)
        if self.asked>=self.most or now+wait>=self.until: self.shut("limit",True)
        time.sleep(wait); self.asked += 1; session.trust_env = False      # no proxy and no password from this computer
        # JobSpy leaves this wish out for LinkedIn. It is the site's own filter for remote jobs.
        if self.remote and "params" in more: more["params"] = {**more["params"],"f_WT":"2"}
        try:
            r = session._send(method,url,**{**more,"allow_redirects":False,"stream":True})
            got = taken(r); r.close(); r._content = got or b""
        except Exception: self.shut("unreachable")
        finally: self.last = time.monotonic()
        if got is None: self.shut("unreadable")
        code,to = r.status_code,r.headers.get("location","")
        if code in REFUSED or code==503 and r.headers.get("retry-after") or 300<=code<400 and urlsplit(urljoin(url,to)).path.startswith(SIGN_IN):
            self.shut("refused",True)
        if code in (404,410) or 300<=code<400 and "expired_jd_redirect" in to: self.shut("gone")
        if 300<=code<400:
            # LinkedIn has a second address for a posting, with its title in it. Nothing else is followed, and that only once.
            old,new = urlsplit(url),urlsplit(urljoin(url,to)); a,b = POSTING.fullmatch(old.path),POSTING.fullmatch(new.path)
            if again or not a or not b or a[1]!=b[1] or new.netloc!=self.host: self.shut("moved")
            return self.request(session,method,f"https://{self.host}{new.path}",True)
        if code!=200: self.shut("unreadable")
        return r

class Left(logging.Handler):
    """Counts the postings JobSpy could not read. It says so only in its log."""
    count = 0
    def emit(self,record):
        if str(record.msg).startswith("skipping job"): self.count += 1

def site(name,door):
    """What answers the tasks of one site."""
    import jobspy.util
    from jobspy.indeed import Indeed
    from jobspy.linkedin import LinkedIn
    from jobspy.linkedin.constant import headers
    from jobspy.model import Location, ScraperInput
    jobspy.util.RotatingProxySession.request = lambda session,method,url,**more:door.request(session,method,url,**more)
    left = Left(); log = logging.getLogger("jobspy"); log.addHandler(left); log.propagate = False
    def flat(job):
        # As JobSpy's own table has them: a day, a place and a pay interval in words.
        return {k:v[:TEXT] if k=="description" and isinstance(v,str) else v if isinstance(v,(str,int,float,bool,type(None))) else str(v) for k,v in job.model_dump().items() if k in KEPT}
    def search(task):
        door.why,left.count,door.remote = None,0,name=="linkedin" and bool(task.get("remote"))
        given = {k:task[k] for k in ("location","distance") if task.get("location")}
        if name=="indeed" and task.get("remote"): given["is_remote"] = True
        reader = LinkedIn() if name=="linkedin" else Indeed()
        reader.delay = 0      # the door keeps the pause
        jobs = reader.scrape(ScraperInput(site_name=name,search_term=task["term"],results_wanted=task["results"],hours_old=task["hours"],country_indeed="usa",description_format="html",verbose=0,**given))
        return dict(jobs=[flat(j) for j in jobs],left=left.count,end=door.why or ("unreadable" if reader.error else "ok"))
    def full(task):
        door.why,door.remote = None,False
        reader = LinkedIn(); reader.scraper_input = ScraperInput(site_name=name,description_format="html",fetch_description=True)
        reader.session = jobspy.util.create_session(jobspy.util.RequestsRotating(clear_cookies=True),reader.scraper_input,headers)
        found = reader._fetch_details(task["full"])
        if door.why or not found.get("description"): return dict(end=door.why or "unreadable")
        # A pay range that JobSpy only guessed from the text is left to Atlas's own rules, which read the text too.
        if found.get("salary_source"): found = {**found,"min_amount":None,"max_amount":None,"currency":None}
        found,said = {**found,"description":found["description"][:TEXT]},found.get("interval")
        return dict(end="ok",job={k:getattr(said,"value",None) if k=="interval" else found.get(k) for k in ("description","min_amount","max_amount","currency","interval")})
    return lambda task:full(task) if "full" in task else search(task)

def through(way):
    """Every connection of this program from now on is one that Atlas opened, to the one site."""
    import urllib3.util.connection
    def connect(address,timeout=None,*rest,**more):
        try: way.settimeout(LONGEST); way.sendall(b"c"); said,given,_,_ = socket.recv_fds(way,1,1)
        except OSError: way.close(); raise      # a late answer must not be taken for the next one
        if said!=b"y" or not given: raise OSError("no connection")
        s = socket.socket(fileno=given[0]); s.settimeout(timeout if isinstance(timeout,(int,float)) else LONGEST); return s
    urllib3.util.connection.create_connection = connect

def serve(path,program):
    """Take one call after another. A call begins with the way out, and the program ends with it."""
    with contextlib.suppress(FileNotFoundError): os.unlink(path)
    with socket.socket(socket.AF_UNIX) as door:
        door.bind(path); os.chmod(path,0o666); door.listen(1)      # Atlas is another user. Nobody else has this folder
        while True:
            line,_ = door.accept()
            with line, contextlib.suppress(OSError): call(line,program)
def call(line,program):
    line.settimeout(10); _,given,_,_ = socket.recv_fds(line,1,1); line.settimeout(None)
    if not given: return
    try: run = subprocess.Popen([*program,str(given[0])],stdin=line,stdout=line,stderr=subprocess.DEVNULL,pass_fds=given,start_new_session=True,
        env={**{k:v for k in NEEDED if (v := os.environ.get(k))},"OPENBLAS_NUM_THREADS":"1"})
    finally:
        for fd in given: os.close(fd)
    gone = select.poll(); gone.register(line,select.POLLRDHUP)
    while run.poll() is None and not gone.poll(200): pass
    with contextlib.suppress(ProcessLookupError): os.killpg(run.pid,signal.SIGKILL)
    run.wait()

def fitting(answer):
    """One line that Atlas takes. When it is too long or has too many brackets, every description is cut until it fits."""
    cut = TEXT
    while True:
        line = json.dumps(answer,ensure_ascii=False).encode(errors="backslashreplace")+b"\n"
        if len(line)<=LINE and line.count(b"{")+line.count(b"[")<=BRACKETS or cut<100 or not (answer.get("jobs") or answer.get("job")): return line
        cut //= 2
        answer = {**answer,"jobs":[{**j,"description":j["description"] and j["description"][:cut]} for j in answer.get("jobs",())],"job":{**answer.get("job",{}),"description":(answer.get("job",{}).get("description") or "")[:cut]}}

def main():
    out,sys.stdout = os.fdopen(os.dup(1),"wb"),sys.stderr      # nothing else can write an answer
    def say(answer): out.write(fitting(answer)); out.flush()
    begin = json.loads(sys.stdin.readline())
    door = Door(begin["site"],begin["gap"],begin["most"],begin["seconds"])
    try: through(socket.socket(fileno=int(sys.argv[-1]))); answer = site(begin["site"],door)
    except ImportError: say(dict(end="missing")); return
    say(dict(end="ok"))
    for line in sys.stdin:
        try: said = answer(json.loads(line))
        except Exception: said = dict(end=door.why or "unreadable")
        say({**said,"asked":door.asked,"over":door.over})

if __name__=="__main__":
    if sys.argv[1]=="serve": serve(sys.argv[2],[sys.executable,"-I","-B",os.path.abspath(__file__)])
    else: main()
