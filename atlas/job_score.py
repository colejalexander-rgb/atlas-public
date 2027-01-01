"""How the score of one posting is made up (JOB-30): the parts, their weights, what each adds and why, and what is taken off.

Nothing is stored. The rules of jobs/ are asked again, with today's settings and answers, about the posting that is held, so the total can differ
from the score that was saved, and the answer holds both. Of an old score, from before a score meant the chance of being hired and not rated
again, only the saved parts are given, with no reason made up.
It changes nothing.
"""
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Header
import core, job_fetch, job_list, job_store
from adapters.jobsearch import local, posting, rating
from core import authenticate, digest, fail, store

router = APIRouter(prefix="/v1/job-search/score")
_stock = [None,None]      # of the last settings and texts, as counting the words of every posting takes a while

def saved_parts(text):
    """The parts of a rating by AI, as far as they were saved as numbers."""
    try: found = json.loads(text or "{}")
    except (ValueError,RecursionError): return []
    if not isinstance(found,dict): return []
    return [dict(name=rating.PARTS.get(k,k.replace("_"," ")),score=v) for k,v in found.items() if k!="scale" and type(v) in (int,float) and abs(v)<1e9]

def near(c,id,settings):
    """(the sum of a local job, or why there is none)."""
    if "local" not in settings: return None,"The settings have no part for local jobs any more"
    if wrong := local.problem(settings): return None,wrong
    held,row = job_store.held(c,"postings",id),job_store.held(c,"locals",id)
    found = held and row and local.explain(job_fetch.as_job(c,held),row,settings["local"])
    if not found: return None,"The drive to this job is not known any more"
    parts,weights,why,total = found
    return rating.table(parts,weights,why,[],total,local.PARTS),None

@router.get("/{id}")
def view(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        p = job_list.listed(c,id)
        if p["dropped"] or p["rank"] is None: fail(404,"This posting has no score")
        out = dict(how="local" if p["local"] else "old" if p["old"] else "rules",score=p["rank"],rated=p["rated"],by=p["by"],parts=[],cuts=[],facts=[],total=None,weights=None,problem=None)
        if p["old"]:
            row = job_store.held(c,"ratings",id); return dict(out,parts=saved_parts(row and (row["components"] if p["by"]=="ai" else row["rule_components"])))
        revision,settings,wrong = job_store.saved(c)
        if wrong: return dict(out,problem=wrong)
        if p["local"]:
            made,why = near(c,id,settings); return dict(out,**(made or {}),problem=why)
        if wrong := rating.problem(settings): return dict(out,problem=wrong)
        held,row = job_fetch.held_job(c,id) or (None,None)
        if not held: return dict(out,problem="Nothing is saved to work it out from")
        if c.execute("SELECT 1 FROM job_fetched WHERE id=? AND added=1",(id,)).fetchone():      # as job_fetch.rate_found rates what Atlas fetched
            row = job_fetch.today(held,row,settings); row["loc_note"] = posting.where(job_fetch.as_job(c,held),settings).note
        lessons = rating.lessons(job_store.rows(c,"passes","active=1 ORDER BY id"))
        # Which texts are held: their digests change when a copy changes the words of a posting.
        texts = digest("".join(t or "" for t, in c.execute("SELECT text FROM job_postings ORDER BY id")))
    stock = None
    if any(settings["rating"].get("resumes",{}).values()) and not (stock := rating.kept_stock(settings)):      # outside the store, as it reads in parts
        if _stock[0]!=(revision,texts): _stock[:] = (revision,texts),rating.stock(job_fetch.listed_texts())
        stock = _stock[1]
    told = {}
    rating.stored(held,row,settings,datetime.fromtimestamp(core.now(),timezone.utc),stock,lessons,told)
    return dict(out,**told,problem=None if told else "The rules would not keep this posting now, so they give it no score")
