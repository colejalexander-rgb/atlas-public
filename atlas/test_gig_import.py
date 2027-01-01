"""GIG-02, SHIFT-4: the older app's records come over whole, once and unchanged. The copy is built here from made-up rows."""
import contextlib, hashlib, io, json, os, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import OWNER, ApiCase
import gig, gig_import
from test_gig import CASES, ONE

PREFS = dict(hourly=22.5,costPerMile=.25,extraMiles=1.25,goal=640,vehicle=dict(gas=3,mpg=30,maintenance=.07,depreciation=.08))
def older(s):
    """A shift as the older app stores it."""
    r = dict(zip(gig.SHIFT,s))
    return dict(id=r["id"],day=r["day"],platform=r["platform"],gross=r["gross_cents"]/100,miles=r["miles100"]/100,minutes=r["minutes"],
                **({"start":r["start"]} if r["start"] else {}),rate=r["rate_cents"]/100,net=r["net_cents"]/100)

@unittest.skipUnless(CASES,"needs apps/gigcheck/engine-cases.json, which the image leaves out")
class Importing(ApiCase):
    def setUp(self):
        super().setUp()
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.copy = Path(d.name)/"copy.sqlite"; self.get("owner","gig/shifts"); self.rows = [older(s) for s in CASES["shifts"]]
    def write(self,rows=None,prefs=PREFS):
        self.copy.unlink(missing_ok=True)
        c = sqlite3.connect(self.copy)
        with c:
            c.execute("CREATE TABLE prefs(id INTEGER PRIMARY KEY, data TEXT)"); c.execute("CREATE TABLE shifts(id TEXT PRIMARY KEY, data TEXT)")
            if prefs: c.execute("INSERT INTO prefs VALUES(1,?)",(json.dumps(prefs),))
            c.executemany("INSERT INTO shifts VALUES(?,?)",[(r["id"],json.dumps(r)) for r in (self.rows if rows is None else rows)])
        c.close()
        return self.copy
    def bring(self,**more): return gig_import.bring(gig_import.read(self.copy),self.http,OWNER,**more)
    def held(self): return self.sql("SELECT count(*) FROM gig_shifts")[0][0]

    def test_whole_once_and_unchanged(self):
        before = hashlib.sha256(self.write().read_bytes()).hexdigest()
        self.assertEqual(dict(added=120,already=0,settings="imported",removed=0),self.bring())
        here = self.get("owner","gig/shifts")
        self.assertEqual(CASES["shifts"],[[s[k] for k in gig.SHIFT] for s in here["shifts"]])
        self.assertEqual((2250,125,64000,25,3000),(*[here["settings"][k] for k in ("hourly_cents","extra100","goal_cents","cost_cents")],here["settings"]["vehicle"]["mpg100"]))
        # The weekly figures are the ones the older app's own code gives for these rows.
        for week in CASES["weeks"]: self.assertEqual(week,{k:v for k,v in self.get("owner","gig?today="+week["today"]).items() if k in week})
        self.assertEqual(dict(added=0,already=120,settings="same",removed=0),self.bring())
        self.assertEqual(120,self.held())
        self.assertEqual((before,["copy.sqlite"]),(hashlib.sha256(self.copy.read_bytes()).hexdigest(),os.listdir(self.copy.parent)))
    def test_one_bad_row_stops_all_of_it(self):
        good = self.rows[5]
        for change in (dict(net=round(good["net"]+.01,2)),dict(day="2026-02-30"),dict(platform="Other"),dict(minutes=0),dict(minutes=1.5),dict(gross=1.005),dict(gross="1"),dict(extra=1),dict(id="other"),dict(platform="Spark ")):
            rows = [dict(r) for r in self.rows]; rows[5].update(change)
            self.write([]); c = sqlite3.connect(self.copy)
            with c: c.executemany("INSERT INTO shifts VALUES(?,?)",[(self.rows[i]["id"],json.dumps(r)) for i,r in enumerate(rows)])
            c.close()
            with self.assertRaisesRegex(gig_import.Problem,"Shift 6",msg=str(change)): self.bring()
            self.assertEqual(0,self.held())
        self.assertEqual(1,self.get("owner","gig/shifts")["settings"]["revision"])
    def test_a_conflict_with_atlas_stops_all_of_it(self):
        self.write(); self.ok("owner","gig/shifts",**{**ONE,"id":self.rows[9]["id"]})
        with self.assertRaisesRegex(gig_import.Problem,"Shift 10 .*other figures"): self.bring()
        self.assertEqual(1,self.held())
    def test_what_changed_in_atlas_stays(self):
        self.write(); self.bring()
        s = {k:v for k,v in self.get("owner","gig/shifts")["settings"].items()}
        self.ok("owner","gig/settings",**{**s,"goal_cents":70000}); self.ok("owner","gig/shifts/made-up-3/removed",removed=True)
        self.assertEqual(dict(added=0,already=120,settings="kept",removed=1),self.bring())
        here = self.get("owner","gig/shifts"); self.assertEqual((70000,119,["made-up-3"]),(here["settings"]["goal_cents"],len(here["shifts"]),[r["id"] for r in here["removed"]]))
        self.assertEqual("imported",self.bring(replace=True)["settings"])
        self.assertEqual(64000,self.get("owner","gig/shifts")["settings"]["goal_cents"])
    def test_no_settings_and_no_goal(self):
        self.write(prefs=None); self.assertEqual("none",self.bring()["settings"])
        self.write(prefs={k:PREFS[k] for k in ("hourly","costPerMile","extraMiles")}); self.assertEqual("imported",self.bring()["settings"])
        self.assertEqual((50000,None),tuple(self.get("owner","gig/shifts")["settings"][k] for k in ("goal_cents","vehicle")))
    def test_a_file_in_use_or_another_file_is_refused(self):
        self.write()
        for end in ("-wal","-journal"):
            beside = Path(str(self.copy)+end); beside.write_bytes(b"")
            with self.assertRaisesRegex(gig_import.Problem,"beside the file"): gig_import.read(self.copy)
            beside.unlink()
        self.copy.write_bytes(b"not a database, and long enough to be looked at")
        with self.assertRaisesRegex(gig_import.Problem,"not a GigCheck file"): gig_import.read(self.copy)
        self.copy.write_bytes(b"")
        with self.assertRaisesRegex(gig_import.Problem,"empty"): gig_import.read(self.copy)
        with self.assertRaisesRegex(gig_import.Problem,"no file"): gig_import.read(self.copy.parent/"nothing.sqlite")
        self.write([]); c = sqlite3.connect(self.copy); c.execute("PRAGMA journal_mode=WAL"); c.close()
        with self.assertRaisesRegex(gig_import.Problem,"newest changes"): gig_import.read(self.copy)
        with self.assertRaisesRegex(gig_import.Problem,"own file name"): gig_import.read(self.write().rename(self.copy.parent/"local.sqlite"))
        self.write()
        with patch.object(Path,"read_bytes",side_effect=PermissionError(13,"Permission denied")),self.assertRaisesRegex(gig_import.Problem,"cannot be read"): gig_import.read(self.copy)
        with patch.object(Path,"read_bytes",side_effect=[b"a",b"b"]),self.assertRaisesRegex(gig_import.Problem,"being changed"): gig_import.read(self.copy)
    def test_another_order_stops_all_of_it(self):
        self.write([self.rows[2]]); self.bring(); self.write()
        with self.assertRaisesRegex(gig_import.Problem,"another order"): self.bring()
        self.assertEqual(1,self.held())
    def test_only_a_safe_address(self):
        for url,ok in {"https://atlas.example":1,"http://localhost:8080":1,"http://127.0.0.1:1":1,"http://atlas.example":0,"http://localhost.example":0,"localhost:80":0,"http://localhost:x":0,"":0,"https://":0}.items(): self.assertEqual(bool(ok),gig_import.safe(url),url)
    def test_an_answer_that_is_not_atlas(self):
        class Other:
            def post(me,*a,**k): return httpx.Response(200,text=me.text)
        self.write(); other = Other()
        for other.text in ("<html>",'{"ok":true}',"[]"):
            with self.assertRaisesRegex(gig_import.Problem,"does not answer like Atlas"): gig_import.bring(gig_import.read(self.copy),other,"x")
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()),patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":"x"}):
            self.assertEqual(1,gig_import.main([str(self.copy),"--url","https://a\x7fb"]))
    def test_a_difference_is_found(self):
        self.write(); self.bring(); given,here = gig_import.read(self.copy),self.get("owner","gig/shifts")
        self.assertEqual([],gig_import.differences(given,here,"imported"))
        self.sql("UPDATE gig_shifts SET net_cents=net_cents+1 WHERE id='made-up-7'"); self.sql("DELETE FROM gig_shifts WHERE id='made-up-8'"); self.sql("UPDATE gig_settings SET goal_cents=1")
        found = "\n".join(gig_import.differences(given,self.get("owner","gig/shifts"),"imported"))
        for words in ("Shift 8 (made-up-7) differs","Shift 9 (made-up-8) is missing","settings differ"): self.assertIn(words,found)
    def test_the_command_prints_no_amount(self):
        self.write([older(["made-up","2026-12-28",None,"Spark",98765,0,60,0,98765])])
        out = io.StringIO()
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return self.http
            def __exit__(me,*a): pass
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            self.assertEqual(0,gig_import.main([str(self.copy)])); self.assertEqual(0,self.held())
            with patch.object(gig_import.httpx,"Client",Client): self.assertEqual(0,gig_import.main([str(self.copy),"--url","http://localhost"]))
            with patch.dict(os.environ,{"ATLAS_OWNER_TOKEN":""}): self.assertEqual(1,gig_import.main([str(self.copy),"--url","http://localhost"]))
            self.assertEqual(1,gig_import.main([str(self.copy),"--url","http://atlas.example"]))
            here = self.get("owner","gig/shifts")["settings"]; self.ok("owner","gig/settings",**{**here,"goal_cents":70000}); self.ok("owner","gig/shifts/made-up/removed",removed=True)
            with patch.object(gig_import.httpx,"Client",Client): self.assertEqual(0,gig_import.main([str(self.copy),"--url","http://localhost"]))
        for words in ("1 added, 0 already there. Every shift matches","were imported and match","SETTINGS DIFFER","1 of them were removed","has to start with https"): self.assertIn(words,out.getvalue())
        self.assertNotIn("987",out.getvalue())

if __name__=="__main__": unittest.main()
