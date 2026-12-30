"""The usage counter around pretend apps. Nothing here uses the network."""
import asyncio, threading, unittest
import service_reporter, usage

PAGE = {"accept":"text/html,application/xhtml+xml,*/*;q=0.8","user-agent":"Mozilla/5.0"}
CHECK = {"user-agent":usage.CHECKER,"accept":"*/*"}

class Shared:
    """The same rules for both kinds of app. get returns the status and headers, or raises what the app raised."""
    def totals(self): return self.counter.count.opens,self.counter.count.errors
    def expect(self,opens,errors,status,headers=PAGE,method="GET"):
        before = self.totals(); self.get(status,headers,method); after = self.totals()
        self.assertEqual((after[0]-before[0],after[1]-before[1]),(opens,errors),(status,headers,method))
    def test_what_is_an_open_and_what_is_an_error(self):
        self.expect(1,0,200); self.expect(1,0,304)
        for status in (302,401,404): self.expect(0,0,status)
        self.expect(0,1,500); self.expect(0,1,503,{"accept":"*/*"})
        for quiet in ({"accept":"*/*"},{"accept":"image/png"},{},CHECK,dict(CHECK,**{"accept":"text/html"}),dict(PAGE,**{"sec-purpose":"prefetch;prerender"})): self.expect(0,0,200,quiet)
        for method in ("POST","HEAD"): self.expect(0,0,200,method=method)
        self.expect(0,0,500,CHECK)
    def test_a_crash_is_one_error_and_still_reaches_the_server(self):
        for how,errors in (("crash",1),("answer-then-crash",1)):
            before = self.totals()[1]
            with self.assertRaisesRegex(RuntimeError,"pretend"): self.get(how,PAGE)
            self.assertEqual(self.totals()[1]-before,errors,how)
        self.assertEqual(self.totals()[0],0)
    def test_only_the_checker_is_told(self):
        self.get(200,PAGE); self.get(500,PAGE)
        self.assertEqual(self.get(200,PAGE),(200,[("content-type","text/html; charset=utf-8")]))
        status,headers = self.get(200,CHECK)
        self.assertEqual((status,headers[0],{k.lower():v for k,v in headers[1:]}),(200,("content-type",WsgiApp.kind),{"atlas-opens":"2","atlas-errors":"1"}))
        self.assertEqual(len(self.get(401,CHECK)[1]),3)   # a sign-in page says it too
    def test_many_at_once_are_all_counted(self):
        def some():
            for _ in range(200): self.get(200,PAGE)
        many = [threading.Thread(target=some) for _ in range(8)]
        for t in many: t.start()
        for t in many: t.join()
        self.assertEqual(self.totals(),(1600,0))
    def test_only_a_page_is_an_open(self):
        self.counter.app.kind = "text/csv"; self.expect(0,0,200); self.expect(0,1,500)
        self.counter.app.kind = "text/html"; self.expect(1,0,200,dict(PAGE,**{"sec-fetch-dest":"document"}))
        for part in ({"sec-fetch-dest":"iframe"},{"sec-fetch-dest":"empty"},{"x-requested-with":"XMLHttpRequest"}): self.expect(0,0,200,dict(PAGE,**part))

class WsgiApp:
    kind = "text/html; charset=utf-8"
    def __call__(self,environ,start):
        want = environ["want"]
        if want=="crash": raise RuntimeError("pretend")
        start("500 No" if want=="answer-then-crash" else f"{want} Yes",[("content-type",self.kind)])
        if want=="answer-then-crash": raise RuntimeError("pretend")
        return [b"body"]
