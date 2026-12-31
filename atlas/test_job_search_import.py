"""JOB-04: the older Job Search app's records come over whole, once and unchanged. The copy is built here from made-up rows."""
import contextlib, hashlib, io, json, os, re, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import OWNER, ApiCase
import job_records, job_search_import as imp
from test_job_search import T1, T2, T3, decided, nearby, one, own, rated, refusal

OLD = dict(conflict="acme_risk",conflict_why="acme_reason",home="oh_status",home_why="oh_evidence")
REAL = "salary_min salary_max loc_weight rank sal_min sal_max hourly_min hourly_max score".split(); WHOLE = "active passed eligible senior career part_time rescore_due commute_min yoe kw_score ai_fit".split()
ROWS = dict(postings=[one(1),one(2,duplicate_of=f"{1:012x}",description=""),one(3,description=None,location="Exampleton, OH\u2028; caf\u00e9",extra='{"brief": true}')],
    decisions=[decided(1,resume_variant="plants",next_action="Call back ",next_action_at="2027-01-04"),decided(3,status="passed",applied_at=None,notes="Not interested: Pay too low")],
    passes=[refusal(1,job_id=f"{3:012x}",reasons='["pay"]',note="too little"),refusal(4,active=0,job_id=f"{2:012x}")],
    ratings=[rated(1,home="listed",home_why="Eligible states: OH, TX",conflict="yellow",conflict_why="grows roses",bucket="remote",ai_why='["near"]',ai_scored_at=T1),rated(3,passed=0,bucket="remote_oh_excluded")],locals=[nearby(1,conflict="none")])

