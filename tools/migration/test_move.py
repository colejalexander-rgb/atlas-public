"""Move a made-up app and prove the comparison catches every kind of loss."""
import contextlib, io, json, shutil, sqlite3, tempfile, unittest
from pathlib import Path
import move

HERE = Path(__file__).resolve().parent

class Move(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.old = self.dir/"old"
        (self.old/"uploads").mkdir(parents=True)
        (self.old/"uploads/resume.txt").write_text("synthetic")
        (self.old/"export.csv").write_text("id,name\n1,a\n2,\"b\nc\"\n")
        self.sql(self.old,"CREATE TABLE jobs(id INTEGER PRIMARY KEY, title TEXT, pay)","CREATE INDEX by_title ON jobs(title)",
            "INSERT INTO jobs VALUES(1,'one',10),(2,'two',NULL),(3,'two',2.5)","CREATE TABLE log(t TEXT)","INSERT INTO log VALUES('x'),('x')")
        self.new = self.dir/"new"

    def sql(self,folder,*lines):
        c = sqlite3.connect(folder/"app.db")
        with c:
            for x in lines: c.execute(x)
        c.close()
    def copy(self):
        shutil.rmtree(self.new,ignore_errors=True); shutil.copytree(self.old,self.new)
    def problems(self): return move.compare(move.snapshot(self.old),move.snapshot(self.new))
    def cli(self,*args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try: code = move.main([str(a) for a in args])
            except SystemExit as e: code = e.code
        return code,out.getvalue()

    def test_a_faithful_move_matches(self):
        self.copy()
        self.assertEqual(self.problems(),[])
        s = move.snapshot(self.old)
        self.assertEqual({k:v["rows"] for k,v in s["app.db"]["tables"].items()},{"jobs":3,"log":2})
        self.assertEqual(s["export.csv"]["rows"],2)

    def test_rebuilt_database_with_the_same_rows_matches(self):
        self.copy(); (self.new/"app.db").unlink()
        self.sql(self.new,"CREATE TABLE log(t TEXT)","INSERT INTO log VALUES('x'),('x')","CREATE TABLE jobs(id INTEGER PRIMARY KEY, title TEXT, pay)",
            "INSERT INTO jobs VALUES(3,'two',2.5),(1,'one',10),(2,'two',NULL)","CREATE INDEX by_title ON jobs(title)")
        self.assertEqual(self.problems(),[])

    def test_every_loss_is_named(self):
        for change,expect in [
            (["DELETE FROM jobs WHERE id=2"],"jobs: 3 rows before, 2 after"),
            (["DELETE FROM jobs WHERE id=2","INSERT INTO jobs VALUES(2,'TWO',NULL)"],"jobs: same number of rows, different contents"),
            (["UPDATE jobs SET pay='10' WHERE id=1"],"jobs: same number of rows, different contents"),
            (["UPDATE jobs SET pay='' WHERE id=2"],"jobs: same number of rows, different contents"),
            (["DELETE FROM log","INSERT INTO log VALUES('x'),('y')"],"log: same number of rows, different contents"),
            (["UPDATE jobs SET title=CAST(title AS BLOB) WHERE id=1"],"jobs: same number of rows, different contents"),
            (["DROP TABLE log"],"log: missing after"),
            (["DROP INDEX by_title"],"structure"),
            (["INSERT INTO jobs VALUES(4,'late',1)"],"jobs: 3 rows before, 4 after")]:
            self.copy(); self.sql(self.new,*change)
            self.assertIn(expect," | ".join(self.problems()),change)
        self.copy(); (self.new/"uploads/resume.txt").write_text("synthetiC")
        self.assertIn("uploads/resume.txt: different contents"," | ".join(self.problems()))
        self.copy(); (self.new/"uploads/resume.txt").unlink(); (self.new/"extra").write_text("x")
        self.assertEqual(self.problems(),["extra: only after","uploads/resume.txt: missing after"])

    def test_rows_still_in_the_write_ahead_log_are_counted(self):
        c = sqlite3.connect(self.old/"app.db"); self.addCleanup(c.close)
        c.execute("PRAGMA journal_mode=WAL"); c.execute("INSERT INTO jobs VALUES(4,'pending',1)"); c.commit()
        s = move.snapshot(self.old)
        self.assertEqual(s["app.db"]["tables"]["jobs"]["rows"],4)
        self.assertFalse([n for n in s if n.endswith(("-wal","-shm"))])

    def test_reads_only_and_keeps_values_private(self):
        before = {p:(p.stat().st_mtime_ns,p.read_bytes()) for p in self.old.rglob("*") if p.is_file()}
        code,_ = self.cli("snapshot",self.old,self.dir/"before.json")
        self.assertEqual(code,0)
        self.assertEqual(before,{p:(p.stat().st_mtime_ns,p.read_bytes()) for p in self.old.rglob("*") if p.is_file()})
        text = (self.dir/"before.json").read_text()
        for private in ("two","synthetic","late"): self.assertNotIn(f'"{private}"',text)
        self.assertEqual((self.dir/"before.json").stat().st_mode & 0o077,0)
        self.assertNotEqual(self.cli("snapshot",self.old,self.dir/"before.json")[0],0,"Must not replace an earlier snapshot")

    def test_damage_empty_and_missing_are_not_a_pass(self):
        (self.dir/"empty").mkdir()
        self.assertNotEqual(self.cli("snapshot",self.dir/"empty",self.dir/"e.json")[0],0)
        self.assertNotEqual(self.cli("snapshot",self.dir/"none",self.dir/"n.json")[0],0)
        (self.old/"app.db").write_bytes(b"SQLite format 3\0"+b"junk"*400)
        self.assertNotEqual(self.cli("snapshot",self.old,self.dir/"d.json")[0],0)

    def test_compare_command(self):
        self.copy()
        self.cli("snapshot",self.old,self.dir/"a.json"); self.cli("snapshot",self.new,self.dir/"b.json")
        self.assertEqual(self.cli("compare",self.dir/"a.json",self.dir/"b.json")[0],0)
        self.sql(self.new,"DELETE FROM jobs"); self.cli("snapshot",self.new,self.dir/"c.json")
        code,text = self.cli("compare",self.dir/"a.json",self.dir/"c.json")
        self.assertEqual(code,1); self.assertIn("Do not switch over",text)

    def record(self,**over):
        r = json.loads((HERE/"example.json").read_text()); r.update(over)
        p = self.dir/"r.json"; p.write_text(json.dumps(r)); return p
    def test_a_complete_record_is_ready(self):
        self.assertEqual(self.cli("check",self.record())[0],0)
    def test_gaps_keep_an_app_from_moving(self):
        ok = json.loads((HERE/"example.json").read_text())
        for over,expect in [(dict(port="unknown"),"port"),(dict(source=dict(ok["source"],commit="unknown")),"source.commit"),
            (dict(writer=dict(ok["writer"],after="")),"writer.after"),(dict(rollback=[]),"rollback"),
            (dict(restore_check=dict(ok["restore_check"],result="failed")),"restore_check"),
            (dict(restore_check=dict(ok["restore_check"],at="2020-01-01T00:00:00Z")),"before the backup"),
            (dict(data=[]),"data"),(dict(surprise=1),"surprise")]:
            code,text = self.cli("check",self.record(**over))
            self.assertEqual(code,1,over); self.assertIn(expect,text)
    def test_two_apps_cannot_share_a_port(self):
        a = self.record(); b = self.dir/"b.json"; b.write_text(a.read_text().replace("sample-app","other-app"))
        code,text = self.cli("check",a,b)
        self.assertEqual(code,1); self.assertIn("port",text)
    def test_real_apps_are_recorded_as_not_ready(self):
        files = sorted((HERE/"apps").glob("*.json"))
        self.assertEqual([p.stem for p in files],["finance","gigcheck","job-search"])
        for p in files: self.assertEqual(self.cli("check",p)[0],1,p)

if __name__=="__main__": unittest.main()
