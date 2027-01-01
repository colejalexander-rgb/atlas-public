"""A guess at an employer's industry, from fixed words (JOB-30). Nothing is stored and nothing is asked outside.

The employer's name decides first. Else the posting's text, and only where it is clear: it says "we are a ...", or it
holds two phrases of one industry and more of it than of any other. Anything else is Unknown.
"""
import json, re

INDUSTRIES = ("Health care","Insurance","Banking and lending","Software and IT","Government","Education","Manufacturing","Retail",
    "Construction and property","Nonprofit","Transport and logistics")
UNKNOWN = "Unknown"
CHOICES = (*INDUSTRIES,UNKNOWN)      # what the owner can filter by, in this order
HEALTH,INSURANCE,BANKING,SOFTWARE,GOVERNMENT,EDUCATION,MAKING,RETAIL,BUILDING,NONPROFIT,TRANSPORT = INDUSTRIES
READ = 30_000      # characters of a posting that are read

def whole(words): return re.compile(r"(?<!\w)(?:"+words+r")(?!\w)",re.I)
def phrase(words):
    """(what a text with it must hold, the pattern). Looking for the plain letters first keeps thousands of postings fast."""
    plain = re.match(r"[a-z0-9 ]+",words)[0]
    if words[len(plain):].startswith("?"): plain = plain[:-1]      # that letter may be left out
    return plain,re.compile(r"(?<!\w)(?:"+words+r")(?!\w)")      # for a text in small letters. Not \b, which fails after ")"
# In this order: the first that the name holds decides, so that "Health Insurance" is insurance and "University Hospital" health care.
NAMES = [(industry,whole(words)) for industry,words in (
    (GOVERNMENT,r"(?:city|county|town|village|borough|township|state|commonwealth) of|department of"),
    (NONPROFIT,r"food bank"),
    (INSURANCE,r"insurance|assurance|reinsurance"),
    (HEALTH,r"blood bank|hospitals?|health ?care|health system|medical (?:center|centre|group)|clinics?|university (?:health|medical)"),
    (EDUCATION,r"university|college|schools?|school district|academy|isd"),
    (GOVERNMENT,r"county|municipal\w*|government|police|sheriff"),
    (HEALTH,r"health|medical|dental|pharma\w*|pediatric\w*|therapeutics|hospice"),
    (SOFTWARE,r"software|technologies|technology|saas|cybersecurity|cyber|cloud|it (?:services|solutions)"),
    (BANKING,r"bank|bancorp|banking|bancshares|credit union|lending|lenders?|mortgage|loans?"),
    (MAKING,r"manufacturing|industries|industrial|foundry|fabrication"),
    (BUILDING,r"construction|builders|contracting|contractors|realty|real estate|properties|property (?:management|group)|roofing"),
    (TRANSPORT,r"logistics|trucking|freight|transit|transportation|transport|airlines?|airways|railway|railroad"),
    (RETAIL,r"stores?|retail(?:ers?)?|supermarkets?|grocery|outlet"),
    (NONPROFIT,r"foundation|non-?profit|charit\w+|ymca|united way"))]
# What an employer says of itself after "we are a", with up to five words between.
SELF = {industry:re.compile(r"\bwe(?: are|'re|’re)\s+(?:a|an|the)\s+(?:[\w,&-]+\s+){0,5}?(?:"+words+r")\b",re.I) for industry,words in (
    (HEALTH,r"hospital|health system|health ?care (?:provider|organization|company)|medical (?:center|practice|group)|clinic"),
    (INSURANCE,r"insurance (?:company|carrier|agency|provider|group)|insurer"),
    (BANKING,r"bank|credit union|(?:mortgage )?lender|lending company"),
    (SOFTWARE,r"software (?:company|provider|firm|vendor)|saas (?:company|provider|platform)"),
    (GOVERNMENT,r"government agency|county government|city government|municipality"),
    (EDUCATION,r"university|college|school district|school"),
    (MAKING,r"manufacturer|manufacturing company"),
    (RETAIL,r"retailer|retail (?:company|chain)"),
    (BUILDING,r"construction (?:company|firm)|general contractor|property management company|home ?builder"),
    (NONPROFIT,r"non-?profit|charity"),
    (TRANSPORT,r"(?:logistics|trucking|transportation|freight) (?:company|provider|carrier)"))}
