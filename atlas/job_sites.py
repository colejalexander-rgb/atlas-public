"""Nine more hiring systems that employers use, for job_sources.py. JOB-11.

Each reader gives what the readers there give: (postings, whether the board was read in full, {posting ID: where its full
text is}). The IDs are the older app's. Several of these systems answer with a page instead of data. A page is cut up by
plain searches, and patterns only see short pieces, so that no page can make the reading slow.
"""
import html, ipaddress, json, re, socket, urllib.parse
from datetime import datetime
import httpx
import job_sources as sources
from job_sources import SLUG, mode, moment, number, plain, word
from adapters.jobsearch import posting
from adapters.jobsearch.posting import HYBRID, ONSITE, REMOTE, Job

PAGE = "text/html, application/xhtml+xml, application/xml"
CARD = 20_000             # characters of one posting in a list that are looked at
MOST_PAGES = 40
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
YEARLY = dict(hour=2080,hourly=2080,hr=2080,day=260,daily=260,week=52,weekly=52,wk=52,biweekly=26,semimonthly=24,month=12,monthly=12,mo=12,year=1,yearly=1,yr=1,annual=1,annually=1)

# ---- Pages from strangers
def page(web,url,params=None): return web.ask(url,params,accept=PAGE).decode("utf-8","replace")
def pieces(text,start,end):
    """What stands between each start and the next end after it."""
    return [part.split(end,1)[0] for part in text.split(start)[1:]]
def inside(text,tag,at=0):
    """What the first such element from there on holds, as one line of text."""
    a = text.find("<"+tag,at); b = text.find(">",a) if a>=0 else -1; c = text.find(f"</{tag}>",b) if b>=0 else -1
    return line(text[b+1:c]) if c>=0 else ""
def line(markup): return " ".join(html.unescape(re.sub(r"<[^<>]*>"," ",markup[:CARD])).split())
def data_from(text,mark):
    """The JSON value that follows the mark."""
    m = re.compile(re.escape(mark)+r"\s*").search(text)
    return json.JSONDecoder(strict=False).raw_decode(sources.sized(text),m.end())[0]
def posting_data(text):
    """The description that a page holds for search engines."""
    for part in pieces(text,"<script","</script>"):
        head,_,body = part.partition(">")
        if "application/ld+json" not in head: continue
        try: found = json.loads(sources.sized(body),strict=False)
        except ValueError: continue
        for x in found if isinstance(found,list) else [found]:
            for y in x["@graph"] if isinstance(x,dict) and isinstance(x.get("@graph"),list) else [x]:
                if isinstance(y,dict) and "JobPosting" in (kind if isinstance(kind := y.get("@type"),list) else [kind]): return y      # one thing can have several types
    raise ValueError
def without(text,*tags):
    """The page without those elements."""
    names = "|".join(tags); first,*parts = re.split(rf"(?i)<(?:{names})\b",text)
    ends = [(part,re.search(rf"(?i)</(?:{names})\s*>",part)) for part in parts]
    return first+" ".join(part[m.end():] for part,m in ends if m)
def rest(job,description,**more):
    """The posting with its full text. Without one it cannot be judged, so it is left out and counted."""
    if not description.strip(): raise ValueError
    held = dict(vars(job)); held.pop("cut")
    return Job(**{**held,"description":description,**{k:v for k,v in more.items() if v is not None}})
def only_this(read):
    """A full posting that sends Atlas elsewhere is left out alone. The others of its employer are still read."""
    def careful(job,at,web):
        try: return read(job,at,web)
        except sources.Moved: raise ValueError from None
    return careful
def places(found): return "; ".join(dict.fromkeys(p for p in found if p))
def in_state(place,state):
    return f"{place}, {state}" if place and state and "remote" not in place.lower() and not posting.states_in(place) else place
def count(v): return v if type(v) is int and v>=0 else None
def enough(n,counts):
    """Were as many postings read as every page counted? A page without a count proves nothing."""
    return bool(counts) and None not in counts and n>=max(counts)
