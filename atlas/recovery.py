"""Create a verified, deauthorized recovery copy without replacing any file."""
import argparse, hashlib, json, os, sqlite3, tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from itertools import zip_longest
from pathlib import Path

REQUIRED=set("job reminders events identities tasks attempts request_log audit project_memory project_history device_state worker_leases".split())

# Every table is in one of these two, with the reason. test_recovery_tables.py fails for one that is in neither.
# A table goes in RESET, and gets a statement in check(), if an old row could still allow something, hold a lease or
# read as current.
RESET = dict(
    identities="A token signed out since the backup would work again",
    tasks="A running task has no worker here",
    attempts="A running attempt has no worker here",
    worker_leases="An active lease would block or admit a worker",
    device_state="An old Windows reading could allow a power action",
    power_signals="Old network and plug readings could allow a power action",
    power_ops="An operation under way then is not under way now",
    receivers="An old receiver reading is not its health now",
    resolvers="An old DNS reading is not its health now",
    dns_control="A pause of blocking would still be running",
    approvals="An open approval could still be spent",
    providers="A provider switched off since the backup would be on again",
    local_model="The desktop's model would be wanted again, and its last report would pass for a current one",
    crew="An agent switched off since the backup would be on again",
    allowance_readers="A sign-in that no longer works would still be named to send readings",
    planned="A planned shutdown would still silence alerts",
    planned_log="A planned shutdown would still excuse missing hours",
    readings="An old host reading is not its health now",
    service_latest="An old reading of a service is not its state now",
    change_latest="Its last reading of GitHub is not how the changes stand now",
    advisors="An advisor switched off or signed out since the backup would be on again, and questions asked since are not counted",
    advisor_questions="A question still waiting or being asked then could be sent a second time",
    owners="A yes to what is sent, taken back since the backup, would count again",
    draft_rules="A yes to what is sent, taken back since the backup, would count again",
    draft_runs="A draft waiting or under way then could be sent a second time",
    owner_runs="A run under way then has no worker here, and nobody knows whether it was asked",
    change_public="A project closed since the backup would still count as public",
    task_missing="What a computer could not do then says nothing about now",
    delivery_switch="A yes to sending finished work to GitHub, taken back since the backup, would count again",
    updates="An older yes to update by itself would still count",
    passkeys="A device removed since the backup could sign in again",
    passkey_code="A code still open then could add a device",
    passkey_sessions="A page signed in then would still be signed in")