# Words for the employer's trade, not for duties that any employer has. Health cover and bank holidays are left alone.
PHRASES = {industry:[phrase(w) for w in words] for industry,words in (
    (HEALTH,("patient care","our patients","hospitals?","health system","clinical","medical center","nurses","physicians")),
    (INSURANCE,("insurance (?:company|carrier|agency)","insurer","policyholders?","underwriting","claims (?:adjusters?|processing)","reinsurance","actuarial")),
    (BANKING,("banking","loan officers?","lending","mortgages?","deposit accounts","fdic","credit union","commercial loans")),
    (SOFTWARE,("software company","our software","saas","software as a service","our platform","software products?","software development company")),
    (GOVERNMENT,("civil service","city government","county government","public sector employer","residents of the (?:city|county)","taxpayers","city council","board of (?:county )?commissioners","government agency")),
    (EDUCATION,("our students","students and (?:faculty|staff)","faculty","school district","our campus","curriculum","classrooms?")),
    (MAKING,("we manufacture","manufacturing (?:facility|plant|company)","production (?:floor|lines?)","assembly lines?","leading manufacturer")),
    (RETAIL,("our stores","retail stores","store (?:associates|locations)","merchandising","our shoppers")),
    (BUILDING,("construction (?:company|projects)","general contractor","job sites","property management","our tenants","subcontractors")),
    (NONPROFIT,("non-?profit",r"501\(c\)\(3\)|501c3","donors","charitable","volunteers")),
    (TRANSPORT,("freight","trucking","our fleet","cdl drivers","shipments","logistics company")))}

def by_name(company): return next((industry for industry,said in NAMES if said.search(company or "")),None)
def by_text(text):
    text = " ".join((text or "")[:READ].split()).lower()
    own = [industry for industry,said in SELF.items() if said.search(text)] if "we" in text else []
    if len(own)==1: return own[0]
    hits = sorted(((sum(plain in text and bool(said.search(text)) for plain,said in words),industry) for industry,words in PHRASES.items()),reverse=True)
    return hits[0][1] if hits[0][0]>=2 and hits[0][0]>hits[1][0] else UNKNOWN
def guess(company,text): return by_name(company) or by_text(text)

_known = {}      # by the employer and the digest of the text, so that a posting is read once
BATCH = 200      # texts held at a time
def guesses(c,ids):
    """{ID: the guess at its industry}. A text is read only for a posting that is new here and whose employer's name says nothing."""
    rows = c.execute("SELECT id,company,text FROM job_postings WHERE id IN (SELECT value FROM json_each(?))",(json.dumps(ids),)).fetchall()
    new = {(company,text):by_name(company) for _,company,text in rows if (company,text) not in _known}
    unread = {}      # by the digest of the text, the employers that wait for it
    for (company,text),found in new.items():
        if found: _known[company,text] = found
        else: unread.setdefault(text,[]).append(company)
    wanted = [t for t in unread if t]
    for start in range(0,len(wanted),BATCH):
        for digest,said in c.execute("SELECT digest,text FROM job_texts WHERE digest IN (SELECT value FROM json_each(?))",(json.dumps(wanted[start:start+BATCH]),)):
            industry = by_text(said)
            for company in unread.pop(digest): _known[company,digest] = industry
    for text,companies in unread.items():      # no kept text: the posting holds its own, or none
        for company in companies: _known[company,text] = by_text(text)
    out = {id:_known[company,text] for id,company,text in rows}
    if len(_known)>100_000: _known.clear()      # far more than one person's list holds
    return out
