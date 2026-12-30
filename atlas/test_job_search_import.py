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
        self.assertIn("Nothing was saved",say("--settings",private)); self.assertEqual(0,self.get("owner","job-search/settings")["revision"])
        self.assertIn("were saved",say("--settings",private,*at)); self.assertIn("the same",say("--settings",private,*at))
        s = own(); s["years"]["max"] = 5; private.write_text(json.dumps(s)); self.assertIn("KEPT THEM",say("--settings",private,*at,code=1))
        self.assertEqual(3,self.get("owner","job-search/settings")["settings"]["years"]["max"])
        self.assertIn("were saved",say("--settings",private,*at,"--replace-settings"))
        del s["pay"]["floor"]; private.write_text(json.dumps(s)); self.assertIn("pay lacks floor",say("--settings",private,code=1)); self.assertIn("cannot be read",say("--settings",private.parent/"no.json",code=1))
    def test_only_a_safe_address(self):
        for url,ok in {"https://atlas.example":1,"http://localhost:8080":1,"http://127.0.0.1:1":1,"http://atlas.example":0,"http://localhost.example":0,"localhost:80":0,"http://localhost:x":0,"":0,"https://":0}.items(): self.assertEqual(bool(ok),imp.safe(url),url)

if __name__=="__main__": unittest.main()
