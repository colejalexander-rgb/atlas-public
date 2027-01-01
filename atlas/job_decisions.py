"""What the owner changes: a decision, an answer, a hidden employer, and undo (JOB-06).

Every change is kept with the rows as they were before and after it, so it can be undone, and so that an import knows what is the
owner's own. What the owner changed in Atlas wins. What the older app says instead is kept beside it, in job_theirs.
"""
import json
from datetime import datetime, timedelta, timezone
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import core, job_record, job_records, screen
from adapters.jobsearch.posting import company_key
from core import Request, digest, fail, mutate
from job_list import listed
from job_store import FIELDS, about, held, lead, moment, put, rows, words_of

router = APIRouter(prefix="/v1/job-search")
MINE = 1_000_000_000   # IDs of answers given in Atlas start here, so that no answer of the older app has the same one

class Undo(Request):
    posting:str=Field(min_length=1,max_length=64)
    version:str=Field(min_length=1,max_length=64)   # of what the page showed
    digested:ClassVar=("posting","version")
class Decide(Undo):
    change:str=Field(max_length=20_000)             # a job_records.Change, as JSON text
    digested:ClassVar=("posting","version","change")

def hidings(c): return [p for p in rows(c,"passes","active=1 AND company IS NOT NULL ORDER BY id") if "company" in words_of(p["reasons"])]
def live(c): return [(id,json.loads(r)) for id,r in c.execute("SELECT id,rows FROM job_changes WHERE undone IS NULL ORDER BY id")]
def mine(c):
    """Every row that a change of the owner's stands on, with what it was before the first of them."""
    first = {}
    for _,changed in live(c):
        for kind,id,before,_ in changed: first.setdefault((kind,id),before)
    return first
def touched(c): return {lead(c,job) for job, in c.execute("SELECT DISTINCT job_id FROM job_changes WHERE undone IS NULL")}
def standing(c,p,hiding=None):
    """What stands about one posting, and its version. A page sends the version back, so that nothing is changed from an old view."""
    on,key = p["decided_on"] or p["id"],company_key(p["company"])   # a repeat has its decision on another copy
    hiding = [h for h in (hidings(c) if hiding is None else hiding) if key and company_key(h["company"])==key]
    decision,answers = held(c,"decisions",on),rows(c,"passes","job_id=? ORDER BY id",on)
    changes = c.execute("SELECT id,at,what,rows,undone FROM job_changes WHERE job_id=? ORDER BY id DESC",(on,)).fetchall()
    theirs = [dict(kind=k,row=json.loads(d),as_of=t) for k,d,t in c.execute("SELECT kind,data,as_of FROM job_theirs ORDER BY kind,id")]
    theirs = [t for t in theirs if about(c,t["kind"],t["row"]) in (lead(c,on),key)]
    last = next((r for r in changes if not r[4]),None)
    # An employer can be shown again from another of its postings. That one is undone first.
    undo = last and dict(what=json.loads(last[2]),at=last[1],later=any(held(c,k,i)!=after for k,i,_,after in json.loads(last[3])))
    return dict(on=on,decision=decision,answers=[dict(a,why=words_of(a["reasons"])) for a in answers],hiding=hiding,theirs=theirs,undo=undo,
        history=[dict(at=at,what=json.loads(what),undone=undone) for _,at,what,_,undone in changes],resumes=[r for r, in c.execute("SELECT DISTINCT resume_variant FROM job_decisions WHERE resume_variant<>'' ORDER BY 1")],
        version=digest(json.dumps([on,decision,answers,hiding,theirs,[(r[0],r[4]) for r in changes],undo])))
def current(c,req):
    p = listed(c,req.posting); s = standing(c,p)
    if s["version"]!=req.version: fail(409,"What you decided about this posting has changed since this page read it. Nothing was saved")
    return p,s
def teaches(reasons,note): return bool(job_records.LESSONS&{*reasons} or "other" in reasons and note)
def shown_again(hiding):
    """The answers that hid an employer, without that. What else they say stays."""
    changed = []
    for h in hiding:
        rest = [r for r in words_of(h["reasons"]) if r!="company"]
        changed.append(("passes",h["id"],dict(h,reasons=json.dumps(rest)) if teaches(rest,h["note"]) else dict(h,active=0)))
    return changed
def keep(c,on,what,changed):
    """Write the rows and the change itself. changed: (kind, ID or None for a new answer, the new row)."""
    n = c.execute("INSERT INTO job_changes(job_id,at,what,rows) VALUES(?,?,?,'')",(on,moment(),json.dumps(what))).lastrowid
    done = []
    for kind,id,row in changed:
        if id is None: id = MINE+n; row = dict(row,id=id)
        before = held(c,kind,id); put(c,kind,id,job_records.checked(kind,row)); done.append([kind,id,before,row])
    c.execute("UPDATE job_changes SET rows=? WHERE id=?",(json.dumps(done),n))
KEPT = ("title","company","location","url","salary_text","salary_min","salary_max","text")
def keep_copy(c,id,at,shown):
    """The posting as it reads now, for the day an employer calls. Called where a decision becomes Applied. shown is
    the posting on the page. The decision, id, can stand on another copy of it."""
    p = rows(c,"postings","id=?",shown)[0]
    text = c.execute("SELECT text FROM job_texts WHERE digest=?",(p["text"],)).fetchone()
    c.execute("INSERT OR REPLACE INTO job_copies VALUES(?,?,?)",(id,at,json.dumps(dict({k:p[k] for k in KEPT},text=text[0] if text else p["text"]))))
