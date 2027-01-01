"""FIN-01, LEDGER-4 to LEDGER-6: a copy of the older finance app's folder comes over whole, once and unchanged."""
import contextlib, copy, hashlib, io, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import OWNER, ApiCase
import ledger_import, ledger_shape as shape
from test_ledger import DATA, OLDER, RAW, RULES

@unittest.skipUnless(OLDER,"needs apps/finance/older-records.json, which the image leaves out")
class Importing(ApiCase):
    def setUp(self):
        super().setUp()
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.folder = Path(d.name)/"copy"; self.folder.mkdir(); self.write()
    def write(self,files=RAW):
        for file,doc in files.items(): (self.folder/(file+".json")).write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    def prints(self): return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.folder.iterdir()}
    def bring(self,**more): return ledger_import.bring(ledger_import.read(self.folder)[0],self.http,OWNER,**more)
    def no(self,words):
        with self.assertRaisesRegex(ledger_import.Problem,words) as seen: ledger_import.read(self.folder)
        return str(seen.exception)
    def run_it(self,*words,token=OWNER):
        """The command, with this test's Atlas behind the address."""
        case = self; out = io.StringIO()
        class Client:
            def __init__(me,**kw): pass
            def __enter__(me): return case.http
            def __exit__(me,*a): pass
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out),patch.object(ledger_import.httpx,"Client",Client),patch.object(ledger_import.os,"environ",{**os.environ,"ATLAS_OWNER_TOKEN":token}):
            code = ledger_import.main([str(self.folder),*words])
        return code,out.getvalue()

    def test_whole_once_and_unchanged(self):
        before = self.prints()
        self.assertEqual("imported",self.bring()["result"]); self.assertEqual("same",self.bring()["result"])
        self.assertTrue(shape.same(OLDER,json.loads(self.get("owner","ledger/records")["records"])))
        self.assertEqual(before,self.prints())
    def test_a_long_history_fits(self):
        """A few years of transactions are more than the 2 MB other requests may have."""
        row = dict(accountId="a1",amount="12.34",date="2026-12-28",description="Made up "*20)
        self.write({DATA:dict(accounts={"a1":dict(id="a1",ledger="1.00")},transactions={f"t{n}":dict(row,id=f"t{n}") for n in range(10000)})})
        sent,post = [],self.http.post
        with patch.object(self.http,"post",lambda path,**k:(sent.append((path,len(json.dumps(k["json"])))),post(path,**k))[1]): self.assertEqual("imported",self.bring()["result"])
        self.assertEqual(["/v1/ledger/import"],[path for path,_ in sent]); self.assertGreater(sent[0][1],2_500_000)
    def test_other_files_are_named_and_never_opened(self):
        """LEDGER-5."""
        names = ["made-up-connection.json","web-sessions.json","notes.txt","list.csv","OLD.JSON","finance-data.json.corrupt-1.backup","caf\u00e9.json"]
        for name in names: (self.folder/name).write_text("not to be read")
        (self.folder/"before").mkdir(); (self.folder/"before"/"inside.json").write_text("not to be read")
        opened,real = [],Path.read_bytes
        with patch.object(Path,"read_bytes",lambda p:(opened.append(p.stem),real(p))[1]),patch.object(Path,"read_text",side_effect=AssertionError): files,closed,left = ledger_import.read(self.folder)
        self.assertEqual((set(shape.FILES),sorted([*names[:-1],"caf\\xe9.json","before/"])),(set(opened),sorted(closed)))
        said = "\n".join(ledger_import.remarks(files,closed,left))
        for words in ("before/","notes.txt","web-sessions.json","never carried over","1 messages from the bank connection, 1 web addresses of banks","never carried over"): self.assertIn(words,said)
        self.assertNotIn("not to be read",said)
    def test_a_secret_in_a_record_file_stops_it(self):
        bad = copy.deepcopy(OLDER); bad[DATA]["connection"] = dict(encryptedAccessUrl="made-up-value"); self.write(bad)
        self.assertNotIn("made-up-value",self.no("password, token or key"))
    def test_only_a_finished_copy(self):
        for name,words in (("lockfile","open"),("finance-data.json.tmp","half saved")):
            (self.folder/name).write_text(""); self.no(words); (self.folder/name).unlink()
        with patch.dict(os.environ,{"APPDATA":str(self.folder.parent)}): self.no("apps keep their own data")
        with patch.object(Path,"read_bytes",side_effect=(str(n).encode() for n in range(99))): self.no("being changed")
        with patch.object(Path,"read_bytes",side_effect=PermissionError(13,"Permission denied")): self.no("cannot be read")
        (self.folder/(RULES+".json")).write_bytes(b"\xff"); self.no("not readable text")
        (self.folder/(RULES+".json")).write_text("{"); self.no(RULES+".json cannot be read")
        (self.folder/(DATA+".json")).unlink(); self.no("has no finance-data")
        with self.assertRaisesRegex(ledger_import.Problem,"no folder"): ledger_import.read(self.folder/"none")
    def test_what_the_owner_is_told(self):
        few = copy.deepcopy(OLDER); few[RULES]["profile"].pop("employerMatch"); few[DATA]["accounts"].popitem(); few.pop("budget-settings"); (self.folder/"budget-settings.json").unlink(); self.write(few)
        code,said = self.run_it(); self.assertEqual(0,code)
        for words in ("62 transactions","Not in this copy: budget-settings","3 transactions belong to an account","1 edits belong","own code for: employerMatch.","Nothing was imported"): self.assertIn(words,said)
        self.assertEqual({},self.get("owner","ledger")["records"])
    def test_the_command_prints_counts_only(self):
        """LEDGER-6."""
        here = ("--url","http://localhost"); said = ""
        for words,code,expect in ((here,0,"Imported. Every record was read back and matches"),(here,0,"Nothing was added"),(("--url","http://atlas.example"),1,"https")):
            got,text = self.run_it(*words); self.assertEqual(code,got,text); self.assertIn(expect,text); said += text
        self.assertEqual(1,self.run_it(*here,token="")[0])
        newer = copy.deepcopy(OLDER); newer[DATA]["transactions"].popitem(); self.write(newer)
        got,text = self.run_it(*here); self.assertEqual(1,got); self.assertIn("transactions: 1 only in Atlas",text); said += text
        got,text = self.run_it(*here,"--replace"); self.assertEqual(0,got); self.assertIn("Replaced.",text); said += text
        bad = copy.deepcopy(OLDER); list(bad[DATA]["transactions"].values())[4]["amount"] = "77.777"; self.write(bad)
        got,text = self.run_it(*here); self.assertEqual(1,got); self.assertIn("Number 5 of the transactions: amount is not a whole number of cents",text); said += text
        for private in ("77.7","Made-up warning","bank.example","2100","Example","Corner","CON-1","TRN","Made-up car","Kite"): self.assertNotIn(private,said)
    def test_what_a_replacement_empties_is_said_before_and_after(self):
        here = ("--url","http://localhost","--replace"); self.bring(); f = copy.deepcopy(RAW); f[RULES]["manualBills"] = []; self.write(f)
        with patch.object(self.http,"post",side_effect=httpx.ConnectError("x")): self.assertIn("This copy empties what Atlas holds: bills: 2 before, 0 after",self.run_it(*here)[1])
        code,said = self.run_it(*here); self.assertEqual(0,code); self.assertIn("\nEmptied: bills: 2 before, 0 after",said)
        self.assertNotIn("mptie",self.run_it(*here)[1])
        with patch.object(self.http,"get",return_value=httpx.Response(200,text="<html>")): code,said = self.run_it(*here)
        self.assertEqual(1,code); self.assertIn("nothing was sent",said)
    def test_a_sign_in_that_cannot_be_sent(self):
        for token in ("p\u00e4ss"*9,"two words","line\nbreak","\ud83c"):
            with patch.object(self.http,"post",side_effect=AssertionError): code,said = self.run_it("--url","http://localhost",token=token)
            self.assertEqual(1,code); self.assertIn("ATLAS_OWNER_TOKEN holds a space or a character",said); self.assertNotIn(token,said)
    def test_a_record_changed_in_atlas_is_found(self):
        real = self.http.get
        def later(path,**kw): self.sql("UPDATE ledger_transactions SET cents=cents+1 WHERE seq=7"); return real(path,**kw)
        with patch.object(self.http,"get",later),self.assertRaisesRegex(ledger_import.Problem,"^Stored, but not verified. Run it again.*not hold the same records:\ntransactions: 1 different"): self.bring()
    def test_a_lost_or_strange_answer_to_the_import(self):
        """LEDGER-4. Nobody knows then whether it was stored, unless it was refused or never sent."""
        def fail(error):
            with patch.object(self.http,"post",side_effect=error): return self.run_it("--url","http://localhost")
        for error in (httpx.ReadTimeout("x"),httpx.RemoteProtocolError("x"),httpx.WriteError("x")): code,said = fail(error); self.assertEqual(1,code); self.assertIn("Nobody knows whether Atlas stored",said)
        code,said = fail(httpx.ConnectError("x")); self.assertEqual(1,code); self.assertIn("Nothing was sent",said)
        for status,text in ((200,"<html>"),(200,'{"ok":true}'),(200,"[]"),(200,'{"result":["x"],"changes":[]}'),(200,'{"result":"replaced"}'),(502,"bad gateway"),(500,'{"detail":"x"}')):
            with patch.object(self.http,"post",return_value=httpx.Response(status,text=text)): code,said = self.run_it("--url","http://localhost")
            self.assertEqual(1,code); self.assertIn("Nobody knows whether Atlas stored",said)
    def test_stored_but_not_verified(self):
        """LEDGER-4. After the records are in, trouble with reading them back never reads as a failed import."""
        for trouble in (dict(side_effect=httpx.ReadTimeout("x")),dict(side_effect=httpx.ConnectError("x")),*(dict(return_value=httpx.Response(status,text=text)) for status,text in
                ((500,"x"),(401,'{"detail":"x"}'),(200,"<html>"),(200,"[]"),(200,"{}"),(200,'{"records":7}'),(200,'{"records":"["}'),(200,'{"records":"[]"}'),(200,'{"records":"{\\"finance-data\\":[]}"}')))):
            with patch.object(self.http,"get",**trouble): code,said = self.run_it("--url","http://localhost")
            self.assertEqual(1,code); self.assertIn("Stored, but not verified. Run it again",said); self.assertNotIn("Traceback",said)
        code,said = self.run_it("--url","http://localhost"); self.assertEqual(0,code); self.assertIn("Nothing was added",said)
    def test_only_a_safe_address(self):
        for url,ok in {"https://atlas.example":1,"http://localhost:8080":1,"http://127.0.0.1:1":1,"http://atlas.example":0,"http://localhost.example":0,"http://localhost:x":0,"":0}.items(): self.assertEqual(bool(ok),ledger_import.safe(url),url)

if __name__=="__main__": unittest.main()
