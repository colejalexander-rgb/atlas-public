"""INCOME-05: the government's surplus auctions, against a pretend service. Every lot, person and key here is made up."""
import asyncio, gzip, io, json, logging, os, stat, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch
import httpx
from api_case import ApiCase, lasting
import auctions, core, recovery

TODAY = "2026-12-30"
KEY = "MadeUpKey"+"0"*31
def made(number,**change):
    """A lot as the service's own pages describe it, with the officials it names."""
    return {**dict(SaleNo="51QSMADE27001",LotNo=number,ItemName=f"Made-up bench {number}",AucStartDt="2026-12-20",AucEndDt="2027-01-05",PropertyAddr1="SECRET DEPOT",
        PropertyAddr2="",PropertyAddr3="1 SECRET ROAD",PropertyCity="SAMPLETON",PropertyState="ZZ",PropertyZip="00000",AuctionStatus="A",BiddersCount=2,HighBidAmount="125.50",
        Reserve=0,AucIncrement=5.0,ContractOfficer="SECRET PERSON",COEmail="secret@agency.example",COPhone="5550100",Instruction1="CALL SECRET PERSON",AgencyName="Made-up agency",
        LotInfo=[dict(LotSequence=1,LotDescript="SECRET TEXT")],ItemDescURL=f"https://gsaauctions.gov/auctions/preview/{number}",ImageURL="https://gsaauctions.gov/x.jpg"),**change}
ONE = "51QSMADE27001-1"

class Case(ApiCase):
    def setUp(self):
        super().setUp(); self.on(TODAY); self.asked,self.rows,self.reply,self.texts = [],[made(1)],None,[]
        p = patch.object(auctions,"TRANSPORT",httpx.MockTransport(self.pretend)); p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.done)      # runs first: nothing is still being written when the database goes
    def pretend(self,request):
        self.asked.append(request); r = self.reply(request) if self.reply else httpx.Response(200,text=json.dumps(dict(Results=self.rows)))
        return httpx.Response(r.status_code,headers=r.headers,stream=httpx.ByteStream(r.read()))      # not read yet, as a real one
    def test_a_packed_answer_is_not_unpacked(self):
        packed = gzip.compress(json.dumps(dict(Results=self.rows)).encode())
        class Raw(httpx.Response):
            def read(self): return packed
        self.reply = lambda r:Raw(200,headers={"Content-Encoding":"gzip"},stream=httpx.ByteStream(packed))
        with self.assertRaisesRegex(auctions.Trouble,"could not be read"): auctions.fetch(KEY)
        self.assertEqual("identity",self.asked[-1].headers["accept-encoding"])
    def done(self):
        if auctions._thread: auctions._thread.join(20); self.assertFalse(auctions._thread.is_alive())
    def on(self,today): self.clock = datetime.fromisoformat(today+"T12:00:00+00:00").timestamp()
    def view(self,today=TODAY): r = self.get("owner",f"auctions?today={today}"); self.texts.append(json.dumps(r)); return r
    def act(self,path,code=200,**body):
        r = self.post("owner","auctions/"+path,**body); self.texts.append(r.text); self.assertEqual(code,r.status_code,r.text); self.done(); return r.json()
    def rules(self,**change): return self.act("rules",**{**dict(revision=self.view()["rules"]["revision"],states=["ZZ"]),**change})
    def read(self,code=200): self.clock += auctions.PAUSE; self.act("read",code); return self.view()
    def begin(self,*rows,**rules): self.rows = list(rows) or self.rows; self.rules(**rules); self.act("key",key=KEY); return self.view()
    def names(self,part="shortlist",**more): return [l["name"] for l in self.view(**more)[part]]

