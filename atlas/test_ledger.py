"""FIN-01: the older finance app's records are kept exactly. Everything here is made up. apps/finance/older-records.json was
written by that app's own code on made-up input."""
import copy, json, os, shutil, sqlite3, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase, lasting
import app, ledger, recovery
import ledger_shape as shape

FILE = Path(__file__).parent.parent/"apps/finance/older-records.json"
RAW = json.loads(FILE.read_text(encoding="utf-8")) if FILE.is_file() else None
OLDER = RAW and shape.leave_out(RAW)[0]      # as the import sends it
ANALYSIS = os.environ.get("ATLAS_OLDER_ANALYSIS")   # read here, because a test starts without Atlas settings
DATA,RULES = "finance-data","analysis-settings"
def one(**more):
    """The smallest set of files, with one transaction."""
    t = dict(dict(id="t1",accountId="a1",amount="12.34",date="2026-12-28",description="Made up"),**more)
    return {DATA:dict(accounts={},transactions={"t1":{k:v for k,v in t.items() if v is not ...}})}

class Shape(unittest.TestCase):
    def test_the_sign_is_turned_once_each_way(self):
        """LEDGER-1. Checked against the numbers themselves, so turning it twice cannot pass."""
        for there,here in (("12.34",-1234),("-1500.55",150055),("0",0),("100",-10000),("-0.07",7)):
            rows,kept = shape.lay(one(amount=there))
            self.assertEqual((here,{}),(rows["transactions"][0]["cents"],rows["transactions"][0]["extra"]))
            self.assertEqual(there,shape.build(rows,kept)[DATA]["transactions"]["t1"]["amount"])
    def test_a_balance_keeps_its_sign(self):
        files = one(); files[DATA].update(accounts={"a1":dict(id="a1",ledger="-310.86",available=None)},cardBalanceSnapshots=[dict(accountId="a1",rawBalance=-310.86)])
        rows,_ = shape.lay(files)
        self.assertEqual((-31086,None,-31086),(rows["accounts"][0]["balance_cents"],rows["accounts"][0]["available_cents"],rows["card balances"][0]["cents"]))
    def test_exact_or_refused(self):
        """LEDGER-2."""
        for value,n in ((12.34,1234),(0.29,29),(1.1,110),("12.50",1250),("1.10000",110),(9007199254740.99,900719925474099),("-0",0),(None,None),("",None)): self.assertEqual(n,shape.cents(value),value)
        for value in (1.005,.1+.2,"1.001","1."+"0"*40+"1","1,234.50","$5","(5.00)","1e3",1e16,"12.",".5"," 5","5 ","٥","NaN",float("inf"),True,[],{}):
            with self.assertRaises(shape.Problem,msg=str(value)): shape.cents(value)
        for n in range(-100000,100000,7): self.assertEqual(n,shape.cents(shape.number(n)))
    def test_a_bad_record_is_named_by_place_only(self):
        """LEDGER-4."""
        for change in (dict(amount="9.876"),dict(amount=...),dict(amount=None),dict(amount=""),dict(date="2026-02-30"),dict(date="12/28/2026"),dict(date=...),dict(accountId=...),dict(accountId=7),dict(id="other"),dict(id="")):
            with self.assertRaisesRegex(shape.Problem,"^Number 1 of the transactions: ") as seen: shape.lay(one(**change))
            for private in ("9.876","t1","Made up"): self.assertNotIn(private,str(seen.exception))
    def test_forms_that_are_not_the_older_apps(self):
        for files in ([],{},{RULES:{}},{DATA:[]},{DATA:{}},{DATA:dict(accounts={},transactions=[])},{**one(),"other":{}},{**one(),RULES:dict(rules={})},{**one(),RULES:dict(overrides=dict(t1=1))},{**one(),RULES:dict(manualBills=["x"])}):
            with self.assertRaises(shape.Problem,msg=str(files)): shape.lay(files)
        for text in ('{"a":1,"a":2}','{"a":NaN}','{"a"','',"["*100000):
            with self.assertRaises(shape.Problem): shape.load(text)
    def test_no_secret_is_taken(self):
        """LEDGER-5. In any file, at any depth, and without repeating it."""
        for bad in (dict(encryptedAccessUrl="made-up"),dict(x=[dict(access_token="made-up")]),dict(x=dict(clientSecret="made-up")),dict(password=1),dict(x="https://made:up@bank.example/x")):
            for file in (DATA,"projection-settings"):
                files = one(); files.setdefault(file,{})["more"] = bad
                with self.assertRaisesRegex(shape.Problem,"password, token or key") as seen: shape.lay(files)
                self.assertNotIn("made",str(seen.exception))
    def test_a_secret_is_found_however_it_is_written(self):
        names = "key privateKey secretKey tokens accessTokenValue passwordHash pwd authorization cookie sessionId access.token ACCESS-TOKEN a_p_i_k_e_y PWD Refresh\u00a0Token \uff54oken client_key pin userPin OTP connectionString".split(" ")+["access token"]
        texts = ("https://made-up-token@bank.example/x","see https://bank.example/?a=1&access_token=made-up","https://bank.example/%3Fapi%5Fkey%3Dmade-up","https://bank.example/cb#session=made-up","Bearer made-up-made-up-made-up-1","sent ghp_"+"madeup0"*5,'got {"access_token":"made-up"} back',r'{\"a\":1,\"client_secret\" : \"made-up\"}',
            "https://bank.example/cb%253Faccess_token%253Dmade-up","https%25253A%25252F%25252Fbank.example%25252F%25253Fpin%25253Dmade-up","bank.example/cb?x=1&token=made-up","localhost:80/?key=made-up","id AKIA"+"IOSFODNN7EXAMPLE","ASIA"+"2MADE4UP6KEY8ABC")
        spots = [("a field",lambda f,x:f[DATA]["accounts"].update(a9=dict(id="a9",**x))),("a deep field",lambda f,x:f[DATA].update(more=[dict(a=[[x]])])),("another file",lambda f,x:f.update({"budget-settings":dict(x)})),("a transaction",lambda f,x:f[DATA]["transactions"]["t1"].update(x)),("a list by ID",lambda f,x:f[DATA].update(institutions=dict(x)))]
        for spot,put in spots:
            for x in (*({n:"made-up"} for n in names),*({"note":t} for t in texts),*({t:dict(a=1)} for t in ("https://u:made-up@h",*texts))):
                files = one(); put(files,x)
                with self.subTest(spot=spot,x=x),self.assertRaisesRegex(shape.Problem,"password, token or key.*Its place is entry [0-9]") as seen: shape.lay(files)
                for private in ("made","ghp","a9"): self.assertNotIn(private,str(seen.exception))
    def test_ordinary_words_are_not_secrets(self):
        for text in ("TOKEN: ARCADE 12","Token of thanks, see https://bank.example/a:b@c","KEY FOB REPLACEMENT","Cookie Session 7, key=blue","PASSWORD CLUB: monthly","Bearer bond","WWW.SHOP.EXAMPLE/?ref=12&item=9","SQ *SECRET GARDEN","ASIAEXPRESSRESTAURANT","ASIANFOODMARKETINC00123","ASIANFOODMARKETS0012","EVENT TICKET #PASS=ADULT","H&M;KEYS=2","B&KEY=1","ST.LOUIS B&KEY=1","PIN PURCHASE","OTP BANK","CODE 25","100%25 KEY & CO",'THE "KEY" CLUB',"me@bank.example"):
            files = one(description=text,counterparty=text,note=text); files["transaction-overrides"] = {"t1":dict(note=text)}
            files[RULES] = dict(expenseCategories=[dict(id="secret-santa",label=text)],rules=[dict(id="r",match=text,classification="ignore")]); files["budget-settings"] = dict(categoryBudgets={"secret-santa":5,"key":1})
            files[DATA]["transactions"]["csv-9_Key_token4"] = dict(id="csv-9_Key_token4",accountId="a",amount="1",date="2026-12-30")
            self.assertTrue(shape.same(files,shape.build(*shape.lay(files))),text)
    def test_what_the_connection_said_is_left_out(self):
        files = one(); files[DATA].update(providerErrors=[dict(code="c",message="https://made-up@h"),dict(code="d")],institutions={"i1":dict(id="i1",name="N",organizationUrl="https://h")}); before = copy.deepcopy(files)
        with self.assertRaises(shape.Problem): shape.lay(files)
        out,left = shape.leave_out(files)
        self.assertEqual(([dict(code="c"),dict(code="d")],{"i1":dict(id="i1",name="N")},[1,1],before),(out[DATA]["providerErrors"],out[DATA]["institutions"],list(left.values()),files)); shape.lay(out)
        files[DATA]["providerErrors"] = []
        with self.assertRaisesRegex(shape.Problem,"web addresses of banks, which are not records"): shape.lay(files)
    def test_too_deep_or_too_large(self):
        """LEDGER-2."""
        for text,words in (("["*41+"]"*41,"nested too deeply"),("["*900+"]"*900,"nested too deeply"),('{"a":'*200000,"nested too deeply|cannot be read"),("[1e400]","too large"),("[-1e999]","too large"),("[Infinity]","too large")):
            with self.assertRaisesRegex(shape.Problem,words): shape.load(text)
        shape.load("["*40+"]"*40)
    def test_another_order_is_a_difference(self):
        """LEDGER-3. With two loans of one kind the older app takes the first, so their order matters."""
        def files(turn):
            f = one(); f[DATA]["transactions"]["t0"] = dict(f[DATA]["transactions"]["t1"],id="t0"); f[DATA]["manualLoans"] = dict(b1={},a1={}); f["card-payment-decisions"] = {"x|1":{},"a|1":{}}
            if turn: at = turn[:-1] and f[turn[0]] or f; at[turn[-1]] = dict(reversed(at[turn[-1]].items()))
            return f
        for turn,words in (((DATA,"transactions"),"transactions: in another order"),((DATA,"manualLoans"),"finance-data: 1 other sections differ"),(("card-payment-decisions",),"card-payment-decisions: in another order")):
            self.assertEqual([words],shape.differences(files(()),files(turn)))
        self.assertEqual([],shape.differences(files(()),shape.build(*shape.lay(files(())))))
    def test_what_has_no_column_is_kept(self):
        """LEDGER-3."""
        files = one(description="half \ud83d",note="  spaces ",split=[dict(cents=1)],hidden=True,amount="12.50",category=7,status=None,**{"__proto__":1}); files[DATA]["future"] = dict(a=[1,1.0,None])
        files[RULES] = dict(expenseCategories=[dict(id="x",label="X",builtIn=False),dict(label="no id"),dict(id=None)],manualBills=[dict(id="b",name="B",amount=5,dueDay=31.5),dict(amount="5.10",dueDay=True)],overrides={"gone":"ignore"})
        files["transaction-overrides"] = {"gone":dict(note="",id="odd",assistantEdit=dict(previous={}))}
        rows,kept = shape.lay(json.loads(shape.write(files)))
        back = shape.build(json.loads(shape.write(rows)),kept)
        self.assertTrue(shape.same(files,back)); self.assertEqual([],shape.differences(files,back))
    def test_a_missing_section_is_not_an_empty_one(self):
        for doc in ({},dict(rules=[]),dict(rules=[],overrides={})):
            files = {**one(),RULES:doc}; self.assertTrue(shape.same(files,shape.build(*shape.lay(files))))
    def test_every_difference_is_found(self):
        a = {**one(),RULES:dict(rules=[dict(id="r",match="m",classification="ignore")],rollingDays=30)}
        for change,words in ((lambda f:f[DATA]["transactions"]["t1"].update(amount=12.34),"transactions: 1 different"),(lambda f:f[DATA]["transactions"].clear(),"transactions: 1 not in Atlas"),
                (lambda f:f[RULES]["rules"].append({}),"rules: 1 only in Atlas"),(lambda f:f[RULES].update(rollingDays=31),"analysis-settings: 1 other sections differ"),(lambda f:f[RULES].pop("rules"),"rules: 1 not in Atlas"),(lambda f:f.pop(RULES),"analysis-settings: not in Atlas")):
            b = copy.deepcopy(a); change(b); self.assertIn(words,shape.differences(a,b))
        self.assertEqual([],shape.differences(a,copy.deepcopy(a)))