KEEP = dict(
    job="Practice step on sample data",
    reminders="Practice reminder on sample data",
    events="Practice requests already answered",
    request_log="Answers a repeated request without doing it twice, and only for a valid identity",
    audit="History, added to by the recovery itself",
    project_memory="Notes, each with its revision",
    project_history="Earlier revisions of the notes",
    project_index="Pointers, each with its date",
    version_models="The model that a version of an agent names",
    task_details="The longer text of a job. It is only ever read",
    task_needs="Which task waits for which. It only holds work back",
    task_inputs="Which accepted results an attempt was made from. It only refuses work made from older ones",
    task_reviews="Dated verdicts on one attempt and commit",
    task_returns="What the owner said about a try when sending it back. It is only shown and told to the next one",
    task_checks="When agents' checks ran. One still open only holds work back, and ends at its own limit",
    opinions="Second opinions and what they said. They change no task, and every agent is off in the copy",
    agent_versions="Written instructions, each with its date. Every agent is off in the copy",
    app_notes="What the owner and the agents know about each app, each statement with its source. Nothing acts on it",
    app_note_history="The earlier words of those statements",
    owner_notes="What each Product Owner noted, every version. Nothing acts on it",
    owner_told="Which records a Product Owner was told of. It only keeps it from hearing them twice",
    tickets="Proposals and what the owner decided. Only the owner makes a job of one",
    deliveries="What became of accepted work that was to be sent to GitHub. Sending is off in the copy, and nothing is opened there twice",
    results="Diff, test and log of a finished attempt",
    controls="A stop stays in force. When not stopped it admits nobody, as every identity is signed out",
    pool="How many workers may run at once. It admits nobody, as every identity is signed out",
    mode="Gaming and Maintenance only hold work back. The page shows which is on",
    schedules="When work comes back. It only adds jobs, and someone signed in has to ask for that",
    schedule_runs="Which job was made for which time, so that a time gets one job",
    presence="Whether games hold heavy work back. It only holds work back",
    presence_sensors="What each sensor last said. They are signed out in a copy, which holds heavy work back until the owner starts over",
    lease_notes="What a worker was asked. It means nothing once its lease has ended",
    checkpoints="How far a job came. Only the next worker on the same inputs goes on from it",
    releases="Graphics memory that nobody confirmed free. It only holds work back",
    heavy_jobs="A pause stays in force. When not paused it admits nobody, as every identity is signed out",
    cost_readings="Shown with the date they were read",
    fuel="Settings of a gauge that only holds work back. Every provider is off in the copy",
    pause_log="When each provider was paused. The pause itself is kept too",
    api_rates="Published prices with the date they were read",
    usage_log="Dated entries the owner typed in",
    alerts="Closed by the first check, as the readings behind them are gone",
    notices="Dated history of what was told",
    metric_hours="Dated hourly history",
    metric_slots="Dated five-minute history",
    metric_units="Dated history of what each service used",
    metric_unit_flows="Dated history of each service's disk and network use",
    metric_units_now="The last reading per service, shown only beside the reading it came with, which is not restored",
    radio_events="Dated history. An alert carries its own end time",
    dns_rules="The owner's simulated lists. They are settings, not a timed permission",
    dns_days="Dated daily history of home DNS",
    schema_parts="Versions of the tables beside it",
    features="Revision of each feature's history",
    feature_events="History that is only added to. A decision counts for one commit",
    services="The owner's list. An entry only names a service and allows nothing",
    change_projects="The owner's list of public projects. It allows nothing",
    service_days="Dated daily history",
    service_slots="Dated half-hourly history",
    service_changes="Dated history of when a state changed",
    chats="The owner's conversations. They allow nothing, and the sign-in to ChatGPT is not in the database",
    chat_messages="What was said, with its date. An answer still being written is ended at the next start",
    gig_settings="The owner's cost and goal settings. They allow nothing",
    gig_shifts="The owner's own shift log",
    job_postings="The owner's job postings. They allow nothing",
    job_texts="The full text of those postings, each under its digest",
    job_decisions="What the owner decided about each posting, with its dates",
    job_passes="The owner's not-interested answers, each with its date",
    job_ratings="Saved ratings with their reasons and dates",
    job_locals="Saved ratings of the second list, of local jobs",
    job_settings="The owner's own job settings. They only judge postings",
    job_changes="What the owner changed about those, with the rows before and after. It allows nothing",
    job_theirs="What the older app says where the owner's own change was kept",
    job_staged="Parts of an unfinished import. Nothing reads them, and the next import clears them",
    job_import="How far the last import came. It takes parts from the owner only",
    job_searches="The owner's own employers and searches. Fetching stays off until the owner switches it on",
    job_answers="The owner's own answers for application forms and the wording of a follow-up. Atlas sends none of it",
    job_me="The owner's resume texts, facts and contact details. Nothing is sent without a new yes",
    job_copies="Postings as they read when the owner applied",
    job_master="The owner's record of work, schooling and skills, and the resume versions. Atlas sends none of it",
    job_files="Resume files the owner last downloaded for a job. Atlas sends none of them",
    job_sent="Resume files and facts kept with each application",
    job_talks="The interviews and offers the owner noted, and the next step they set. Atlas sends none of it",
    job_ready="What the owner tells and asks at an interview, and the wording of two notes",
    job_fetch="How the last fetch went, with its times",
    job_fetched="Which postings Atlas fetched itself. It allows nothing",
    job_signs="When a fetch last found each posting, and which left the older app's copy. It allows nothing",
    job_own="Which jobs the owner added, with the time",
    job_dropped="IDs of postings the rules dropped, with the date and the rule. Title, employer and place where the title fits",
    inbox="Notes staged for review. Whether one is stale is worked out when asked",
    ledger_accounts="The owner's own finance records. They allow nothing and hold no sign-in",
    ledger_transactions="The owner's own finance records",
    ledger_balances="Dated card balances",
    ledger_edits="The owner's changes to transactions",
    ledger_marks="The owner's decisions about transactions and accounts",
    ledger_categories="The owner's spending categories",
    ledger_rules="The owner's rules for sorting transactions",
    ledger_bills="Bills the owner typed in",
    ledger_about="When the finance records came in, until which day each account was read, and the owner's private words for sorting them",
    ledger_changes="What the owner changed in the finance records, so that it can be undone",
    ledger_kept="The rest of the older finance app's files, as they were written",
    burble_settings="The owner's own settings. They allow nothing",
    burble_places="The owner's own list of drop zones. It allows nothing",
    resale_about="The owner's usual costs for the retail arbitrage test. They allow nothing",
    resale_items="The owner's looked-up items and their dates. They allow nothing",
    income_plans="The owner's own income experiments and their limits. They allow nothing",
    income_records="Dated results the owner typed in for those",
    income_compare="What the owner wrote down to compare ways to earn. It allows nothing",
    income_lots="Public surplus auctions with their last bid seen. The key for the service is in no copy",
    income_lot_rules="The states, highest bid and skipped words the owner chose for those",
    income_lot_reads="How the last read of the auctions went, with its times",
    income_lab_state="How the strategy lab's last read and scoring went. Its switch is in no copy",
    income_lab_rules="Every rule the strategy lab ever scored, and where it stopped",
    income_lab_predictions="What the live rules would have bought, on paper",
    food_foods="Foods the owner added or changed. They allow nothing",
    food_stock="What is in the owner's kitchen, roughly",
    food_names="What a name on a receipt means to the owner",
    food_trips="Receipts the owner saved, each with its day and total",
    food_prices="What the owner paid or saw on a shelf",
    food_recipes="The owner's own recipes",
    food_marks="Which recipes the owner likes or hid",
    food_undo="How the rows of the last changes were before, so that they can be undone",
    shop_places="The owner's shops. A link is only stored, and Atlas opens none",
    shop_items="What is on the shopping list beside food",
    shop_prices="What the owner paid, with the day and the shop",
    shop_food="Where the owner buys a food",
    shop_undo="How the rows of the last changes to the list were before",
    whats_new="Which update notes the owner has seen and closed. It allows nothing")