class Key(Case):
    def test_nothing_is_asked_without_a_key(self):
        """AUCTION-1."""
        self.assertFalse(self.view()["on"]); self.act("read",409); auctions.tick(); self.done(); self.assertEqual([],self.asked)
        for bad in ("short","x"*200,"a key with spaces in it, long","https://example.com/aaaaaaaaaaaaaaaaaaaa"): self.act("key",422,key=bad)
        self.assertFalse(auctions.file().exists()); self.assertEqual([],self.asked)
    def test_the_key_is_kept_apart_and_never_shown(self):
        """AUCTION-1 and AUCTION-2."""
        out,err,log = io.StringIO(),io.StringIO(),io.StringIO(); handler = logging.StreamHandler(log); logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler,handler)
        with redirect_stdout(out),redirect_stderr(err):
            self.begin(); self.act("key",409,key=KEY)
            self.reply = lambda r:httpx.Response(403,text=KEY); self.read()
            self.reply = lambda r:1/0; self.read()
        self.assertIn("The read failed",self.view()["last"]["why"])
        if os.name!="nt": self.assertEqual(0o600,stat.S_IMODE(auctions.file().stat().st_mode))
        copy = self.path+".copy"; recovery.check(self.path,copy)
        for held in (Path(self.path).read_bytes().decode("latin-1"),Path(copy).read_bytes().decode("latin-1"),out.getvalue(),err.getvalue(),log.getvalue(),*self.texts): self.assertNotIn(KEY,held)
        for r in self.asked: self.assertEqual((auctions.ADDRESS+"?format=JSON",KEY),(str(r.url),r.headers["x-api-key"])); self.assertNotIn("ZZ",str(r.url)+str(r.headers))
    def test_forgetting_stops_the_reading_and_keeps_the_lots(self):
        """AUCTION-1."""
        self.begin(); self.act("forget"); self.assertFalse(auctions.file().exists())
        self.on("2027-01-01"); auctions.tick(); self.done(); self.assertEqual(1,len(self.asked)); now = self.view()
        self.assertEqual((False,1),(now["on"],now["counts"]["shortlist"])); self.act("forget")
    def test_a_read_that_was_under_way_stores_nothing_after_forgetting(self):
        def late(r): auctions.file().unlink(); return httpx.Response(200,json=dict(results=self.rows))
        self.reply = late; now = self.begin(); self.assertEqual((None,None,[]),(now["good"],now["last"],now["shortlist"]))
    def test_a_damaged_file_means_no_key(self):
        for text in ("{broken","[]",'{"key":5}','{"key":""}'): auctions.file().write_text(text); self.assertIsNone(auctions.key())
    def test_only_the_owner(self):
        """AUCTION-7."""
        self.scoped("helper","read","task","memory","home","report"); self.scoped("maker","worker"); self.scoped("checker","read","review")
        calls = (("key",dict(key=KEY)),("forget",{}),("read",{}),("rules",dict(revision=1,states=[])),("aside",dict(id="a",aside=True)))
        for who in ("helper","maker","checker"):
            self.get(who,f"auctions?today={TODAY}",403)
            for path,body in calls: self.refused(403,who,"auctions/"+path,**body)
        self.assertEqual(401,self.http.get(f"/v1/auctions?today={TODAY}").status_code)
        for path,body in calls: self.assertEqual(401,self.http.post("/v1/auctions/"+path,json=dict(body,request_id="x")).status_code)
        self.assertEqual([],self.asked)