class Saved(unittest.TestCase):
    """SPEED-02: a save writes only what differs and leaves what a complete rewrite would have left."""
    def setUp(self): self.c = sqlite3.connect(":memory:"); self.addCleanup(self.c.close); ledger.tables(self.c)
    def all(self,c): return [c.execute(f"SELECT * FROM {t} ORDER BY {'rowid' if t=='ledger_kept' else 'part,seq'}").fetchall() for t in (*shape.TABLES,"ledger_kept")]
    def wrote(self,files): before = self.c.total_changes; ledger.keep(self.c,*shape.lay(files)); return self.c.total_changes-before
    def test_only_what_differs_is_written(self):
        """QUICK-1 and QUICK-2."""
        files = one(); rows = files[DATA]["transactions"]; rows.update({f"t{n}":dict(rows["t1"],id=f"t{n}") for n in range(2,40)})
        files[RULES] = dict(rules=[dict(id=str(n),match="m",classification="ignore") for n in range(3)],overrides=dict(t1="ignore",t2="ignore")); files["transaction-overrides"] = dict(t3=dict(note="n"))
        def turned(f,*keys):
            at = f[DATA]["transactions"]; order = list(at); a,b = map(order.index,keys); order[a],order[b] = order[b],order[a]; f[DATA]["transactions"] = {k:at[k] for k in order}
        steps = [(None,lambda f:None),(0,lambda f:None),(2,lambda f:f[DATA]["transactions"]["t5"].update(amount="9.99")),(2,lambda f:f[DATA]["transactions"]["t5"].update(split=[1])),(1,lambda f:f[DATA]["transactions"].update(t99=dict(rows["t1"],id="t99"))),
            (1,lambda f:f[DATA]["transactions"].pop("t99")),(4,lambda f:turned(f,"t3","t30")),(None,lambda f:f[DATA]["transactions"].pop("t1")),(1,lambda f:f[RULES]["overrides"].pop("t2")),(None,lambda f:f[RULES].pop("rules")),
            (None,lambda f:f[RULES].update(rules=[dict(match="m")],overrides={})),(None,lambda f:f.pop("transaction-overrides")),(None,lambda f:f.update({"budget-settings":dict(monthlySpendLimit=1)})),(None,lambda f:f.update({RULES:f.pop(RULES)})),(None,lambda f:f[DATA].update(transactions={}))]
        for n,(most,step) in enumerate(steps):
            step(files)
            with self.subTest(n):
                wrote = self.wrote(files); self.assertTrue(most is None or wrote==most,wrote)
                whole = sqlite3.connect(":memory:"); ledger.tables(whole); ledger.keep(whole,*shape.lay(files)); self.assertEqual(self.all(whole),self.all(self.c)); whole.close()
                self.assertEqual([],shape.differences(files,ledger.held(self.c))); self.assertEqual(list(files),list(ledger.held(self.c)))
    def test_a_remembered_answer_is_the_same_answer(self):
        """QUICK-4."""
        found = "see https://bank.example/?a=1&access_token=made-up"
        for text in (found,"Paper shop","x"*shape.SHORT+found):
            self.assertEqual([shape.shaped.judge(text)]*3,[shape.shaped(text) for _ in range(3)],text[:20])
        for ask in (shape.shaped,shape.named): held = ask.kept.cache_info().currsize; ask("y"*(shape.SHORT+1)); self.assertEqual(held,ask.kept.cache_info().currsize,"A long text is not remembered")
    def test_rows_of_a_section_that_is_no_more_go(self):
        """QUICK-2. One would hold the ID that a record of today needs."""
        for part in ("older","accounts"):
            self.wrote(one()); self.c.execute("UPDATE ledger_transactions SET part=?",(part,)); self.wrote(one())
            self.assertEqual([("transactions","t1")],self.c.execute("SELECT part,id FROM ledger_transactions").fetchall())
    def test_same(self):
        for a,b,is_ in ((1,1,True),(1,1.0,False),(1,True,False),("1",1,False),("a","a",True),(0.0,-0.0,False),(None,None,True),(dict(a=1,b=2),dict(b=2,a=1),True),([1],[1.0],False),(10**30,10**30,True)): self.assertIs(is_,shape.same(a,b),(a,b))