class Wsgi(Shared,unittest.TestCase):
    def setUp(self): self.counter = usage.Wsgi(WsgiApp())
    def get(self,want,headers,method="GET"):
        out = []
        body = self.counter({"REQUEST_METHOD":method,"want":want,**{"HTTP_"+k.upper().replace("-","_"):v for k,v in headers.items()}},lambda status,headers,*more:out.append((int(status[:3]),headers)))
        self.assertEqual(body,[b"body"]); return out[0]

    def lazy(self,app,headers=PAGE):
        """An app that is a generator, run as a server would."""
        said = []
        self.counter = usage.Wsgi(app); body = self.counter({"REQUEST_METHOD":"GET",**{"HTTP_"+k.upper().replace("-","_"):v for k,v in headers.items()}},lambda *a:said.append(a))
        return said,body
    def test_a_generator_app(self):
        closed = []
        def works(environ,start):
            try: start("200 Yes",[("Content-Type","text/html")]); yield b"a"; yield b"b"
            finally: closed.append(1)
        said,body = self.lazy(works); self.assertEqual(next(body),b"a"); body.close()
        self.assertEqual((self.totals(),closed),((1,0),[1]))
        def crashes(environ,start):
            raise RuntimeError("pretend"); yield
        said,body = self.lazy(crashes)
        with self.assertRaisesRegex(RuntimeError,"pretend"): list(body)
        self.assertEqual(self.totals(),(0,1))
    def test_an_answer_taken_back_is_an_error(self):
        def app(environ,start):
            start("200 Yes",[("Content-Type","text/html")]); start("500 No",[],exc_info=("pretend",)); return [b"no"]
        said,_ = self.lazy(app,CHECK); self.assertEqual([len(a[1]) for a in said],[3,2]); self.assertEqual(said[1][2],("pretend",)); self.assertEqual(self.totals(),(0,0))
        self.lazy(app); self.assertEqual(self.totals()[1],1)

class AsgiApp:
    kind = "text/html; charset=utf-8"
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http": return await send({"type":scope["type"]+".done"})
        want = scope["want"]
        if want=="crash": raise RuntimeError("pretend")
        await send({"type":"http.response.start","status":500 if want=="answer-then-crash" else want,"headers":[(b"content-type",self.kind.encode())]})
        if want=="answer-then-crash": raise RuntimeError("pretend")
        await send({"type":"http.response.body","body":b"body"})
class Asgi(Shared,unittest.TestCase):
    def setUp(self): self.counter = usage.Asgi(AsgiApp())
    def get(self,want,headers,method="GET",kind="http"):
        out = []
        async def send(m): out.append(m)
        asyncio.run(self.counter({"type":kind,"method":method,"want":want,"headers":[(k.encode(),v.encode()) for k,v in headers.items()]},None,send))
        if kind!="http": return out
        self.assertEqual(out[1:],[{"type":"http.response.body","body":b"body"}])
        return out[0]["status"],[(k.decode(),v.decode()) for k,v in out[0]["headers"]]
    def test_start_up_and_sockets_pass_through(self):
        for kind in ("lifespan","websocket"): self.assertEqual(self.get(200,PAGE,kind=kind),[{"type":kind+".done"}])
        self.assertEqual(self.totals(),(0,0))

class Framework(unittest.TestCase):
    def test_the_guides_lines_work_in_fastapi(self):
        try: from fastapi import FastAPI; from fastapi.responses import HTMLResponse; from fastapi.testclient import TestClient
        except ImportError: self.skipTest("FastAPI is not installed")
        app = FastAPI(); app.add_middleware(usage.Asgi)
        @app.get("/",response_class=HTMLResponse)
        def home(): return "<p>pretend"
        @app.get("/bad")
        def bad(): raise RuntimeError("pretend")
        client = TestClient(app,raise_server_exceptions=False)
        for path in ("/","/","/bad","/none"): client.get(path,headers=PAGE)
        self.assertNotIn("atlas-opens",client.get("/").headers)
        told = client.get("/",headers=CHECK).headers; self.assertEqual((told["atlas-opens"],told["atlas-errors"]),("2","1"))

class Same(unittest.TestCase):
    def test_the_checker_is_known_by_the_name_it_uses(self):
        import inspect
        self.assertIn(f'"User-Agent":"{usage.CHECKER}"',inspect.getsource(service_reporter.ask))

if __name__=="__main__": unittest.main()
