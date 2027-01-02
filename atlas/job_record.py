"""The master record (JOB-31): the owner's work, schooling, certificates and skills, kept once. A resume version is a choice of
entries and lines from it, and holds no text of its own. Only what the owner has checked goes into a file. The files that belong
to an application are kept with it. No AI and no outside request.
"""
import base64, json, re
from collections import Counter
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import advisors, chat, core, job_list, job_me, resume_files, screen
from core import Request, authenticate, digest, fail, mutate, store

router = APIRouter(prefix="/v1/job-search/record")
ENTRIES,LINES,VERSIONS = 60,60,12
KINDS = tuple(resume_files.SECTIONS)
def storable(text): return chat.writable(text) if text else text
def one_line(text): return " ".join(advisors.clean(text).split())
Text = lambda most,least=0:Annotated[str,StringConstraints(strip_whitespace=True,max_length=most),AfterValidator(storable),AfterValidator(one_line),StringConstraints(min_length=least)]
ID = Annotated[str,StringConstraints(max_length=12,pattern=r"^([EL]\d+)?$")]
class Strict(BaseModel): model_config = ConfigDict(extra="forbid",strict=True)
class Line(Strict):
    id:ID=""                  # empty for a new one
    text:Text(600,1)
    checked:bool=False
    ask:Text(300)=""          # why it is still to check
class Entry(Strict):
    id:ID=""
    kind:Literal["work","projects","education","certifications","skills"]
    title:Text(200)=""
    org:Text(200)=""
    place:Text(200)=""
    dates:Text(100)=""        # as the owner writes them. Atlas never works with them
    checked:bool=False
    ask:Text(300)=""
    lines:list[Line]=Field(default=[],max_length=LINES)
class Entries(Strict):
    entries:list[Entry]=Field(max_length=ENTRIES)
class Version(Strict):
    id:Annotated[str,StringConstraints(max_length=12,pattern=r"^(V\d+)?$")]=""
    name:Text(100,1)
    picked:list[ID]=Field(max_length=ENTRIES*(LINES+1))      # entry and line IDs in the order of the file
class Save(Request):
    revision:int=Field(ge=0,strict=True)
    entries:str=Field(max_length=600_000)      # Entries as JSON text. The request log keeps its digest only
    digested:ClassVar=("entries",)
    seen:bool=False            # the owner has dealt with what an import left over, so that list goes
class Import(Request):
    revision:int=Field(ge=0,strict=True)
    text:str=Field(max_length=30_000)
    digested:ClassVar=("text",)
class SaveVersion(Request):
    revision:int=Field(ge=0,strict=True)
    version:str=Field(max_length=100_000)
    digested:ClassVar=("version",)
class Remove(Request):
    revision:int=Field(ge=0,strict=True)
    id:str=Field(max_length=12)