class Reading(Case):
    def test_how_often(self):
        """AUCTION-3."""
        self.begin(); self.act("read",429); start = self.clock
        for _ in range(7): self.read()
        self.read(429); self.assertEqual(8,len(self.asked))
        self.clock = start+auctions.DAY-1; auctions.tick(); self.done(); self.assertEqual(8,len(self.asked))      # eight in one day already
        self.clock = start+auctions.DAY+1; auctions.tick(); self.done(); auctions.tick(); self.done(); self.assertEqual(9,len(self.asked))
        self.clock += auctions.EVERY-1; auctions.tick(); self.done(); self.assertEqual(9,len(self.asked))
        self.clock += 1; auctions.tick(); self.done(); self.assertEqual(10,len(self.asked))
    def test_a_clock_set_back_does_not_stop_it(self):
        self.begin(); self.clock -= 40*auctions.DAY; auctions.tick(); self.done(); self.assertEqual(2,len(self.asked))
    def test_slowing_down(self):
        """AUCTION-3."""
        for said,seconds in (("",3600),("5",3600),("7200",7200),("999999999",86400),("Wed, 30 Dec",3600),("date",5*3600+1)):
            with self.subTest(said):
                self.act("forget"); self.clock += 2*auctions.DAY; self.reply = lambda r:httpx.Response(429,headers={"Retry-After":format_datetime(datetime.fromtimestamp(self.clock+5*3600,timezone.utc),usegmt=True) if said=="date" else said}); self.act("key",key=KEY)
                now = self.view(); self.assertIn("slow down",now["last"]["why"]); self.assertEqual(auctions.moment(self.clock+seconds),now["read_from"])
                self.clock += seconds-1; self.act("read",429); self.clock += 1; self.reply = None; self.act("read"); self.assertTrue(self.view()["last"]["ok"])
    def test_a_wait_outlasts_the_key_but_not_a_wrong_clock(self):
        """AUCTION-3."""
        def late(r): auctions.remove(); return httpx.Response(429,headers={"Retry-After":"7200"})
        self.reply = late; self.begin(); self.reply = None; self.clock += 3600; self.act("key",key=KEY); self.assertEqual(1,len(self.asked))
        self.clock += 3600; auctions.tick(); self.done(); self.assertEqual(2,len(self.asked))
        self.clock += 400*auctions.DAY; self.reply = lambda r:httpx.Response(429); self.read(); self.reply = None
        self.on(TODAY); self.clock += 3*auctions.DAY; auctions.tick(); self.done(); self.assertEqual(4,len(self.asked)); self.assertTrue(self.view()["last"]["ok"])
    def test_a_new_key_is_tried_as_soon_as_it_may(self):
        """AUCTION-1."""
        self.reply = lambda r:httpx.Response(403); self.begin(); self.act("forget"); self.reply = None; self.clock += 120; now = self.act("key",key=KEY[::-1])
        self.assertIsNone(now["last"]); auctions.tick(); self.done(); self.assertEqual(1,len(self.asked))
        self.clock += auctions.PAUSE; auctions.tick(); self.done(); self.assertTrue(self.view()["last"]["ok"]); self.assertEqual(KEY[::-1],self.asked[1].headers["x-api-key"])
        self.clock += auctions.PAUSE; auctions.tick(); self.done(); self.assertEqual(2,len(self.asked))
    def test_a_thread_that_cannot_start(self):
        self.begin(); self.clock += auctions.EVERY
        with patch.object(auctions.threading.Thread,"start",side_effect=RuntimeError("made up")): self.assertRaises(RuntimeError,auctions.tick)
        self.assertFalse(self.view()["running"]); self.assertTrue(self.read()["last"]["ok"])
    def test_a_key_is_stored_with_its_note_or_not_at_all(self):
        with patch.object(auctions,"note",side_effect=RuntimeError("made up")): self.assertRaises(RuntimeError,self.post,"owner","auctions/key",key=KEY)
        self.assertIsNone(auctions.key())
        with patch.object(auctions.os,"replace",side_effect=PermissionError("made up")): self.act("key",503,key=KEY)
        self.assertIsNone(auctions.key()); self.assertEqual([],self.sql("SELECT * FROM audit WHERE action='auctions:key'")); self.assertEqual([],self.asked)
    def test_no_redirect_is_followed(self):
        """AUCTION-2."""
        self.reply = lambda r:httpx.Response(302,headers={"Location":"https://evil.example/"}); now = self.begin()
        self.assertEqual(1,len(self.asked)); self.assertIn("(302)",now["last"]["why"])
    def test_an_answer_that_is_no_good_changes_nothing(self):
        """AUCTION-5."""
        self.begin(made(1),made(2)); before = self.sql("SELECT * FROM income_lots"),self.view()["good"]
        def slow(r): raise httpx.ConnectTimeout("made up "+KEY)
        for reply,words in ((httpx.Response(500),"(500)"),(httpx.Response(401),"refused the key"),(httpx.Response(200,text="<xml/>"),"could not be read"),(httpx.Response(200,text="["*100000),"could not be read"),
                (httpx.Response(200,json=dict(results=[])),"no auctions at all"),(httpx.Response(200,json=dict(other=1)),"no list"),(httpx.Response(200,json=3),"no list"),
                (httpx.Response(200,json=dict(results=[made(1),{},None])),"Most of the auctions"),(httpx.Response(200,content=b" "*(auctions.MOST+1)),"too large"),(slow,"could not be reached")):
            with self.subTest(words):
                self.clock += 2*auctions.DAY; self.reply = reply if callable(reply) else lambda r,x=reply:x; now = self.read()
                self.assertFalse(now["last"]["ok"]); self.assertIn(words,now["last"]["why"]); self.assertIn("No record was changed",now["last"]["why"])
                self.assertEqual(before,(self.sql("SELECT * FROM income_lots"),now["good"]))
    def test_a_store_that_fails_changes_nothing(self):
        """AUCTION-5."""
        self.begin(); self.rows = [made(2)]; real = auctions.keep
        def broken(c,data):
            if "good" in data and data["good"]["at"]==self.clock: raise RuntimeError
            real(c,data)
        with patch.object(auctions,"keep",broken),redirect_stderr(io.StringIO()): now = self.read()
        self.assertIn("could not store",now["last"]["why"]); self.assertEqual(["Made-up bench 1"],self.names()); self.assertFalse(now["running"])
    def test_what_is_kept(self):
        """AUCTION-4."""
        now = self.begin(made(1),made(2,PropertyState="YY"),made(3,PropertyState="YY",AuctionStatus="P"),made(4,PropertyState="XX"))
        self.assertEqual([(ONE,"Made-up bench 1","SAMPLETON","ZZ","open","2026-12-20","2027-01-05",12550,2,0,500,"https://gsaauctions.gov/auctions/preview/1")],
            [tuple(l[f] for f in auctions.FIELDS) for l in now["shortlist"]])
        self.assertEqual(dict(listed=4,kept=1,added=1,unread=0,by_state=dict(XX=1,YY=1,ZZ=1)),{k:v for k,v in now["good"].items() if k!="at"})
        held = lasting(Path(self.path).read_bytes().decode("latin-1"))
        for private in ("SECRET","secret@","5550100","bench 2"): self.assertNotIn(private,held)
    def test_a_lot_that_cannot_be_read_is_left_out(self):
        """AUCTION-5."""
        bad = [made(9,**c) for c in (dict(SaleNo="a b"),dict(LotNo=None),dict(ItemName=" "),dict(PropertyState="ZZZ"),dict(AuctionStatus="Q"),dict(AucEndDt="soon"),dict(AucEndDt="2026-02-30"),
            dict(HighBidAmount="NaN"),dict(HighBidAmount=-1),dict(HighBidAmount="1e99"),dict(HighBidAmount=[]),dict(BiddersCount="many"),dict(ItemName="\ud800"),dict(ItemName=True))]+[{k:v for k,v in made(9).items() if k!=gone} for gone in ("AuctionStatus","AucEndDt","HighBidAmount")]
        for b in bad: self.assertRaises(auctions.BAD,lambda b=b:json.dumps(auctions.lot(b),ensure_ascii=False).encode())
        now = self.begin(*(made(n) for n in range(1,20)),*bad); self.assertEqual((17,19),(now["good"]["unread"],now["good"]["kept"]))
    def test_a_field_that_is_gone_is_no_answer(self):
        """AUCTION-5. A bid that is not there must not pass for no bid."""
        for gone in ("AuctionStatus","AucEndDt","HighBidAmount"):
            with self.subTest(gone): self.rows = [{k:v for k,v in made(n).items() if k!=gone} for n in (1,2)]; self.assertRaises(auctions.Trouble,auctions.read,self.rows)
    def test_a_lot_that_cannot_be_read_once_is_not_over(self):
        """AUCTION-5 and AUCTION-6."""
        self.begin(*(made(n) for n in range(1,6))); self.rows = [made(1,AucEndDt="TBD"),made(2),made(3)]; now = self.read()
        self.assertEqual({"Made-up bench 4","Made-up bench 5"},{l["name"] for l in now["over"]}); self.assertEqual(3,now["counts"]["shortlist"])
        self.rows = [made(2),made(None),made(3)]; self.assertEqual(3,self.read()["counts"]["shortlist"])      # which lot it is cannot be told, so none is over
        self.rows = [made(n) for n in range(1,6)]; self.assertEqual((5,0),tuple(self.read()["counts"][k] for k in ("shortlist","over")))
    def test_an_odd_row_spares_a_lot_for_a_day_only(self):
        """AUCTION-6."""
        for odd in (made("12A"),made(1,AuctionStatus="C",HighBidAmount=900)):
            with self.subTest(odd["LotNo"]):
                self.act("forget"); self.sql("DELETE FROM income_lots"); self.clock += 2*auctions.DAY; self.begin(made(1,AucEndDt=""),made(2)); self.rows = [odd,made(2)]
                self.clock += auctions.DAY-2*auctions.PAUSE; self.assertEqual(2,self.read()["counts"]["shortlist"])
                self.clock += auctions.PAUSE; now = self.read(); self.assertEqual((["Made-up bench 2"],["Made-up bench 1"]),tuple([l["name"] for l in now[k]] for k in ("shortlist","over")))
    def test_contact_details_in_a_text(self):
        """AUCTION-4."""
        for text,want in (("Truck, call 555-010-0199 or x@example.com now","Truck, call or now"),("Bench (555) 010-0199","Bench"),("Pump 1-555.010.0199","Pump"),("Lot 2027-123-4567 of 10, 6130-01-541-9930","Lot 2027-123-4567 of 10, 6130-01-541-9930")):
            self.assertEqual(want,auctions.lot(made(1,ItemName=text,PropertyCity=text))["name"]); self.assertEqual(want[:40].strip(),auctions.lot(made(1,PropertyCity=text))["city"])
    def test_other_ways_to_write_it(self):
        one = auctions.lot({**made(1,AucEndDt="01/05/2027 17:00",HighBidAmount="$1,250.00",AuctionStatus=" ",BiddersCount=None,LotNo="001",PropertyState="zz")})
        self.assertEqual((ONE,"2027-01-05",125000,"scheduled",0,"ZZ"),tuple(one[k] for k in ("id","ends","bid","status","bidders","state")))
        self.assertIsNone(auctions.lot(made(1,AucEndDt="",HighBidAmount=None))["bid"]); self.rows = [{k.lower():v for k,v in made(1).items()}]
        self.reply = lambda r:httpx.Response(200,json=self.rows); self.assertEqual(1,self.begin()["counts"]["shortlist"])
    def test_where_a_link_may_lead(self):
        """AUCTION-7."""
        for text,want in (("http://www.gsaauctions.gov/a?b=1","https://www.gsaauctions.gov/a?b=1"),("https://gsaauctions.gov.evil.example/",None),("https://evilgsa.gov/",None),("https://a"+"@gsa.gov/",None),
                ("javascript:alert(1)",None),("https://gsa.gov:81/",None),("https://evil.example\\"+"@gsa.gov/",None),("https://[bad/",None),(None,None)): self.assertEqual(want,auctions.link(text),text)