def listed(data,key,total):
    """The postings of one page. An answer without them is not a board, unless it counts none."""
    found = data.get(key)
    if not isinstance(found,list) and total!=0: raise ValueError
    return found or []
def a_year(v,per):
    """Pay by the year. An unknown unit gives none, as a wrong figure would drop the posting."""
    n,unit = number(v),re.sub(r"[^a-z]","",word(per).lower()).removeprefix("per")
    if n and not unit: return n if n>=10_000 else None
    return n*YEARLY[unit] if n and unit in YEARLY else None
def parts(url,host):
    """The address split up, when it is https at that system."""
    u = urllib.parse.urlsplit(url or "")
    return u if u.scheme=="https" and re.fullmatch(host,u.netloc) else None
def one_of(query,name,pattern):
    found = urllib.parse.parse_qs(query).get(name) or [""]
    return found[0] if re.fullmatch(pattern,found[0]) else None

# ---- iCIMS: https://careers-NAME.icims.com
def icims_host(e): return u.netloc if (u := parts(e["url"],r"[a-z0-9-]{1,100}\.icims\.com")) else None
def icims_place(raw):
    """US-OH-Exampleton is "Exampleton, OH", and US-Remote is "Remote"."""
    out = []
    for part in re.split(r"[|;]",raw):
        bits = [b.strip() for b in part.split("-") if b.strip()]
        home = bits[:1]==["US"]      # CA-ON-Toronto is not in California
        if home: bits = bits[1:]
        out.append(f"{'-'.join(bits[1:])}, {bits[0]}" if home and len(bits)>1 and len(bits[0])==2 else " ".join(bits))
    return "; ".join(filter(None,out))
def icims_pay(said):
    m = re.search(r"(?i)(\d[\d,]{0,15}(?:\.\d{1,4})?) ?(?:/|per\b|an?\b)? ?(?:(bi-?weekly|semi-?monthly|hour|hourly|hr|day|daily|week|weekly|wk|month|monthly|mo|year|yearly|yr|annual|annually)\b)?",said)
    n = number(m[1].replace(",","")) if m else None
    return a_year(n,m[2] if m and m[2] else "hour" if n and n<300 else "")      # under $300 can only be by the hour
def icims(e,web):
    host,out,details,pages,at,whole = icims_host(e),[],{},1,0,True
    while at<min(pages,MOST_PAGES):
        text = page(web,f"https://{host}/jobs/search",dict(pr=at,in_iframe=1))
        m = re.search(r"\bPage\s+(\d{1,5})\s+of\s+(\d{1,5})\b",text)
        if m: pages = max(pages,int(m[2]))
        cards = pieces(text,'<li class="iCIMS_JobCardItem',"</li>")
        if not at and not m and not cards: raise ValueError
        whole = whole and bool(m and cards) and int(m[1])==at+1      # without the count of pages there may be more
        for card in web.rows(cards):
            with web.one():
                card = card[:CARD]
                link = re.search(rf'href="https://{re.escape(host)}(/jobs/(\d{{1,20}})/[^/?#"\\\s<>]{{1,300}}/job)["?]',card)
                url = f"https://{host}{link[1]}"
                fields = {inside(p,"dt").lower():inside(p,"dd") for p in ("<dt"+x for x in card.split("<dt")[1:])}
                label = re.search(r'field-label">(?:Job )?Locations?</span>',card)
                place = icims_place(inside(card,"span",label.end()) if label else "")
                away = fields.get("remote","").lower().startswith("yes")
                if away and "remote" not in place.lower(): place = places([place,"Remote"])
                low,high = icims_pay(fields.get("posted min pay rate","")),icims_pay(fields.get("posted max pay rate",""))
                job = sources.known(Job("icims",f"{host}:{link[2]}",e["name"],inside(card,"h3"),url,place,work_mode_hint=REMOTE if away else None,
                    salary_min=low,salary_max=high,salary_text=sources.pay_words(low,high)))
                out.append(job); details[job.id] = url
        at += 1
    return out,whole and at>=pages,details