@unittest.skipUnless(OLDER,"needs apps/finance/older-records.json, which the image leaves out")
class Kept(ApiCase):
    def bring(self,files=OLDER,**more): return self.ok("owner","ledger/import",records=shape.write(files),**more)
    def back(self): return json.loads(self.get("owner","ledger/records")["records"])
    def rows(self): return sum(self.sql(f"SELECT count(*) FROM {t}")[0][0] for t in (*shape.TABLES,"ledger_kept"))

    def test_the_older_apps_own_records_come_back(self):
        """LEDGER-1 and LEDGER-3, on what that app's own code wrote."""
        r = self.bring(); self.assertEqual("imported",r["result"]); self.assertEqual((4,62,1,4),tuple(r["records"][k] for k in ("accounts","transactions","card balances","edits")))
        back = self.back(); self.assertTrue(shape.same(OLDER,back)); self.assertEqual(list(OLDER[DATA]["transactions"]),list(back[DATA]["transactions"]))
        there = OLDER[DATA]["transactions"]
        for id,cents in self.sql("SELECT id,cents FROM ledger_transactions"): self.assertEqual(round(float(there[id]["amount"])*100),-cents)
        # Money in and out by day, by the finance package's rule.
        self.assertEqual([(150055,)],self.sql("SELECT cents FROM ledger_transactions WHERE day='2026-12-04'"))
        self.assertEqual([("ignore",)],self.sql("SELECT m.value FROM ledger_marks m JOIN ledger_transactions t ON t.id=m.id WHERE t.description='Fee waived'"))
    def test_once(self):
        """LEDGER-4."""
        self.bring(); before = self.rows()
        self.assertEqual(("same",[]),tuple(self.bring()[k] for k in ("result","changes"))); self.assertEqual(before,self.rows())
        first = self.post("owner","ledger/import",rid="again",records=shape.write(OLDER)); again = self.post("owner","ledger/import",rid="again",records=shape.write(OLDER))
        self.assertEqual((200,first.json()),(again.status_code,again.json()))
    def test_all_or_nothing(self):
        bad = copy.deepcopy(OLDER); list(bad[DATA]["transactions"].values())[-1]["amount"] = "1.005"
        self.assertIn("Number 62 of the transactions",self.refused(422,"owner","ledger/import",records=shape.write(bad))); self.assertEqual(0,self.rows())
        self.bring(); held = self.rows()
        self.refused(422,"owner","ledger/import",records=shape.write(bad),replace=True); self.assertEqual(held,self.rows()); self.assertTrue(shape.same(OLDER,self.back()))
    def test_a_loss_while_keeping_is_noticed(self):
        """Every way back is read before the change counts, so a fault in keeping stores nothing."""
        real = ledger.keep
        for fault in ("UPDATE ledger_transactions SET cents=cents+1 WHERE seq=3","DELETE FROM ledger_edits WHERE seq=1","UPDATE ledger_kept SET data='{}' WHERE file='budget-settings'","UPDATE ledger_transactions SET seq=-seq"):
            with patch.object(ledger,"keep",lambda c,*a:(real(c,*a),c.execute(fault))): self.assertIn("unchanged",self.refused(422,"owner","ledger/import",records=shape.write(OLDER)),fault)
            self.assertEqual(0,self.rows())
    def test_a_copy_that_empties_the_core_is_refused(self):
        self.bring()
        for change,words in ((lambda f:f[DATA]["transactions"].clear(),"transactions: 62 before, 0 after"),(lambda f:f[DATA]["accounts"].clear(),"accounts: 4 before, 0 after"),(lambda f:f.pop("budget-settings"),"the file budget-settings")):
            f = copy.deepcopy(OLDER); change(f); self.assertIn(words,self.refused(409,"owner","ledger/import",records=shape.write(f),replace=True))
            self.assertTrue(shape.same(OLDER,self.back()))
        f = {DATA:dict(accounts={},transactions={})}; said = self.refused(409,"owner","ledger/import",records=shape.write(f),replace=True)
        for words in ("the file analysis-settings","accounts: 4 before","transactions: 62 before"): self.assertIn(words,said)
    def test_a_smaller_section_may_be_emptied_and_is_named(self):
        """Clearing the last reimbursement or bill is ordinary use."""
        self.bring(); f = copy.deepcopy(OLDER); f[DATA].update(expectedReimbursements={},manualLoans={}); f[DATA].pop("cardBalanceSnapshots"); f["transaction-overrides"].clear(); f["card-payment-decisions"].clear()
        f[RULES].update(dismissedBills=[],settledWorkCharges=[],manualBills=[]); f[RULES]["runway"].update(checks=[],items=[])
        r = self.bring(f,replace=True); self.assertEqual("replaced",r["result"]); self.assertTrue(shape.same(f,self.back()))
        self.assertEqual({"card balances: 1","edits: 4","bills: 2","finance-data expectedReimbursements: 1","finance-data manualLoans: 1","analysis-settings settledWorkCharges: 1","analysis-settings dismissedBills: 1","analysis-settings runway items: 1","analysis-settings runway checks: 1","card-payment-decisions: 1"},{x.removesuffix(" before, 0 after") for x in r["emptied"]})
        self.assertEqual([],self.bring(f,replace=True)["emptied"])
    def test_the_same_records_in_another_order_are_another_copy(self):
        self.bring(); f = copy.deepcopy(OLDER); f[DATA]["transactions"] = dict(reversed(f[DATA]["transactions"].items()))
        self.assertIn("another order",self.refused(409,"owner","ledger/import",records=shape.write(f)))
        self.bring(f,replace=True); self.assertEqual(list(f[DATA]["transactions"]),list(self.back()[DATA]["transactions"]))
    def test_atlas_itself_refuses_what_the_command_would(self):
        for text,words in (('{"finance-data":{"accounts":{},"transactions":{},"x":1e400}}',"too large"),('{"finance-data":'+"["*900+"]"*900+"}","nested too deeply"),(shape.write(RAW),"not records"),('{"finance-data":{"accounts":{},"transactions":{},"x":{"private key":"y"}}}',"password, token or key")):
            self.assertIn(words,self.refused(422,"owner","ledger/import",records=text))
        self.assertEqual(0,self.rows())
    def test_a_failure_while_writing_leaves_what_was_there(self):
        self.bring(); newer = copy.deepcopy(OLDER); newer[RULES]["rollingDays"] = 31
        self.sql("CREATE TRIGGER stop BEFORE INSERT ON ledger_kept BEGIN SELECT RAISE(ABORT,'made up'); END")
        with self.assertRaises(Exception): self.post("owner","ledger/import",records=shape.write(newer),replace=True)
        self.sql("DROP TRIGGER stop"); self.assertTrue(shape.same(OLDER,self.back()))
    def test_a_newer_copy_only_when_told(self):
        self.bring(); newer = copy.deepcopy(OLDER); t = newer[DATA]["transactions"]; gone = next(iter(t)); t.pop(gone); t["new"] = dict(id="new",accountId="a",amount="1",date="2026-12-30")
        said = self.refused(409,"owner","ledger/import",records=shape.write(newer))
        for words in ("transactions: 1 not in Atlas","transactions: 1 only in Atlas"): self.assertIn(words,said)
        self.assertTrue(shape.same(OLDER,self.back()))
        self.assertEqual("replaced",self.bring(newer,replace=True)["result"]); self.assertTrue(shape.same(newer,self.back()))
    def test_only_the_owner(self):
        """LEDGER-6."""
        self.bring(); self.scoped("helper","read","task","memory","home","report"); self.scoped("checker","read","review"); self.scoped("maker","worker")
        for who in ("helper","checker","maker"):
            for path in ("ledger","ledger/records"): self.get(who,path,403)
            self.refused(403,who,"ledger/import",records="{}")
        self.assertEqual(401,self.http.get("/v1/ledger/records").status_code)
    def test_history_holds_counts_only(self):
        self.bring(); newer = copy.deepcopy(OLDER); newer[DATA]["transactions"].popitem(); self.refused(409,"owner","ledger/import",records=shape.write(newer)); self.bring(newer,replace=True)
        text = lasting(str(self.sql("SELECT * FROM audit"))+str(self.sql("SELECT * FROM request_log"))+json.dumps(self.get("owner","ledger")))
        for private in ("Corner","1500","150055","TRN-","Example Bank","Made-up car"): self.assertNotIn(private,text)
        self.assertIn("ledger:import",text)
    def test_a_recovery_copy_keeps_them(self):
        """LEDGER-8."""
        self.bring(); to = self.path+".copy"; recovery.check(self.path,to)
        self.path = to; os.environ["ATLAS_DB"] = self.path; self.assertTrue(shape.same(OLDER,self.back()))
    def test_nothing_imported_yet(self):
        self.assertEqual({},self.back()); self.assertEqual({},self.get("owner","ledger")["records"])

    @unittest.skipUnless(ANALYSIS and shutil.which("node"),"needs Node and ATLAS_OLDER_ANALYSIS, the path of a copy of the older app's analysis.js, which is not part of Atlas")
    def test_the_older_calculations_give_the_same_answers(self):
        """LEDGER-7."""
        def answers(files):
            with tempfile.TemporaryDirectory() as d:
                given = Path(d)/"records.json"; given.write_text(shape.write(files),encoding="utf-8")
                done = subprocess.run(["node",str(Path(__file__).with_name("analysis_check.cjs")),ANALYSIS,str(given)],capture_output=True,timeout=60,env={**os.environ,"TZ":"UTC"})
                self.assertEqual(0,done.returncode,done.stderr.decode()); return json.loads(done.stdout)
        self.bring(); before,after = answers(RAW),answers(self.back())
        self.assertEqual(before,after)
        self.assertEqual((3001.1,1152.05),tuple(before["spending"]["totals"][k] for k in ("income","spending"))); self.assertTrue(before["bills"]["detected"])
        # The check can fail: the sign the wrong way round gives other answers.
        turned = self.back()
        for t in turned[DATA]["transactions"].values(): t["amount"] = str(-float(t["amount"]))
        self.assertNotEqual(before,answers(turned))

if __name__=="__main__": unittest.main()
