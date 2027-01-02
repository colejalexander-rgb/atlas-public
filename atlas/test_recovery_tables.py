"""ARCHITECTURE.md finding 7. Every table is classified in recovery.py, and the ones it resets really are reset.
ONE-01: one app comes back from a copy, and every other row stays. Every record here is made up."""
import json, os, re, shutil, sqlite3, tracemalloc, unittest
from contextlib import closing
from pathlib import Path
from api_case import ApiCase
import app, handoff, ledger, recovery, storage
import ledger_shape, test_gig, test_job_search, test_ledger_edit, test_income, test_resale      # for their made-up records

HERE = Path(__file__).parent
TRIAL = "intake"      # QUEUE-01, a trial that the app does not load, which test_intake.py checks. The day it is loaded, its tables belong in recovery.py
FAR = 4e9   # long after any clock these tests use
# One live row for each table that recovery resets. Each would still give a permission, a lease or a current reading.
LIVE = dict(
    identities="INSERT INTO identities VALUES('phone','x','read,task',0)",
    tasks="INSERT INTO tasks(id,title,status) VALUES('t','Sample','running')",
    attempts="INSERT INTO attempts(task,number,provider,outcome,evidence) VALUES('t',1,'script','running','x')",
    worker_leases=f"INSERT INTO worker_leases VALUES('l','t','w','job-followup',1,{FAR},'active',1,1)",
    device_state="UPDATE device_state SET state='running',observed=1",
    power_signals="INSERT INTO power_signals VALUES('plug','on',1)",
    power_ops=f"INSERT INTO power_ops(action,actor,status,started,deadline) VALUES('start','owner','active',1,{FAR})",
    receivers="INSERT INTO receivers(name,actor,at,ok,simulated) VALUES('r','w',1,1,1)",
    resolvers="INSERT INTO resolvers(name,actor,at,simulated,answering,api_ok,blocking) VALUES('r','w',1,1,1,1,'enabled')",
    dns_control=f"UPDATE dns_control SET paused_until={FAR}",
    approvals=f"INSERT INTO approvals VALUES('a','phone','restart','desktop',1,'approved',1,{FAR})",
    providers="UPDATE providers SET enabled=1 WHERE name='claude'",
    local_model="UPDATE local_model SET enabled=1,state='ready',model='m',heard=4e9",
    crew="INSERT INTO crew VALUES('a',1,'A','x','staff','claude',NULL,10,1,NULL,NULL)",
    allowance_readers="UPDATE allowance_readers SET reader='phone' WHERE provider='claude'",
    planned=f"INSERT INTO planned VALUES('box',{FAR})",
    planned_log=f"INSERT INTO planned_log VALUES('box',1,{FAR},'owner')",
    readings="INSERT INTO readings VALUES('box','w','r',1,'{}')",
    service_latest=f"INSERT INTO service_latest VALUES('web','w','r','{{}}',{FAR},'running',1,0,NULL)",
    change_latest=f"INSERT INTO change_latest VALUES('a/b','w','r','x',{FAR},NULL,{FAR},'{{}}',0)",
    delivery_switch="UPDATE delivery_switch SET enabled=1,since=1,seen=1,trouble='key'",
    change_public="INSERT INTO change_public VALUES('a/b',1,1)",
    advisors="UPDATE advisors SET enabled=1,agreed=1,signed=1 WHERE name='astra'",
    advisor_questions="INSERT INTO advisor_questions(advisor,asker,cause,files,about,text,asked,state) VALUES('astra','owner','owner:x','[]','a','x',1,'waiting')",
    owners="INSERT INTO owners VALUES('a',1,'job-search',6,'UTC',NULL,1,'x','2026-12-28',1,'x')",
    owner_runs=f"INSERT INTO owner_runs(agent,kind,day,began,expires,state,worker,claim,provider,new,stand,mark,about,text) VALUES('a','day','2026-12-28',1,{FAR},'asking','w','c','claude','[]','','m','a','t')",
    draft_rules="UPDATE draft_rules SET agreed=1,agreed_to='x'",
    draft_runs="INSERT INTO draft_runs(revision,job,state,at,day,week,provider,model,resume,facts,mark,about,text,asked) VALUES(1,'j','waiting',1,'2026-12-28','2026-12-28','claude','sonnet','r','1.0','m','a','t','{}')",
    task_missing="INSERT INTO task_missing VALUES('t','w','x',1)",
    updates=f"UPDATE updates SET auto=1,asked={FAR},pull='{{}}'",
    passkeys="INSERT INTO passkeys VALUES('p','Phone','k',0,1,NULL,0)",
    passkey_code=f"INSERT INTO passkey_code VALUES(1,'x',{FAR},0)",
    passkey_sessions=f"INSERT INTO passkey_sessions VALUES('x','p',{FAR})")
