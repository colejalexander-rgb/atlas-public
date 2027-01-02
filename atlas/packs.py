"""What a Product Owner is told about its area, and nothing else (OWNER-01).

SENT names every field that may go to a provider. pick() lets nothing else through, whatever a function here hands it. The owner
says yes to this list. mark() stands for it, so a new field, or a new RULE after any other change of what is sent, ends that yes.
It only reads.
"""
import hashlib, json
from collections import Counter
from datetime import datetime, time as clock, timedelta, timezone
from zoneinfo import ZoneInfo
import advisors, briefs, core, job_day, job_list, job_me, job_places, job_results, screen
from job_store import lead, words_of

RULE = 1              # raise it when the same fields come to mean more than before
POSTINGS = 40         # new postings in one run, the best rated first
OPENING = 1200        # characters of a posting's own text
SHORT = 200           # and of any other field
MOST = 60_000         # characters of everything about the area
SKILLS = 40
AREAS = {"job-search":"Job Search"}
CAREER = "career"     # what the weekly look at the direction is told (JOB-25). It has a yes of its own and gets no notes
# area: {part: (what it is, {field: what the owner reads about it})}
SENT = {"job-search":{
    "numbers":("How many there are",{"new":"new postings worth a look","left_out":"new postings that did not fit in. The best rated go first, and these are not told later","open":"open applications","applied":"applications in all","answered":"applications that got an answer","offers":"offers"}),
    "skills":("Skills summary",{"words":"skills your resume and the postings have in common, as single words or phrases"}),
    "postings":("New postings since the last time",{"title":"title","company":"employer","place":"place","pay":"pay, as your list shows it","mode":"on site, hybrid or remote","seen":"day it was first seen","years":"years of experience it asks for","has":"skills it asks for that you have","lacks":"skills it asks for that you may lack","text":"the first 1,200 characters of its text, except for a job you typed in yourself"}),
    "applications":("Applications and saved postings that are open",{"title":"title","company":"employer","stage":"stage","next_day":"day of the next step","due":"whether something is due","silent":"days without news"}),
    "chosen":("What the person decided since the last time",{"title":"title","company":"employer","choice":"your choice, without the reason"})},
  CAREER:{
    "numbers":("How the applications went",{"sent":"applications in all","old_enough":"applications sent long enough ago to judge","answered":"applications that got an answer","interviews":"applications that led to an interview"}),
    "applications":("Applications",{"title":"title","company":"employer","stage":"stage","waited":"days until the first answer","resume":"the name of the resume you used"}),
    "skills":("Skills that good jobs ask for and your resume lacks",{"word":"the skill","jobs":"how many good jobs ask for it","compared":"out of how many"}),
    "searches":("What Atlas searches for now",{"words":"your search words"})}}

OWN = ("What it wrote itself",["its notes from last time","once a week the titles of its earlier tickets, and whether you approved them"])
PAGE = ("The area's page",["the whole page about this area, as anyone can read it in Atlas's public project"])     # NOTES-02

def mark(area): return hashlib.sha256(core.stringify([RULE,*([] if area==CAREER else [OWN,PAGE]),SENT[area]]).encode()).hexdigest()[:16]
def told(area): return [dict(part=what,fields=list(fields.values())) for what,fields in SENT[area].values()]+([] if area==CAREER else [dict(part=what,fields=fields) for what,fields in (OWN,PAGE)])
def plain(value,most):
    text = briefs.lines(advisors.clean(str(value)))
    if screen.hidden(text): return "(left out: it looks like it holds a password or key)"
    return text if len(text)<=most else text[:most].rstrip()+" ..."
def pick(area,part,record):
    """The fields of the list, in its order, as text that shows all it holds."""
    return {k:plain(record[k],OPENING if k=="text" else SHORT) for k in SENT[area][part][1] if record.get(k) not in (None,"",[])}
def barred(text): return "\n".join("| "+line for line in text.split("\n"))
def said(record):
    """One line for each field. Every line of a longer text has a bar in front, so that no posting can look like the rest of what is sent."""
    return "\n".join(f"{k}: {v}" if "\n" not in v and k!="text" else f"{k}:\n"+barred(v) for k,v in record.items())
def today(zone): return datetime.fromtimestamp(core.now(),ZoneInfo(zone)).date()
def morning(zone):
    """When the owner's day began, as job_day takes it."""
    return datetime.combine(today(zone),clock(),ZoneInfo(zone)).astimezone(timezone.utc).isoformat(timespec="seconds")

