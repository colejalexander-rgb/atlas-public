"""The list as it counts: every posting with its status, the one rating that is shown, its pay, and the reasons (JOB-05).

It only reads. What the page asks for and how it is sorted and filtered is in job_search.py.
"""
import hashlib, json, re
import job_industry
from adapters.jobsearch.posting import company_key
from core import fail
from job_store import SENT, about, gone, rows, words_of

UNCOMPARED = "not compared with a resume, so closeness, experience gaps and missing skills are left out"
SHOWN = """SELECT p.id,p.title,p.company,p.location,p.salary_text,p.salary_min,p.salary_max,p.first_seen,p.last_seen,p.active,p.link_status,p.duplicate_of,CASE WHEN o1.dedupe_key<>'' AND o1.dedupe_key NOT LIKE '|%' THEN o1.dedupe_key ELSE coalesce(o1.id,p.id) END job,d.status,d.updated_at,
 r.passed kept,r.rank,r.sal_min,r.sal_max,r.sal_source,r.scored_at,r.ai_scored_at,r.ai_verdict,r.rule_verdict,r.rule_components IS NOT NULL ruled,r.ai_fit IS NOT NULL AND r.components IS NOT NULL ai,f.added=1 own,o.at yours,r.rule_components LIKE '%"scale"%' hire,r.work_mode mode,r.commute_min drive,l.commute_min near_drive,r.family,l.kind,
 l.passed near,l.score,l.hourly_min,l.hourly_max,l.pay_source,l.scored_at near_at,s.absent
 FROM job_postings p LEFT JOIN job_postings o1 ON o1.id=coalesce(p.duplicate_of,p.id) LEFT JOIN job_decisions d ON d.id=p.id LEFT JOIN job_ratings r ON r.id=p.id LEFT JOIN job_locals l ON l.id=p.id LEFT JOIN job_fetched f ON f.id=p.id LEFT JOIN job_signs s ON s.id=p.id LEFT JOIN job_own o ON o.id=p.id AND o.seen=0"""