def icims_full(job,at,web):
    d = posting_data(page(web,at,dict(in_iframe=1)))
    return rest(job,plain(d.get("description")),posted_at=job.posted_at or moment(d.get("datePosted")))

# ---- UKG, once UltiPro: https://recruitingN.ultipro.com/COMPANY/JobBoard/ID
def ultipro_board(e):
    u = parts(e["url"],r"recruiting\d{0,3}\.ultipro\.com"); m = u and re.match(rf"/[A-Za-z0-9]{{1,60}}/JobBoard/{UUID}(?=/|$)",u.path)
    return f"https://{u.netloc}{m[0]}" if m else None
def ultipro(e,web):
    base,out,details,at,counts = ultipro_board(e),[],{},0,[]
    while at<1000:
        data = web.json(f"{base}/JobBoardView/LoadSearchResults",body=dict(
            opportunitySearch=dict(Top=50,Skip=at,QueryString="",OrderBy=[dict(Value="postedDateDesc",PropertyName="PostedDate",Ascending=False)],Filters=[]),
            matchCriteria=dict(PreferredJobs=[],Educations=[],LicenseAndCertifications=[],Skills=[],hasNoLicenses=False,SkippedSkills=[])))
        counts.append(count(data.get("totalCount"))); found = listed(data,"opportunities",counts[-1])
        for j in web.rows(found):
            with web.one():
                id,where = word(j["Id"]),[]
                if not re.fullmatch(SLUG,id): raise ValueError
                for x in j.get("Locations") or []:
                    a,name = x.get("Address") or {},word(x.get("LocalizedName"))
                    town,state = word(a.get("City")),word((a.get("State") or {}).get("Code"))
                    if town and state: where.append(f"{town}, {state}")
                    if "remote" in name.lower() or not (town and state): where.append(name)
                url,place = f"{base}/OpportunityDetail?opportunityId={id}",places(where)
                job = sources.known(Job("ultipro",id,e["name"],word(j.get("Title")),url,place,plain(j.get("BriefDescription")),moment(j.get("PostedDate")),REMOTE if "remote" in place.lower() else None))
                out.append(job); details[job.id] = url
        at += len(found)
        if not found or None in counts or at>=max(counts): break
    return out,enough(len({j.id for j in out}),counts),details
def ultipro_full(job,at,web):
    text = page(web,at); m = re.search(r'"Description":(?="[^"])',text)      # there can be empty ones before it
    return rest(job,plain(data_from(text[m.start():],m[0])))

# ---- Oracle Recruiting: https://HOST.fa.REGION.oraclecloud.com/hcmUI/CandidateExperience/en/sites/SITE
def oracle_board(e):
    u = parts(e["url"],r"[a-z0-9-]{1,60}\.fa\.(?:[a-z0-9-]{1,30}\.){1,2}oraclecloud\.com"); m = u and re.search(r"/sites/([A-Za-z0-9_-]{1,100})(?=/|$)",u.path)
    return (u.netloc,m[1]) if m else None