def answer(on,posting,reasons,**more): return dict(dict.fromkeys(FIELDS["passes"]),job_id=on,company=posting["company"].strip(),reasons=json.dumps(reasons),created_at=moment(),active=1,**more)

# What a change returns is written to the audit list, so it holds counts and never a record.
@router.post("/decide")
def decide(req:Decide,authorization:str|None=Header(None)):
    """One change to what the owner decided, by the older app's rules."""
    def op(c,actor):
        try: given = job_records.change(req.change)
        except ValueError as error: fail(422,f"Nothing was saved. {error}")
        if any(screen.secret(t) for t in (given.note,given.detail,given.next_action,given.resume_variant) if t): fail(422,screen.MESSAGE)
        p,s = current(c,req)
        on,was = s["on"],s["decision"] or dict.fromkeys(FIELDS["decisions"],None)
        posting = held(c,"postings",on); stage = was["status"]
        if given.take_back is not None:
            taken = next((a for a in rows(c,"passes","job_id=? AND active=1",on) if a["id"]==given.take_back),None)
            if not taken: fail(404,"No such answer")
            if taken["id"] in [h["id"] for h in s["hiding"]]: fail(409,"This answer hides an employer. Show the employer again instead")
            keep(c,on,[stage,stage,"back"],[("passes",taken["id"],dict(taken,active=0))])
        elif given.employer=="hide":
            if not company_key(p["company"]): fail(422,"This posting names no employer")
            if s["hiding"]: return dict(changed=0)
            keep(c,on,[stage,stage,"hide"],[("passes",None,answer(None,p,["company"]))])
        elif given.employer=="show":
            if not s["hiding"]: return dict(changed=0)
            keep(c,on,[stage,stage,"show"],shown_again(s["hiding"]))
        else:
            row = dict(was,id=on,status=given.status or stage,lane=was["lane"] or ("bridge" if p["local"] else None))   # the older app's word for its local list
            if not row["status"]: fail(422,"Nothing was saved. Choose a status first")
            if given.status=="applied": row["applied_at"] = was["applied_at"] or moment()
            for name in ("next_action","next_action_at","resume_variant"):
                if (typed := getattr(given,name)) is not None and typed!=(was[name] or ""): row[name] = typed or None
            if row["next_action_at"] and not row["next_action"]: row["next_action"] = "Follow up"
            reasons,note = [r for r in job_records.REASONS if r in (given.reasons or ())]," ".join(given.note.split())
            detail = given.detail if "experience" in reasons else ""
            line = note
            if given.reasons is not None:
                said = ", ".join(job_records.REASONS[r]+(f" ({detail})" if r=="experience" and detail else "") for r in reasons)
                line = "Not interested"+(f": {said}" if said else "")+(f". {note}" if note else "")
            if line:
                try: near = abs(job_records.date(given.day)-datetime.fromtimestamp(core.now(),timezone.utc).date())<=timedelta(days=1)
                except ValueError: near = False
                if not near: fail(422,"Nothing was saved. The day on this device is not today's")
                row["notes"] = (was["notes"]+"\n" if was["notes"] else "")+f"[{given.day}] {line}"
            if row==dict(was,id=on,lane=row["lane"]): return dict(changed=0)
            changed = [("decisions",on,dict(row,updated_at=moment()))]
            # An answer that teaches nothing and hides nobody is only in the notes.
            if given.reasons is not None and (teaches(reasons,"") or note or "company" in reasons): changed.append(("passes",None,answer(on,posting,reasons,title=posting["title"],detail=detail or None,note=note or None)))
            also = [name for name,yes in (("reasons",reasons),("note",note),("next",any(row[n]!=was[n] for n in ("next_action","next_action_at"))),("resume",row["resume_variant"]!=was["resume_variant"]),("hide","company" in reasons)) if yes]
            keep(c,on,[stage,row["status"],*also],changed)
            if row["applied_at"]!=was["applied_at"]:
                keep_copy(c,on,row["applied_at"],p["id"])       # as it reads on the day (JOB-14)
                job_record.keep_sent(c,on,row["applied_at"],p["id"],row["resume_variant"])      # the files and facts of that day (JOB-31)
        return dict(changed=1,version=standing(c,listed(c,req.posting))["version"])      # read again: the change can move which copy holds the decision
    return mutate(authorization,"owner","job-search:decide",req,op,audit_fields=("changed",))
@router.post("/undo")
def undo(req:Undo,authorization:str|None=Header(None)):
    """Put back what was there before the last change. Under the first one that is what the older app said last."""
    def op(c,actor):
        p,s = current(c,req)
        last = c.execute("SELECT id,rows FROM job_changes WHERE job_id=? AND undone IS NULL ORDER BY id DESC LIMIT 1",(s["on"],)).fetchone()
        if not last: fail(409,"There is no change to undo")
        if s["undo"]["later"]: fail(409,"The same employer was changed from another posting after this. Undo that change first")
        for kind,id,before,_ in json.loads(last[1]): put(c,kind,id,before)
        c.execute("UPDATE job_changes SET undone=? WHERE id=?",(moment(),last[0]))
        # What an import kept apart is taken once nothing of the owner's stands against it.
        ours,jobs = mine(c),touched(c)
        for kind,id,data in c.execute("SELECT kind,id,data FROM job_theirs").fetchall():
            if (kind,id) in ours or about(c,kind,row := json.loads(data)) in jobs: continue
            put(c,kind,id,row); c.execute("DELETE FROM job_theirs WHERE kind=? AND id=?",(kind,id))
        return dict(changed=1,version=standing(c,listed(c,req.posting))["version"])      # read again: the change can move which copy holds the decision
    return mutate(authorization,"owner","job-search:undo",req,op,audit_fields=("changed",))
