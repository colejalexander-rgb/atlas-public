"""The list as it counts: every posting with its status, the one rating that is shown, its pay, and the reasons (JOB-05).

It only reads. What the page asks for and how it is sorted and filtered is in job_search.py.
"""
import json, re
from adapters.jobsearch.posting import company_key
from core import fail
from job_store import about, gone, words_of

UNCOMPARED = "not compared with a resume, so closeness, experience gaps and missing skills are left out"
SHOWN = """SELECT p.id,p.title,p.company,p.location,p.salary_text,p.salary_min,p.salary_max,p.first_seen,p.last_seen,p.active,p.link_status,p.duplicate_of,coalesce(nullif(o1.dedupe_key,''),o1.id,p.id) job,d.status,d.updated_at,
 r.passed kept,r.rank,r.sal_min,r.sal_max,r.sal_source,r.scored_at,r.ai_scored_at,r.ai_verdict,r.rule_verdict,r.rule_components IS NOT NULL ruled,r.ai_fit IS NOT NULL AND r.components IS NOT NULL ai,f.added=1 own,o.at yours,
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
def shown(c):
    """Every posting as the list needs it, with the owner's status and the one rating that counts."""
    cursor = c.execute(SHOWN); names = [n for n,*_ in cursor.description]; found = [dict(zip(names,r)) for r in cursor]
    refused,employers = set(),set()
    for job,company,reasons in c.execute("SELECT job_id,company,reasons FROM job_passes WHERE active=1"):
        if job: refused.add(job)
        if company and "company" in words_of(reasons): employers.add(company_key(company))
    for p in found: p["status"] = p["status"] or ("passed" if p["id"] in refused else None)
    other = {about(c,kind,json.loads(d)) for kind,d in c.execute("SELECT kind,data FROM job_theirs")}
    for p in found: p["differs"] = bool(other and {p["duplicate_of"] or p["id"],company_key(p["company"])}&other)
    # A decision about one copy of a posting is about the same job, also when the job is listed again (JOB-17). The copy that
    # is shown for the others goes first, and then one of another posting of the job.
    decided = {}
    for p in sorted(found,key=lambda p:(bool(p["duplicate_of"]),p["id"])):
        if p["status"]: decided.setdefault(p["duplicate_of"] or p["id"],p); decided.setdefault(("job",p["job"]),p)
    decided = {job:(p["id"],p["status"]) for job,p in decided.items()}
    for p in found:
        p["decided_on"],status = (None,None) if p["status"] else decided.get(p["duplicate_of"] or p["id"]) or decided.get(("job",p["job"]),(None,None))
        p["status"] = p["status"] or status or ("hidden" if employers and company_key(p["company"]) in employers else "none")
        # The older app's local list has its own rating, for a posting that its first list did not keep.
        near,kept = p.pop("near"),p.pop("kept"); p["local"],p["dropped"] = bool(near and not kept),kept==0 and not near
        ai,ruled,own,by_ai,by_rule,near_at,score = (p.pop(k) for k in ("ai","ruled","own","ai_verdict","rule_verdict","near_at","score"))
        if p["local"]: p.update(by="local",verdict=None,rank=score,rated=near_at)
        else: p.update(by="ai" if ai else ("atlas" if own else "rules") if ruled else None,verdict=by_ai if ai else by_rule if ruled else None,rated=ai and p["ai_scored_at"] or p["scored_at"])
        if p["dropped"]: p.update(verdict=None,rank=None)   # what is left of its rating says nothing
        p["gone"] = gone(p)      # absent stays beside it: the date of the copy that lacked it, or None
        p["pay"],p["posted_pay"] = pay(p)
        for name in ("ai_scored_at","scored_at","salary_text","salary_min","salary_max","sal_min","sal_max","sal_source","hourly_min","hourly_max","pay_source"): del p[name]
    stand_ins(found)
    return found
def stand_ins(found):
    """Which posting is offered for a job (JOB-17). stands: this one, which is open. That is a repeat only when each posting shown for the job closed.
    open_at: where a closed one is listed now. again: the day a job was first found that closed and was listed again."""
    jobs = {}
    for p in found:
        p.update(stands=False,open_at=None,again=None)
        jobs.setdefault(p["job"],[]).append(p)
    for same in jobs.values():
        heads = [p for p in same if not p["duplicate_of"]]
        still = [p for p in heads if p["gone"] is None] or [p for p in same if p["gone"] is None and all(h["gone"]=="closed" for h in heads)]
        if not still: continue
        now = min(still,key=lambda p:(p["rank"] is None or p["verdict"]=="skip",p["first_seen"],p["id"])); now["stands"] = True
        shut = [p for p in same if p["gone"]=="closed"]
        for p in shut: p["open_at"] = now["id"]
        now["again"] = min((p["first_seen"] for p in shut if p["last_seen"]<now["first_seen"]),default=None)
def reasons(c,p):
    """Why, why not, what is missing and other remarks, from the rating that is shown."""
    p.update(summary=None,why=[],why_not=[],gaps=[],flags=[])
    if p["local"]:
        signals,flags = c.execute("SELECT signals,reasons FROM job_locals WHERE id=?",(p["id"],)).fetchone()
        p.update(why=words_of(signals),flags=words_of(flags))
    elif row := c.execute(f"SELECT ai_summary,{'ai_why,why_not,gaps' if p['by']=='ai' else 'rule_why,rule_why_not,rule_gaps'},reasons,ai_flags,kw_missing FROM job_ratings WHERE id=?",(p["id"],)).fetchone():
        p.update(dict(zip(("why","why_not","gaps"),map(words_of,row[1:4]))),summary=row[0] if p["by"]=="ai" else None,flags=words_of(row[4])+(words_of(row[5]) if p["by"]=="ai" else []))
        if p["by"]=="atlas" and row[6] is None: p["flags"].append(UNCOMPARED)      # Atlas holds no words of a resume
        # A label of the pay settings at the fetch would say the opposite of a rating made with today's.
        if p["by"]=="atlas" and "pay meets your target" in p["why"]: p["flags"] = [f for f in p["flags"] if not f.startswith("compromise pay")]
    return p
def is_weak(p): return p["status"]=="none" and (p["verdict"]=="skip" or p["dropped"])
def undecided(p): return p["status"] in ("none","hidden")
def set_aside(p):
    """One that left the older app's copy (JOB-15) is no longer offered, unless the owner decided about it."""
    return bool(p["absent"]) and undecided(p)
def listed(c,id): return next((p for p in shown(c) if p["id"]==id),None) or fail(404,"No such posting")