class Files(Request):
    job:str|None=Field(default=None,max_length=64)      # the posting these are for, when there is one

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS job_master(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")
    # What was last downloaded for a job, until it is marked applied.
    c.execute("CREATE TABLE IF NOT EXISTS job_files(job TEXT NOT NULL, version TEXT NOT NULL, data TEXT NOT NULL, docx BLOB NOT NULL, pdf BLOB NOT NULL, PRIMARY KEY(job,version))")
    c.execute("CREATE TABLE IF NOT EXISTS job_sent(id TEXT PRIMARY KEY, at TEXT NOT NULL, data TEXT NOT NULL, docx BLOB, pdf BLOB)")

def held(c):
    row = c.execute("SELECT revision,data FROM job_master").fetchone()
    return dict(dict(left=[]),revision=row[0],**json.loads(row[1])) if row else dict(revision=0,next=1,entries=[],versions=[],left=[])
def current(c,revision):
    d = held(c)
    if d["revision"]!=revision: fail(409,"Your record was changed elsewhere")
    return d
def put(c,d):
    kept = {k:v for k,v in d.items() if k!="revision"}
    c.execute("INSERT OR REPLACE INTO job_master VALUES(1,?,?,?)",(d["revision"]+1,json.dumps(kept),core.now()))
    return dict(revision=d["revision"]+1)
def words(entries): return [t for e in entries for t in (e["title"],e["org"],e["place"],e["dates"],e["ask"],*(x for l in e["lines"] for x in (l["text"],l["ask"])))]
def numbered(d,entries):
    """Give each new entry and line its ID. An ID is never used again, so that a version cannot come to mean another line."""
    known = {x["id"] for e in d["entries"] for x in (e,*e["lines"])}; seen = set()
    for e in entries:
        for kind,x in (("E",e),*(("L",l) for l in e["lines"])):
            if x["id"] and (x["id"] not in known or x["id"] in seen or x["id"][0]!=kind): fail(422,"Nothing was saved. The record holds an ID that is not its own")
            if not x["id"]: x["id"] = f"{kind}{d['next']}"; d["next"] += 1
            seen.add(x["id"])
    return entries

# ─── A version and its files ─────────────────────────────────────────────────
def find(d,id): return next((v for v in d["versions"] if v["id"]==id),None) or fail(404,"No such resume version")
def chosen(d,picked):
    """(the entries and lines of a version that may go into a file, in its order, and what was left out for being unchecked)."""
    at = {id:n for n,id in enumerate(picked)}; out,left = [],[]
    for e in d["entries"]:
        lines = sorted((l for l in e["lines"] if l["id"] in at),key=lambda l:at[l["id"]])
        if e["id"] not in at and not lines: continue
        name = resume_files.heading(e)[0] or resume_files.SECTIONS[e["kind"]]
        if not e["checked"]: left.append(name+": the heading and its lines"); continue
        left += [l["text"] for l in lines if not l["checked"]]
        first = min(at[x] for x in (e["id"],*(l["id"] for l in lines)) if x in at)
        out.append((first,dict(kind=e["kind"],title=e["title"],org=e["org"],place=e["place"],dates=e["dates"],lines=[l["text"] for l in lines if l["checked"]])))
    return [e for _,e in sorted(out,key=lambda x:x[0])],left
def stamp(d,picked):
    entries,left = chosen(d,picked); return digest(json.dumps([entries,left]))
def document(c,d,version):
    m = job_me.me(c); entries,left = chosen(d,version["picked"])
    # Pasted text can carry characters that a file cannot hold.
    return dict(name=one_line(m["name"]),contact=[x for x in map(one_line,m["contact"]) if x],entries=entries),left
def rendered(doc):
    if not doc["entries"]: fail(409,"Nothing in this version is checked yet, so there is no file to make")
    if ch := resume_files.unwritable(doc): fail(422,f"The PDF cannot show the character “{ch}” (U+{ord(ch):04X}). Change it in the record or in your name and contact details")
    pdf,pages = resume_files.pdf(doc)
    return resume_files.docx(doc),pdf,pages
def coded(b): return base64.b64encode(b).decode() if b else None

# ─── Reading and changing the record ─────────────────────────────────────────
@router.get("")
def read(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); d = held(c); m = job_me.me(c)
        versions = []
        for v in d["versions"]:
            entries,left = chosen(d,v["picked"])
            versions.append(dict(v,changed=stamp(d,v["picked"])!=v["seen"],left_out=left,lines=sum(len(e["lines"]) for e in entries)))
        return dict(revision=d["revision"],entries=d["entries"],versions=versions,named=bool(m["name"]),reachable=bool(m["contact"]),left=d["left"],
            resumes=[dict(name=r["name"],text=r["text"]) for r in m["resumes"] if r["text"]])
@router.post("")
def save(req:Save,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = Entries.model_validate_json(req.entries).model_dump()["entries"]
        except ValidationError as error: fail(422,f"Nothing was saved. Something is missing, too long or not readable. At most {ENTRIES} entries of {LINES} lines each")
        if any(screen.secret(t) for t in words(given)): fail(422,screen.MESSAGE)
        d = current(c,req.revision); d["entries"] = numbered(d,given); d["left"] = d["left"] if not req.seen else []
        return put(c,d)
    return mutate(authorization,"owner","job-search:record",req,op)

# ─── Bringing in a resume ────────────────────────────────────────────────────
HEADINGS = (("work",r"(work |professional |relevant )?(experience|history)|employment( history)?"),("education",r"education"),
    ("certifications",r"(certifications?|licen[cs]es?)( (&|and) (skills|licen[cs]es|certifications))?"),("skills",r"(technical |core )?skills( (&|and) certifications)?"),("projects",r"projects"))
BULLET = re.compile(r"^\s*(?:[•●○■□➢➤►◦▪‣·\uf0b7\uf0a7]\s*|[*\-–]\s+)")
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
WHEN = rf"(?:(?:(?:{MONTH}|spring|summer|fall|winter)\s+|\d{{1,2}}/)?(?:19|20)\d\d)"
DATES = re.compile(rf"(?<!\w){WHEN}(?:\s*(?:-|–|—|to)\s*(?:{WHEN}|present|now|current))?(?!\w)",re.I)
# Other headings of resumes. The record has no place for what stands under them, so it is shown as left over.
OTHER = r"(professional |career )?(summary|profile|objective)|interests|hobbies|awards( (&|and) honou?rs)?|honou?rs|references|languages|publications|activities|volunteer(ing| experience| work)?"
def section(line):
    bare = line.strip().strip(":").strip().lower()
    if re.fullmatch(OTHER,bare): return "other"
    return next((kind for kind,pattern in HEADINGS if re.fullmatch(pattern,bare)),None)
def parts(line):
    """(what a heading line says besides its dates, in columns, and the dates)."""
    found = DATES.search(line); dates = found[0] if found else ""
    rest = line[:found.start()]+"  "+line[found.end():] if found else line
    return [p.strip(" ,;-–—|") for p in re.split(r"\t|\s{2,}|\|",rest.replace("()","")) if p.strip(" ,;-–—|")],dates
def parsed(text):
    """(entries, all to check, and the lines that fit no entry). Every line of the text ends up in one of the two."""
    entries,left,kind,e,heads = [],[],None,None,[]
    def start(**more):
        entries.append(dict(dict(id="",kind=kind,title="",org="",place="",dates="",checked=False,ask="",lines=[]),**more)); return entries[-1]
    def add(entry,t): entry["lines"].append(dict(id="",text=t[:600],checked=False,ask=""))
    def close():
        """Turn the heading lines that were gathered into an entry."""
        nonlocal e,heads
        if not heads: return
        (first,dates),under = parts(heads[0]),heads[1:]
        if kind in ("work","projects"):
            e = start(dates=dates)
            before = next((x for x in reversed(entries[:-1]) if x["kind"]==kind),None)
            if not under and "|" in heads[0] and len(first)==1 and before and before["org"]:      # another role at the same employer: "Role | dates"
                e["title"] = (first[0] if first else "")[:200]; e["org"] = before["org"]; e["place"] = ", ".join(first[1:])[:200]
            else:
                # Under a line with the employer alone, or with no dates above a line with dates, stands the role. Otherwise the top line has both.
                if under and (len(first)==1 or "|" not in heads[0] or not dates and DATES.search(under[0])):      # tabs part an employer from its place, bars a role from its employer
                    second,own = parts(under[0]); under = under[1:]; e["org"] = (first[0] if first else "")[:200]; e["title"] = (second[0] if second else "")[:200]; e["place"] = ", ".join(first[1:]+second[1:])[:200]; e["dates"] = e["dates"] or own
                else:
                    e["title"] = (first[0] if first else "")[:200]; e["org"] = ", ".join(first[1:])[:200]
            for more in under:
                second,own = parts(more)
                if not second and own and not e["dates"]: e["dates"] = own      # the dates on a line of their own
                else: add(e,more.strip())
        else:
            e = start(title=", ".join(first)[:200],dates=dates)
            for more in under:
                second,own = parts(more); e["dates"] = e["dates"] or own
                if second: add(e,second[0])
                if len(second)>1: e["place"] = ", ".join(second[1:])[:200]
        heads = []
    for raw in advisors.clean(text).split("\n"):
        line = raw.strip()
        if not line: close(); continue
        if found := section(line): close(); kind,e = None if found=="other" else found,None; continue
        if not kind: left.append(line); continue
        if BULLET.match(raw):
            close(); said = BULLET.sub("",raw).strip()
            if not said: continue
            named = re.match(r"([^:;,()]{2,40}):\s+(.+)",said) if kind in ("certifications","skills") else None
            if named:      # "Technologies: one; two" is a group of its own
                group = start(kind="certifications" if named[1].lower().startswith(("cert","licen")) else "skills",title=named[1].strip())
                for x in re.split(r";\s*",named[2]):
                    if x.strip(): add(group,x.strip())
                e = None; continue
            if not e: e = start()
            add(e,said)
        elif not heads and e and e["lines"] and line[:1].islower(): e["lines"][-1]["text"] = (e["lines"][-1]["text"]+" "+line)[:600]      # a line that a PDF broke in two
        else:
            if len(heads)>=2 and DATES.search(line) and any(DATES.search(h) for h in heads): close()
            if not heads and e and not e["lines"] and not DATES.search(line) and kind not in ("work","projects"): add(e,line); continue
            heads.append(line)
    close()
    entries = [x for x in entries if x["lines"] or x["title"] or x["org"]]
    return entries,left+lost(text,entries,left)

def lost(text,entries,left):
    """The lines of the text that are not whole in the entries or among the leftovers, such as a second date or the end of a long
    line. Whatever the rules above miss, it is shown and never dropped."""
    words = lambda t:Counter(re.findall(r"\w+",t.casefold()))
    have = words(" ".join([*left,*(t for e in entries for t in (e["title"],e["org"],e["place"],e["dates"],*(l["text"] for l in e["lines"])))]))
    out = []
    for raw in advisors.clean(text).split("\n"):
        line = raw.strip()
        if not line or section(line): continue
        need = words(line)
        if need-have: out.append(line)
        else: have -= need
    return out

@router.post("/import")
def bring_in(req:Import,authorization:str|None=Header(None)):
    """A pasted resume becomes entries that are all to check. It adds to the record and changes nothing in it."""
    def op(c,actor):
        if screen.secret(req.text): fail(422,screen.MESSAGE)
        d = current(c,req.revision); found,left = parsed(req.text)
        if not found: fail(422,"Nothing was brought in. Atlas found no headings such as Experience or Education with lines under them")
        if len(d["entries"])+len(found)>ENTRIES or any(len(e["lines"])>LINES for e in found): fail(422,f"Nothing was brought in. The record holds at most {ENTRIES} entries of {LINES} lines each")
        try: found = Entries.model_validate(dict(entries=found)).model_dump()["entries"]
        except ValidationError: fail(422,"Nothing was brought in. A line or heading could not be read")
        have = d["entries"]; fresh = numbered(dict(d,entries=[]),found)      # every one is new
        d["next"] = 1+max(int(x["id"][1:]) for e in (*have,*fresh) for x in (e,*e["lines"]))
        d["entries"] = have+fresh; d["left"] = (d["left"]+left)[-2000:]      # shown from the record, so that no text of it enters a log
        return dict(put(c,d),added=len(found),lines=sum(len(e["lines"]) for e in found),left=len(left))
    return mutate(authorization,"owner","job-search:record-import",req,op)

# ─── Versions ────────────────────────────────────────────────────────────────
@router.post("/versions")
def keep_version(req:SaveVersion,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = Version.model_validate_json(req.version).model_dump()
        except ValidationError: fail(422,"Nothing was saved. A version needs a name of at most 100 letters")
        if screen.secret(given["name"]): fail(422,screen.MESSAGE)
        d = current(c,req.revision); known = {x["id"] for e in d["entries"] for x in (e,*e["lines"])}
        given["picked"] = list(dict.fromkeys(x for x in given["picked"] if x in known))
        if any(v["name"].casefold()==given["name"].casefold() and v["id"]!=given["id"] for v in d["versions"]): fail(422,"Nothing was saved. Two versions would have one name")
        given["seen"] = stamp(d,given["picked"])
        if given["id"]: find(d,given["id"]).update(given)
        else:
            if len(d["versions"])>=VERSIONS: fail(409,f"There can be {VERSIONS} versions")
            given["id"] = f"V{d['next']}"; d["next"] += 1; d["versions"].append(given)
        return dict(put(c,d),id=given["id"])
    return mutate(authorization,"owner","job-search:record-version",req,op)
@router.post("/versions/remove")
def remove(req:Remove,authorization:str|None=Header(None)):
    def op(c,actor):
        d = current(c,req.revision); find(d,req.id); d["versions"] = [v for v in d["versions"] if v["id"]!=req.id]
        return put(c,d)
    return mutate(authorization,"owner","job-search:record-version-remove",req,op)
@router.get("/versions/{id}")
def preview(id:str,authorization:str|None=Header(None)):
    """The words of a version's file, what was left out of it and how long the PDF is."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); d = held(c); doc,left = document(c,d,find(d,id))
    pages,why = None,None
    try: pages = rendered(doc)[2]
    except HTTPException as error: why = error.detail
    return dict(text=resume_files.text(doc),left_out=left,pages=pages,why=why)
@router.post("/versions/{id}/files")
def files(id:str,req:Files,authorization:str|None=Header(None)):
    """The Word file and the PDF as they are now. For a job, they are remembered until it is marked applied.
    Nothing of them enters the request log or the audit list, and asking twice gives the same."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); d = held(c); v = find(d,id); doc,left = document(c,d,v)
    docx,pdf,pages = rendered(doc)
    if req.job:
        with store() as c:
            authenticate(c,authorization,"owner"); p = job_list.listed(c,req.job)
            data = dict(id=v["id"],name=v["name"],record=d["revision"],made=core.now(),left_out=len(left),text=resume_files.text(doc))
            c.execute("INSERT OR REPLACE INTO job_files VALUES(?,?,?,?,?)",(p["decided_on"] or p["id"],v["id"],json.dumps(data),docx,pdf))
    return dict(name=v["name"],docx=coded(docx),pdf=coded(pdf),pages=pages,left_out=left)

# ─── What is kept with an application ────────────────────────────────────────
def downloaded(c,on,v,name):
    """What was downloaded for this job from this version: by its ID, so a renamed one counts. By name only when it is gone."""
    for row in c.execute("SELECT version,data,docx,pdf FROM job_files WHERE job=?",(on,)):
        made = json.loads(row[1])
        if (row[0]==v["id"]) if v else made["name"]==name: return made,row[2],row[3]
def earlier(c,on,v,name):
    """The downloaded files kept before an Undo, when the same version is marked again. Files made at the marking are made anew."""
    row = c.execute("SELECT data,docx,pdf FROM job_sent WHERE id=?",(on,)).fetchone()
    if not row or row[1] is None: return None
    made = json.loads(row[0])
    if made["downloaded"] and (made.get("id")==v["id"] if v else made["version"]==name): return made,row[1],row[2]
def keep_sent(c,on,at,shown,resume):
    """Called where a decision becomes Applied. on: the posting the decision stands on. shown: the posting on the page."""
    p = job_list.listed(c,shown); d = held(c); v = next((v for v in d["versions"] if v["name"]==resume),None)
    data = dict(version=resume or "",id=v and v["id"],downloaded=False,record=d["revision"],score=p["rank"],verdict=p["verdict"],first_seen=p["first_seen"],files=False)
    docx = pdf = None
    if row := downloaded(c,on,v,resume):
        made,docx,pdf = row; data.update(id=made["id"],downloaded=True,record=made["record"],made=made["made"],files=True)
    elif row := earlier(c,on,v,resume):
        made,docx,pdf = row; data.update(id=made["id"],downloaded=made["downloaded"],record=made["record"],made=made["made"],files=True)
    elif v:
        try: docx,pdf,_ = rendered(document(c,d,v)[0]); data.update(made=core.now(),files=True)
        except Exception: pass      # marking a job applied never fails for a file
    c.execute("INSERT OR REPLACE INTO job_sent VALUES(?,?,?,?,?)",(on,at,json.dumps(data),docx,pdf))
    c.execute("DELETE FROM job_files WHERE job=?",(on,))
def sent_of(c,decision):
    """What is kept for this application, without the files. One from before an Undo is not shown."""
    if not decision or not decision["applied_at"]: return None
    row = c.execute("SELECT data FROM job_sent WHERE id=? AND at=?",(decision["id"],decision["applied_at"])).fetchone()
    if not row: return None
    d = json.loads(row[0]); return {k:d.get(k) for k in ("version","downloaded","files","made")}
@router.get("/sent/{id}")
def sent(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); p = job_list.listed(c,id); on = p["decided_on"] or p["id"]
        row = c.execute("""SELECT s.data,s.docx,s.pdf FROM job_sent s JOIN job_decisions d ON d.id=s.id AND d.applied_at=s.at WHERE s.id=?""",(on,)).fetchone()
        if not row or row[1] is None: fail(404,"No files are kept for this application")
        return dict(name=json.loads(row[0])["version"],docx=coded(row[1]),pdf=coded(row[2]))
