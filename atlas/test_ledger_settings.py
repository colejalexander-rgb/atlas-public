"""FIN-05: the private settings and what the Finance page reads. Everything here is made up."""
import io, json, shutil, tempfile, unittest
from datetime import date, timedelta
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from api_case import OWNER, ApiCase, lasting
import ledger, ledger_settings, recovery

OWN = {"profile":{"employerMatch":"Hazel Tuba"},"words":{"lenders":["quince","osprey"],"categories":{"dining":["fern cello"]}}}
FILES = {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday")},transactions={"t":dict(id="t",accountId="a",amount="12.50",date="2026-12-28",description="Kite Shop")},balanceSnapshots=[dict(total=1)],institutions={"x":dict(name="Bank")})}

class Settings(ApiCase):
    def test_only_the_owner_reads_and_sets_them(self):
        """FINVIEW-4 and 5."""
        self.scoped("phone","read","task")
        for path in ("ledger/screen","ledger/settings"): self.get("phone",path,403)
        self.refused(403,"phone","ledger/settings",settings=json.dumps(OWN))
        self.assertEqual(self.http.get("/v1/ledger/screen").status_code,401)
        self.assertEqual(dict(records=None,imported=None,settings=None,settings_at=None,edit=None,balances=[]),self.get("owner","ledger/screen"))
        self.assertEqual({"settings":3},self.ok("owner","ledger/settings",settings=json.dumps(OWN)))
        self.assertEqual(OWN,json.loads(self.get("owner","ledger/settings")["settings"]))
        plan = '{"plan":{"neverBills":["fern cello"]}}'; self.ok("owner","ledger/settings",settings=plan); self.assertEqual(json.loads(plan),json.loads(self.get("owner","ledger/screen")["settings"]))   # PLAN-3
        self.ok("owner","ledger/settings",settings='{"words":{}}'); self.assertEqual({"words":{}},json.loads(self.get("owner","ledger/screen")["settings"]))
    def test_no_word_reaches_the_logs(self):
        self.ok("owner","ledger/settings",settings=json.dumps(OWN)); self.ok("owner","ledger/import",records=json.dumps(FILES)); self.get("owner","ledger/screen")
        kept = lasting(json.dumps(self.sql("SELECT * FROM audit")+self.sql("SELECT * FROM request_log"))).lower()
        for word in ("quince","hazel","fern","kite","everyday","12.50"): self.assertNotIn(word,kept)
    def test_a_bad_file_changes_nothing(self):
        self.ok("owner","ledger/settings",settings=json.dumps(OWN))
        for bad in ("","{","[]","{}",'{"word":{}}','{"words":[]}','{"plan":[]}','{"plan":{"api_key":"x"}}','{"words":{},"words":{}}','{"words":{"api_key":"x"}}','{"words":{"lenders":["https://made:up@bank.example"]}}'):
            self.assertIn("Nothing was changed",self.refused(422,"owner","ledger/settings",settings=bad),bad)
        self.assertEqual(OWN,json.loads(self.get("owner","ledger/settings")["settings"]))
    def test_the_page_gets_the_records_and_when_they_came(self):
        """FINVIEW-2. What the page has no use for stays behind, and the full copy still holds it."""
        self.ok("owner","ledger/import",records=json.dumps(FILES)); seen = self.get("owner","ledger/screen"); data = json.loads(seen["records"])["finance-data"]
        self.assertEqual({"accounts","transactions"},set(data)); self.assertEqual("12.50",data["transactions"]["t"]["amount"]); self.assertTrue(seen["imported"])
        self.assertEqual(FILES,json.loads(self.get("owner","ledger/records")["records"]))
        self.ok("owner","ledger/import",records=json.dumps(FILES)); self.assertEqual(seen["imported"],self.get("owner","ledger/screen")["imported"],"the same copy again is not a newer one")
    def test_the_balance_day_by_day(self):
        """ORB-13. The days in order, in cents. What cannot be read is left out and never guessed."""
        day = lambda d,v,**more:dict(date=d,netLiquidPosition=v,**more)
        kept = [day("2026-12-30",10878.37),day("2026-12-28","-12.345"),day("2026-12-29",0),day("2026-12-30",1),day("2026-02-30",5),day("20261227",5),day(None,5),day("2026-12-26",None),day("2026-12-25","NaN"),day("2026-12-24","1e99"),day("2026-12-24","1e999999"),day("2026-12-23","much"),dict(date="2026-12-22"),"text",None]
        self.ok("owner","ledger/import",records=json.dumps({"finance-data":FILES["finance-data"]|dict(balanceSnapshots=kept)})); seen = self.get("owner","ledger/screen")
        self.assertEqual([["2026-12-28",-1235],["2026-12-29",0],["2026-12-30",100]],seen["balances"]); self.assertNotIn("balanceSnapshots",seen["records"])
        self.scoped("phone","read","task"); self.get("phone","ledger/screen",403)
        many = [day(str(date(2026,1,1)+timedelta(days=n)),n) for n in range(364)];
        self.assertEqual(ledger.KEPT_DAYS,len(ledger.balances(dict(balanceSnapshots=many)))); self.assertEqual("2026-12-30",ledger.balances(dict(balanceSnapshots=many))[-1][0])
        for odd in (None,{},"x",[],5,True): self.assertEqual([],ledger.balances(dict(balanceSnapshots=odd)))
    def test_a_restored_copy_keeps_them(self):
        self.ok("owner","ledger/settings",settings=json.dumps(OWN)); self.assertIn("ledger_about",recovery.KEEP)
        both = {**OWN,"plan":{"neverBills":["fern cello"],"unlistedCards":[],"billWords":["osprey"]}}; self.ok("owner","ledger/settings",settings=json.dumps(both))   # FIN-03
        recovery.check(self.path,self.path+".copy"); self.ok("owner","ledger/settings",settings=json.dumps(OWN)); self.path += ".copy"
        self.assertEqual(both,json.loads(self.sql("SELECT settings FROM ledger_about")[0][0]))

    def run_it(self,*args,token=OWNER,text=None):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"own.json"; path.write_text(json.dumps(OWN) if text is None else text,encoding="utf-8"); said = io.StringIO()
            class Site:
                def __enter__(s): return self.http
                def __exit__(s,*_): pass
            with patch.dict("os.environ",{"ATLAS_OWNER_TOKEN":token}),patch.object(ledger_settings.httpx,"Client",lambda **_:Site()),redirect_stdout(said),redirect_stderr(said): code = ledger_settings.main([str(path),*args])
            return code,said.getvalue()
    def test_the_command(self):
        code,said = self.run_it(); self.assertEqual(0,code); self.assertIn("Nothing was stored",said); self.assertIsNone(self.get("owner","ledger/settings")["settings"])
        code,said = self.run_it("--url","http://localhost"); self.assertEqual(0,code,said); self.assertIn("Stored 3 settings and read them back",said); self.assertEqual(OWN,json.loads(self.get("owner","ledger/settings")["settings"]))
        for word in ("quince","Hazel","fern"): self.assertNotIn(word,said)
        if shutil.which("node"):   # PLAN-3: the page would lose only the runway, and the command still stops it
            code,said = self.run_it("--url","http://localhost",text=json.dumps({**OWN,"plan":{"neverBil":["fern cello"]}})); self.assertEqual(1,code); self.assertIn("neverBil",said); self.assertEqual(OWN,json.loads(self.get("owner","ledger/settings")["settings"]))
        self.assertEqual(1,self.run_it("--url","http://atlas.example")[0]); self.assertEqual(1,self.run_it("--url","http://localhost",token="")[0]); self.assertEqual(1,self.run_it("--url","http://localhost",text="{")[0])
        with patch.object(ledger_settings,"sign_in",lambda:"x"*40): code,said = self.run_it("--url","http://localhost"); self.assertEqual(1,code); self.assertIn("Atlas refused",said)

if __name__=="__main__": unittest.main()
