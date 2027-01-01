"""An employer's own careers site, read where its robots.txt allows it. JOB-29.

Many employers whose hiring system Atlas may not read also show their jobs at a site of their own, with a list for search
engines: a sitemap of job pages, or a feed with whole postings. Atlas asks for robots.txt first, obeys it with its pauses,
reads that list, and then only the pages of jobs whose title fits. A page describes its job for search engines in a fixed
form (schema.org JobPosting), so no page needs a reader of its own.

The host is the owner's to name. Everything stays on it: no other host, no redirect, no cookies, and only a public address.
A site that refuses Atlas is left alone for 30 days. Atlas does not try to get past a check.
"""
import collections, html, json, re, urllib.parse
import job_sites as sites, job_sources as sources
from job_sites import PAGE, a_year, line, pieces, posting_data, rest
from job_sources import mode, moment, number, plain, word
from adapters.jobsearch import posting
from adapters.jobsearch.posting import REMOTE, Job

SITE,LABEL = "careers","Own careers site"
ME = "job-reader"                 # the name in sources.CLIENT that a robots.txt can speak to
LISTS = 60                        # sitemaps of one site in one run
MOST = 5_000                      # job pages of one site that are looked at, the newest first
FOUND = 60_000                    # addresses of job pages gathered from its sitemaps, before only the newest are kept
ROBOTS,RULES = 500_000,500       # characters of a robots.txt that are read, and rules for Atlas. A site with more is not read
BROKEN = 3                        # job pages of one site that may fail in a run before the rest wait
PLACES = 50                       # places of one posting
LONGEST_GAP = 15                  # seconds a robots.txt may ask for between two requests. With more, a run would read next to nothing
ENGLISH = re.compile(r"(?<![a-z])en(?![a-z])",re.I)
ABOUT_JOB = re.compile(r"job|position|vacanc|opening|requisition",re.I)
JOB = re.compile(r"/(?:jobs?|positions?|vacanc(?:y|ies)|openings?|requisitions?)/",re.I)
ID = re.compile(r"[A-Za-z]{0,8}[-_]?\d{3,}(?:[-_][\d_-]*)?|[0-9a-fA-F]{16,}|"+sites.UUID)
YEAR = re.compile(r"(19|20)\d\d")      # of a date in a path, which is no posting's ID
# Sites with a reader of their own, and job search sites, whose terms do not allow this.
ELSEWHERE = re.compile(r"(?:^|\.)(?:myworkdayjobs|myworkdaysite|workday|icims|ultipro|ukg|oraclecloud|adp|paylocity|rippling|governmentjobs|taleo|smartrecruiters|workable|linkedin|indeed|glassdoor|ziprecruiter|monster|careerbuilder|simplyhired|dice|adzuna|dejobs|usnlx|jobicy|remotive|weworkremotely)\.(?:com|net|org)$|(?:^|\.)(?:greenhouse\.io|lever\.co|ashbyhq\.com|himalayas\.app)$",re.I)

def address(e):
    """(host, path of its list or "") of an employer's own site, or None."""
    u = sites.parts(e.get("url"),r"(?:[a-z0-9-]{1,63}\.){1,5}[a-z]{2,24}")
    if not u or re.search(rf"\.{sites.NOT_OUTSIDE}$",u.netloc) or ELSEWHERE.search(u.netloc): return None
    path = u.path+("?"+u.query if u.query else "")
    return u.netloc,path if re.search(r"\.xml$|/xml/?$|/(?:rss|feed)/?$",u.path) else ""

# ---- robots.txt, as RFC 9309 has it. The one in Python does not know * inside a path, which these sites use
def fits(rule,path):
    """Whether the rule stands for this path. * is anything and a last $ the end. No rule can make this slow."""
    end = rule.endswith("$"); first,*others = (rule[:-1] if end else rule).split("*")
    if not path.startswith(first): return False
    at = len(first)
    if not others: return not end or at==len(path)
    for part in others[:-1]:
        at = path.find(part,at)
        if at<0: return False
        at += len(part)
    last = others[-1]
    return path.endswith(last) and len(path)-len(last)>=at if end else path.find(last,at)>=0