# What one() brings back together. test_recovery_tables.py fails for a kept table of an app that is not here.
# job, without anything after it, is the practice step and belongs to no app.
APPS = {
    "finance":set("ledger_accounts ledger_transactions ledger_balances ledger_edits ledger_marks ledger_categories ledger_rules ledger_bills ledger_about ledger_changes ledger_kept".split()),
    "job-search":set("job_postings job_texts job_decisions job_passes job_ratings job_locals job_settings job_changes job_theirs job_staged job_import job_searches job_answers job_me job_copies job_master job_files job_sent job_talks job_ready job_fetch job_fetched job_own job_signs job_dropped".split()),
    "gigcheck":{"gig_settings","gig_shifts"},
    "burble":{"burble_settings","burble_places"},
    "resale":{"resale_about","resale_items"},
    "income":{"income_plans","income_records","income_compare","income_lots","income_lot_rules","income_lot_reads","income_lab_state","income_lab_rules","income_lab_predictions"},
    "food":set("food_foods food_stock food_names food_trips food_prices food_recipes food_marks food_undo".split()),
    "shopping":set("shop_places shop_items shop_prices shop_food shop_undo".split())}

def file_sha256(path):
    """Read in pieces. After years the database is several gigabytes, more than the computer can hold at once."""
    with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