def found_by(finder): return urllib.parse.quote(finder,safe=";=,")      # Oracle's own signs stay as they are
def oracle(e,web):
    (host,site),seen,out,details = oracle_board(e),set(),[],{}
    api,terms = f"https://{host}/hcmRestApi/resources/latest",e.get("search") or [""]
    most = 50*min(10,100//len(terms))      # so that many search words do not use up the requests of one source
    for term in terms:
        at,counts,words = 0,[]," ".join(re.sub(r'[",;]'," ",term).split())      # these would end the search words
        while at<most:
            finder = f"findReqs;siteNumber={site},limit=50,offset={at}{f',keyword={chr(34)}{words}{chr(34)}' if words else ''},sortBy=POSTING_DATES_DESC"
            items = web.json(f"{api}/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder={found_by(finder)}")["items"]
            counts.append(count(items[0].get("TotalJobsCount"))); found = listed(items[0],"requisitionList",counts[-1])
            for j in web.rows(found):
                with web.one():
                    id = str(j["Id"])
                    if id in seen: continue
                    if not re.fullmatch(SLUG,id): raise ValueError
                    seen.add(id)
                    where = [word(j.get("PrimaryLocation")),*(word(x.get("Name")) for x in j.get("secondaryLocations") or [])]
                    job = sources.known(Job("oracle",f"{host}:{id}",e["name"],word(j.get("Title")),f"{oracle_page(host,site)}{id}",places(where),plain(j.get("ShortDescriptionStr")),
                        moment(j.get("PostedDate")),mode(j.get("WorkplaceType"))))
                    out.append(job); details[job.id] = f"{api}/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder="+found_by(f'ById;Id="{id}",siteNumber={site}')
            at += len(found)
            if not found or None in counts or at>=max(counts): break
    return out,not any(t.strip() for t in terms) and enough(len(seen),counts),details
def oracle_page(host,site): return f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/"
def oracle_full(job,at,web):
    d = web.json(at)["items"][0]
    return rest(job,"\n\n".join(filter(None,(plain(d.get(f"External{k}Str")) for k in ("Description","Responsibilities","Qualifications")))))

# ---- ADP Workforce Now: its careers address with ?cid=ID
ADP = "https://workforcenow.adp.com/mascsr/default/"
def adp_ids(e):
    u = parts(e["url"],r"workforcenow\.adp\.com"); cid = u and one_of(u.query,"cid",UUID)
    return (cid,one_of(u.query,"ccId",r"[A-Za-z0-9_]{1,60}") or "19000101_000001") if cid else None
def adp(e,web):
    (cid,cc),out,details,at,counts = adp_ids(e),[],{},0,[]
    api,ask = ADP+"careercenter/public/events/staffing/v1/job-requisitions",dict(cid=cid,ccId=cc,lang="en_US",locale="en_US",timeStamp="1")
    while at<1000:
        data = web.json(api,{**ask,"$top":100,"$skip":at})
        counts.append(count((data.get("meta") or {}).get("totalNumber"))); found = listed(data,"jobRequisitions",counts[-1])
        for j in web.rows(found):
            with web.one():
                id,where = word(j["itemID"]),[]
                if not re.fullmatch(SLUG,id): raise ValueError
                shown = next((word(f.get("stringValue")) for f in (j.get("customFieldGroup") or {}).get("stringFields") or [] if (f.get("nameCode") or {}).get("codeValue")=="ExternalJobID"),"") or id
                for x in j.get("requisitionLocations") or []:
                    a,name = x.get("address") or {},word((x.get("nameCode") or {}).get("shortName")).strip()
                    town,state,away = word(a.get("cityName")),word((a.get("countrySubdivisionLevel1") or {}).get("codeValue")),"remote" in name.lower()
                    if away: where.append("Remote - United States" if re.search(r"\bUS\b|United States",name) else name)
                    if town and state: where.append(f"{town}, {state}")
                    elif not away: where.append(name)
                place = places(where)
                job = sources.known(Job("adp",f"{cid}:{id}",e["name"],word(j.get("requisitionTitle")).strip(),f"{ADP}mdf/recruitment/recruitment.html?cid={cid}&ccId={cc}&jobId={urllib.parse.quote(shown,safe='')}&lang=en_US",
                    place,posted_at=moment(j.get("postDate")),work_mode_hint=REMOTE if place.lower().startswith("remote") else None))
                out.append(job); details[job.id] = f"{api}/{id}",ask
        at += len(found)
        if not found or None in counts or at>=max(counts): break
    return out,enough(len({j.id for j in out}),counts),details
def adp_full(job,at,web): return rest(job,plain(web.json(*at).get("requisitionDescription")))

# ---- Rippling: https://ats.rippling.com/SLUG/jobs
def rippling(e,web):
    slug,held,at,whole,last = e["slug"],{},0,True,None
    while at<MOST_PAGES:
        data = web.json(f"https://ats.rippling.com/api/v2/board/{slug}/jobs",dict(page=at))
        pages = count(data.get("totalPages")); found = listed(data,"items",pages); whole = whole and bool(found) and found!=last; last = found
        for j in web.rows(found):
            with web.one():
                if not re.fullmatch(SLUG,word(j["id"])): raise ValueError
                held.setdefault(j["id"],[]).append(j)      # a job is listed once for each place
        at += 1
        if pages is None or at>=pages: break
    out,details = [],{}
    for id,copies in held.items():
        with web.one():
            where,modes = [],set()
            for x in (x for j in copies for x in j.get("locations") or []):
                how = mode(x.get("workplaceType")); modes.add(how); town,name,state = word(x.get("city")),word(x.get("name")),word(x.get("stateCode"))
                if how==REMOTE: where.append("Remote - "+(name if town else word(x.get("country")) or name or "United States"))
                else: where.append(f"{town}, {state}" if town and state else name)
            job = sources.known(Job("rippling",f"{slug}:{id}",e["name"],word(copies[0].get("name")).strip(),f"https://ats.rippling.com/{slug}/jobs/{id}",places(where),
                work_mode_hint=modes.pop() if len(modes)==1 else None))
            out.append(job); details[job.id] = f"https://api.rippling.com/platform/api/ats/v1/board/{slug}/jobs/{id}"
    return out,whole and pages is not None and at>=pages,details
def rippling_full(job,at,web):
    d = web.json(at); said,pay = d.get("description") or {},(d.get("payRangeDetails") or [{}])[0]
    per = pay.get("frequency")
    low,high = a_year(pay.get("rangeStart"),per),a_year(pay.get("rangeEnd"),per)
    return rest(job,"\n\n".join(filter(None,(plain(said.get(k)) for k in ("role","company")))),posted_at=job.posted_at or moment(d.get("createdOn")),
        salary_min=low,salary_max=high,salary_text=sources.pay_words(low,high))

# ---- Paylocity: https://recruiting.paylocity.com/Recruiting/Jobs/All/ID
PAYLOCITY = "https://recruiting.paylocity.com/Recruiting/Jobs/"
def paylocity_id(e):
    u = parts(e["url"],r"recruiting\.paylocity\.com"); m = u and re.match(rf"/[Rr]ecruiting/[Jj]obs/All/({UUID})(?=/|$)",u.path)
    return m[1] if m else None
def paylocity(e,web):
    out,details = [],{}
    for j in web.rows(data_from(page(web,PAYLOCITY+"All/"+paylocity_id(e)),"window.pageData =")["Jobs"]):
        with web.one():
            if j.get("IsInternal"): continue
            if type(id := j["JobId"]) is not int: raise ValueError
            name,at = word(j.get("LocationName")).strip(),j.get("JobLocation") or {}
            town,state = word(at.get("City")),word(at.get("State"))
            if m := re.fullmatch(r"(?i)remote worker ?- ?([A-Z]{2})",name): place = "Remote - "+m[1].upper()
            elif j.get("IsRemote"): place = f"Remote; {name}" if name else "Remote - United States"
            else: place = f"{town}, {state}" if town and state else name
            job = sources.known(Job("paylocity",str(id),e["name"],word(j.get("JobTitle")).strip(),f"{PAYLOCITY}Details/{id}",place,plain(j.get("Description")),moment(j.get("PublishedDate")),
                REMOTE if place.lower().startswith("remote") else None))
            out.append(job); details[job.id] = job.url
    return out,True,details
def paylocity_full(job,at,web): return rest(job,plain(posting_data(page(web,at)).get("description")))

# ---- NEOGOV: the feed of one agency at governmentjobs.com. It holds the full postings
def neogov(e,web):
    slug,out = e["slug"],[]
    text = page(web,"https://www.governmentjobs.com/SearchEngine/JobsFeed",dict(agency=slug))
    if "<rss" not in text[:1000]: raise ValueError
    head,*items = text.split("<item")
    m = re.search(r", ?([A-Z]{2})$",inside(head,"title")); state = e.get("state") or (m and m[1])      # "Exampleton, City of (OH), OH"
    for item in web.rows(items):
        with web.one():
            item = item.split("</item>",1)[0]
            def tag(name):
                for name in ("joblisting:"+name,name):
                    a = item.find(f"<{name}>"); b = item.find(f"</{name}>",a)
                    if 0<=a<b:
                        v = item[a+len(name)+2:b].strip()
                        return v[9:-3] if v.startswith("<![CDATA[") else html.unescape(v)
                return ""
            link,per = tag("link").strip(),line(tag("salaryInterval"))
            day = re.search(r"\b(\d{1,2} [A-Z][a-z]{2} \d{4})\b",tag("advertiseFromDate"))
            low,high = tag("minimumSalary").replace(",",""),tag("maximumSalary").replace(",","")
            said = " - ".join(f"${n:,.2f}" for n in map(number,(low,high)) if n)
            out.append(sources.known(Job("neogov",f"{slug}:{tag('jobId').strip() or link}",e["name"],line(tag("title")),link,in_state(line(tag("location")),state),
                "\n\n".join(filter(None,(plain(tag(k)) for k in ("description","examplesofduties","qualifications","supplementalinformation")))),
                datetime.strptime(day[1],"%d %b %Y").date().isoformat() if day else None,salary_min=a_year(low,per),salary_max=a_year(high,per),
                salary_text=(f"{said} per {per.lower()}" if per else said) if said else None)))
    return out,text.rstrip().endswith("</rss>"),{}

# ---- Taleo Business Edition: https://HOST.tbe.taleo.net/SITE/ats/careers/v2/searchResults?org=NAME&cws=NUMBER
TALEO_PAGE = 10      # a board that lists as many may hold more, which only its own page can ask for
def taleo_board(e):
    """(where the board's pages are, org, cws)"""
    u = parts(e["url"],r"[a-z0-9-]{1,60}\.tbe\.taleo\.net"); m = u and re.fullmatch(r"(/[A-Za-z0-9]{1,60}/ats/careers/v2/)searchResults",u.path)
    org,cws = (one_of(u.query,"org",r"[A-Za-z0-9_-]{1,60}"),one_of(u.query,"cws",r"\d{1,9}")) if m else (None,None)
    return (f"https://{u.netloc}{m[1]}",org,cws) if org and cws else None
def taleo(e,web):
    (base,org,cws),out,details = taleo_board(e),[],{}
    text = page(web,base+"searchResults",dict(org=org,cws=cws))
    if "oracletaleocwsv2" not in text: raise ValueError
    rows = text.split('<h4 class="oracletaleocwsv2-head-title">')[1:]
    for row in web.rows(rows):
        with web.one():
            row = row[:CARD]; link = re.search(r'<a href="([^"\s<>]{1,900})"',row)
            u = urllib.parse.urlsplit(urllib.parse.urljoin(base,html.unescape(link[1])))
            rid = one_of(u.query,"rid",r"\d{1,20}")
            if not rid or not one_of(u.query,"org",re.escape(org)) or u.scheme!="https" or not u.path.endswith("/viewRequisition") or f"https://{u.netloc}/{u.path.split('/')[1]}/"!=base.removesuffix("ats/careers/v2/") or ".." in u.path: raise ValueError
            after = row.split("</h4>",1)[1].split("<div")      # the kind of work, and then the place
            place = line(after[2].partition(">")[2].split("</div>",1)[0]) if len(after)>2 else ""
            job = sources.known(Job("taleo_tbe",f"{org}:{rid}",e["name"],inside(row,"a"),urllib.parse.urlunsplit(u._replace(fragment="")),in_state(place,e.get("state"))))
            if job.id in details: continue
            out.append(job); details[job.id] = job.url
    return out,len(rows)<TALEO_PAGE,details
def taleo_full(job,at,web):
    text = plain(without(page(web,at),"script","style","header","footer","nav"))
    return rest(job,text[text.index(job.title):])      # a page without the title is not this posting's

# ---- PeopleSoft: https://HOST/NUMBER, the short link of a search page. JOB-11 v2
# The host is the employer's own, so it comes from the owner's list. The search keeps its place in cookies and in hidden
# fields of the page, and the short link leads to it by a redirect. All of it stays on that host and ends with the read.
PLACES = dict(id="HRS_APP_JBSCH_I_HRS_JOB_OPENING_ID",title="SCH_JOB_TITLE",place="LOCATION",part="HRS_BU_DESCR",opened="SCH_OPENED")
NOT_OUTSIDE = r"(local|localhost|localdomain|internal|intranet|lan|home|corp|private|arpa|test|docker|box|homenet|intra|workgroup|ip|ts\.net|nip\.io|sslip\.io)"
HOPS = sources.SPARE      # requests for one page, redirects included
NAT64 = ipaddress.ip_network("64:ff9b::/96")      # an IPv4 address inside an IPv6 one
OLD_FORMS = tuple(map(ipaddress.ip_network,("::/96","::ffff:0:0:0/96")))      # other IPv6 ways to write an IPv4 address, none of them public
def public(ip):
    """Whether the address is one on the internet. An IPv4 address inside an IPv6 one is judged as itself."""
    if ip.version==6 and ip in NAT64: ip = ipaddress.IPv4Address(ip.packed[-4:])
    if ip.version==6 and any(ip in n for n in OLD_FORMS): return False
    return ip.is_global and not ip.is_multicast and not getattr(ip,"is_site_local",False)
def outside(host):
    """The addresses of a public name, to connect to. A name that leads into the home is refused."""
    try: found = [ipaddress.ip_address(i[4][0].split("%")[0]) for i in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)]
    except (OSError,ValueError): raise sources.Trouble("could not be reached") from None
    found = list(dict.fromkeys(getattr(ip,"ipv4_mapped",None) or ip for ip in found))
    if not found: raise sources.Trouble("could not be reached")
    if not all(map(public,found)): raise sources.Trouble("is not at a public address")
    return [str(ip) for ip in found]