class Rules:
    def __init__(self,text):
        groups,names,fresh,self.lists,self.over = {},set(),False,[],len(text)>ROBOTS
        for row in text[:ROBOTS].removeprefix("\ufeff").splitlines():
            key,colon,value = row.split("#",1)[0].partition(":"); key,value = key.strip().lower(),value.strip()
            if not colon: continue
            if key=="sitemap": self.lists.append(value)
            elif key=="user-agent":
                if not fresh: names = set()
                fresh = True
                if (name := value.lower()) in (ME,"*"): names.add(name); groups.setdefault(name,[])      # no other name is Atlas's
            elif key in ("allow","disallow","crawl-delay"):
                fresh = False
                for name in names:
                    if len(groups[name])<RULES: groups[name].append((key,value[:sources.URL]))
                    else: self.over = True
        mine = groups.get(ME,groups.get("*",[]))
        self.rules = [(len(v),k=="allow",urllib.parse.unquote(v)) for k,v in mine if k!="crawl-delay" and v]
        self.gap = max((n for k,v in mine if k=="crawl-delay" and (n := number(v))),default=0)
    def allow(self,url):
        u = urllib.parse.urlsplit(url); path = urllib.parse.unquote((u.path or "/")+("?"+u.query if u.query else ""))
        return max(((n,yes) for n,yes,rule in self.rules if fits(rule,path)),default=(0,True))[1]      # the longest rule counts, and of two the one that allows

def ask(web,url):
    """One page or list of the site. One that refuses Atlas is left alone."""
    host = urllib.parse.urlsplit(url).netloc
    at = sites.outside(host)
    if "check "+host in web.slow: raise sources.Denied(sources.DENIED)
    web.gaps.setdefault(host,0)      # from here on a 401 or 403 of this host is a refusal of Atlas
    try: return web.ask(url,accept=PAGE,guard=True,at=at).decode("utf-8-sig","replace")
    except sources.Denied: web.slow.add("check "+host); web.asked["check "+host] = sources.CHECKED; raise
def rules_of(host,web):
    try: rules = Rules(ask(web,f"https://{host}/robots.txt"))
    except sources.Gone: rules = Rules("")      # a site without one allows it
    if rules.over: raise sources.Trouble("its robots.txt is longer than Atlas reads")      # what is not read may forbid
    if rules.gap>LONGEST_GAP: raise sources.Trouble("asks for longer pauses than a fetch has time for")
    web.gaps[host] = rules.gap
    return rules

# ---- The list
def tag(part,name):
    a = part.find(f"<{name}>"); b = part.find(f"</{name}>",a)
    if not 0<=a<b: return ""
    v = part[a+len(name)+2:b].strip()
    return v[9:-3] if v.startswith("<![CDATA[") and v.endswith("]]>") else html.unescape(v)
def entries(text,name):
    """[(address, when it changed)] of a sitemap."""
    return [(tag(p[:5000],"loc").strip(),tag(p[:5000],"lastmod").strip()) for p in pieces(text,f"<{name}>",f"</{name}>")]
def named(path):
    """(the posting's ID at the site, the words of its title as the address spells them). The ID stands nearest the end. Which step
    after the one that says it is a job is the title differs between sites, so all of them are judged. The page gives the real one."""
    steps = [s for s in urllib.parse.unquote(path).split("/") if s]
    at = max(n for n,s in enumerate(steps) if JOB.fullmatch(f"/{s}/")); before,after = steps[:at],steps[at+1:]
    ids = lambda part:[s for s in part if ID.fullmatch(s) and not YEAR.fullmatch(s)]
    words = lambda part:[s for s in part if len(s)>2 and not ID.fullmatch(s) and not s.isdigit()]
    found = ids(after) or ids(before)
    title = " ".join(re.sub(r"(-"+sites.UUID+r"|\.html?)$","",s) for s in words(after) or words(before)[-1:])      # a long ID after the words is not part of the title
    return found[-1] if found else "/".join(after),re.sub(r"[-_+\s]+"," ",title).strip()
