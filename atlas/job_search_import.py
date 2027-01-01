"""Bring the older Job Search app's records into Atlas, then read every row back and compare.

  python job_search_import.py COPY.db                  read the copy, check every row and say what is in it. Changes nothing
  python job_search_import.py COPY.db --url ADDRESS    import into the Atlas at that address, all of it or nothing
  python job_search_import.py COPY.db --check --url ADDRESS
                                                       only compare: is everything the owner decided in the older app in
                                                       Atlas? Changes nothing. Ends with 1 when something is missing. For
                                                       the last copy, before the older app is switched off
  python job_search_import.py --settings FILE.json     check the private settings, and with --url save them
  python job_search_import.py --settings FILE.json --resume KIND=RESUME.txt... --leave-out WORD...
                                                       first put into FILE's rating part which words each resume has and
                                                       how often, never its text. Links, addresses with @ and every word
                                                       after --leave-out, such as your name and town, are not counted.
                                                       A kind not named keeps its counts. Make them again after changing
                                                       the lists of skills. With the counts of --rarity in FILE it also
                                                       notes how much of each resume was left out, as one number (JOB-09)
  python job_search_import.py --settings FILE.json --local PROFILE.yaml...
                                                       first take the older app's settings for its list of local jobs from
                                                       its profile files into FILE, a later one over an earlier one. Give
                                                       its config/profile.example.yaml first and then the owner's
                                                       profile/profile.yaml. That needs PyYAML (JOB-22)
  python job_search_import.py COPY.db --rarity FILE.json
                                                       put into FILE's rating part in how many of the older app's postings
                                                       each word stands, so that Atlas weighs words as that app does. Sends
                                                       nothing. Do this before --resume. Save the file afterwards with
                                                       --settings and --url (JOB-09)
  python job_search_import.py COPY.db --compare-ratings FILE.json
                                                       rate the copy's postings with these settings beside the older
                                                       app's rating by rules, and print how far apart they are. Sends
                                                       and saves nothing
  python job_search_import.py --searches FILE...       check the private employers and searches that Atlas asks for new
                                                       postings, and with --url save them. JSON as apps/jobs/example_searches.json,
                                                       or the older app's own list and profile files (that needs PyYAML)

Use a finished copy, never the file of a running app. The app's own backup makes one. The copy is only read, and nothing beside it.
Taken are the postings the older app kept that are active, and every posting the owner decided about. The address has to be https, or this computer. The
owner's sign-in comes from ATLAS_OWNER_TOKEN, so it is not in the command. Only counts, record IDs and names of settings are printed.
Running it again adds nothing. A later copy that differs from Atlas is refused unless --update is given. Decisions and answers
are taken only for postings the owner has not touched in Atlas, with or without it. What was kept is counted and named.
A posting that an earlier copy gave and this one lacks was closed or screened out there. Atlas keeps it and stops offering it, until
a later copy or a fetch has it again (JOB-15). When unusually many are missing, the copy may be incomplete, so nothing is changed
about them unless --accept-missing is given.
"""
import argparse, hashlib, json, os, re, shutil, sqlite3, sys, tempfile, urllib.parse, uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import httpx
import job_records, job_sources as sources, screen
from adapters.jobsearch import local, posting, rating
from job_records import KINDS

LIVE = ("app.json","refresh.lock","logs")   # what a running app has beside its jobs.db, and its own backup leaves out
VERSION = 3            # of the older app's tables
SIZE = 4_000_000       # characters aimed at in one part. A longer single row may go up to job_records.PART
REMOVED = "[left out by the import: it looked like a password or key]"
TABLES = dict(postings="jobs",decisions="applications",passes="feedback",ratings="scores",locals="bridge")
IDS = dict(decisions="job_id",ratings="job_id",locals="job_id")
# Left out on purpose. Anything else the importer does not know stops it.
CONTACT = "contact details on a decision"
FIELDS_OUT = dict(decisions={"contact":CONTACT},ratings={"resume_variant":"resume suggested for a posting"})
TABLES_OUT = dict(board_suggestions="company board suggested",source_health="state of a source",runs="run in the history")
# Two pairs of columns are found by how their names end.
CONFLICT,HOME = ("conflict",r"(\w+)_risk","_reason"),("home",r"(\w\w)_status","_evidence")
PAIRS = dict(ratings=(CONFLICT,HOME),locals=(CONFLICT,))
KEPT = "(EXISTS(SELECT 1 FROM scores WHERE job_id=j.id AND passed=1) OR EXISTS(SELECT 1 FROM bridge WHERE job_id=j.id AND passed=1))"
DECIDED = "SELECT job_id FROM applications UNION SELECT job_id FROM feedback WHERE job_id IS NOT NULL"
# The postings taken. A decided one that repeats another needs the one shown in its place.
WANTED = f"""WITH RECURSIVE said(id) AS ({DECIDED} UNION SELECT duplicate_of FROM jobs JOIN said USING(id) WHERE duplicate_of IS NOT NULL)
    SELECT j.id FROM jobs j WHERE j.id IN said OR (j.active=1 AND j.duplicate_of IS NULL AND {KEPT})"""
