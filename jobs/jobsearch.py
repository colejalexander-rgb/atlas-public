"""Offline reference workflow, no connectors or external calls."""
from __future__ import annotations
import argparse, datetime as dt, json, sqlite3, re, pathlib
from urllib.parse import urlsplit
# Made-up defaults. Real preferences belong in a private file passed with --config, never in Git.
DEFAULT = {"start_state":"OH","future_state":"TX","target_pay":60000,"floor_pay":50000,"commute_max":40,"remote_only":False,"avoid_roles":["sales"]}
STAGES = ["found","verified","shortlisted","ready_to_apply","applied","recruiter_screen","interview","offer","rejected","withdrawn","closed"]
TERMINAL = {"offer","rejected","withdrawn","closed"}
WEIGHTS = {"actionable":25,"fit":20,"compensation":20,"growth":15,"sustainability":10,"location":10}
PROFILE_RESUME = {"specialist":"specialist","systems":"systems","finance":"finance"}
KNOWN = {"allowed","excluded","unknown"}
def evidence(v):
    # A recorded observation is required; fixture evidence is explicitly synthetic.
    return isinstance(v,dict) and all(isinstance(v.get(k),str) and v[k].strip() for k in ("url","observed_at","excerpt")) 
def calendar_day(text):
    """A date written YYYY-MM-DD. Other forms Python accepts, such as 20261228, sort wrongly beside it as text."""
    if not isinstance(text,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",text): raise ValueError("write dates as YYYY-MM-DD")
    return dt.date.fromisoformat(text)
def canonical(job):
    norm=lambda s: re.sub(r"[^a-z0-9]+","",s.lower())
    company=norm(job["company"]); req=norm(job.get("requisition_id",""))
    if req: return company+"|req|"+req
    return company+"|title|"+norm(job["title"])+"|"+norm(job.get("location",""))
def screen(job, config=None):
    cfg=DEFAULT| (config or {}); reject=[]; review=[]; warnings=[]
    verified=job.get("evidence",{})
    def supported(field): return evidence(verified.get(field))
    def obs(field, default="unknown"):
        return job.get(field,default) if supported(field) else default
    if obs("vacancy")=="closed": reject.append("closed vacancy")
    elif obs("vacancy")!="open": review.append("vacancy unverified")
    if obs("link")=="broken": review.append("application link broken")
    elif obs("link")!="working": review.append("direct application link unverified")
    elif urlsplit(job.get("apply_url","")).scheme!="https": review.append("canonical HTTPS application URL missing")
    mode=job.get("work_mode","unknown")
    if cfg["remote_only"] and mode!="remote": reject.append("remote-only preference")
    fit_states=job.get("states",{}) if supported("states") else {}
    start=fit_states.get(cfg["start_state"],"unknown"); future=fit_states.get(cfg["future_state"],"unknown")
    commute=None
    if mode=="remote":
        if start=="excluded": reject.append("start state excluded")
        elif start!="allowed": review.append("start-state eligibility unverified")
        if future=="excluded": warnings.append("future state excluded; location locked")
        elif future!="allowed": warnings.append("future relocation eligibility unverified")
        if obs("relocation_approval")!="not_required": warnings.append("confirm relocation permission before moving")
    elif mode in {"hybrid","onsite"}:
        commute=job.get("commute_minutes") if supported("commute") else None
        if not job.get("office_site") or not isinstance(commute,(int,float)) or commute<0: review.append("actual site/commute unverified")
        elif commute>cfg["commute_max"]: reject.append("commute exceeds hard cap")
        elif commute>30: warnings.append("long commute stretch")
    else: review.append("work arrangement unverified")
    salary=job.get("salary_max") if supported("salary") and job.get("salary_basis")=="annual_base" else None
    low=job.get("salary_min") if salary is not None else None
    if salary is not None and salary<cfg["floor_pay"]: reject.append("advertised pay below floor")
    elif salary is None: review.append("salary unknown")
    elif salary<cfg["target_pay"]: warnings.append("salary compromise")
    elif low is not None and low<cfg["target_pay"]: warnings.append("range includes salary below target")
    risk=obs("hiring_rule","yellow")
    if risk=="red": reject.append("employer hiring rule not met")
    elif risk!="green": review.append("employer hiring rule unknown; manual review")
    if obs("qualifications")=="missing": reject.append("mandatory qualifications not met")
    elif obs("qualifications")!="met": review.append("mandatory qualifications unverified")
    if obs("role") in cfg["avoid_roles"]: reject.append("incompatible role scope")
    elif obs("role") not in {"technical_ic","analytical_ic","routine_ic"}: review.append("scope unverified")
    if obs("employment") in {"unpaid","commission_only"}: reject.append("unsustainable compensation type")
    elif obs("employment")!="full_time_w2": review.append("employment type or benefits unverified")
    # Score only clearly eligible roles; unknown never counts as a pass.
    components=None
    if not reject and not review:
        role=obs("role"); family=job.get("family","other")
        components={
          "actionable":20 if job.get("junior") else 15,
          "fit":20 if family=="specialist" and role=="technical_ic" else 18 if family in {"specialist","systems"} and role!="routine_ic" else 12 if family=="finance" else 8,
          "compensation":20 if low is not None and low>=cfg["target_pay"] else 15 if salary>=cfg["target_pay"] else 10,
          "growth":15 if role=="technical_ic" else 10 if role=="analytical_ic" else 4,
          "sustainability":10 if obs("hours")=="predictable_40" else 3 if obs("hours")=="high" else 5,
          "location":10 if mode=="remote" and future=="allowed" else 8 if mode=="remote" else 9 if commute<=15 else 7 if commute<=30 else 3}
    lane="excluded" if reject else "review" if review else "compromise" if salary<cfg["target_pay"] or (low is not None and low<cfg["target_pay"]) else "ready"
    return {"key":canonical(job),"company":job["company"],"title":job["title"],"lane":lane,"score":sum(components.values()) if components else None,"score_components":components,"reject":reject,"review":review,"warnings":warnings,"resume_route":PROFILE_RESUME.get(job.get("family"),"manual selection"),"start_state":cfg["start_state"],"start_eligibility":start,"future_state":cfg["future_state"],"future_eligibility":future,"commute_minutes":commute,"salary_min":low,"salary_max":salary,"hiring_rule":risk,"apply_url":job.get("apply_url"),"evidence":verified,"synthetic":bool(job.get("synthetic"))}
class Tracker:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, payload TEXT NOT NULL, first_seen TEXT NOT NULL,last_seen TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,job_key TEXT NOT NULL REFERENCES jobs(key),request_id TEXT UNIQUE NOT NULL,stage TEXT NOT NULL,at TEXT NOT NULL,resume_version TEXT,next_action_at TEXT,note TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS one_application ON events(job_key) WHERE stage='applied';""")
    def add(self,job,at):
        key=canonical(job)
        with self.db: self.db.execute("INSERT INTO jobs VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload,last_seen=excluded.last_seen",(key,json.dumps(job),at,at))
        return key
    def event(self,key,request_id,stage,at,resume_version=None,next_action_at=None,note=None):
        if stage not in STAGES: raise ValueError("invalid stage")
        calendar_day(at)
        if next_action_at is not None and next_action_at!="done": calendar_day(next_action_at)
        if stage=="applied" and not resume_version: raise ValueError("applied requires recorded resume version")
        with self.db:
            prior=self.db.execute("SELECT * FROM events WHERE request_id=?",(request_id,)).fetchone()
            if prior:
                if tuple(prior[k] for k in ("job_key","stage","at","resume_version","next_action_at","note"))!=(key,stage,at,resume_version,next_action_at,note): raise ValueError("request id conflict")
                return "duplicate"
            current=self.db.execute("SELECT stage FROM events WHERE job_key=? ORDER BY id DESC LIMIT 1",(key,)).fetchone()
            if current and current["stage"] in TERMINAL: raise ValueError("terminal record; review manually")
            sent=self.db.execute("SELECT 1 FROM events WHERE job_key=? AND stage='applied'",(key,)).fetchone()
            if stage=="applied" and sent: raise ValueError("already applied")
            if sent and STAGES.index(stage)<STAGES.index("applied"): raise ValueError("already applied, so it cannot go back to "+stage)
            self.db.execute("INSERT INTO events(job_key,request_id,stage,at,resume_version,next_action_at,note) VALUES(?,?,?,?,?,?,?)",(key,request_id,stage,at,resume_version,next_action_at,note))
        return "recorded"
    def summary(self,asof):
        calendar_day(asof)
        rows=self.db.execute("SELECT e.* FROM events e JOIN (SELECT job_key,max(id) id FROM events GROUP BY job_key) latest ON e.id=latest.id").fetchall()
        outcomes={}
        for x in rows: outcomes[x["stage"]]=outcomes.get(x["stage"],0)+1
        # A follow-up stays due through stage changes until a new date or "done" replaces it.
        stage={x["job_key"]:x["stage"] for x in rows}
        planned=self.db.execute("SELECT e.* FROM events e JOIN (SELECT job_key,max(id) id FROM events WHERE next_action_at IS NOT NULL GROUP BY job_key) latest ON e.id=latest.id ORDER BY e.next_action_at,e.id").fetchall()
        due=[{**dict(x),"stage":stage[x["job_key"]]} for x in planned if stage[x["job_key"]] not in TERMINAL and x["next_action_at"]!="done" and x["next_action_at"]<=asof]
        apps=self.db.execute("SELECT count(*) FROM events WHERE stage='applied'").fetchone()[0]
        return {"tracked":self.db.execute("SELECT count(*) FROM jobs").fetchone()[0],"applications_recorded":apps,"latest_stages":outcomes,"followups_due":due}
def main():
    p=argparse.ArgumentParser(); p.add_argument("--db",default="jobsearch.sqlite"); sub=p.add_subparsers(dest="command",required=True)
    s=sub.add_parser("screen"); s.add_argument("file");s.add_argument("--config")
    i=sub.add_parser("import");i.add_argument("file");i.add_argument("--date",required=True)
    e=sub.add_parser("event");e.add_argument("key");e.add_argument("request_id");e.add_argument("stage");e.add_argument("date");e.add_argument("--resume-version");e.add_argument("--next-action");e.add_argument("--note")
    a=sub.add_parser("summary");a.add_argument("date")
    args=p.parse_args()
    if args.command=="screen":
        jobs=json.loads(pathlib.Path(args.file).read_text()); cfg=json.loads(pathlib.Path(args.config).read_text()) if args.config else {}
        unique={canonical(j):j for j in jobs}
        result=sorted((screen(j,cfg) for j in unique.values()),key=lambda r: ({"ready":0,"compromise":1,"review":2,"excluded":3}[r["lane"]],-(r["score"] or 0)))
    else:
        tracker=Tracker(args.db)
        if args.command=="import": result=[tracker.add(j,args.date) for j in json.loads(pathlib.Path(args.file).read_text())]
        elif args.command=="event": result=tracker.event(args.key,args.request_id,args.stage,args.date,args.resume_version,args.next_action,args.note)
        else: result=tracker.summary(args.date)
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()