def trimmed(query):
    """A link's question without what only counts visits."""
    return "&".join(p for p in query.split("&") if p and not p.lower().startswith("utm_"))[:sources.URL]
def feed(e,host,text,web):
    read = []      # one entry each. A posting for several places stands once for each of them
    for part in web.rows(pieces(text,"<job>","</job>")):
        with web.one():
            get = lambda name:line(tag(part,name))
            link = urllib.parse.urlsplit(tag(part,"url").strip()); away = mode(get("remotetype")) or (REMOTE if posting.AWAY.search(get("remotetype")) else None)
            if link.scheme!="https" or link.netloc!=host or not get("title"): raise ValueError
            given = get("requisitionid") or get("referencenumber"); query = trimmed(link.query)
            country = get("country"); spot = sites.places([get("city"),get("state"),"" if re.fullmatch(r"(?i)us|usa|united states( of america)?",country) else country]).replace("; ",", ")
            # Without a number of its own a posting is known by its whole link, which a question can be part of.
            read.append(dict(given=given,path=link.path+('?'+query if query else ''),title=get("title"),url=urllib.parse.urlunsplit(link._replace(query="" if given else query,fragment="")),
                spot=spot,day=moment(get("date")),away=away,text=tag(part,"description")))
    titles = collections.defaultdict(set)
    for r in read: titles[r["given"] or r["path"]].add(r["title"].casefold())
    one = {}      # the entries of one posting, by its number, or by its link where the number stands under several titles
    for r in read: one.setdefault(r["given"] if r["given"] and len(titles[r["given"]])==1 else r["path"],[]).append(r)
    out = []
    for id,same in one.items():
        with web.one():
            r = same[0]; away = {x["away"] for x in same}
            out.append(rest(Job(SITE,f"{host}:{id}",e["name"],r["title"],r["url"],sites.places([x["spot"] for x in same][:PLACES*4]),posted_at=r["day"],
                work_mode_hint=r["away"] if len(away)==1 else None),plain(r["text"])))
            out[-1].id
    return out,text.rstrip().endswith("</source>"),{}
def careers(e,web):
    """(postings, whether the list was read in full, {posting ID: its page})"""
    host,path = address(e); rules = rules_of(host,web); mine = f"https://{host}/"
    def english(urls): return [u for u in urls if ENGLISH.search(urllib.parse.urlsplit(u).path)] or urls
    todo = [f"https://{host}{path}"] if path else english([u for u in rules.lists[:LISTS] if u.startswith(mine)]) or [mine+"sitemap.xml"]
    seen,found,whole,refused = set(),{},True,0
    while todo:
        url = todo.pop(0)
        if url in seen: continue
        if not rules.allow(url): refused += 1; whole = False; continue
        if len(seen)==LISTS or len(found)>=FOUND: whole = False; break
        seen.add(url); text = ask(web,url)
        if "<job>" in text and "<source" in text[:2000]:
            out,ended,details = feed(e,host,text,web)
            return out,ended and whole and not todo,details      # another list beside the feed was not read
        if "<sitemapindex" in text[:2000]:
            inner = [u for u,_ in entries(text,"sitemap") if u.startswith(mine)]; about = [u for u in inner if ABOUT_JOB.search(urllib.parse.urlsplit(u).path)]
            todo = (todo+english(about or inner))[:LISTS+1]
        elif "<urlset" in text[:2000]:
            for u,day in entries(text,"url"):
                if len(found)>=FOUND: whole = False; break
                if u.startswith(mine) and len(u)<=sources.URL and JOB.search(urllib.parse.urlsplit(u).path): found[u] = day[:40]
            whole = whole and text.rstrip().endswith("</urlset>")
        else: raise sources.Trouble("has no list of jobs that Atlas can read")
    if refused and not seen: raise sources.Trouble("its robots.txt does not allow reading the list")
    if not found: raise sources.Trouble("its list names no job pages")
    newest = sorted(found,key=lambda u:found[u],reverse=True); whole = whole and len(newest)<=MOST
    pages,n = [],0
    for url in newest[:MOST]:
        web.in_time()
        if rules.allow(url): pages.append(url)
        else: whole = False
    if not pages: raise sources.Trouble("its robots.txt does not allow reading the job pages")
    read = []
    for url in pages:
        with web.one():
            id,title = named(urllib.parse.urlsplit(url).path)
            if not title: raise ValueError
            read.append((url,id,title))
    titles = collections.defaultdict(set)
    for _,id,title in read: titles[id].add(title.casefold())
    out,details = [],{}
    for url,id,title in read:
        with web.one():
            if len(titles[id])>1: id = urllib.parse.urlsplit(url).path      # one number under several titles is not a posting's own
            job = sources.known(Job(SITE,f"{host}:{id}",e["name"],title,url))
            if job.id not in details: out.append(job); details[job.id] = url
    return out,whole,details