class Visit:
    def __init__(self,host): self.host,self.cookies,self.to,self.url = host,httpx.Cookies(),"",None
    def page(self,web,url,form=None):
        at = outside(self.host)
        for _ in range(HOPS):
            if (u := urllib.parse.urlsplit(url)).scheme!="https" or u.netloc not in (self.host,self.host+":443"): raise sources.Moved("sent Atlas to another address")
            self.url = url
            try: return web.ask(url,accept=PAGE,visit=self,form=form,at=at).decode("utf-8","replace")
            except sources.Moved: url,form = urllib.parse.urljoin(url,self.to),None
        raise sources.Moved("sent Atlas to another address")
def peoplesoft_host(e):
    u = parts(e["url"],r"(?:[a-z0-9-]{1,63}\.){1,5}[a-z]{2,24}")
    return u.netloc if u and re.fullmatch(r"/\d{1,9}",u.path) and not re.search(rf"\.{NOT_OUTSIDE}$",u.netloc) else None
def column(text,name):
    """{row: text} of one column of the results."""
    out = {}
    for part in text.split(f"id='{name}$")[1:]:
        m = re.match(r"(\d{1,5})'",part)
        if m: out[int(m[1])] = line(part[:CARD].partition(">")[2].split("</span>",1)[0])
    return out