PER_YEAR = {2080:"hourly",260:"daily",52:"weekly",26:"two-weekly",12:"monthly"}   # how the older app makes pay yearly
def numbers(wording): return [float(n.replace(",",""))*(1000 if k else 1) for n,k in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(k\b)?",wording or "",re.I)]
def worked_from(low,high,wording):
    """What a yearly figure was worked out from, or None. The older app kept the wording, but not that it had multiplied."""
    said = numbers(wording)
    near = lambda times:any(abs(n*times-v)<=1 for n in said for v in (low,high) if v)
    if near(1): return None
    return next((name for times,name in PER_YEAR.items() if near(times)),None) or ("hourly" if re.search(r"/\s*h(ou)?r\b|\bhour(ly)?\b|\bhr\b",wording or "",re.I) else None)
def pay(p):
    """(pay in words, how the posting said it). A figure the older app worked out says so, and one its AI read says that."""
    dollars = lambda v:f"${v:,.2f}".removesuffix(".00")
    def span(low,high,unit): return (dollars(low) if low==high else f"{dollars(low)} to {dollars(high)}" if low and high else f"from {dollars(low)}" if low else f"up to {dollars(high)}")+unit
    if p["local"] and (p["hourly_min"] or p["hourly_max"]):
        low,high,wording = p["hourly_min"],p["hourly_max"],p["pay_source"] or p["salary_text"]
        return span(low,high," an hour")+(", worked out from yearly pay" if any(abs(n/2080-v)<.01 for n in numbers(wording) if n>=300 for v in (low,high) if v) else ""),wording
    low,high,wording = p["sal_min"],p["sal_max"],p["sal_source"]
    if not (low or high): low,high,wording = p["salary_min"],p["salary_max"],p["salary_text"]
    if wording=="posted": wording = None   # the older app's word for figures that came without any
    if not (low or high): return (wording or p["salary_text"] or "Pay unknown"),wording or p["salary_text"]
    if (wording or "").startswith("AI"): return span(low,high," a year")+" (AI read)",None
    if max(low or 0,high or 0)<300: return span(low,high," an hour"),wording   # too little for a year
    made = worked_from(low,high,wording)
    return span(low,high," a year")+(f", worked out from {made} pay" if made else ""),wording
def yearly(low,high):
    """The most a job pays in a year, or None. The older app keeps small figures as pay by the hour."""
    most = max(low or 0,high or 0)
    return None if not most else most*2080 if most<300 else most
def paid(r): return yearly(r["sal_min"],r["sal_max"]) or yearly(r["salary_min"],r["salary_max"]) or yearly(r["hourly_min"],r["hourly_max"])
SORTS = ("best","pay","drive","newest")
def arrange(found,sort):
    """The list in the order that was asked for (JOB-30). It is sorted where it stands, and what comes out equal stays as it was."""
    if sort=="newest": found.sort(key=lambda p:p["first_seen"],reverse=True)
    elif sort=="pay": found.sort(key=lambda p:-(paid(p) or 0))
    elif sort=="drive": found.sort(key=lambda p:0 if p["mode"]=="remote" else 10**9 if p["drive"] is None else p["drive"])
    else: found.sort(key=lambda p:(p["rank"] is None,bool(p["local"]),p["verdict"]=="skip",-(p["rank"] or 0)))      # long shots after the rest, then local jobs, then what has no score
def role_names(settings):
    """The types of role to choose from: the title families, then the kinds of local job."""
    return [*settings["titles"]["families"],*("local:"+k for k in settings.get("local",{}).get("kinds",{}))] if settings else []
def role_words(names): return [("Local: " if n.startswith("local:") else "")+n.removeprefix("local:").replace("_"," ") for n in names]+["Other"] if names else []
def of_industry(c,found,n):
    """The jobs of one industry: n counts from 1 in job_industry.CHOICES. 0 is all. A number, as for the type of role."""
    if not n: return found
    known,want = job_industry.guesses(c,[p["id"] for p in found]),job_industry.CHOICES[n-1]
    return [p for p in found if known[p["id"]]==want]
def of_role(found,names,n):
    """The jobs of one type: n counts from 1, and one past the named ones is the rest. 0 is all. A number, so that no address holds a name."""
    if not n or not names: return found
    return [p for p in found if (p["role"]==names[n-1] if n<=len(names) else p["role"] not in names)]
RAW = ("ai_scored_at","scored_at","salary_text","salary_min","salary_max","sal_min","sal_max","sal_source","hourly_min","hourly_max","pay_source")
def shown(c,only=None):
    """Every posting as the list needs it, with the owner's status and the one rating that counts. only: just these IDs, which must be all postings of a job.
    What nobody sees until a posting is drawn, its pay and reasons, reasons() works out, because there can be tens of thousands here."""
    cursor = c.execute(SHOWN+(" WHERE p.id IN (SELECT value FROM json_each(?))" if only else ""),(json.dumps(only),) if only else ()); names = [n for n,*_ in cursor.description]; found = [dict(zip(names,r)) for r in cursor]
    refused,employers = set(),set()
    for job,company,reasons in c.execute("SELECT job_id,company,reasons FROM job_passes WHERE active=1"):
        if job: refused.add(job)
        if company and "company" in words_of(reasons): employers.add(company_key(company))
    for p in found: p["status"] = p["status"] or ("passed" if p["id"] in refused else None)
    other = {about(c,kind,json.loads(d)) for kind,d in c.execute("SELECT kind,data FROM job_theirs")}
    for p in found: p["differs"] = bool(other and {p["duplicate_of"] or p["id"],company_key(p["company"])}&other)
    # A decision about one copy of a posting is about the same job, also when the job is listed again (JOB-17). That on the copy
    # shown for the others goes first, when both were listed at the same time. Then one that was sent, and then the last.
    decided,by_id = {},{p["id"]:p for p in found}
    for p in sorted(found,key=lambda p:(p["status"] in SENT and p["status"]!="closed",p["updated_at"] or "",not p["duplicate_of"],p["id"]),reverse=True):
        if p["status"]: decided.setdefault(p["job"],p)
    def about_it(p):
        first = by_id.get(p["duplicate_of"])
        q = first if first and first["status"] and together(p,first) else decided.get(p["job"])
        return (q["id"],q["status"]) if q else (None,None)
    said = {p["id"]:about_it(p) for p in found if not p["status"]}
    for p in found:
        p["decided_on"],status = (None,None) if p["status"] else said[p["id"]]
        p["status"] = p["status"] or status or ("hidden" if employers and company_key(p["company"]) in employers else "none")
        # The older app's local list has its own rating, for a posting that its first list did not keep.
        near,kept = p.pop("near"),p.pop("kept"); p["local"],p["dropped"] = bool(near and not kept),kept==0 and not near
        ai,ruled,own,by_ai,by_rule,near_at,score = (p.pop(k) for k in ("ai","ruled","own","ai_verdict","rule_verdict","near_at","score"))
        hire,near_drive,family,kind = (p.pop(k) for k in ("hire","near_drive","family","kind"))
        p["role"] = "local:"+(kind or "") if p["local"] else family
        if p["local"]: p.update(by="atlas" if own else "local",verdict=None,rank=score,rated=near_at,mode=None,drive=near_drive)
        elif hire: p.update(by="atlas",verdict=by_rule,rated=p["scored_at"])
        else: p.update(by="ai" if ai else ("atlas" if own else "rules") if ruled else None,verdict=by_ai if ai else by_rule if ruled else None,rated=ai and p["ai_scored_at"] or p["scored_at"])
        p["old"] = not p["local"] and not hire and p["rank"] is not None      # rated before a score meant the chance of being hired (JOB-30)
        if p["dropped"]: p.update(verdict=None,rank=None)   # what is left of its rating says nothing
        p["gone"] = gone(p)      # absent stays beside it: the date of the copy that lacked it, or None
    stand_ins(found)
    return found
def part_of(found,start,size):
    """(a part of a list, what stood before it and what stands up to its end, each as a short digest of the IDs). A page that loads
    a list part by part sees by them whether the list is still the one it began with (JOB-27)."""
    mark = lambda end:hashlib.sha256("\n".join(p["id"] for p in found[:end]).encode()).hexdigest()[:16]
    return found[start:start+size],dict(before=mark(start),mark=mark(start+size))
def together(a,b):
    """Whether two postings of a job were listed at the same time. Otherwise the job was listed again."""
    return a["first_seen"]<=b["last_seen"] and b["first_seen"]<=a["last_seen"]
def lines(c,every):
    """[(decision, the posting it leads to)]. Each decision stands for itself, but one on a copy gives way to that on the posting
    shown for it, when both were listed at the same time."""
    held,by_id,jobs = {row["id"]:row for row in rows(c,"decisions")},{p["id"]:p for p in every},{}
    for p in every: jobs.setdefault(p["job"],[]).append(p)
    out = []
    for id,row in held.items():
        if not (p := by_id.get(id)): continue
        family = [q for q in jobs[p["job"]] if q["id"] in held and q is not p and (q["duplicate_of"] or q["id"])==(p["duplicate_of"] or id)]
        if any(together(p,q) and (bool(q["duplicate_of"]),q["id"])<(bool(p["duplicate_of"]),id) for q in family): continue
        q = led_to(row,jobs[p["job"]])
        out.append((row,q if (q["decided_on"] or q["id"])==id else p))      # never to one that shows another decision when it is opened
    return out
def talked(c):
    """What stands about interviews and offers (JOB-18): whether the next step of a decision is one that was set for an interview, and whether the owner accepted
    and has only the first day to come."""
    steps,accepted = {},set()
    for id,given,yes in c.execute("SELECT id,steps,json_extract(data,'$.offer.accepted') FROM job_talks"):
        steps[id] = json.loads(given)
        if yes: accepted.add(id)
    def about_step(id,step,at): return [step,at] in steps.get(id,()) and step.startswith(("Interview","Phone screen")),id in accepted and step in (None,"","First day","Answer the offer")
    return about_step
PREPARING = ("shortlisted","ready_to_apply")

def preparing(c,every):
    """The canonical posting for each decision still in preparation."""
    return [(row,p) for row,p in lines(c,every) if row["status"] in PREPARING]

def led_to(row,same):
    """The posting a decision is about. One that had closed before the owner applied gives way to the one that was listed then (JOB-17)."""
    own,sent = next(p for p in same if p["id"]==row["id"]),row["applied_at"] if row["status"] in SENT else None
    # While the posting shown for its repeats is open, it is the one the list shows.
    if shown := next((p for p in same if p["id"]==own["duplicate_of"] and p["gone"]!="closed"),None): return shown
    if own["gone"]!="closed" or row["status"] in SENT and (not sent or own["last_seen"]>=sent): return own
    later = [p for p in same if p["first_seen"]>own["last_seen"] and (not sent or p["first_seen"]<=sent)]
    return max(later,key=lambda p:(not sent and p["gone"] is None,p["first_seen"],p["id"]),default=own)
def stand_ins(found):
    """Which posting is offered for a job (JOB-17). stands: this one, which is open. That is a repeat only when no posting shown for the job is open and one closed.
    open_at: where a closed one is listed now. again: the day a job was first found that closed and was listed again."""
    jobs = {}
    for p in found:
        p.update(stands=False,open_at=None,again=None)
        jobs.setdefault(p["job"],[]).append(p)
    for same in jobs.values():
        heads = [p for p in same if not p["duplicate_of"]]
        still = [p for p in heads if p["gone"] is None] or [p for p in same if p["gone"] is None and any(h["gone"]=="closed" for h in heads)]
        if not still: continue
        now = min(still,key=lambda p:(p["rank"] is None or p["verdict"]=="skip",bool(p["local"]),p["first_seen"],p["id"])); now["stands"] = True
        shut = [p for p in same if p["gone"]=="closed"]
        for p in shut: p["open_at"] = now["id"]
        now["again"] = min((p["first_seen"] for p in shut if p["last_seen"]<now["first_seen"]),default=None)
def reasons(c,p):
    """A posting as the page gets it: its pay, and why, why not, what is missing and other remarks from the rating that is shown."""
    p["pay"],p["posted_pay"] = pay(p)
    p["industry"] = job_industry.guesses(c,[p["id"]])[p["id"]]      # a guess, see job_industry.py
    for name in RAW: del p[name]
    p.update(summary=None,why=[],why_not=[],gaps=[],flags=[],noted=[])
    if p["local"]:
        signals,flags = c.execute("SELECT signals,reasons FROM job_locals WHERE id=?",(p["id"],)).fetchone()
        p.update(why=words_of(signals),flags=words_of(flags))
    elif row := c.execute(f"SELECT ai_summary,{'ai_why,why_not,gaps' if p['by']=='ai' else 'rule_why,rule_why_not,rule_gaps'},reasons,ai_flags,kw_missing FROM job_ratings WHERE id=?",(p["id"],)).fetchone():
        p.update(dict(zip(("why","why_not","gaps"),map(words_of,row[1:4]))),summary=row[0] if p["by"]=="ai" else None,flags=words_of(row[4])+(words_of(row[5]) if p["by"]=="ai" else []))
        if p["by"]=="atlas" and row[6] is None: p["flags"].append(UNCOMPARED)      # Atlas holds no words of a resume
        # A label of the pay settings at the fetch would say the opposite of a rating made with today's.
        if p["by"]=="atlas" and "pay meets your target" in p["why"]: p["flags"] = [f for f in p["flags"] if not f.startswith("compromise pay")]
    if not p["local"] and p["by"]!="ai" and not p["dropped"]: p["noted"] = noted(c,p["id"])
    return p
PAY_LINE = re.compile(r"\$\s?\d|\b(?:pay|paid|salary|salaries|compensation|wages?|hourly|per (?:hour|year)|\d{2,3}k)\b|/\s?(?:hr|hour|yr|year)\b",re.I)
def noted(c,id):
    """What the older app's AI had noted as missing or against, without what it said about pay (JOB-30). Nothing counts it."""
    row = c.execute("SELECT gaps,why_not FROM job_ratings WHERE id=?",(id,)).fetchone()
    return list(dict.fromkeys(line for text in row or () for line in words_of(text) if isinstance(line,str) and not PAY_LINE.search(line)))
def is_weak(p): return p["status"]=="none" and (p["verdict"]=="skip" or p["dropped"])
def undecided(p): return p["status"] in ("none","hidden")
def set_aside(p):
    """One that left the older app's copy (JOB-15) is no longer offered, unless the owner decided about it."""
    return bool(p["absent"]) and undecided(p)
def listed(c,id):
    """One posting. Its status can come from a decision about another posting of the same job (JOB-17), so all of those are read."""
    row = c.execute("SELECT o.id,o.dedupe_key FROM job_postings p JOIN job_postings o ON o.id=coalesce(p.duplicate_of,p.id) WHERE p.id=?",(id,)).fetchone()
    lead,key = row or (c.execute("SELECT id,NULL FROM job_postings WHERE id=?",(id,)).fetchone() or fail(404,"No such posting"))
    same = [i for i, in c.execute("SELECT id FROM job_postings WHERE id IN (:lead,:id) OR duplicate_of=:lead OR dedupe_key=:key OR duplicate_of IN (SELECT id FROM job_postings WHERE dedupe_key=:key)",dict(lead=lead,id=id,key=key or None))]
    return next(p for p in shown(c,same) if p["id"]==id)