class Importing(ApiCase):
    def setUp(self):
        super().setUp()
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.addCleanup(self.shut); self.open = None
        self.copy = Path(d.name)/"copy.db"; self.get("owner","job-search")
    def write(self,rows=ROWS,then=(),contact="A Person, 555-0100",end=T3):
        self.shut(); self.copy.unlink(missing_ok=True); c = sqlite3.connect(self.copy)
        with c:
            for kind,table in imp.TABLES.items():
                names = [imp.IDS.get(kind,"id") if n=="id" else OLD.get(n,n) for n in job_records.KINDS[kind].model_fields]
                more = list(imp.FIELDS_OUT.get(kind,()))
                c.execute(f"CREATE TABLE {table}({','.join(n+(' INTEGER PRIMARY KEY AUTOINCREMENT' if (kind,n)==('passes','id') else ' REAL' if n in REAL else ' INTEGER' if n in WHOLE else ' TEXT') for n in names+more)})")
                for r in rows.get(kind,()): c.execute(f"INSERT INTO {table} VALUES({','.join('?'*len(names+more))})",[*r.values(),*(contact for _ in more)])
            c.execute("CREATE TABLE board_suggestions(company TEXT, status TEXT)"); c.executemany("INSERT INTO board_suggestions VALUES(?,?)",[("a","added"),("b","none"),("c","dismissed")])
            c.execute("CREATE TABLE runs(id INTEGER,started TEXT,finished TEXT)"); c.execute("INSERT INTO runs VALUES(1,?,?)",(T1,end)); c.execute("PRAGMA user_version=3")
            for sql in then: c.execute(sql)
        c.close(); return self.copy
    def read(self): self.shut(); self.open = imp.Copy(self.copy); return self.open
    def shut(self):
        if self.open: self.open.close()   # Windows keeps an open file from being replaced
    def bring(self,http=None,**more): return imp.bring(self.read(),http or self.http,OWNER,**more)
    def held(self): return list(self.get("owner","job-search")["counts"].values())
    def stopped(self,words):
        with self.assertRaisesRegex(imp.Problem,words): self.read()

    def test_whole_once_and_unchanged(self):
        """STORE-2, STORE-3 and STORE-5."""
        before = hashlib.sha256(self.write().read_bytes()).hexdigest()
        self.assertEqual(dict(added=10,changed=0,already=0,only_here=0),self.bring())
        for kind in ("decisions","passes","locals"): self.assertEqual(ROWS[kind],self.get("owner","job-search/records/"+kind)["rows"])
        self.assertEqual([ROWS["ratings"][0],dict(ROWS["ratings"][1],bucket="remote_home_excluded")],self.get("owner","job-search/records/ratings")["rows"])
        for given in ROWS["postings"]:
            want = dict(given); want["text"] = want.pop("description"); self.assertEqual(want,self.get("owner","job-search/postings/"+given["id"])["posting"])
        self.assertEqual(dict(added=0,changed=0,already=10,only_here=0),self.bring())
        self.assertEqual((before,["copy.db"]),(hashlib.sha256(self.copy.read_bytes()).hexdigest(),os.listdir(self.copy.parent)))
    def test_what_is_taken(self):
        """STORE-2 and STORE-6. Kept and active, or decided. Each posting left out is counted once, with the first reason."""
        no,yes = dict(passed=0),dict(passed=1)
        posts = [one(1),one(2),one(3),one(4,active=0),one(5,duplicate_of=f"{1:012x}"),one(6,active=0),one(7),one(8,duplicate_of=f"{9:012x}",active=0),one(9,active=0),one(10,active=0,duplicate_of=f"{1:012x}"),one(11)]
        self.write(dict(postings=posts,ratings=[rated(1),rated(2,**no),rated(3,**no),rated(4),rated(5),rated(6,**no),rated(7,**no),rated(8),rated(10)],locals=[nearby(3),nearby(2,**no),nearby(7,**no)],decisions=[decided(6,status="passed"),decided(8)],passes=[refusal(1,job_id=f"{7:012x}"),refusal(2)]))
        copy = self.read(); self.assertEqual([2,2,1,1],[copy.left[k] for k in ("posting screened out or never rated","posting no longer active","posting repeats another posting","rating of a posting taken, that the second list did not accept")])
        self.bring(); self.assertEqual([1,3,6,7,8,9],sorted(int(r["id"],16) for r in self.get("owner","job-search/records/postings")["rows"]))
        self.assertEqual([[1,3,6,7,8],[3]],[[int(r["id"],16) for r in self.get("owner","job-search/records/"+k)["rows"]] for k in ("ratings","locals")])
        self.write(dict(postings=[one(1)],ratings=[rated(1)])); self.assertEqual(5,self.bring()["only_here"])
    def test_a_later_copy(self):
        self.write(); self.bring()
        self.write({**ROWS,"decisions":[dict(ROWS["decisions"][0],status="offer",updated_at=T3)]})
        with self.assertRaisesRegex(imp.Problem,"1 decisions"): self.bring()
        self.assertEqual(dict(added=0,changed=1,already=8,only_here=0),self.bring(update=True)); self.assertEqual([3,2,2,2,1],self.held())
        self.write(end=T2)
        with self.assertRaisesRegex(imp.Problem,"copy is older"): self.bring(update=True)
    def change(self,n,**change):
        at = f"{n:012x}"; self.ok("owner","job-search/decide",posting=at,version=self.get("owner","job-search/postings/"+at)["change"]["version"],change=json.dumps(change))
    def test_what_the_owner_changed_in_atlas_is_kept_and_named(self):
        """JOB-06 DECIDE-4. The comparison after the import still finds what is truly wrong."""
        self.write(); self.bring(); self.change(1,status="offer"); self.change(3,take_back=1); names = [f"decisions, ID {1:012x}","passes, ID 1"]
        self.assertEqual(dict(added=0,changed=0,already=8,only_here=0,kept=2,both=0,names=names),self.bring())
        self.write({**ROWS,"decisions":[dict(ROWS["decisions"][0],status="rejected",updated_at=T3),dict(ROWS["decisions"][1],notes="More")]})
        self.assertEqual(dict(added=0,changed=0,already=7,only_here=0,kept=3,both=2,names=[names[0],f"decisions, ID {3:012x}",names[1]]),self.bring(update=True)); self.assertEqual(["offer","passed"],[d["status"] for d in self.get("owner","job-search/records/decisions")["rows"]])
        self.sql("UPDATE job_ratings SET rank=1 WHERE passed=0"); self.assertEqual([f"ratings, ID {3:012x} differs"],imp.differences(self.read(),lambda path:self.get("owner","job-search/"+path)))
    def test_the_morning_update(self):
        """JOB-06 DECIDE-4. The same command line two days in a row, after decisions were changed in Atlas."""
        old = ROWS["postings"]; posts = [*old,one(5),one(6),one(7,duplicate_of=f"{5:012x}")]; first = dict(ROWS,postings=posts,decisions=[*ROWS["decisions"],decided(6)],ratings=[*ROWS["ratings"],rated(5)])
        self.write(first); self.bring(); at = lambda n:self.get("owner",f"job-search/postings/{n:012x}")
        self.change(1,status="interview",note="Went well",day="2026-12-28",next_action="Write back",next_action_at="2027-01-09"); self.change(3,take_back=1); self.change(5,status="shortlisted"); mine = [at(n)["decision"] for n in (1,3,5)]
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return self.http
            def __exit__(me,*a): pass
        def update():
            out = io.StringIO()
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out),patch.object(imp.httpx,"Client",Client),patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":OWNER}): self.assertEqual(0,imp.main([str(self.copy),"--url","http://localhost","--update"]),out.getvalue())
            return out.getvalue()
        def stands(title,rank): # the owner's own stay, and the rest is the older app's
            self.assertEqual(mine,[at(n)["decision"] for n in (1,3,5)]); self.assertEqual([0],[p["active"] for p in at(3)["passes"]]); self.assertEqual([],at(1)["passes"]); self.assertIsNone(at(7)["decision"]); self.assertEqual((title,rank),(at(1)["posting"]["title"],at(1)["rating"]["rank"]))
        rows = dict(first,postings=[dict(posts[0],title="Seed Packer II"),*posts[1:],one(8)],ratings=[dict(ROWS["ratings"][0],rank=70),ROWS["ratings"][1],rated(5),rated(8)],passes=[*ROWS["passes"],refusal(9,job_id=f"{1:012x}",reasons='["pay"]')],
            decisions=[dict(ROWS["decisions"][0],status="rejected",notes="Other words",next_action_at="2027-02-02"),dict(ROWS["decisions"][1],notes="More"),decided(6,status="closed"),decided(7),decided(8)])
        self.write(rows,end="2026-12-29T10:00:00+00:00"); said = update(); stands("Seed Packer II",70); self.assertEqual(("closed","applied"),(at(6)["decision"]["status"],at(8)["decision"]["status"]))
        self.assertIn("4 added, 3 changed, ",said); self.assertIn("5 decisions and answers kept as you left them in Atlas",said); self.assertIn("4 of those changed in the older app too",said)
        for name in (f"decisions, ID {1:012x}",f"decisions, ID {3:012x}",f"decisions, ID {7:012x}","passes, ID 1","passes, ID 9"): self.assertIn("  "+name+"\n",said)
        self.write(dict(rows,postings=[dict(posts[0],title="Seed Packer III"),*posts[1:],one(8),one(9)],ratings=[dict(ROWS["ratings"][0],rank=75),ROWS["ratings"][1],rated(5),rated(8),rated(9)],decisions=[*rows["decisions"][:2],decided(6,status="offer"),*rows["decisions"][3:]]),end="2026-12-30T10:00:00+00:00")
        said = update(); stands("Seed Packer III",75); self.assertEqual("offer",at(6)["decision"]["status"]); self.assertIn("2 added, 3 changed, ",said); self.assertIn("5 decisions and answers kept",said)
        # Undone, what waited is taken, also what the older app decided about another copy.
        def undo(n): self.ok("owner","job-search/undo",posting=f"{n:012x}",version=at(n)["change"]["version"])
        self.assertEqual([f"{7:012x}"],[t["row"]["id"] for t in at(5)["change"]["theirs"]]); undo(5); self.assertEqual([],at(1)["passes"],"Another posting's wait goes on"); self.assertEqual(("applied",f"{7:012x}"),(at(7)["decision"]["status"],at(5)["change"]["on"])); undo(1); self.assertEqual(("rejected",[9]),(at(1)["decision"]["status"],[p["id"] for p in at(1)["passes"]]))
        undo(3); self.assertIn("0 added, 0 changed, ",said := update()); self.assertNotIn("kept",said)
    def test_what_is_left_out_is_said(self):
        """STORE-6."""
        self.write({**ROWS,"decisions":[decided(1,notes="Portal password: hunter2hunter2")]})
        copy = self.read(); self.assertEqual({imp.CONTACT:1,"resume suggested for a posting":2,"company board suggested":3,"of those boards, added or dismissed by the owner":2,"run in the history":1,"posting screened out or never rated":0,"posting no longer active":0,"posting repeats another posting":0,"rating of a posting taken, that the second list did not accept":0},copy.left)
        self.assertEqual([f"decisions, ID {1:012x}: notes"],copy.told)
        self.bring(); self.assertEqual(imp.REMOVED,self.get("owner","job-search/records/decisions")["rows"][0]["notes"])
        kept = json.dumps([self.sql("SELECT * FROM "+t) for t, in self.sql("SELECT name FROM sqlite_master WHERE type='table'")])
        for word in ("hunter2","555-0100"): self.assertNotIn(word,kept)
    def test_a_file_that_cannot_be_trusted(self):
        """STORE-3."""
        for end in ("-wal","-shm","-journal"):
            self.write(); beside = Path(str(self.copy)+end); beside.write_bytes(b""); self.stopped("beside the file"); beside.unlink()
        for data,words in ((b"","empty"),(b"not a database, and long enough to be looked at","not a Job Search file")): self.copy.write_bytes(data); self.stopped(words)
        self.write(); c = sqlite3.connect(self.copy); c.execute("PRAGMA journal_mode=WAL"); c.close(); self.stopped("newest changes")
        self.write({"postings":[one(n,description="x"*500) for n in range(1,200)]}); data = bytearray(self.copy.read_bytes()); data[20000:60000] = b"\7"*40000; self.copy.write_bytes(data); self.stopped("damaged")
    def test_a_refusal_never_repeats_the_text(self):
        """STORE-1."""
        for column,value,words in (("notes","CAST(x'68756e74657232ff' AS TEXT)","column notes"),("updated_at","'hunter2'","updated_at")):
            self.write(then=[f"UPDATE applications SET {column}={value}"])
            with self.assertRaises(imp.Problem) as stopped: self.read()
            self.assertIn(words,str(stopped.exception)); self.assertNotIn("hunter2",str(stopped.exception))
            said = io.StringIO()
            with contextlib.redirect_stderr(said),contextlib.redirect_stdout(said): self.assertEqual(1,imp.main([str(self.copy)]))
            self.assertNotIn("hunter2",said.getvalue())
        self.write()
        with patch.object(imp,"fingerprint",side_effect=["a","b"]): self.stopped("being changed")
        self.write(then=["PRAGMA user_version=4"]); self.stopped("version 4")
        self.write().rename(self.copy.parent/"jobs.db"); self.copy = self.copy.parent/"jobs.db"; self.read()   # as the app's own backup calls it
        (self.copy.parent/"app.json").write_text("{}"); self.stopped("running app's own file")
        self.copy = self.copy.parent/"none.db"; self.stopped("no file")
    def test_what_the_importer_does_not_know(self):
        for sql,words in (("CREATE TABLE plans(id)","does not know: plans"),("DROP TABLE feedback","lacks the table feedback"),("ALTER TABLE jobs ADD COLUMN wage","does not know: wage"),("ALTER TABLE jobs DROP COLUMN url","lack the column url"),
                ("ALTER TABLE applications DROP COLUMN contact","lack the column contact"),("ALTER TABLE scores ADD COLUMN tx_status","ratings have a column.*tx_status"),("ALTER TABLE scores DROP COLUMN acme_risk","no single pair"),
                ("UPDATE applications SET status='maybe'",rf"decisions, ID {1:012x}: status"),("UPDATE jobs SET title=x'00ff'","postings, ID .*title"),("DELETE FROM jobs WHERE id LIKE '%3'",r"decisions: the posting \w+3 is missing"),("DROP TABLE bridge","lacks the table bridge"),("UPDATE scores SET scored_at='soon'","ratings, ID .*scored_at")):
            with self.subTest(sql): self.write(then=[sql]); self.stopped(words)
        self.assertEqual([0]*5,self.held())
    def test_many_parts(self):
        """STORE-4. Every part stays under the limit, and a row over it is named before anything is sent."""
        rows = dict(postings=[one(n,description="caf\u00e9 "*40+str(n)) for n in range(1,61)],ratings=[rated(n) for n in range(1,61)])
        with patch.object(imp,"SIZE",3000):
            self.write(rows); copy = self.read(); self.assertGreater(copy.parts,5); self.assertLess(max(map(len,copy.sending())),3100)
            self.assertEqual(120,self.bring()["added"])
        with patch.object(job_records,"PART",900): self.write(dict(postings=[one(1),one(2,description="x"*900)],ratings=[rated(1),rated(2)])); self.stopped(rf"{2:012x}: this row is too large")
    def test_a_lost_answer(self):
        """STORE-6. Cut off at each step in turn, and the importer says what is known. Running it again always ends well."""
        self.write(); real = self.http
        class Cut:
            """Answers until the step named, where the request gets there or not and no answer comes back."""
            def __init__(me,at,arrives,how): me.at,me.arrives,me.how = at,arrives,how
            def go(me,method,path,**k):
                if not path.endswith(me.at): return getattr(real,method)(path,**k)
                if me.arrives: getattr(real,method)(path,**k)
                if isinstance(me.how,Exception): raise me.how
                return me.how
            def post(me,path,**k): return me.go("post",path,**k)
            def get(me,path,**k): return me.go("get",path.split("?")[0],**k)
        for how in (httpx.ReadTimeout("x"),httpx.DecodingError("x"),httpx.Response(502,text="<html>"),httpx.Response(200,text="{}")):
            for at,words in (("/import","Nothing was imported"),("/part","Nothing was imported"),("/finish","UNKNOWN WHETHER"),("/records/ratings","were stored, but not yet compared")):
                for arrives in (False,True):
                    for t in ("postings","decisions","passes","ratings","locals","texts"): self.sql("DELETE FROM job_"+t)
                    with self.subTest(at=at,arrives=arrives,how=how):
                        with self.assertRaisesRegex(imp.Problem,words): self.bring(Cut(at,arrives,how))
                        stored = at=="/records/ratings" or at=="/finish" and arrives
                        self.assertEqual([3,2,2,2,1] if stored else [0]*5,self.held())
                        self.assertEqual(10*(not stored),self.bring()["added"])
        busy = httpx.Response(503,json=dict(detail="Database busy. Retry shortly."))
        with self.assertRaisesRegex(imp.Problem,"^Atlas refused: Database busy"): self.bring(Cut("/finish",False,busy))
    def test_a_difference_is_found(self):
        self.write(); self.bring(); copy = self.read(); get = lambda path:self.get("owner","job-search/"+path)
        self.assertEqual([],imp.differences(copy,get))
        self.sql("UPDATE job_decisions SET notes=rtrim(notes,char(10)) WHERE status='applied'"); self.sql("DELETE FROM job_passes WHERE id=4"); self.sql("UPDATE job_postings SET text='x' WHERE id LIKE '%1'")
        self.assertEqual([f"postings, ID {1:012x} differs",f"decisions, ID {1:012x} differs","passes, ID 4 is missing"],imp.differences(copy,get))
    def test_nothing_the_owner_decided_is_missing(self):
        """STORE-9. The check before the older app goes. It reads only, whatever it finds."""
        tables = ("postings","decisions","passes","ratings","locals","texts","staged","import","changes","theirs")
        def everything():
            with contextlib.closing(sqlite3.connect(self.path)) as c: return [c.execute(f"SELECT * FROM job_{t} ORDER BY 1").fetchall() for t in tables]
        class Reads:
            """Atlas, for reading alone."""
            def __init__(me,**kw): pass
            def __enter__(me): return me
            def __exit__(me,*a): pass
            def get(me,*a,**k): return self.http.get(*a,**k)
        def say(*words,code=0,client=Reads):
            before = everything()
            with patch.object(imp.httpx,"Client",client),patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":OWNER}): said = self.command(self.copy,"--check",*(words or ("--url","http://localhost")),code=code)
            self.assertEqual(before,everything()); self.assertNotRegex(said,"Sample Gardens|Called|555-0100|too little"); return said
        self.write(); said = say(code=1); self.assertIn("NOT EVERYTHING IS IN ATLAS: 7.",said); self.assertIn(f"decisions, ID {1:012x} is missing",said); self.assertIn(f"postings, ID {3:012x} is missing",said)
        self.bring(); said = say(); self.assertIn("Compared: 2 decisions and 2 answers",said); self.assertIn("Everything you decided",said); self.assertIn("2 x contact details",said); self.assertNotRegex(said,"NOT|you changed|password")
        self.sql("UPDATE job_ratings SET rank=1"); said = say(); self.assertIn("2 postings or ratings differ",said); self.assertIn("Everything you decided",said)
        for sql,name in (("UPDATE job_decisions SET notes='x' WHERE status='applied'",f"decisions, ID {1:012x} differs"),("DELETE FROM job_passes WHERE id=4","passes, ID 4 is missing"),(f"DELETE FROM job_postings WHERE id='{3:012x}'",f"postings, ID {3:012x} is missing")):
            self.sql(sql); self.assertIn("  "+name,say(code=1))
        self.bring(update=True); say()
        self.change(1,status="offer"); said = say(); self.assertIn("1 of them you changed in Atlas",said); self.assertIn(f"  decisions, ID {1:012x}\n",said)
        self.write({**ROWS,"decisions":[dict(ROWS["decisions"][0],status="rejected"),ROWS["decisions"][1],decided(2,notes="Portal password: hunter2hunter2")]},contact="",end="2026-12-30T10:00:00+00:00")
        said = say(code=1); self.assertIn("NOT EVERYTHING IS IN ATLAS: 2.",said); self.assertEqual(1,said.count("looks like it holds a password")); self.assertNotRegex(said,"Write down|hunter2"); self.bring(update=True); say()
        # What the older app said after the last import is not hidden by the owner's own change in Atlas, nor by what waits beside it.
        last = [dict(ROWS["decisions"][0],status="rejected",notes="Other words"),ROWS["decisions"][1]]; at = "2026-12-30T11:00:00+00:00"
        self.write({**ROWS,"decisions":last},end=at); said = say(code=1); self.assertIn("NOT EVERYTHING IS IN ATLAS: 1.",said); self.assertIn(f"  decisions, ID {1:012x} has a later word",said); self.assertNotIn("you changed in Atlas",said)
        self.bring(update=True); self.assertIn("1 of them you changed",say()); last[0]["status"] = "closed"; self.write({**ROWS,"decisions":last},end=at); self.assertIn("has a later word",say(code=1)); self.bring(update=True); say()
        self.change(3,take_back=1); say(); self.write({**ROWS,"decisions":last,"passes":[dict(ROWS["passes"][0],note="More words"),ROWS["passes"][1]]},end=at); self.assertIn("  passes, ID 1 has a later word",say(code=1)); self.bring(update=True); say()
        self.write({**ROWS,"decisions":last,"passes":[dict(ROWS["passes"][0],note="More words"),ROWS["passes"][1]],"postings":[*ROWS["postings"],one(5)],"ratings":[*ROWS["ratings"],rated(5)]},end=at); said = say(); self.assertIn("2 postings or ratings differ or are not",said)
        self.write(); self.assertIn("already took a newer copy",say(code=1))
        class Gone(Reads):
            def get(me,*a,**k): raise httpx.ReadTimeout("x")
        self.assertIn("Nothing was compared, and nothing was changed",say(code=1,client=Gone))
        for words in (("--update","--url","http://localhost"),("--update",)): self.assertIn("without --update",say(*words,code=1))
        self.assertIn("goes with a copy and --url",self.command(self.copy,"--check",code=1)); self.assertIn("goes with a copy and --url",self.command("--settings","x.json","--check","--url","http://localhost",code=1))
    def test_the_command(self):
        self.write(); private = self.copy.parent/"mine.json"; private.write_text(json.dumps(own()))
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return self.http
            def __exit__(me,*a): pass
        def say(*words,code=0,token=OWNER):
            out = io.StringIO()
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out),patch.object(imp.httpx,"Client",Client),patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":token}): self.assertEqual(code,imp.main([str(w) for w in words]),out.getvalue())
            self.assertNotRegex(out.getvalue(),"Sample Gardens|Called|555-0100|61000"); return out.getvalue()
        at = ("--url","http://localhost")
        self.assertIn("Nothing was imported",say(self.copy)); self.assertEqual([0]*5,self.held())
        self.assertIn("ATLAS_OWNER_TOKEN",say(self.copy,*at,code=1,token="")); self.assertIn("https://",say(self.copy,"--url","http://atlas.example",code=1))
        said = say(self.copy,*at); self.assertIn("10 added, 0 changed, 0 already",said); self.assertIn("2 x contact details",said)
        self.change(1,status="offer"); said = say(self.copy,*at); self.assertIn(f"1 decisions and answers kept as you left them in Atlas. The copy has other values for them:\n  decisions, ID {1:012x}\n",said); self.assertIn("Every other row was read back",said); self.assertNotIn("too",said)
        self.write({**ROWS,"decisions":[dict(ROWS["decisions"][0],status="rejected"),ROWS["decisions"][1]]}); self.assertIn("1 of those changed in the older app too",say(self.copy,*at))
        self.assertIn("Nothing was saved",say("--settings",private)); self.assertEqual(0,self.get("owner","job-search/settings")["revision"])
        self.assertIn("were saved",say("--settings",private,*at)); self.assertIn("the same",say("--settings",private,*at))
        s = own(); s["years"]["max"] = 5; private.write_text(json.dumps(s)); self.assertIn("KEPT THEM",say("--settings",private,*at,code=1))
        self.assertEqual(3,self.get("owner","job-search/settings")["settings"]["years"]["max"])
        self.assertIn("were saved",say("--settings",private,*at,"--replace-settings"))
        del s["pay"]["floor"]; private.write_text(json.dumps(s)); self.assertIn("pay lacks floor",say("--settings",private,code=1)); self.assertIn("cannot be read",say("--settings",private.parent/"no.json",code=1))
    def command(self,*words,code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out): self.assertEqual(code,imp.main([str(w) for w in words]),out.getvalue())
        return out.getvalue()
    def test_the_rating_part_and_the_resumes(self):
        """JOB-09 RATE-2 and RATE-6. Only words and how often go into the file, and only counts are printed."""
        folder = self.copy.parent; private,resume = folder/"mine.json",folder/"plants.txt"
        s = own(); s["rating"]["lens"] = "growth"; del s["rating"]["resumes"],s["local"]; private.write_text(json.dumps(s))
        resume.write_text("Robin Example, robin@example.com\nGrew seedlings. Grew ferns in Sampleville.",encoding="utf-8")
        said = self.command("--settings",private,"--resume",f"plants={resume}","--leave-out","Robin","Example","Sampleville")
        self.assertIn("The resume for plants: 3 different words counted",said); self.assertNotRegex(said,"seedlings|Robin")
        written = json.loads(private.read_text(encoding="utf-8"))
        self.assertEqual({"plants":{"grew":2,"seedlings":1,"ferns":1}},written["rating"]["resumes"]); self.assertEqual(dict(s["rating"],resumes=written["rating"]["resumes"]),written["rating"])
        self.assertNotIn("made-up",said)
        before = private.read_text(encoding="utf-8")
        out = ("--leave-out","Robin")
        for words,why in ((("--resume",f"attic={resume}"),"no such kind of job: attic"),(("--resume",f"plants={folder/'none.txt'}"),"cannot be read"),(("--resume",str(resume)),"KIND=FILE"),(("--resume",f"plants={resume}",f"plants={resume}"),"given twice")):
            self.assertIn(why,self.command("--settings",private,*words,*out,code=1))
        self.assertIn("with --leave-out",self.command("--settings",private,"--resume",f"plants={resume}",code=1))
        resume.write_bytes(b"%PDF-1.7 seedlings"); self.assertIn("not a plain text file",self.command("--settings",private,"--resume",f"plants={resume}",*out,code=1))
        self.assertEqual(before,private.read_text(encoding="utf-8"))
        resume.write_text("Served visitors.",encoding="utf-8")      # another kind is added, and the first stays
        self.command("--settings",private,"--resume",f"shop={resume}",*out); self.assertEqual(["plants","shop"],list(json.loads(private.read_text(encoding="utf-8"))["rating"]["resumes"]))
        os.chmod(private,0o600); link = folder/"link.json"
        try: link.symlink_to(private)
        except OSError: link = private      # Windows lets few people make links
        self.command("--settings",link,"--resume",f"plants={resume}",*out)
        self.assertEqual({"served":1,"visitors":1},json.loads(private.read_text(encoding="utf-8"))["rating"]["resumes"]["plants"])
        if os.name=="posix": self.assertEqual(0o600,private.stat().st_mode&0o777); self.assertTrue(link.is_symlink())
        good = json.loads(private.read_text(encoding="utf-8"))
        private.write_text(json.dumps(dict(good,rating=dict(good["rating"],lens="quick")))); before = private.read_text(encoding="utf-8")
        self.assertIn("left as it was",self.command("--settings",private,"--resume",f"plants={resume}",*out,code=1))
        self.assertEqual(before,private.read_text(encoding="utf-8"))
        written["rating"]["resumes"] = {"plants":"Grew seedlings."}; private.write_text(json.dumps(written))
        self.assertIn("never the text of a resume",self.command("--settings",private,code=1))
        del written["rating"]; private.write_text(json.dumps(written)); self.assertIn("no posting will be rated",self.command("--settings",private))
        self.assertIn("no rating part to put",self.command("--settings",private,"--resume",f"plants={resume}",*out,code=1))
        self.assertEqual([],[p.name for p in folder.iterdir() if p.name.startswith("mine.json.")])
    def test_how_much_of_a_resume_was_left_out(self):
        """JOB-09 RATE-12. One number for each resume, made only with the older app's counts, and never an old one."""
        self.write(dict(postings=[one(1,description="Ferns and moss."),one(2,description="Seedlings.")],ratings=[rated(1)])); folder = self.copy.parent; private,resume = folder/"mine.json",folder/"r.txt"
        s = own(); s["rating"]["resumes"] = {}; private.write_text(json.dumps(s)); resume.write_text("Robin Sample grew ferns in Sampleville.",encoding="utf-8")
        make = lambda kind,*out,code=0:self.command("--settings",private,"--resume",f"{kind}={resume}","--leave-out",*out,code=code)
        part = lambda:json.loads(private.read_text(encoding="utf-8"))["rating"]
        self.assertIn("Use --rarity first",make("plants","Robin")); self.assertNotIn("left_out",part())
        self.command(self.copy,"--rarity",private); said = make("plants","Robin","Sample","Sampleville"); made = part()
        self.assertNotRegex(said,"(?i)first|robin|sample"); self.assertRegex(said,r"2 different words counted\. The words left out hold \d\d\.\d% of its weight"); self.assertNotRegex(json.dumps(dict(made["resumes"],**made["left_out"])),"(?i)robin|sample")
        self.assertEqual(dict(plants=imp.rating.left_out("Robin Sample grew ferns in Sampleville.",dict(grew=1,ferns=1),imp.rating.kept_stock(dict(rating=made)))),made["left_out"]); self.assertTrue(.5<made["left_out"]["plants"]<1)
        made_file = json.loads(private.read_text(encoding="utf-8")); self.assertIn("run --resume again",self.command(self.copy,"--rarity",private)); self.assertEqual(made_file,json.loads(private.read_text(encoding="utf-8")))
        make("shop","Nobody"); self.assertEqual(dict(made["left_out"],shop=0),part()["left_out"],"The other kind keeps its own")
        self.assertIn("made-up example one",self.command("--settings",private))
        now = json.loads(private.read_text(encoding="utf-8")); del now["rating"]["rarity"]; private.write_text(json.dumps(now)); make("shop","Robin"); self.assertEqual(made["left_out"],part()["left_out"],"An old share of a new count is gone")
        make("plants","Robin"); self.assertNotIn("left_out",part())
        for odd in ([.2],None,"Robin"): private.write_text(json.dumps(dict(made_file,rating=dict(made,left_out=odd)))); make("plants","Robin"); self.assertEqual(["plants"],list(part()["left_out"]))
        gone = dict(made,left_out=dict(made["left_out"],shop=.1)); private.write_text(json.dumps(dict(made_file,rating=gone))); make("plants","Robin"); self.assertEqual(["plants"],list(part()["left_out"]),"A share without its counts goes")
        now["rating"]["rarity"] = dict(postings=1); private.write_text(json.dumps(now)); before = private.read_text(); self.assertIn("left as it was",make("plants","Robin",code=1)); self.assertEqual(before,private.read_text())
    def test_the_ratings_compared(self):
        """JOB-09 RATE-7. Counts only. Nothing is sent or saved."""
        parts = dict(actionable=58,skill_fit=10,compensation=50,trajectory=62,sustainability=64)
        rows = dict(ROWS,ratings=[rated(1,eligible=1,senior=0,family="plants",salary_lane="unknown",loc_weight=0.9,rule_components=json.dumps(parts),rule_verdict="apply"),ROWS["ratings"][1]])
        self.write(rows); private = self.copy.parent/"mine.json"; private.write_text(json.dumps(own()))
        said = self.command(self.copy,"--compare-ratings",private)
        self.assertIn("Rated beside the older app's rules: 1 postings. The same verdict: 0",said); self.assertIn("older app apply, Atlas maybe: 1",said)
        self.assertIn("actionable: the same in 1 of 1",said); self.assertRegex(said,r"skill_fit: the same in 0 of 1, apart by \d+\.\d on average and \d+ at most")
        self.assertNotRegex(said,"Seed Packer|Sample Gardens|Pack seeds"); self.assertEqual([0]*5,self.held())
        self.assertIn("without --url",self.command(self.copy,"--compare-ratings",private,"--url","http://localhost",code=1))
        s = own(); del s["rating"]; private.write_text(json.dumps(s)); self.assertIn("no rating part",self.command(self.copy,"--compare-ratings",private,code=1))
    def test_how_rare_each_word_is(self):
        """JOB-09 RATE-8 and RATE-9. Counted over every active posting of the older app, also those it did not keep, each once."""
        texts = {1:"Ferns and moss.",2:"Ferns and moss.",3:"Ferns.",4:None,5:"Tulips."}
        posts = [one(n,description=t,**({2:dict(duplicate_of=f"{1:012x}"),5:dict(active=0)}.get(n,{}))) for n,t in texts.items()]
        parts = json.dumps(dict(actionable=58,skill_fit=10,compensation=50,trajectory=62,sustainability=64))
        self.write(dict(postings=posts,ratings=[rated(1,eligible=1,senior=0,family="plants",salary_lane="unknown",loc_weight=0.9,rule_components=parts,rule_verdict="maybe"),rated(3,passed=0),rated(4,passed=0),rated(5)]))
        private = self.copy.parent/"mine.json"; s = own(); private.write_text(json.dumps(s)); before = self.copy.read_bytes()
        said = self.command(self.copy,"--rarity",private); self.assertIn("3 postings counted, 2 different words kept",said); self.assertNotRegex(said,"(?i)ferns|moss")
        made = json.loads(private.read_text(encoding="utf-8")); self.assertEqual(dict(postings=3,other=0,words=dict(ferns=2,moss=1)),made["rating"].pop("rarity")); self.assertEqual(s,made)
        self.assertEqual(before,self.copy.read_bytes()); self.assertEqual(["copy.db","mine.json"],sorted(os.listdir(self.copy.parent)))
        with patch.object(imp.rating,"stored",wraps=imp.rating.stored) as used: self.assertIn("by the counts in the settings",self.command(self.copy,"--compare-ratings",private))
        self.assertEqual((3,2,0),(used.call_args[0][4][0],used.call_args[0][4][1]["ferns"],used.call_args[0][4][1]["tulips"]))
        self.assertRegex(self.command("--settings",private),"(?s)are complete.*made-up example one","Real counts do not hide that the rest is made up")
        private.write_text(json.dumps(s)); self.assertIn("by the postings taken",self.command(self.copy,"--compare-ratings",private))
        for words in (("--url","http://localhost"),("--compare-ratings",private),("--update",),("--replace-settings",),("--replace-searches",)): self.assertIn("with a copy alone",self.command(self.copy,"--rarity",private,*words,code=1))
        for name in ("--rarity","--compare-ratings"): self.assertIn("without --url" if name[2]=="c" else "with a copy alone",self.command(self.copy,name,"","--url","http://localhost",code=1),"An empty name is not an import")
        self.assertIn("with a copy alone",self.command("--settings",private,"--rarity",private,code=1))
        for stop in (patch.object(imp.os,"replace",side_effect=OSError(28,"No space left on device")),patch.object(imp.shutil,"copymode",side_effect=PermissionError(13,"Permission denied"))):
            with stop: self.assertIn("could not be written",self.command(self.copy,"--rarity",private,code=1))
            self.assertEqual(json.dumps(s),private.read_text(),"Never half written"); self.assertEqual(["copy.db","mine.json"],sorted(os.listdir(self.copy.parent)))
        with patch.object(imp.rating,"rarity",side_effect=lambda texts:(list(texts),self.copy.write_bytes(before+b"x"),dict(postings=3,other=0,words=dict(ferns=2)))[2]): self.assertIn("being changed",self.command(self.copy,"--rarity",private,code=1))
        self.assertEqual(json.dumps(s),private.read_text()); self.copy.write_bytes(before)
        c = sqlite3.connect(self.copy); c.execute("UPDATE jobs SET description=x'ff00' WHERE active=0"); c.commit(); c.close(); self.command(self.copy,"--rarity",private); private.write_text(json.dumps(s))
        c = sqlite3.connect(self.copy); c.execute(f"UPDATE jobs SET description=x'ff00' WHERE id='{3:012x}'"); c.commit(); c.close(); self.assertIn("not text",self.command(self.copy,"--rarity",private,code=1)); self.copy.write_bytes(before)
        broken = json.dumps(dict(s,rating=dict(s["rating"],lens="quick"))); private.write_text(broken); self.assertIn("left as it was",self.command(self.copy,"--rarity",private,code=1)); self.assertEqual(broken,private.read_text())
        del s["rating"]; private.write_text(json.dumps(s)); self.assertIn("no rating part to put",self.command(self.copy,"--rarity",private,code=1))
    def test_only_a_safe_address(self):
        for url,ok in {"https://atlas.example":1,"http://localhost:8080":1,"http://127.0.0.1:1":1,"http://atlas.example":0,"http://localhost.example":0,"localhost:80":0,"http://localhost:x":0,"":0,"https://":0}.items(): self.assertEqual(bool(ok),imp.safe(url),url)

if __name__=="__main__": unittest.main()
