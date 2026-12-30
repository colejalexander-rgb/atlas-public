"""Requests that are too long, or that another website sends, are turned away before anything reads them."""
import asyncio, json, unittest
from api_case import ApiCase
import app

class Size(ApiCase):
    def send(self,body,path="passkeys/sign-in/finish",**headers):
        return self.http.post("/v1/"+path,content=body,headers={"Content-Type":"text/plain",**headers})
    def test_a_long_request_is_refused_without_a_sign_in(self):
        r = self.send(b" "*(app.MOST+1)); self.assertEqual(r.status_code,413); self.assertIn("Content-Security-Policy",r.headers)
        self.assertEqual(self.send(b" "*app.MOST).status_code,422)      # read, and then found to be no answer
    def drive(self,path,*headers):
        """Send ten times the usual limit in small parts. Returns the answer and how many parts Atlas asked for."""
        given,said = 0,[]
        async def receive():
            nonlocal given
            given += 1; return dict(type="http.request",body=b" "*(app.MOST//4),more_body=given<80)
        async def send(part): said.append(part)
        scope = dict(type="http",asgi=dict(version="3.0"),http_version="1.1",method="POST",scheme="http",path="/v1/"+path,raw_path=b"",
            query_string=b"",root_path="",headers=[(b"host",b"localhost"),(b"content-type",b"text/plain"),*headers],client=("127.0.0.1",1),server=("localhost",80))
        asyncio.run(app.app(scope,receive,send))
        [code] = [p["status"] for p in said if p["type"]=="http.response.start"]
        return code,given
    def test_a_request_that_hides_its_length_is_refused_as_it_arrives(self):
        self.assertEqual(self.drive("passkeys/sign-in/finish"),(413,5))      # the rest was never asked for
    def test_a_long_import_needs_the_owner_before_any_of_it_is_read(self):
        self.scoped("w","worker"); key = lambda who: (b"authorization",b"Bearer "+self.tokens[who].encode())
        self.tokens["nobody"] = "x"*43
        for path in app.IMPORTS:
            for told in ((),((b"content-length",str(app.MOST*2).encode()),),((b"transfer-encoding",b"chunked"),(b"content-length",b"5"))):
                self.assertEqual(self.drive(path[4:],*told),(401,0),path)
                self.assertEqual(self.drive(path[4:],key("nobody"),*told),(401,0),path)
                self.assertEqual(self.drive(path[4:],key("w"),*told),(403,0),path)
        self.assertEqual(self.drive("gig/import",key("owner")),(413,41))      # the owner may send more, up to the larger limit
        self.assertTrue(any(d["actor"]=="w" and "/v1/gig/import" in json.dumps(d) for d in self.get("owner","audit?kind=denied")))
    def test_the_longer_limit_is_for_the_imports_alone(self):
        self.assertEqual(app.IMPORTS,("/v1/gig/import","/v1/ledger/import","/v1/job-search/import/part"))
        owner = (b"authorization",b"Bearer "+self.tokens["owner"].encode()); more = (b"content-length",str(app.MOST*2).encode())
        for near in ("gig/import/","gig/imports","ledger/imported","job-search/import"): self.assertEqual(self.drive(near,owner,more),(413,0),near)
    def test_a_length_that_is_no_number_is_refused(self):
        for length in ("-1","1e9","9"*20): self.assertEqual(self.send(b"",**{"Content-Length":length}).status_code,413)
    def test_an_import_may_be_long(self):
        long = json.dumps(dict(request_id="i",records="é\""*2_000_000),ensure_ascii=False).encode()
        self.assertGreater(len(long),app.MOST); auth = dict(Authorization="Bearer "+self.tokens["owner"])
        self.assertEqual(self.send(long,"gig/import",**auth,**{"Content-Type":"application/json"}).status_code,422)      # read, and not records
        self.assertEqual(self.send(long,"gig/settings",**auth).status_code,413)
        self.assertEqual(self.send(b" "*(app.MOST_IMPORT+1),"gig/import",**auth).status_code,413)
    def test_the_longest_result_a_worker_may_send_still_fits(self):
        self.assertLess(len(json.dumps(dict(diff="\U0001f600"*65536,log="\U0001f600"*65536))),app.MOST)
    def test_another_website_cannot_write(self):
        owner = dict(Authorization="Bearer "+self.tokens["owner"])
        make = lambda n,**h: self.http.post("/v1/tasks",json=dict(request_id=n,id=n,title="A job"),headers={**owner,**h}).status_code
        for site in ("cross-site","same-site"): self.assertEqual(make("x",**{"Sec-Fetch-Site":site}),403,site)
        self.assertEqual(make("a",**{"Sec-Fetch-Site":"same-origin"}),200)
        self.assertEqual(make("b"),200)      # a program, such as a worker, sends no such header
    def test_a_link_from_another_website_still_opens_the_page(self):
        self.assertEqual(self.http.get("/",headers={"Sec-Fetch-Site":"cross-site"}).status_code,200)

if __name__=="__main__": unittest.main()