NAMES = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"

# Kept tables that belong to none of the apps. A new table goes in recovery.APPS, or here when it is not an app's.
NO_APP = set("""app_notes app_note_history deliveries job reminders events request_log audit project_memory project_history project_index task_details task_needs task_inputs task_reviews task_returns task_checks opinions
    agent_versions version_models owner_notes owner_told tickets results controls pool mode schedules schedule_runs presence presence_sensors lease_notes checkpoints releases heavy_jobs cost_readings fuel
    pause_log api_rates usage_log alerts notices metric_hours metric_slots metric_units metric_unit_flows metric_units_now radio_events dns_rules dns_days schema_parts features feature_events services change_projects
    service_days service_slots service_changes chats chat_messages inbox whats_new""".split())

class Tables(ApiCase):
    def setUp(self):
        super().setUp()
        with storage.db() as c: handoff.ready(c,1)   # the inbox is made only when a note is first staged
    def dump(self,path):
        c = sqlite3.connect(path)
        try: return {t:c.execute(f'SELECT * FROM "{t}" ORDER BY rowid').fetchall() for t, in c.execute(NAMES).fetchall()}
        finally: c.close()

class Classified(Tables):
    def test_every_table_is_reset_or_kept_for_a_stated_reason(self):
        tables = set(self.dump(self.path))
        # A table made on demand, like the inbox, is found in the source.
        for p in HERE.glob("*.py"):
            if p.name.startswith("test_") or p.name==TRIAL+".py": continue
            tables |= set(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+) ?\(",p.read_text(encoding="utf-8")))
        both = {**recovery.RESET,**recovery.KEEP}
        self.assertEqual(set(),tables-set(both),"Say in atlas/recovery.py whether a restored copy resets or keeps this table")
        self.assertEqual(set(),set(both)-tables,"Classified in atlas/recovery.py, but no such table exists")
        self.assertEqual(set(),set(recovery.RESET)&set(recovery.KEEP))
        self.assertEqual([],[t for t,why in both.items() if len(why.split())<3 or "\n" in why],"Give a one-line reason")

    def test_a_live_row_does_not_survive_in_any_reset_table(self):
        self.assertEqual(set(LIVE),set(recovery.RESET),"Give each reset table a live row here")
        for sql in LIVE.values(): self.sql(sql)
        self.sql("INSERT INTO dns_days VALUES('r',20000,1,2,1,200,30,7)")   # NET-4: kept, so there must be one to lose
        recovery.check(self.path,self.path+".copy")
        before,after = self.dump(self.path),self.dump(self.path+".copy")
        for t in recovery.RESET: self.assertNotEqual(before[t],after[t],t)
        for t in set(recovery.KEEP)-{"audit"}: self.assertEqual(before[t],after[t],t)
        self.assertEqual(before["audit"],after["audit"][:-1])

    def test_a_provider_is_off_in_a_restored_copy(self):
        self.ok("owner","providers/claude/switch",revision=1,enabled=True)
        self.sql("UPDATE providers SET paused='quota',detail='Used up' WHERE name='claude'")
        recovery.check(self.path,self.path+".copy")
        self.path += ".copy"
        self.assertEqual(self.sql("SELECT name,revision,enabled,paused FROM providers ORDER BY name"),[("claude",3,0,"quota"),("codex",1,0,None)])

    def test_a_copy_is_restored_only_when_it_holds_tables_and_indexes_alone(self):
        """HARD-3. Atlas, fully set up, makes no trigger and no view, and a copy with one is not restored."""
        with closing(sqlite3.connect(self.path)) as c:
            self.assertEqual({"table","index"},{kind for kind, in c.execute("SELECT type FROM sqlite_master")})
            recovery.plain(c)
        for number,(add,gone) in enumerate((("CREATE TRIGGER made_up AFTER INSERT ON audit BEGIN SELECT 1; END","DROP TRIGGER made_up"),
                ("CREATE VIEW made_up AS SELECT 1","DROP VIEW made_up"))):
            with self.subTest(add):
                copy,new = f"{self.path}.{number}",f"{self.path}.{number}.new"
                with closing(sqlite3.connect(self.path)) as a, closing(sqlite3.connect(copy)) as b: a.backup(b); b.execute(add); b.commit()
                with self.assertRaisesRegex(ValueError,"trigger or a view"): recovery.check(copy,new)
                with self.assertRaisesRegex(ValueError,"trigger or a view"): recovery.one(self.path,copy,"burble",new)
                self.assertFalse(Path(new).exists())

class OneApp(Tables):
    def test_every_kept_table_of_an_app_is_in_that_app(self):
        """ONE-2."""
        self.assertEqual({"finance","job-search","gigcheck","burble","resale","income","food","shopping"},set(recovery.APPS))
        self.assertEqual(set(recovery.KEEP)-NO_APP,set().union(*recovery.APPS.values()),"Say in recovery.APPS which app this table belongs to, or in NO_APP that it is no app's")
        self.assertEqual(sum(map(len,recovery.APPS.values())),len(set().union(*recovery.APPS.values())),"One table, one app"); self.assertEqual(set(),NO_APP-set(recovery.KEEP))
        for name,mine in recovery.APPS.items():      # one() knows a table of a later version by its first word
            first = {t.split("_")[0]+"_" for t in mine}; self.assertEqual(1,len(first),name)
            self.assertEqual(mine,{t for t in {*recovery.RESET,*recovery.KEEP} if t.startswith(first.copy().pop())},name)

    def fill(self,path,mark,than):
        """A row with this mark in every table of the apps that is still the same as in the other file."""
        now = self.dump(path)
        with closing(sqlite3.connect(path)) as c, c:
            for t in sorted(set().union(*recovery.APPS.values())):
                if now[t]!=than.get(t,[]): continue
                info = c.execute(f"PRAGMA table_info({t})").fetchall()
                c.execute(f"INSERT OR IGNORE INTO {t} VALUES({','.join('?'*len(info))})",[mark if kind in ("INTEGER","REAL") else f"made up {mark}" for _,_,kind,*_ in info])
    def work(self):
        """Every app with records, a copy, and then something new in each app and beside them."""
        self.ok("owner","ledger/import",records=ledger_shape.write(test_ledger_edit.records()))
        jobs = test_job_search.FULL
        self.ok("owner","job-search/import",import_id="a",as_of=test_job_search.T3,parts=1,counts={k:len(v) for k,v in jobs.items()})
        self.ok("owner","job-search/import/part",import_id="a",part=1,records=json.dumps(jobs)); self.ok("owner","job-search/import/finish",import_id="a")
        self.ok("owner","gig/shifts",**test_gig.ONE)
        self.ok("owner","burble/import",settings=json.dumps(dict(homeLat=12.3,homeLon=-34.5)),places=json.dumps([dict(name="Example North",dzId=900001)]))
        item = dict(day="2026-12-28",**{**test_resale.USUAL,**test_resale.GOOD})
        self.ok("owner","resale/usual",revision=1,**test_resale.USUAL); self.ok("owner","resale/items",id="made-up",**item)
        self.ok("owner","income",id="made-up",**test_income.GUESS); self.ok("owner","income/made-up/stage?today=2026-12-28",revision=1,stage="paper")
        self.ok("owner","income/made-up/records?today=2026-12-28",**dict(test_income.HIT,id="made-up",day="2026-12-28"))
        self.ok("owner","auctions/rules",revision=1,states=["ZZ"])
        self.ok("owner","food/trips",today="2026-12-28",id="t",day="2026-12-28",store="Sample Market",rows=[dict(label="MLK",cents=300,food="milk")]); self.ok("owner","food/recipes",today="2026-12-28",id="r",new=True,name="Made-up pot",minutes=5,servings=1,needs="milk")
        shop = dict(today="2026-12-28",new=True,kind="local")
        self.ok("owner","shops/shop",id="s",name="Sample Market",**shop); self.ok("owner","shops/items",today="2026-12-28",id="i",name="Made-up tape",shop="s")
        self.ok("owner","shops/place",today="2026-12-28",id="milk",food=True,shop="s"); self.ok("owner","shops/prices",today="2026-12-28",id="p",day="2026-12-28",store="Sample Market",rows=[dict(name="Made-up tape",cents=100)])
        self.copy,self.live = self.path+".copy",self.path+".live"; shutil.copy(self.path,self.copy)
        edit = self.get("owner","ledger/screen")["edit"]["version"]
        self.ok("owner","ledger/edit/change",version=edit,change=json.dumps(dict(op="row",id="t1",category="dining")))
        id = f"{3:012x}"; version = self.get("owner","job-search/postings/"+id)["change"]["version"]
        self.ok("owner","job-search/decide",posting=id,version=version,change=json.dumps(dict(status="applied",day="2026-12-28")))
        self.ok("owner","gig/shifts",**{**test_gig.ONE,"id":"later"}); self.ok("owner","gig/shifts/made-up/removed",removed=True)
        self.ok("owner","gig/settings",revision=1,**{**test_gig.COSTS,"goal_cents":60000})
        self.ok("owner","burble/import",settings=json.dumps(dict(homeLat=1,homeLon=2)),places="[]",replace=True)
        self.ok("owner","resale/usual",revision=2,**dict(test_resale.USUAL,travel="")); self.ok("owner","resale/items",id="later",**item)
        self.ok("owner","income",id="later",**test_income.GUESS); self.ok("owner","income/made-up/records?today=2026-12-28",**dict(test_income.HIT,id="later",day="2026-12-28"))
        self.ok("owner","auctions/rules",revision=2,states=[])
        self.ok("owner","food/have",today="2026-12-28",food="rice",have=True); self.ok("owner","food/recipes/remove",today="2026-12-28",id="r")
        self.ok("owner","shops/shop",id="later",name="Made-up Depot",**shop); self.ok("owner","shops/items/remove",today="2026-12-28",id="i")
        self.scoped("phone","read"); self.ok("owner","tasks",id="new",title="Made since the copy")
        shutil.copy(self.path,self.live)
    def ids(self):
        with closing(sqlite3.connect(self.path)) as c: return dict(c.execute("SELECT name,seq FROM sqlite_sequence"))
    def held(self,path):
        with closing(sqlite3.connect(path)) as c: return ledger_shape.write(ledger.held(c))

    def test_one_app_comes_back_and_nothing_else_moves(self):
        """ONE-1, ONE-5 and ONE-6, for each app."""
        self.work(); self.change(self.live,*(sql.replace("INSERT INTO","INSERT OR IGNORE INTO") for sql in LIVE.values()),"UPDATE ledger_about SET synced='later'")
        self.fill(self.live,1000,self.dump(self.copy)); self.fill(self.copy,1,self.dump(self.live))
        old,live = self.dump(self.copy),self.dump(self.live)
        for t in set().union(*recovery.APPS.values()): self.assertNotEqual(old[t],live[t],"Nothing would show that this table came back: "+t)
        for name,mine in recovery.APPS.items():
            with self.subTest(name):
                there,back = f"{self.path}.{name}",f"{self.path}.{name}.back"
                told = recovery.one(self.live,self.copy,name,there); new = self.dump(there)
                self.assertEqual(set(live),set(new))
                for t in live:
                    if t=="audit": self.assertEqual(live[t],new[t][:-1]); self.assertEqual(("recovery","recover:"+name,json.dumps(dict(copy=Path(self.copy).name))),new[t][-1][2:])
                    else: self.assertEqual((old if t in mine else live)[t],new[t],t)
                self.assertEqual(mine,set(told))
                for t,n in told.items(): self.assertEqual((len(live[t]),len(new[t])),(n["go"]+n["stay"],n["come"]+n["stay"]),t); self.assertEqual(live[t]!=old[t],bool(n["go"] or n["come"]),t)
                recovery.one(there,self.live,name,back); again = self.dump(back)
                for t in live: self.assertEqual(live[t],again[t][:len(live[t])] if t=="audit" else again[t],t)
                self.assertEqual(2,len(again["audit"])-len(live["audit"]))
    def test_atlas_goes_on_with_what_came_back(self):
        self.work(); ids = self.ids(); last = self.path
        for name in recovery.APPS: recovery.one(last,self.copy,name,f"{self.path}.{name}"); last = f"{self.path}.{name}"
        self.path = last; os.environ["ATLAS_DB"] = last
        self.assertNotEqual(self.held(self.live),self.held(self.copy)); self.assertEqual(self.held(self.copy),self.held(last),"The order of the finance records counts")
        self.assertEqual({**ids,"audit":ids["audit"]+len(recovery.APPS)},self.ids(),"An ID that was given since is not given again")
        self.assertIn("new",[t["id"] for t in self.get("phone","overview")["tasks"]],"A sign-in made since still works")
        self.assertEqual(test_ledger_edit.records()[test_ledger_edit.DATA]["transactions"],json.loads(self.get("owner","ledger/records")["records"])[test_ledger_edit.DATA]["transactions"])
        self.assertEqual("made-up",self.get("owner","gig?today=2026-12-28")["shifts"][-1]["id"])
        self.ok("owner","gig/shifts",**{**test_gig.ONE,"id":"after"}); self.assertEqual([(ids["gig_shifts"]+1,)],self.sql("SELECT seq FROM gig_shifts WHERE id='after'"))
        self.assertEqual("recover:gigcheck",next(r["action"] for r in self.get("owner","audit?actor=recovery") if "gig" in r["action"]))

    def test_a_large_app_and_history_are_not_held_in_memory(self):
        self.work()
        for path in (self.live,self.copy):
            self.change(path,"WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<200) INSERT INTO job_texts SELECT 'd'||i,hex(zeroblob(50000)) FROM n",
                "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<200) INSERT INTO audit(at,actor,action,result) SELECT 'x','owner','a',hex(zeroblob(50000)) FROM n")
        tracemalloc.start(); self.addCleanup(tracemalloc.stop)
        told = recovery.one(self.live,self.copy,"job-search",self.path+".big"); peak = tracemalloc.get_traced_memory()[1]
        self.assertEqual(201,told["job_texts"]["stay"]); self.assertLess(peak,10<<20,"40 MB of rows were compared")
    def refuse(self,words,name="finance"):
        with self.assertRaisesRegex(ValueError,words) as seen: recovery.one(self.live,self.copy,name,self.path+".no")
        self.assertFalse(Path(self.path+".no").exists()); self.assertNotIn("made up",str(seen.exception).lower())
    def change(self,path,*lines):
        with closing(sqlite3.connect(path)) as c, c:
            for sql in lines: c.execute(sql)
    def test_an_older_copy_gets_defaults(self):
        """ONE-4."""
        self.work(); self.change(self.copy,"ALTER TABLE ledger_about DROP COLUMN synced","DROP TABLE ledger_changes","DROP TABLE burble_places","DROP TABLE services")
        self.change(self.live,"UPDATE ledger_about SET synced='x'","ALTER TABLE gig_shifts ADD COLUMN tip INTEGER NOT NULL DEFAULT 7")
        for name in ("finance","burble","gigcheck"): recovery.one(self.live,self.copy,name,self.path+name)
        new = self.dump(self.path+"finance")
        self.assertEqual(([None],[]),([r[-1] for r in new["ledger_about"]],new["ledger_changes"])); self.assertEqual(self.dump(self.live)["services"],new["services"])
        self.assertEqual({7},{r[-1] for r in self.dump(self.path+"gigcheck")["gig_shifts"]})
        self.path += "burble"; os.environ["ATLAS_DB"] = self.path
        self.assertEqual([],self.get("owner","burble")["places"],"The first start makes what is missing")
    def test_what_this_version_does_not_know_is_refused_by_name(self):
        """ONE-4."""
        self.work(); self.change(self.copy,"ALTER TABLE ledger_bills ADD COLUMN shade"); self.refuse("does not know: ledger_bills.shade"); recovery.one(self.live,self.copy,"burble",self.path+".yes")
        self.change(self.copy,"CREATE TABLE later(x)"); self.refuse("does not know: later"); self.refuse("does not know: later","burble")
        self.change(self.copy,"DROP TABLE later","ALTER TABLE ledger_bills DROP COLUMN shade")
        self.change(self.live,"CREATE TABLE ledger_later(x)"); self.refuse("does not know: ledger_later"); self.change(self.live,"DROP TABLE ledger_later")
        self.change(self.live,"DROP TABLE ledger_changes"); self.refuse("lacks: ledger_changes.*start it once")
    def test_a_copy_that_cannot_give_the_app_is_refused(self):
        self.work()
        self.change(self.live,"DROP TABLE gig_settings","CREATE TABLE gig_settings(id INTEGER PRIMARY KEY, revision INTEGER, must TEXT NOT NULL)")
        self.change(self.copy,"DROP TABLE gig_settings","CREATE TABLE gig_settings(id INTEGER PRIMARY KEY, revision INTEGER)"); self.refuse("no default: gig_settings.must","gigcheck")
        self.change(self.copy,"DROP INDEX ledger_transactions_once","UPDATE ledger_transactions SET id='made up'")
        with self.assertRaises(sqlite3.IntegrityError) as seen: recovery.one(self.live,self.copy,"finance",self.path+".no")
        self.assertNotIn("made up",str(seen.exception)); self.assertFalse(Path(self.path+".no").exists())
        self.change(self.copy,*("DROP TABLE "+t for t in recovery.APPS["finance"])); self.refuse("holds nothing of it")
        self.change(self.copy,"DROP TABLE audit"); self.refuse("Missing Atlas tables")
        with self.assertRaises(ValueError): recovery.one(self.live,self.copy,"job",self.path+".no")
        with self.assertRaises(ValueError): recovery.one(self.live,self.copy,"burble",self.live)
    def test_a_text_that_cannot_be_read_is_brought_back_or_left_and_never_repeated(self):
        """ONE-1 and ONE-5. SQLite calls such a database whole, and Python's own error would repeat the text."""
        self.work(); self.change(self.live,"UPDATE gig_shifts SET platform=CAST(x'6d61646520757020ff' AS TEXT)")
        told = recovery.one(self.live,self.copy,"gigcheck",self.path+".yes"); self.assertEqual(dict(go=2,come=1,stay=0),told["gig_shifts"]); self.assertEqual(self.dump(self.copy)["gig_shifts"],self.dump(self.path+".yes")["gig_shifts"])
        recovery.one(self.live,self.copy,"burble",self.path+".other")
        with closing(sqlite3.connect(self.path+".other")) as c: self.assertEqual({b"made up \xff"},{x for x, in c.execute("SELECT CAST(platform AS BLOB) FROM gig_shifts")})
        self.change(self.live,"CREATE TRIGGER odd AFTER DELETE ON burble_places BEGIN UPDATE gig_shifts SET platform=platform||'x'; END"); self.refuse("not right.*: gig_shifts$","burble")
    def test_a_new_file_with_any_other_difference_is_not_made(self):
        """ONE-1 and ONE-3. A trigger stands in for whatever could go wrong."""
        self.work(); start = "CREATE TRIGGER odd AFTER INSERT ON "
        for sql,words in (("burble_settings BEGIN UPDATE tasks SET title='x'; END","tasks"),("burble_settings BEGIN UPDATE tasks SET title=CAST(title AS BLOB); END","tasks"),("burble_settings BEGIN INSERT INTO reminders VALUES('one more'); END","reminders"),
                ("burble_settings BEGIN DELETE FROM identities; END","identities"),("burble_settings BEGIN UPDATE burble_settings SET data='x'; END","burble_settings"),("audit BEGIN UPDATE audit SET at='x' WHERE seq=1; END","audit")):
            self.change(self.live,start+sql); self.refuse(f"not right, so it was not made: {words}$","burble"); self.change(self.live,"DROP TRIGGER odd")
        # The number is the same and its kind is not.
        self.change(self.live,"DROP TABLE burble_places","CREATE TABLE burble_places(id INTEGER PRIMARY KEY, revision REAL, data TEXT)"); self.refuse("not made: burble_places$","burble")

if __name__=="__main__": unittest.main()