def peoplesoft(e,web):
    host = peoplesoft_host(e); visit = Visit(host); text = visit.page(web,e["url"]); to = visit.url.split("?")[0]
    form = {html.unescape(k):html.unescape(v) for k,v in re.findall(r"<input type='hidden' name='([^'<>]{1,200})' id='[^'<>]{0,200}' value='([^']*)'",text)}
    said = lambda text:[int(re.sub(r"\D","",n)) for n in re.findall(r"(?<![\d,.])(\d{1,3}(?:[,.\s]\d{3}){1,2}|\d{1,7}) rows\b",text)]
    counts = said(text); rows,step = column(text,PLACES["id"]),int(form.get("ICStateNum") or 1)
    if not counts or not rows and max(counts): raise ValueError
    for _ in range(MOST_PAGES):
        if len(rows)>=max(counts): break
        form |= dict(ICAction="HRS_AGNT_RSLT_I$hdown$0",ICAJAX="1",ICStateNum=str(step)); more = visit.page(web,to,form); counts += said(more)      # "more", which adds to the list
        if len(found := column(more,PLACES["id"]))<=len(rows): break
        text,rows,step = more,found,step+1
    out,details,held = [],{},{k:column(text,v) for k,v in PLACES.items()}
    for n,id in web.rows(list(rows.items())):
        with web.one():
            if not re.fullmatch(r"\d{1,12}",id): raise ValueError
            day = held["opened"].get(n)
            job = sources.known(Job(e["ats"],id,e["name"],held["title"][n],f"https://{host}/{id}",in_state(held["place"].get(n,""),e.get("state")),
                posted_at=datetime.strptime(day,"%m/%d/%Y").date().isoformat() if day else None))
            out.append(job); details[job.id] = held["part"].get(n,"")
    return out,len(rows)>=max(counts),details