# ---- A job's page
def said(v): return word(v.get("name") if isinstance(v,dict) else v).strip()
def many(v): return v[:PLACES] if isinstance(v,list) else [v] if v else []
def spot(place):
    a = place.get("address") if isinstance(place,dict) else place
    if not isinstance(a,dict): return word(a).strip()
    country = said(a.get("addressCountry"))
    return ", ".join(dict.fromkeys(filter(None,(said(a.get("addressLocality")),said(a.get("addressRegion")),"" if re.fullmatch(r"(?i)us|usa|united states( of america)?",country) else country))))
def own_data(text):
    """The same of one kind of site (Phenom) that gives no such data on some pages, out of the page's own."""
    for m in list(re.finditer(r'"jobDetail"\s*:\s*(?=\{)',sources.sized(text)))[:5]:
        try: j = json.JSONDecoder(strict=False).raw_decode(text,m.end())[0]["data"]["job"]
        except (ValueError,TypeError,LookupError,RecursionError): continue
        if isinstance(j,dict) and word(j.get("title")) and word(j.get("description")):
            return dict(title=j["title"],description=j["description"],datePosted=j.get("postedDate") or j.get("dateCreated"),
                jobLocation=dict(address=dict(addressLocality=j.get("city"),addressRegion=j.get("state"),addressCountry=j.get("country"))))
    raise ValueError
def careers_full(job,at,web):
    if web.broken>=BROKEN: raise sources.Late("too many of its job pages do not answer")      # the rest wait, and what was read counts
    try: text = ask(web,at)
    except (sources.Gone,sources.Denied,sources.Limit): raise
    except sources.Trouble:
        web.broken += 1; raise ValueError from None      # one page that does not answer does not stop the site
    try: d = posting_data(text)
    except ValueError: d = own_data(text)
    away = any(word(x).upper()=="TELECOMMUTE" for x in many(d.get("jobLocationType")))
    where = [spot(p) for p in many(d.get("jobLocation"))]
    if away and not any(where): where = ["Remote, "+s for x in many(d.get("applicantLocationRequirements")) if (s := said(x))] or ["Remote"]
    pay = d.get("baseSalary"); pay = pay if isinstance(pay,dict) and word(pay.get("currency") or "USD").upper()=="USD" else {}
    v = pay.get("value"); v = v if isinstance(v,dict) else dict(value=v); per = v.get("unitText") or pay.get("unitText")
    low,high = (a_year(v.get(k) or v.get("value"),per) for k in ("minValue","maxValue"))
    return rest(job,plain(d.get("description")),title=line(word(d.get("title"))) or None,location=sites.places(where),posted_at=moment(d.get("datePosted")),work_mode_hint=REMOTE if away else None,
        salary_min=low,salary_max=high,salary_text=sources.pay_words(low,high))

sources.COMPANY[SITE] = careers
sources.FULL[SITE] = sites.only_this(careers_full)
sources.SCOPE[SITE] = lambda e:("url",f"https://{address(e)[0]}/")
sources.CHECK[SITE] = sites.address(address,"https://careers.EMPLOYER.com, the employer's own public site")