class Shortlist(Case):
    def test_plain_rules(self):
        """AUCTION-6."""
        self.begin(made(1,AucEndDt="2027-01-09"),made(2,HighBidAmount=300),made(3,ItemName="Made-up BOAT, old"),made(4,ItemName="Boathouse sign",HighBidAmount=None),made(5,AuctionStatus="P"),
            made(6,AucEndDt="2027-01-02",HighBidAmount="200"),made(7),made(8,AucEndDt=""),most_dollars=200,skip=["boat"])
        self.act("aside",id="51QSMADE27001-7",aside=True); now = self.view()
        self.assertEqual(["Made-up bench 6","Boathouse sign","Made-up bench 1","Made-up bench 8"],[l["name"] for l in now["shortlist"]]); self.assertEqual(["Made-up bench 7"],self.names("aside"))
        self.assertEqual(dict(shortlist=4,over=0,aside=1,not_open_yet=1,bid_too_high=1,skipped_words=1),now["counts"])
        self.read(); self.assertEqual(["Made-up bench 7"],self.names("aside"))      # a read does not bring it back
        self.act("aside",id="51QSMADE27001-7",aside=False); self.assertEqual(5,self.view()["counts"]["shortlist"]); self.act("aside",404,id="none",aside=True)
    def test_the_last_bid_seen_stays(self):
        """AUCTION-6."""
        self.begin(made(1),made(2)); self.rows = [made(1,HighBidAmount=None),made(2,HighBidAmount="180")]; self.read(); self.rows = [made(3)]; now = self.read()
        self.assertEqual(["Made-up bench 3"],[l["name"] for l in now["shortlist"]]); self.assertEqual({ONE:(12550,False),"51QSMADE27001-2":(18000,False)},{l["id"]:(l["bid"],l["listed"]) for l in now["over"]})
        self.assertEqual({3,1,2},{int(l["id"].split("-")[1]) for l in self.view("2027-01-06")["over"]}); self.assertEqual(1,self.view("2027-01-05")["counts"]["shortlist"])
    def test_another_state(self):
        self.begin(made(1),made(2,PropertyState="YY")); self.rules(states=["YY","YY"]); self.assertEqual(([],["YY"]),(self.names(),self.view()["rules"]["states"]))
        self.read(); self.assertEqual(["Made-up bench 2"],self.names()); self.rules(states=["ZZ"]); self.assertEqual(["Made-up bench 1"],self.names())      # still held, and not said to be over
    def test_rules_that_do_not_fit(self):
        for bad in (dict(states=["wi"]),dict(states=["ZZ"]*11),dict(most_dollars=-1),dict(most_dollars="5"),dict(skip=["a"]),dict(skip=["x"*41])): self.act("rules",422,**{**dict(revision=1,states=[]),**bad})
        self.act("rules",409,revision=2,states=[]); self.assertEqual(1,self.view()["rules"]["revision"])
        now = self.rules(skip=["(x","a.b","a.b"]); self.assertEqual(["(x","a.b"],now["skip"]); self.act("key",key=KEY); self.assertEqual(1,self.view()["counts"]["shortlist"])
    def test_how_much_is_held(self):
        with patch.object(auctions,"MOST_LOTS",3),patch.object(auctions,"SHOWN",2):
            now = self.begin(*(made(n) for n in range(1,6))); self.assertEqual((3,2),(now["counts"]["shortlist"],len(now["shortlist"])))
        self.rows = [made(9)]; self.clock += auctions.KEPT+1; self.read(); self.assertEqual([("51QSMADE27001-9",)],self.sql("SELECT id FROM income_lots"))
    def test_a_restored_copy_has_the_lots_and_is_off(self):
        """AUCTION-7."""
        self.begin(); copy = self.path+".copy"; recovery.check(self.path,copy); auctions.file().unlink(); os.environ["ATLAS_DB"] = copy
        now = self.view(); self.assertEqual((False,["ZZ"],1),(now["on"],now["rules"]["states"],now["counts"]["shortlist"]))

if __name__=="__main__": unittest.main()