# How SQLite writes down a table and an index. A trigger or a view is neither, whatever its row in the list calls it.
PLAIN = ("CREATE TABLE ","CREATE INDEX ","CREATE UNIQUE INDEX ")

def plain(c,part="main"):
    """Refuse a copy that holds more than tables and indexes. Atlas makes no trigger and no view."""
    for kind,sql in c.execute(f"SELECT type,sql FROM {part}.sqlite_master"):
        if kind not in ("table","index") or sql is not None and not str(sql).startswith(PLAIN):
            raise ValueError("The copy holds a trigger or a view, which Atlas never makes, so it is not restored")

def check(src,dst):
    src,dst=Path(src),Path(dst)
    if not src.is_file() or dst.exists() or src.resolve()==dst.resolve():
        raise ValueError("Source must exist and destination must be new")
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
        tmp=Path(folder)/"copy.db"
        with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as a, closing(sqlite3.connect(tmp)) as b:
            a.backup(b)
            plain(b)      # before the first write
            tables={r[0] for r in b.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not REQUIRED <= tables:
                raise ValueError("Missing Atlas tables")
            with b:
                b.execute("UPDATE identities SET revoked=1")
                b.execute("UPDATE attempts SET outcome='interrupted',evidence='Recovery copy' WHERE outcome='running'")
                b.execute("UPDATE tasks SET status='failed',revision=revision+1 WHERE status='running'")
                # Nobody can confirm from a copy that a job let go of the graphics card. The owner has to look.
                if "releases" in tables: b.execute("INSERT OR IGNORE INTO releases SELECT l.id,l.task,l.actor,'unknown',? FROM worker_leases l JOIN tasks t ON t.id=l.task WHERE l.status='active' AND t.load='gpu'",(datetime.now(timezone.utc).timestamp(),))
                b.execute("UPDATE worker_leases SET status='expired' WHERE status='active'")
                # Any reading in a backup describes the past. The new revision also voids prepared commands.
                b.execute("UPDATE device_state SET state='unknown',revision=revision+1 WHERE state<>'unknown'")
                if "observed" in {r[1] for r in b.execute("PRAGMA table_info(device_state)")}:
                    b.execute("UPDATE device_state SET observed=NULL")
                if "power_signals" in tables: b.execute("UPDATE power_signals SET value='unknown',observed=NULL")
                if "power_ops" in tables: b.execute("UPDATE power_ops SET status='interrupted',ended=? WHERE status='active'",(datetime.now(timezone.utc).timestamp(),))
                if "receivers" in tables: b.execute("DELETE FROM receivers")
                if "resolvers" in tables: b.execute("DELETE FROM resolvers")
                if "dns_control" in tables: b.execute("UPDATE dns_control SET paused_until=NULL,revision=revision+1 WHERE paused_until IS NOT NULL")
                if "approvals" in tables: b.execute("UPDATE approvals SET status='cancelled' WHERE status IN ('waiting','approved')")
                # A pause for used-up allowance or billing stays. Only the owner switches a provider on again.
                if "providers" in tables: b.execute("UPDATE providers SET enabled=0,revision=revision+1 WHERE enabled<>0")
                if "local_model" in tables: b.execute("UPDATE local_model SET enabled=0,revision=revision+1,state=NULL,model=NULL,heard=NULL")
                if "crew" in tables: b.execute("UPDATE crew SET enabled=0,revision=revision+1 WHERE enabled<>0")
                if "allowance_readers" in tables: b.execute("UPDATE allowance_readers SET reader=NULL,revision=revision+1 WHERE reader IS NOT NULL")
                if "planned" in tables: b.execute("DELETE FROM planned")
                if "planned_log" in tables:
                    at = datetime.now(timezone.utc).timestamp()
                    b.execute("UPDATE planned_log SET until=? WHERE until>?",(at,at))
                if "readings" in tables: b.execute("DELETE FROM readings")
                if "service_latest" in tables: b.execute("DELETE FROM service_latest")
                if "change_latest" in tables: b.execute("UPDATE change_latest SET old=1")
                if "advisors" in tables: b.execute("UPDATE advisors SET enabled=0,agreed=NULL,signed=NULL,restored=?,revision=revision+1",(datetime.now(timezone.utc).timestamp(),))
                if "advisor_questions" in tables: b.execute("UPDATE advisor_questions SET state='unclear',claim=NULL,why='In a restored copy nobody knows whether it was asked' WHERE state IN ('waiting','asking')")
                if "delivery_switch" in tables: b.execute("UPDATE delivery_switch SET enabled=0,since=NULL,seen=NULL,trouble=NULL,revision=revision+1")
                if "owners" in tables: b.execute("UPDATE owners SET agreed=NULL,agreed_to=NULL"+(",career=NULL,career_to=NULL" if "career" in {r[1] for r in b.execute("PRAGMA table_info(owners)")} else "")+",revision=revision+1")
                if "owner_runs" in tables: b.execute("UPDATE owner_runs SET state='unclear',claim=NULL,why='In a restored copy nobody knows whether it was asked' WHERE state='asking'")
                if "draft_rules" in tables: b.execute("UPDATE draft_rules SET agreed=NULL,agreed_to=NULL,revision=revision+1 WHERE agreed IS NOT NULL")
                if "draft_runs" in tables: b.execute("UPDATE draft_runs SET state='unclear',claim=NULL,why='In a restored copy nobody knows whether it was asked' WHERE state IN ('waiting','asking')")
                if "change_public" in tables: b.execute("UPDATE change_public SET public=0")
                if "task_missing" in tables: b.execute("DELETE FROM task_missing")
                if "updates" in tables: b.execute("UPDATE updates SET auto=0,revision=revision+1,asked=NULL,pull=NULL,heard=NULL,report=NULL")
                if "passkeys" in tables: b.execute("UPDATE passkeys SET removed=1")
                for gone in ("passkey_code","passkey_sessions"):
                    if gone in tables: b.execute(f"DELETE FROM {gone}")
                b.execute("INSERT INTO audit(at,actor,action,result) VALUES(?,'recovery','recover','{}')",
                          (datetime.now(timezone.utc).isoformat(),))
            if b.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                raise ValueError("Integrity check failed")
            counts={n:b.execute('SELECT count(*) FROM "'+n.replace('"','""')+'"').fetchone()[0] for n in tables}
        digest=file_sha256(tmp)
        os.chmod(tmp,0o600)
        os.link(tmp,dst)  # Atomic no-replace publication on a local filesystem.
    return {"path":str(dst),"sha256":digest,"counts":counts}

def quoted(name): return '"'+name.replace('"','""')+'"'
def named(c,part="main"): return {r[0] for r in c.execute(f"SELECT name FROM {part}.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\'")}
def columns(c,table,part="main"):
    """Each column, and whether a row has to bring a value for it."""
    return {name:bool(key or needed and default is None) for _,name,_,needed,default,key in c.execute(f"PRAGMA {part}.table_info({quoted(table)})")}
def rows(c,table,names=("*",),part="main"): return c.execute(f"SELECT {','.join(names)} FROM {part}.{quoted(table)} ORDER BY rowid")
def mark(row): return hashlib.sha256(repr(row).encode()).digest()      # stands for a row, so that counting holds no text
def same(one,two): return all(repr(a)==repr(b) for a,b in zip_longest(one,two))      # 1 and 1.0 are two things
def one(live,copy,app,dst):
    """Write a new file: the live database, with one app's tables as they are in the copy and one more line in the history.

    Everything else, sign-ins included, stays as it is in the live one, so nothing has to be reset. It raises before the file
    exists if any other row differs. What it gives back, and what it says when it refuses, holds names of tables and counts only.
    """
    live,copy,dst = Path(live),Path(copy),Path(dst)
    if app not in APPS: raise ValueError("There is no such app")
    if not live.is_file() or not copy.is_file() or dst.exists(): raise ValueError("Both sources must exist and destination must be new")
    with tempfile.TemporaryDirectory(dir=dst.parent,ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)/"one.db"
        with closing(sqlite3.connect(live.resolve().as_uri()+"?mode=ro",uri=True)) as a, closing(sqlite3.connect(tmp.resolve().as_uri(),uri=True)) as b:
            a.backup(b); b.execute("ATTACH ? AS old",(copy.resolve().as_uri()+"?mode=ro",))
            plain(b,"old")
            here,there = named(b),named(b,"old")
            if not REQUIRED<=here&there: raise ValueError("Missing Atlas tables")
            prefix = min(APPS[app]).split("_")[0]+"_"
            if odd := there-here-set(RESET)-set(KEEP)|{t for t in here|there if t.startswith(prefix)}-APPS[app]:
                raise ValueError("This version of Atlas does not know: "+", ".join(sorted(odd)))
            if not there&APPS[app]: raise ValueError("This copy is older than the app in Atlas and holds nothing of it")
            start = ". If Atlas was not started since its last update, start it once, stop it and try again"
            if late := there&APPS[app]-here: raise ValueError("The database lacks: "+", ".join(sorted(late))+start)
            mine,shared = sorted(APPS[app]&here),{}
            for t in mine:
                if t not in there: continue                 # made after the copy, so it was empty then
                new,old = columns(b,t),columns(b,t,"old")
                if odd := [n for n in old if n not in new]: raise ValueError("This version of Atlas does not know: "+", ".join(t+"."+n for n in odd)+start)
                if odd := [n for n,needed in new.items() if needed and n not in old]: raise ValueError("The copy lacks what has no default: "+", ".join(t+"."+n for n in odd))
                shared[t] = [quoted(n) for n in old]
            with b:
                for t in mine:
                    b.execute(f"DELETE FROM main.{quoted(t)}")
                    # In the same order, because the finance records are read by it. IDs that Atlas gave since are not given again.
                    if t in shared: b.execute(f"INSERT INTO main.{quoted(t)}({','.join(shared[t])}) SELECT {','.join(shared[t])} FROM old.{quoted(t)} ORDER BY rowid")
                b.execute("INSERT INTO audit(at,actor,action,result) VALUES(?,'recovery',?,?)",(datetime.now(timezone.utc).isoformat(),"recover:"+app,json.dumps(dict(copy=copy.name))))
            # From here on a text is its bytes. One that cannot be read as text may be the damage, and an error would repeat it.
            a.text_factory = b.text_factory = lambda text:("text",text)
            wrong = [t for t in sorted(here-APPS[app]-{"audit"}) if not same(rows(a,t),rows(b,t))]
            wrong += [t for t,names in shared.items() if not same(rows(b,t,names,"old"),rows(b,t,names))]
            older = b.execute("SELECT * FROM main.audit ORDER BY rowid LIMIT (SELECT count(*)-1 FROM main.audit)")      # all but the line just added
            if not same(rows(a,"audit"),older): wrong.append("audit")
            if wrong: raise ValueError("The new file is not right, so it was not made: "+", ".join(wrong))
            told = {}
            for t in mine:
                was,now = Counter(map(mark,rows(a,t))),Counter(map(mark,rows(b,t)))
                told[t] = dict(go=(was-now).total(),come=(now-was).total(),stay=(was&now).total())
        os.chmod(tmp,0o600)
        os.link(tmp,dst)
    return told

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("new_destination")
    a=p.parse_args()
    print(check(a.source,a.new_destination))
