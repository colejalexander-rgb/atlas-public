"""BURBLE-05: a public directory of load boards is read only when the owner asks, and only names and numbers are kept. Every drop zone is made up and no network is used."""
import json, os, ssl, threading, unittest
from pathlib import Path
from unittest.mock import patch
import certifi, httpx
from api_case import ApiCase
import burble_directory as d, core

def line(id,name,address="https://dzm.burblesoft.com/jumper_manifest_public?dz_id={}"):
    link = address.format(id); return f'<tr><td>{name}</td><td><a href="{link}">{link}</a></td></tr>\n'
def page(rows,day="VERSION: 2026-12-31"): return f"<html><body><h1>Directory</h1><p>DZLIST {day}</p><table><tr><th>Name</th><th>URL</th></tr>{''.join(rows)}</table></body></html>"
ROWS = [line(900000+n,f"Example {n:03}") for n in range(60)]

class Body(httpx.AsyncByteStream):
    def __init__(self,data): self.data = data
    async def __aiter__(self):
        for n in range(0,len(self.data),9000): yield self.data[n:n+9000]
def answer(code=200,data=b"",**headers): return httpx.Response(code,headers=headers,stream=Body(data))

class Reading(unittest.TestCase):
    def test_names_and_numbers(self):
        day,rows = d.read(page(ROWS+[line(7,"Éxample &amp; Söns® &lt;b&gt;  Club"),line(8,"Old",address="https://dzm.burblesoft.com/jmp?dz_id={}")]).encode())
        self.assertEqual(("2026-12-31",62),(day,len(rows))); self.assertIn([7,"Éxample & Söns® <b> Club"],rows); self.assertIn([8,"Old"],rows); self.assertEqual([900000,"Example 000"],rows[0])
    def test_only_a_link_to_a_board_counts(self):
        wrong = ["http://dzm.burblesoft.com/jmp?dz_id={}","https://dzm.burblesoft.com.example.org/jmp?dz_id={}","https://x"+"@dzm.burblesoft.com/jmp?dz_id={}","https://dzm.burblesoft.com/jmp?dz_id={}&amp;a=1","https://dzm.burblesoft.com/other?dz_id={}","javascript:{}","https://dzm.burblesoft.com/jmp?dz_id=0{}"]
        rows = ROWS+[line(77,"Wrong",a) for a in wrong]+[line(2**53,"Too large"),line("","No number"),line(78,""),"<tr><td>No link</td></tr>","<tr></tr>",line(79,"Two")[:-6]+'<td><a href="https://example.org">x</a></td></tr>']
        self.assertEqual(60,len(d.read(page(rows).encode())[1]))
    def test_a_number_that_comes_twice_counts_once_and_a_name_may_come_twice(self):
        rows = d.read(page(ROWS+[line(900000,"Another"),line(5,"Example 001")]).encode())[1]
        self.assertEqual(61,len(rows)); self.assertIn([900000,"Example 000"],rows); self.assertEqual(2,sum(n=="Example 001" for _,n in rows))
    def test_a_page_that_leaves_ends_out_has_other_letters_or_no_day(self):
        rows = [r.replace("</td>","").replace("</tr>","") for r in ROWS]; self.assertEqual(60,len(d.read(page(rows,"today").encode())[1])); self.assertIsNone(d.read(page(rows,"today").encode())[0])
        self.assertIsNone(d.read(page(ROWS,"VERSION: 2026-99-99").encode())[0])
        self.assertIn([5,"Éxample"],d.read(page([*ROWS,line(5,"Éxample")]).encode("cp1252"))[1])
        self.assertEqual(150,len(next(n for i,n in d.read(page([*ROWS,line(5,"a"*400)]).encode())[1] if i==5)))
    def test_a_page_that_is_not_the_list(self):
        for bad in (b"",b"<html>Moved</html>",page(ROWS[:49]).encode(),os.urandom(2000)):
            with self.assertRaises(d.Trouble): d.read(bad)