TAKE = dict(postings="id IN ({})",decisions="1",passes="1",ratings="job_id IN ({})",locals="passed=1 AND job_id IN ({})")
WHY = {"screened out or never rated":f"NOT {KEPT}","no longer active":"active<>1","repeats another posting":"1"}
TIMES = dict(jobs=("last_seen","link_checked_at"),applications=("updated_at",),feedback=("created_at",),scores=("scored_at",),bridge=("scored_at",),runs=("started","finished"))

class Problem(Exception): pass
class Unclear(Problem): """Not an answer of Atlas's, so it says nothing of what Atlas did."""

def fingerprint(path):
    try:
        with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
    except OSError as error: raise Problem(f"The file cannot be read: {error.strerror or type(error).__name__}") from None
def alone(path):
    beside = [path.name+end for end in ("-wal","-shm","-journal") if Path(str(path)+end).exists()]
    if beside: raise Problem(f"{beside[0]} is beside the file, so an app may be using it or the copy is not finished. Make a copy with the app's own backup")

def trouble(error):
    """What SQLite says, without the text of a column that cannot be read, which it repeats."""
    if found := re.match(r"Could not decode to UTF-8 column '(\w+)'",str(error)): return f"The column {found[1]} holds text that is not UTF-8"
    return f"This is not a Job Search file, or it is damaged: {error}"