def peoplesoft_full(job,part,web):
    text = plain(without(Visit(urllib.parse.urlsplit(job.url).netloc).page(web,job.url),"script","style"))
    text = text[text.index("Introduction"):]
    return rest(job,f"Department: {part}\n\n{text}" if part else text)

def short(e): return None if re.fullmatch(SLUG,e["slug"] or "") else "slug must be the board's short name"
def address(find,like): return lambda e:None if find(e) else "url must be like "+like
sources.COMPANY.update(icims=icims,ultipro=ultipro,oracle=oracle,adp=adp,rippling=rippling,paylocity=paylocity,neogov=neogov,taleo_tbe=taleo,peoplesoft=peoplesoft)
sources.FULL.update({k:only_this(f) for k,f in dict(icims=icims_full,ultipro=ultipro_full,oracle=oracle_full,adp=adp_full,rippling=rippling_full,paylocity=paylocity_full,taleo_tbe=taleo_full,peoplesoft=peoplesoft_full).items()})
# A Paylocity posting names its employer nowhere but in the name the owner gave, so its scope is that name.
sources.SCOPE.update(peoplesoft=lambda e:("url",f"https://{peoplesoft_host(e)}/"),icims=lambda e:("external_id",icims_host(e)+":"),ultipro=lambda e:("url",ultipro_board(e)+"/OpportunityDetail?"),oracle=lambda e:("url",oracle_page(*oracle_board(e))),
    adp=lambda e:("external_id",adp_ids(e)[0]+":"),paylocity=lambda e:("company",posting.tidy(posting.shown(e["name"]),posting.TITLE)),taleo_tbe=lambda e:("external_id",taleo_board(e)[1]+":"))
sources.CHECK.update(peoplesoft=address(peoplesoft_host,"https://HOST/NUMBER, at a public site"),rippling=short,neogov=short,icims=address(icims_host,"https://careers-NAME.icims.com"),ultipro=address(ultipro_board,"https://recruiting.ultipro.com/COMPANY/JobBoard/ID"),
    oracle=address(oracle_board,"https://NAME.fa.REGION.oraclecloud.com/hcmUI/CandidateExperience/en/sites/SITE"),adp=address(adp_ids,ADP+"mdf/recruitment/recruitment.html?cid=ID"),
    paylocity=address(paylocity_id,PAYLOCITY+"All/ID"),taleo_tbe=address(taleo_board,"https://NAME.tbe.taleo.net/SITE/ats/careers/v2/searchResults?org=ORG&cws=NUMBER"))