class Asking(ApiCase):
    def setUp(self):
        super().setUp(); self.asked,self.answer = [],lambda r:answer(data=page(ROWS).encode(),**{"set-cookie":"a=b"}); d._failed.clear(); self.clock = [1_800_000_000.0]
        def reply(r): self.asked.append(r); return self.answer(r)
        for p in (patch.object(d,"TRANSPORT",httpx.MockTransport(reply)),patch.object(core,"now",lambda:self.clock[0])): p.start(); self.addCleanup(p.stop)
        self.addCleanup(d.file().unlink,True); self.addCleanup(d._failed.clear); d.file().unlink(missing_ok=True)
    def press(self,code=200,request="a"):
        r = self.post("owner","burble/directory",request); self.assertEqual(code,r.status_code,r.text); return r.json()
    def test_only_the_owner_and_nothing_by_itself(self):
        self.scoped("agent","read","task","memory","home","worker","report"); self.get("agent","burble/directory",403); self.refused(403,"agent","burble/directory"); self.assertEqual(401,self.http.get("/v1/burble/directory").status_code)
        self.assertEqual(dict(at=None,day=None,rows=[]),self.get("owner","burble/directory")); self.get("owner","burble"); self.assertEqual([],self.asked)
    def test_one_press_is_one_plain_request(self):
        got = self.press(); self.assertEqual((60,"2026-12-31",self.clock[0]),(len(got["rows"]),got["day"],got["at"])); self.assertEqual(got,self.get("owner","burble/directory"))
        r, = self.asked; self.assertEqual(("GET",d.FROM,b""),(r.method,str(r.url),r.content)); self.assertEqual({"host","user-agent","accept","accept-encoding","connection"},set(r.headers)); self.assertEqual(d.CLIENT,r.headers["user-agent"])
        self.assertEqual(got,self.press()); self.assertEqual(got,self.press(request="b")); self.assertEqual(1,len(self.asked))
        self.clock[0] += 3601; self.press(request="c"); self.assertEqual(2,len(self.asked)); self.assertNotIn("cookie",self.asked[1].headers)
        kept = json.dumps([self.sql("SELECT * FROM audit"),self.sql("SELECT * FROM request_log")]); self.assertNotIn("Example",kept)
    def test_a_failure_keeps_the_list_and_waits_a_minute(self):
        def cut(r): raise httpx.ConnectError("no")
        good = self.press(); self.clock[0] += 4000
        for n,(say,words) in enumerate(((lambda r:answer(302,location="https://example.org"),"another address"),(lambda r:answer(500),"status 500"),(lambda r:answer(data=b"x"*(d.LARGEST+1)),"too large"),
                (lambda r:answer(data=b"x",**{"content-encoding":"gzip"}),"could not be read"),(lambda r:answer(data=b"Gone"),"no longer looks"),(cut,"could not be reached"))):
            self.answer = say; before = len(self.asked); self.assertIn(words,self.press(503,f"x{n}")["detail"]); self.assertIn("Wait a minute",self.press(503,f"y{n}")["detail"]); self.assertEqual(before+1,len(self.asked))
            self.assertEqual(good,self.get("owner","burble/directory")); self.clock[0] += 61
    def test_a_list_that_cannot_be_kept_is_not_asked_for_at_once_again(self):
        with patch.object(d.os,"replace",side_effect=OSError): self.assertIn("could not be kept",self.press(503)["detail"])
        self.assertIn("Wait a minute",self.press(503,"b")["detail"]); self.assertEqual(1,len(self.asked)); self.clock[0] += 61; self.press(request="c")
    def test_a_much_shorter_list_is_not_whole(self):
        self.answer = lambda r:answer(data=page([line(n+1,f"Example {n}") for n in range(200)]).encode()); self.press(); self.clock[0] += 4000
        self.answer = lambda r:answer(data=page(ROWS).encode()); self.assertIn("far fewer",self.press(503)["detail"]); self.assertEqual(200,len(self.get("owner","burble/directory")["rows"]))
    def test_the_database_is_free_and_a_second_press_waits_for_no_answer(self):
        inside,go = threading.Event(),threading.Event()
        def slow(r): inside.set(); go.wait(10); return answer(data=page(ROWS).encode())
        self.answer = slow; t = threading.Thread(target=self.press); t.start(); self.addCleanup(go.set); self.assertTrue(inside.wait(10))
        self.assertIn("already",self.press(503,"b")["detail"]); s = self.get("owner","burble"); self.ok("owner","burble/settings",revision=s["revision"],settings=json.dumps(s["settings"])); go.set(); t.join(10); self.assertEqual(1,len(self.asked))
    def test_it_ends_in_time(self):
        async def never(): await __import__("asyncio").sleep(60)
        with patch.object(d,"ask",never),patch.object(d,"LONGEST",.05): self.assertIn("in time",self.press(503)["detail"])
    def test_the_certificate_is_checked_in_full(self):
        c = d.trust(); self.assertEqual((ssl.CERT_REQUIRED,True,0),(c.verify_mode,c.check_hostname,c.verify_flags&ssl.VERIFY_X509_PARTIAL_CHAIN)); usual = ssl.create_default_context(cafile=certifi.where())
        names = lambda c:{str(x["subject"]) for x in c.get_ca_certs()}; added, = names(c)-names(usual); self.assertIn("Sectigo Public Server Authentication CA DV R36",added)
        one, = [x for x in c.get_ca_certs() if str(x["subject"])==added]; self.assertIn(str(one["issuer"]),names(usual),"It ends at a root Atlas trusts already")
    def test_a_damaged_file_is_no_list(self):
        self.press()
        for bad in ("","[]","{}",'{"at":1,"day":null,"rows":[["a","b"]]}','{"at":"x","day":null,"rows":[]}','{"at":1,"day":3,"rows":[]}','{"at":1,"day":null,"rows":[[1]]}',"["*100_000):
            d.file().write_text(bad); self.assertEqual([],self.get("owner","burble/directory")["rows"],bad[:50])
        self.press(); self.assertEqual(2,len(self.asked)); self.assertEqual([],list(d.file().parent.glob("burble-directory*.new")))

if __name__=="__main__": unittest.main()