def job_search(c,zone,known,since):
    """(what may be sent, the postings it was made from, a mark of how the applications stand). known(id) says that an earlier run was told of a posting. since: when the last good run began."""
    every,facts = job_list.shown(c),job_day.facts(c)
    own = job_day.job_store.saved(c)[1] or {}
    found = [p for p in job_day.candidates(c,every,facts,own)[0] if not known(p["id"])]
    skills = Counter(w for r in facts.values() for w in set(words_of(r["kw_hits"])))
    typed = {id for id, in c.execute("SELECT id FROM job_own")}
    postings = []
    for p in found[:POSTINGS]:
        r = facts[p["id"]]; text = c.execute("SELECT t.text FROM job_postings p JOIN job_texts t ON t.digest=p.text WHERE p.id=?",(p["id"],)).fetchone()
        postings.append(dict(title=p["title"],company=p["company"],place=p["location"],pay=job_list.pay(p)[0],mode=r["work_mode"],seen=p["first_seen"][:10],years=r["yoe"],
            has=", ".join(words_of(r["kw_hits"])),lacks=", ".join(words_of(r["kw_missing"])),text=text[0] if text and p["id"] not in typed else None))
    applied,saved = job_day.standings(c,every,today(zone),morning(zone)); running = [a for a in applied if a["open"]]+saved
    due = {s["id"]:s["kind"] for s in job_day.steps(running)}
    words = dict(late="overdue",offer="an offer waits for an answer",today="today",quiet="no answer for a while",soon="within a week")
    titles = {p["id"]:p for p in every}; chosen = {}
    for job,what in c.execute("SELECT job_id,what FROM job_changes WHERE undone IS NULL AND at>=? ORDER BY id",(datetime.fromtimestamp(since,timezone.utc).isoformat(timespec="seconds") if since else "9999",)):
        before,after,*_ = json.loads(what); p = titles.get(lead(c,job))
        if p and after and after!=before: chosen[p["id"]] = dict(title=p["title"],company=p["company"],choice=after.replace("_"," "))
    parts = dict(numbers=[dict(new=len(found),left_out=max(0,len(found)-POSTINGS),open=sum(a["open"] for a in applied),applied=len(applied),
            answered=sum(any(e["status"] in job_day.ANSWERS for e in a["events"]) for a in applied),offers=sum(any(e["status"]=="offer" for e in a["events"]) for a in applied))],
        skills=[dict(words=", ".join(w for w,_ in sorted(skills.items(),key=lambda x:(-x[1],x[0]))[:SKILLS]))],postings=postings,
        applications=[dict(title=a["title"],company=a["company"],stage=a["status"].replace("_"," "),next_day=a["next_day"],due=words.get(due.get(a["id"])),silent=a["silent"] or None) for a in running],
        chosen=list(chosen.values()))
    stand = sorted((a["id"],a["status"],a["next_day"],due.get(a["id"])) for a in running)
    return parts,[p["id"] for p in found],hashlib.sha256(core.stringify(stand).encode()).hexdigest()[:16] if stand else ""
def career(c,zone,known,since):
    every,day = job_list.shown(c),today(zone); titles = {p["id"]:p for p in every}
    sent = job_results.applications(c,every,day,morning(zone)); lacks,compared = job_results.lacking(c,every,datetime.fromtimestamp(core.now(),timezone.utc)-timedelta(days=job_day.LEARNS))
    lists = job_places.held(c)[1] or dict(companies=[],remote_boards={})
    own = job_me.me(c); waits = [(r,job_results.waited(r)) for r in sent]
    parts = dict(numbers=[dict(sent=len(sent),old_enough=sum(not r["new"] for r in sent),answered=sum(r["answered"] for r in sent),interviews=sum(r["interview"] for r in sent))] if sent else [],
        applications=[dict(title=titles[r["id"]]["title"],company=titles[r["id"]]["company"],stage=r["events"][-1]["status"].replace("_"," "),waited=None if d is None else round(d),resume=job_me.without(r["resume"],own) if own["name"] else "") for r,d in waits],
        skills=[dict(word=w,jobs=n,compared=compared) for w,n in lacks],searches=[dict(words=w) for w in dict.fromkeys([*(s["term"] for s in job_places.rows(lists,"searches")),*job_places.rows(lists,"words")])])
    stand = [bool(sent) and parts["numbers"][0]["old_enough"]>=job_results.FEW,parts["applications"],parts["skills"],parts["searches"]]
    return parts,[],hashlib.sha256(core.stringify(stand).encode()).hexdigest()[:16] if sent or lacks else ""
MAKERS = {"job-search":job_search,CAREER:career}

def make(c,area,zone,known,since):
    """The exact text about an area, the things it tells of for the first time, and the mark of how the rest stands."""
    parts,new,stand = MAKERS[area](c,zone,known,since)
    chosen = {part:[x for r in parts[part] if (x := pick(area,part,r))] for part in SENT[area]}
    head = f"Today is {today(zone):%A, %d %B %Y}."
    def write():
        out = [head]
        for part,(what,_) in SENT[area].items(): out.append(f"=== {what} ===\n"+("\n\n".join(written[part]) or "None."))
        return "\n\n".join(out)
    # With years of applications thousands are too many. Each is written once and the length counted down: writing all of it again
    # for each one left out took minutes, during which nothing could be saved.
    written = {part:[said(r) for r in chosen[part]] for part in SENT[area]}
    held = {part:sum(map(len,lines)) for part,lines in written.items()}
    def size(part): n = len(written[part]); return len(f"=== {SENT[area][part][0]} ===\n")+(held[part]+2*(n-1) if n else len("None."))
    total = len(head)+sum(2+size(part) for part in SENT[area])
    while total>MOST:      # the longest part gives way from its end, where the least important stand
        longest = max(chosen,key=held.get); before = size(longest)
        chosen[longest].pop(); held[longest] -= len(written[longest].pop())
        total += size(longest)-before
        if longest=="postings":
            before = size("numbers")
            chosen["numbers"][0]["left_out"] = str(int(chosen["numbers"][0]["left_out"])+1)
            held["numbers"] -= len(written["numbers"][0]); written["numbers"][0] = said(chosen["numbers"][0]); held["numbers"] += len(written["numbers"][0])
            total += size("numbers")-before
    return write(),new,stand