class Copy:
    """A finished copy, open for reading only. Checked whole before anything is sent, and again afterwards that it did not change."""
    def __init__(self,path):
        self.path = path = Path(path)
        if not path.is_file(): raise Problem("There is no file at that path")
        if path.name.lower()=="jobs.db" and any((path.parent/n).exists() for n in LIVE): raise Problem("This is the running app's own file. Make a copy with the app's own backup")
        alone(path); self.was = fingerprint(path)
        with open(path,"rb") as f: head = f.read(20)
        if not head: raise Problem("The file is empty")
        # Bytes 18 and 19 say that newer changes may be in a second file, which a copy can miss without a sign.
        if head[:16]==b"SQLite format 3\0" and 2 in head[18:20]: raise Problem("The copy may lack the newest changes. Make a copy with the app's own backup")
        # immutable: SQLite neither locks the file nor makes another beside it.
        self.c = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
        self.c.row_factory = sqlite3.Row
        try: self.look()
        except sqlite3.Error as error: self.c.close(); raise Problem(trouble(error)) from None
        except BaseException: self.c.close(); raise
    def close(self): self.c.close()
    def unchanged(self):
        alone(self.path)
        if fingerprint(self.path)!=self.was: raise Problem("The file is being changed, so it is not a finished copy")
    def count(self,sql): return self.c.execute(sql).fetchone()[0]
    def look(self):
        if self.count("PRAGMA integrity_check")!="ok": raise Problem("The copy is damaged")
        if (version := self.count("PRAGMA user_version"))!=VERSION: raise Problem(f"The copy has version {version} of the older app's tables, and this importer knows {VERSION}")
        tables = {r[0] for r in self.c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if lost := {*TABLES.values()}-tables: raise Problem("The copy lacks the table "+", ".join(sorted(lost)))
        if new := tables-{*TABLES.values(),*TABLES_OUT}: raise Problem("The copy has a table this importer does not know: "+", ".join(sorted(new)))
        self.names = {kind:self.columns(kind) for kind in KINDS}
        self.left = {}
        for kind,out in FIELDS_OUT.items():
            for name,what in out.items(): self.left[what] = self.count(f"SELECT count(*) FROM {TABLES[kind]} WHERE coalesce({name},'')<>''")
        for name in TABLES_OUT.keys()&tables: self.left[TABLES_OUT[name]] = self.count(f"SELECT count(*) FROM {name}")
        if "board_suggestions" in tables: self.left["of those boards, added or dismissed by the owner"] = self.count("SELECT count(*) FROM board_suggestions WHERE status IN ('added','dismissed')")
        self.c.execute("PRAGMA temp_store=MEMORY"); self.c.execute("CREATE TEMP TABLE taken(id PRIMARY KEY)")
        self.c.executemany("INSERT INTO taken VALUES(?)",[tuple(r) for r in self.c.execute(WANTED).fetchall()])
        rest = "j.id NOT IN (SELECT id FROM taken)"
        for why,test in WHY.items(): self.left["posting "+why] = self.count(f"SELECT count(*) FROM jobs j WHERE {rest} AND {test}"); rest += f" AND NOT ({test})"
        self.as_of = max(self.count(f"SELECT coalesce(max({t}),'') FROM {table}") for table,times in TIMES.items() if table in tables for t in times)
        self.counts = {kind:self.count(f"SELECT count(*) FROM {table} WHERE {self.take(kind)}") for kind,table in TABLES.items()}
        self.left["rating of a posting taken, that the second list did not accept"] = self.count("SELECT count(*) FROM bridge WHERE passed<>1 AND job_id IN (SELECT id FROM taken)")
        self.told,self.parts,self.size = [],0,0
        for part in self.sending(): self.parts += 1; self.size += len(part.encode())        # every row is checked here, before any is sent
        ids = lambda kind,name:{r[0] for r in self.c.execute(f"SELECT {name} FROM {TABLES[kind]} WHERE {name} IS NOT NULL")}
        for kind,name in (("postings","duplicate_of"),("decisions","job_id")):
            if lost := ids(kind,name)-ids("postings","id"): raise Problem(f"{kind}: the posting {min(lost)} is missing from the copy")
        self.unchanged()
    def take(self,kind): return TAKE[kind].format("SELECT id FROM taken")
    def columns(self,kind):
        """Atlas's name for each column taken."""
        here = {r["name"] for r in self.c.execute(f"PRAGMA table_info({TABLES[kind]})")}
        names = {}
        for name,start,end in PAIRS.get(kind,()):
            found = [(n,m[1]+end) for n in sorted(here) if (m := re.fullmatch(start,n)) and m[1]+end in here]
            if len(found)!=1: raise Problem(f"The copy's {kind} have no single pair of columns for {name}")
            names.update({found[0][0]:name,found[0][1]:name+"_why"})
        out = FIELDS_OUT.get(kind,{})
        names.update({n:"id" if n==IDS.get(kind) else n for n in here-names.keys()-out.keys()})
        if new := set(names.values())-KINDS[kind].model_fields.keys(): raise Problem(f"The copy's {kind} have a column this importer does not know: {', '.join(sorted(new))}")
        if lost := (KINDS[kind].model_fields.keys()-set(names.values()))|(out.keys()-here): raise Problem(f"The copy's {kind} lack the column {', '.join(sorted(lost))}. Open it once with the newest version of the older app")
        return names
    def rows(self,kind):
        for r in self.c.execute(f"SELECT * FROM {TABLES[kind]} WHERE {self.take(kind)} ORDER BY rowid"):
            row = {name:r[old] for old,name in self.names[kind].items()}
            if kind=="ratings" and row["bucket"]: row["bucket"] = re.sub(r"^remote_[a-z]{2}_excluded$","remote_home_excluded",row["bucket"])
            for k in dict(decisions=("notes","next_action"),passes=("detail","note")).get(kind,()):
                if isinstance(row[k],str) and screen.secret(row[k]): row[k] = REMOVED; self.told.append(f"{kind}, ID {row['id']}: {k}")
            try: yield job_records.checked(kind,row)
            except ValueError as error: raise Problem(f"The copy has a row that cannot be taken. {error}") from None
    def sending(self):
        """The rows in parts of a bounded size, each as (its rows by kind, JSON)."""
        self.told,part,size = [],[],0
        def packed(): return "{"+",".join(f'"{kind}":['+",".join(t for k,t in part if k==kind)+"]" for kind in KINDS)+"}"
        for kind in KINDS:
            for row in self.rows(kind):
                text = json.dumps(row,ensure_ascii=False)
                if len(text)>job_records.PART-100: raise Problem(f"{kind}, ID {row['id']}: this row is too large to send")
                if part and size+len(text)>SIZE: yield packed(); part,size = [],0
                part.append((kind,text)); size += len(text)+1
        yield packed()

def held(row):
    """A row as Atlas lists it: a posting's text is there as its digest."""
    if "description" in row: text = row.pop("description"); row["text"] = hashlib.sha256(text.encode()).hexdigest() if text else text
    return row
def answer(r,also=()):
    try: said = r.json()
    except ValueError: raise Unclear(f"That address does not answer like Atlas: status {r.status_code}") from None
    if r.status_code==200 and isinstance(said,dict) and all(k in said for k in also): return said
    if r.status_code==200 or not isinstance(said,dict) or "detail" not in said: raise Unclear(f"That address does not answer like Atlas: status {r.status_code}")
    raise Problem(f"Atlas refused: {said['detail']}")
def lost(error,what): return Problem((f"{error}. " if isinstance(error,Unclear) else f"Atlas did not answer: {type(error).__name__}. ")+what)
NO_ANSWER = (httpx.RequestError,Unclear)

def bring(copy,http,token,update=False,accept_missing=False):
    """Send the parts, take them all, and compare. http is anything with httpx's get and post."""
    head,name = {"Authorization":"Bearer "+token},uuid.uuid4().hex
    def post(path,also,**body): return answer(http.post("/v1/job-search/"+path,headers=head,json=dict(body,request_id=uuid.uuid4().hex,import_id=name)),also)
    try:
        post("import",("parts",),as_of=copy.as_of,parts=copy.parts,counts=copy.counts)
        for n,records in enumerate(copy.sending(),1): post("import/part",("part",),part=n,records=records)
    except NO_ANSWER as error: raise lost(error,"Nothing was imported. Run it again") from None
    copy.unchanged()
    try: done = post("import/finish",("added","already","changed"),update=update,**dict(accept_missing=True) if accept_missing else {})      # one that knows it not is not asked
    except NO_ANSWER as error: raise lost(error,"IT IS UNKNOWN WHETHER THE RECORDS WERE STORED. Run it again: nothing is added twice") from None
    kept = []
    try: wrong = differences(copy,lambda path:answer(http.get("/v1/job-search/"+path,headers=head),("rows","after","yours")),kept)
    except NO_ANSWER as error: raise lost(error,"The records were stored, but not yet compared. Run it again: nothing is added twice") from None
    if wrong: raise Problem("Atlas does not hold the same records:\n"+"\n".join(wrong[:20]))
    return dict(done,names=kept) if kept else done
def differences(copy,get,kept=None):
    """The copy's rows that Atlas holds otherwise or not at all. Those that wait beside a decision of the owner's are no fault, and go into kept."""
    mark,wrong = lambda row:hashlib.sha256(json.dumps(row,sort_keys=True).encode()).digest(),[]
    for kind in KINDS:
        ours,after = {row["id"]:held(row) for row in copy.rows(kind)},0
        while after is not None:
            page = get(f"records/{kind}?after={after}"); after = page["after"]
            shut = set(page.get("closed",()))      # Atlas's fetch closed these, and a copy that still calls them active is no difference
            differ = []
            for r in page["rows"]:
                if (said := ours.pop(r["id"],None)) is None: continue
                # What Atlas rated again itself is not compared (JOB-30).
                without = (lambda row:{k:v for k,v in row.items() if k not in job_records.RATED}) if kind=="ratings" and '"scale"' in (r["rule_components"] or "") else (lambda row:row)
                if mark(without(said))!=mark(without(r)) and not (r["id"] in shut and mark(said)==mark({**r,"active":1})): differ.append(r["id"])
            wrong += [f"{kind}, ID {id} differs" for id in differ if id not in page["yours"]]
            if kept is not None: kept += [f"{kind}, ID {id}" for id in differ if id in page["yours"]]
        wrong += [f"{kind}, ID {id} is missing" for id in ours if id not in page["yours"]]
        if kept is not None: kept += [f"{kind}, ID {id}" for id in ours if id in page["yours"]]
    return wrong
def check(copy,http,token):
    """JOB-04 STORE-9. Reads only. True when Atlas holds every decision and answer of the copy, or the owner's own change and what this copy says beside it."""
    def get(path,also): return answer(http.get("/v1/job-search"+path,headers={"Authorization":"Bearer "+token}),also)
    kept = []
    try:
        last = get("",("last_import",))["last_import"]
        if last and copy.as_of<last["as_of"]: raise Problem(f"Atlas already took a newer copy, of {last['as_of']}. Use the newest one, as this one cannot show what is missing")
        wrong = differences(copy,lambda path:get("/"+path,("rows","after","yours")),kept)
        heard = {f"{kind}, ID {row['id']}":row for kind in ("decisions","passes") for row in get(f"/records/{kind}?limit=1",("older",))["older"]}
    except NO_ANSWER as error: raise lost(error,"Nothing was compared, and nothing was changed") from None
    copy.unchanged()
    said = {f"{kind}, ID {row['id']}":row for kind in ("decisions","passes") for row in copy.rows(kind)}
    # A row the owner changed in Atlas hides what the older app said later, unless Atlas has that too.
    late = [n for n in kept if n in said and said[n]!=heard.get(n)]; kept = [n for n in kept if n not in late]
    # Without its posting a decision says nothing. Whatever else differs, such as a rating, is not the owner's word.
    needed = {f"postings, ID {row.get('job_id',row['id'])} is missing" for row in said.values()}
    firm = [w for w in wrong if w.startswith(("decisions,","passes,")) or w in needed]
    print(f"Compared: {copy.counts['decisions']} decisions and {copy.counts['passes']} answers. Nothing was changed")
    if kept: print(f"{len(kept)} of them you changed in Atlas, or another copy of the same job, and Atlas keeps yours. The filter Differs from the older app shows those the older app changed too:\n"+"\n".join("  "+n for n in kept))
    if rest := len(wrong)-len(firm): print(f"{rest} postings or ratings differ or are not in Atlas. No decision depends on them")
    firm += [n+" has a later word of the older app, beside your own change in Atlas" for n in late]
    if n := copy.left[CONTACT]: print(f"{n} x {CONTACT}, which Atlas does not take. Write down what you need of them first")
    print("Not looked at: files beside the older app's records, such as drafts and resumes")
    if firm: print(f"NOT EVERYTHING IS IN ATLAS: {len(firm)}. Import this copy with --update, then check again:\n"+"\n".join("  "+n for n in firm[:20]))
    else: print("Everything you decided in the older app up to then is in Atlas")
    return not firm
def save_settings(given,http,token,replace=False,what="settings"):
    head = {"Authorization":"Bearer "+token}
    try: here = answer(http.get("/v1/job-search/"+what,headers=head),("revision",what))
    except NO_ANSWER as error: raise lost(error,"Nothing was saved") from None
    if json.dumps(here[what])==json.dumps(given): return f"The {what} are the same as in Atlas"      # the order counts too
    if here["revision"] and not replace: raise Problem(f"ATLAS HOLDS OTHER {what.upper()} AND KEPT THEM. Give --replace-{what} to take these")
    try: answer(http.post("/v1/job-search/"+what,headers=head,json={"request_id":uuid.uuid4().hex,"revision":here["revision"],what:json.dumps(given)}),("revision",))
    except NO_ANSWER as error: raise lost(error,f"It is unknown whether the {what} were saved. Run it again") from None
    return f"The {what} were saved"

def private_searches(paths):
    """Only the employers, the remote boards and the word searches are taken from a file. Whatever else it holds stays where it is."""
    out = dict(companies=[],remote_boards={})
    for path in map(Path,paths):
        try: text = path.read_text(encoding="utf-8-sig")
        except (OSError,UnicodeDecodeError) as error: raise Problem(f"The searches cannot be read: {getattr(error,'strerror',None) or type(error).__name__}") from None
        try:
            if path.suffix.lower() in (".yaml",".yml"):
                try: import yaml
                except ImportError: raise Problem("Reading the older app's files needs PyYAML: python -m pip install pyyaml") from None
                try: given = yaml.safe_load(text)
                except yaml.YAMLError: raise ValueError("The file is not YAML") from None
            else:
                given = job_records.loaded(text)
                if isinstance(given,dict) and set(given)-job_records.GROUPS: raise ValueError(job_records.ONLY)
            if not isinstance(given,dict): raise ValueError("The file holds no settings")
            if not isinstance(given.get("companies") or [],list) or not isinstance(given.get("remote_boards") or {},dict): raise ValueError("companies is a list, and remote_boards a group")
        except ValueError as error: raise Problem(f"The searches cannot be used. {error}") from None
        out["companies"] += given.get("companies") or []
        out["remote_boards"].update(given.get("remote_boards") or {})
        if given.get("jobspy") is not None: out["jobspy"] = given["jobspy"]
    try: return job_records.searches(json.dumps(out,default=str))
    except ValueError as error: raise Problem(f"The searches cannot be used. {error}") from None

def safe(url):
    """The owner's sign-in and the records must not cross the network in the clear."""
    try: parts = urllib.parse.urlsplit(url); parts.port
    except ValueError: return False
    return bool(parts.hostname) and (parts.scheme=="https" or (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")))
def reach(url):
    if not safe(url): raise Problem("The address has to start with https://, or with http://localhost on this computer")
    if not (token := os.environ.get("ATLAS_OWNER_TOKEN","")): raise Problem("Set ATLAS_OWNER_TOKEN to the owner's sign-in first")
    # The last step takes a while for a large file, and other writes may be waiting in front of it.
    return httpx.Client(base_url=url,timeout=600,trust_env=False),token
def private_settings(path):
    try:
        given = job_records.settings(Path(path).read_text(encoding="utf-8-sig"))
        if "local" in given: local.check(given["local"])
        if "rating" in given: rating.check(given["rating"])
        return given
    except OSError as error: raise Problem(f"The settings cannot be read: {error.strerror or type(error).__name__}") from None
    except (ValueError,RecursionError) as error: raise Problem(f"The settings cannot be used. {error}") from None

# ---- The rating of postings (JOB-09)
def opened(path,needs_rating=True):
    """(the settings file, what it holds, its rating part), to put something into them."""
    try:
        path = Path(path).resolve()      # a link stays a link, and the file it points to is written
        settings = job_records.loaded(path.read_text(encoding="utf-8-sig"))
    except OSError as error: raise Problem(f"The settings cannot be read: {error.strerror or type(error).__name__}") from None
    except ValueError as error: raise Problem(f"The settings cannot be used. {error}") from None
    part = isinstance(settings,dict) and settings.get("rating")
    if not isinstance(settings,dict): raise Problem("The settings cannot be used. The file must be a group of settings")
    if needs_rating and (not isinstance(part,dict) or not isinstance(part.get("families"),dict)): raise Problem("The settings have no rating part to put the word counts in")
    return path,settings,part
def written(path,settings):
    """Write the settings file only when it can be used, and in one step, so that it is never half written."""
    new = None
    try:
        text = json.dumps(settings,indent=1,ensure_ascii=False)
        job_records.settings(text)
        if "rating" in settings: rating.check(settings["rating"])
        if "local" in settings: local.check(settings["local"])
        with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,prefix=path.name+".",delete=False) as f: new = Path(f.name); f.write(text)
        shutil.copymode(path,new); os.replace(new,path); new = None
    except OSError as error: raise Problem(f"The settings could not be written: {error.strerror or type(error).__name__}") from None
    except UnicodeError: raise Problem("The settings could not be written: they hold broken text") from None
    except (ValueError,RecursionError) as error: raise Problem(f"The settings cannot be used, so the file was left as it was. {error}") from None
    finally:
        if new: new.unlink(missing_ok=True)
def of_yaml(path,what):
    """A group of settings from one of the older app's YAML files."""
    try: import yaml
    except ImportError: raise Problem("Reading the older app's files needs PyYAML: python -m pip install pyyaml") from None
    try: given = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError,UnicodeDecodeError) as error: raise Problem(f"{what} cannot be read: {getattr(error,'strerror',None) or type(error).__name__}") from None
    except (yaml.YAMLError,RecursionError): raise Problem(f"{what} is not YAML") from None
    if not isinstance(given,dict): raise Problem(f"{what} holds no settings")
    return given
def local_part(path,profiles):
    """Put the older app's settings for its list of local jobs into the settings file (JOB-22)."""
    path,settings,_ = opened(path,False); held = {}
    for given in (of_yaml(p,"The profile").get("bridge") for p in profiles):
        if given is not None and not isinstance(given,dict): raise Problem("The profile's part for local jobs has another shape")
        held.update({k:{**held[k],**v} if isinstance(v,dict) and isinstance(held.get(k),dict) else v for k,v in (given or {}).items()})
    if held.get("enabled") is False: raise Problem("The older app's list of local jobs is switched off, so nothing was changed")
    if not held.get("kind_titles"): raise Problem("The profiles name no kinds of local jobs. Give the older app's example profile first, and then the owner's")
    try:
        kinds = held["kind_titles"]; floor = held.get("hourly_floor") or 0; off = held.get("kinds")
        def texts(what):
            if not isinstance(what,list) or not all(isinstance(x,str) for x in what): raise ValueError
            return list(dict.fromkeys(what))
        once = lambda name:texts(held.get(name) or [])
        if off is not None and (lost := len(set(texts(off))-kinds.keys())): raise Problem(f"The profile switches on {lost} kind{'s'*(lost>1)} of local jobs without titles. Look for a misspelled name")
        part = dict(hourly_floor=floor,hourly_good=max(floor,held.get("hourly_good") or floor+2),commute_max=int(held.get("commute_max_min") or 25),part_time=held.get("part_time",True) is not False,weights={**local.MOST,**(held.get("weights") or {})},
            kinds={k:texts(v) for k,v in kinds.items() if v},off=[k for k,v in kinds.items() if v and off is not None and k not in off],**{n:once(n) for n in ("exclude","exclude_in_posting","exclude_companies","staffing_agencies")})
    except (TypeError,ValueError,AttributeError,OverflowError): raise Problem("The profile's part for local jobs has another shape") from None
    written(path,{**settings,"local":part})
    print(f"Local jobs: {len(part['kinds'])-len(part['off'])} of {len(part['kinds'])} kinds switched on, {sum(map(len,part['kinds'].values()))} titles, {len(part['exclude'])+len(part['exclude_in_posting'])} patterns that rule a job out")
    if part["commute_max"]>settings["commute"]["max"]: print("The drive allowed for them is longer than the main limit, which counts for local jobs too")
def rarity_counts(copy,path):
    """Put into the settings file how rare each word is among the postings the older app rates by: active, each once."""
    path,settings,part = opened(path)
    listed = "FROM jobs WHERE active=1 AND duplicate_of IS NULL"
    if copy.count(f"SELECT count(*) {listed} AND typeof(description) NOT IN ('text','null')"): raise Problem("The copy has a posting whose description is not text")
    texts = (r[0] or "" for r in copy.c.execute("SELECT description "+listed))
    part["rarity"] = made = rating.rarity(texts); copy.unchanged(); written(path,settings)
    print(f"{made['postings']} postings counted, {len(made['words'])} different words kept. Any other word counts as standing in {made['other']}")
    if part.get("resumes"): print("Now run --resume again, so that how much of each resume was left out is measured with these counts")
def resume_counts(path,resumes,leave_out):
    """Put the word counts of the resumes into the settings file. The resumes stay as they are."""
    path,settings,part = opened(path)
    listed = lambda name:[t for t in part.get(name) or () if isinstance(t,str)] if isinstance(part.get(name) or [],list) else []
    counted,shares = {},{}
    try:
        if "rarity" in part: rating.counted(part["rarity"])
        stock = rating.kept_stock(settings)
    except ValueError as error: raise Problem(f"The settings cannot be used, so the file was left as it was. {error}") from None
    for given in resumes:
        kind,_,name = given.partition("=")
        if not kind or not name: raise Problem("Give each resume as KIND=FILE, where KIND is one of the kinds of job in the rating part")
        if kind in counted: raise Problem(f"The kind {kind} is given twice")
        if kind not in part["families"]: raise Problem(f"The rating part has no such kind of job: {kind}")
        try: raw = Path(name).read_bytes()
        except OSError as error: raise Problem(f"The resume for {kind} cannot be read: {error.strerror or type(error).__name__}") from None
        try: text = raw.decode("utf-8-sig")
        except UnicodeDecodeError: text = None
        if text is None or "\0" in text or text.startswith(("%PDF","PK",r"{\rtf")): raise Problem(f"The resume for {kind} is not a plain text file. Save it as text, in UTF-8")
        counted[kind] = rating.counts(text,leave_out,[*listed("skills"),*listed("common_skills")])
        if not any(counted[kind].values()): raise Problem(f"The resume for {kind} has no words to count")
        if stock: shares[kind] = rating.left_out(text,counted[kind],stock)
    part["resumes"] = {**(part["resumes"] if isinstance(part.get("resumes"),dict) else {}),**counted}
    kept = {k:n for k,n in part.pop("left_out",{}).items() if k in part["resumes"] and k not in counted} if isinstance(part.get("left_out",{}),dict) else {}
    if kept or shares: part["left_out"] = {**kept,**shares}
    written(path,settings)
    for kind,held in counted.items(): print(f"The resume for {kind}: {sum(1 for n in held.values() if n)} different words counted"+(f". The words left out hold {shares[kind]:.1%} of its weight" if stock else ""))
    if not stock: print("How much was left out is not noted, as the settings have no counts of the older app's postings. Use --rarity first, then this again")
def compare(copy,given):
    """JOB-09 RATE-7. Only counts are printed, and nothing is sent or saved."""
    if wrong := rating.problem(given): raise Problem(wrong)
    if not any(given["rating"].get("resumes",{}).values()): print("The settings have no word counts of a resume, so closeness, experience gaps and missing skills are left out")
    postings = {p["id"]:p for p in copy.rows("postings")}
    stock = rating.kept_stock(given)
    print("Words weighed by the counts in the settings" if stock else "Words weighed by the postings taken from the copy, as the settings have no counts of the older app's")
    if not stock: stock = rating.stock(p["description"] for p in postings.values() if p["active"] and not p["duplicate_of"])
    lessons,now = rating.lessons(copy.rows("passes")),datetime.now(timezone.utc)
    verdicts,parts,unread = {},{},0
    for row in copy.rows("ratings"):
        if not row["rule_components"] or not row["rule_verdict"]: continue
        try: theirs = json.loads(row["rule_components"]); ours = rating.stored(postings[row["id"]],row,given,now,stock,lessons,older=True)
        except (ValueError,TypeError,KeyError,RecursionError): theirs = None
        if not isinstance(theirs,dict) or not ours: unread += 1; continue
        both = row["rule_verdict"],ours["rule_verdict"]
        verdicts[both] = verdicts.get(both,0)+1
        for name,value in json.loads(ours["rule_components"]).items():
            apart = parts.setdefault(name,[])
            if type(theirs.get(name)) in (int,float): apart.append(abs(value-theirs[name]))
    total = sum(verdicts.values())
    print(f"Rated beside the older app's rules: {total} postings. The same verdict: {sum(n for (a,b),n in verdicts.items() if a==b)}")
    for (a,b),n in sorted(verdicts.items()):
        if a!=b: print(f"  older app {a if a in ('apply','maybe','skip') else 'other'}, Atlas {b}: {n}")
    for name,apart in parts.items():
        if apart: print(f"  {name}: the same in {sum(d==0 for d in apart)} of {len(apart)}, apart by {sum(apart)/len(apart):.1f} on average and {max(apart):g} at most")
        else: print(f"  {name}: the older app's rating has no such part")
    if unread: print(f"{unread} could not be compared")
def run(chosen):
    if (chosen.resume or chosen.leave_out) and not (chosen.settings and chosen.resume): raise Problem("--resume and --leave-out go with --settings, and --leave-out with --resume")
    if chosen.local and not chosen.settings: raise Problem("--local goes with --settings")
    if chosen.resume and not chosen.leave_out: raise Problem("Name the words that must not be counted, such as your name and town, with --leave-out")
    if chosen.compare_ratings is not None and (not chosen.copy or chosen.url): raise Problem("--compare-ratings goes with a copy, and without --url")
    if chosen.rarity is not None and (not chosen.copy or chosen.url or chosen.compare_ratings is not None or chosen.update or chosen.replace_settings or chosen.replace_searches): raise Problem("--rarity goes with a copy alone. Save the file afterwards with --settings and --url")
    if chosen.check and (not chosen.copy or not chosen.url or chosen.update): raise Problem("--check goes with a copy and --url, and without --update")
    if chosen.accept_missing and (not chosen.copy or not chosen.url or chosen.check): raise Problem("--accept-missing goes with a copy and --url, and without --check")
    if chosen.searches:
        given = private_searches(chosen.searches)
        unread = {}
        for e in given["companies"]:
            if not sources.readable(e): unread[e["ats"]] = unread.get(e["ats"],0)+1
        print(f"The searches can be used: {len(given['companies'])-sum(unread.values())} employers and {len(given['remote_boards'])} remote boards"+(f", and {len(given['jobspy']['searches'])} searches for LinkedIn and Indeed" if "jobspy" in given else ""))
        for site,n in unread.items(): print(f"  Employers on {site}, which Atlas does not read yet: {n}")
        if not chosen.url: print("Nothing was saved. Give --url to save them"); return
        client,token = reach(chosen.url)
        with client as http: print(save_settings(given,http,token,chosen.replace_searches,"searches"))
        return
    if chosen.settings:
        if chosen.local: local_part(chosen.settings,chosen.local)
        if chosen.resume: resume_counts(chosen.settings,chosen.resume,chosen.leave_out or ())
        given = private_settings(chosen.settings); print("The settings are complete")
        if "rating" not in given: print("They have no rating part, so no posting will be rated")
        elif {k:v for k,v in given["rating"].items() if k not in ("resumes","rarity","left_out")}=={k:v for k,v in posting.EXAMPLE["rating"].items() if k!="resumes"}: print("Their rating part is the made-up example one, so postings would be rated by made-up words")
        if given.get("local")==posting.EXAMPLE["local"]: print("Their part for local jobs is the made-up example one, so no real job would fit it")
        if not chosen.url: print("Nothing was saved. Give --url to save them"); return
        client,token = reach(chosen.url)
        with client as http: print(save_settings(given,http,token,chosen.replace_settings))
        return
    with closing(Copy(chosen.copy)) as copy:
        if chosen.rarity is not None: return rarity_counts(copy,chosen.rarity)
        if chosen.compare_ratings is not None: return compare(copy,private_settings(chosen.compare_ratings))
        print("To take: "+", ".join(f"{n} {kind}" for kind,n in copy.counts.items())+f". {copy.size:,} bytes in {copy.parts} parts. Every row was checked")
        print(f"The older app last wrote in this copy at {copy.as_of}")
        print("Left out:\n"+"\n".join(f"  {n} x {what}" for what,n in copy.left.items()))
        for where in copy.told: print(f"  {where}: replaced by a line, as it looks like it holds a password or key")
        if not chosen.url: print("Nothing was imported. Give --url to import"); return
        client,token = reach(chosen.url)
        if chosen.check:
            with client as http: return check(copy,http,token)
        with client as http: done = bring(copy,http,token,chosen.update,chosen.accept_missing)
    print(f"{done['added']} added, {done['changed']} changed, {done['already']} already there. Every {'other ' if done.get('names') else ''}row was read back and matches")
    if names := done.get("names"):
        print(f"{done['kept']} decisions and answers kept as you left them in Atlas. The copy has other values for them:\n"+"\n".join("  "+n for n in names))
        if done.get("both"): print(f"{done['both']} of those changed in the older app too. In Atlas, the filter Differs from the older app shows them")
    if done["only_here"]: print(f"{done['only_here']} postings Atlas already held are not among those of this copy. Nothing about them was deleted")
    if n := done.get("left"): print(f"{n} of them left the older app's copy, so they were closed or screened out there. Atlas no longer offers those you have not decided about. The filter Left the older app's copy shows them")
    if n := done.get("back"): print(f"{n} that had left it are back")
    if n := done.get("missing"): print(f"THE COPY MAY BE INCOMPLETE: it lacks {n} postings that Atlas got from earlier ones. That is unusually many, so Atlas goes on offering them. If the copy is right, run this again with --accept-missing")
def main(argv=None):
    p = argparse.ArgumentParser(description="Bring the older Job Search app's records or the private settings into Atlas")
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("copy",nargs="?"); what.add_argument("--settings",metavar="FILE"); what.add_argument("--searches",metavar="FILE",nargs="+")
    p.add_argument("--url"); p.add_argument("--update",action="store_true"); p.add_argument("--check",action="store_true"); p.add_argument("--accept-missing",action="store_true"); p.add_argument("--replace-settings",action="store_true"); p.add_argument("--replace-searches",action="store_true")
    p.add_argument("--local",metavar="PROFILE",nargs="+")
    p.add_argument("--resume",metavar="KIND=FILE",nargs="+"); p.add_argument("--leave-out",metavar="WORD",nargs="+"); p.add_argument("--compare-ratings",metavar="SETTINGS"); p.add_argument("--rarity",metavar="SETTINGS")
    try:
        if run(p.parse_args(argv)) is False: return 1
    except httpx.InvalidURL: print("That is not an address",file=sys.stderr); return 1
    except Problem as error: print(error,file=sys.stderr); return 1
    except sqlite3.Error as error: print(trouble(error),file=sys.stderr); return 1
    return 0

if __name__=="__main__": sys.exit(main())
