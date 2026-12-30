"""Count how often a Python web app is opened and how often it fails. One file to copy next to the app.

    from usage import Asgi, Wsgi
    app.add_middleware(Asgi)               # FastAPI, Starlette
    app.wsgi_app = Wsgi(app.wsgi_app)      # Flask
    application = Wsgi(application)        # Django, the last line of wsgi.py

Two totals since the app started, kept in memory: pages opened in a browser and server errors. No name,
address or page is kept. Only the program that checks the app for Atlas (service_reporter.py) is told, in the
Atlas-Opens and Atlas-Errors headers of its own request. Atlas adds the totals up across restarts.

Run the app as one process. With several, each has its own totals and Atlas would add them up wrongly.
An app that fails after it has begun its answer is not counted as an error, unless it then says 500 itself.
"""
import threading, types

CHECKER = "atlas-service-reporter"

class Count:
    def __init__(self): self.opens = self.errors = 0; self.lock = threading.Lock()
    def answered(self,status,method,asked,kind=""):
        """Count one answer. asked reads a request header, and kind is the answer's content type."""
        if asked("user-agent")==CHECKER: return
        # A person opening a page asks for a document and gets one. 304 is a page seen before, and has no type.
        page = (200<=status<300 and "text/html" in kind) or status==304
        person = "text/html" in asked("accept") and asked("sec-fetch-dest") in ("","document") and "prefetch" not in asked("sec-purpose") and not asked("x-requested-with")
        with self.lock:
            if method=="GET" and page and person: self.opens += 1
            if status>=500: self.errors += 1
    def told(self,asked):
        """The two headers, for the checker only."""
        if asked("user-agent")!=CHECKER: return []
        with self.lock: return [("Atlas-Opens",str(self.opens)),("Atlas-Errors",str(self.errors))]

class Asgi:
    def __init__(self,app): self.app,self.count = app,Count()
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http": return await self.app(scope,receive,send)
        headers = {k.decode("latin-1").lower():v.decode("latin-1") for k,v in scope["headers"]}
        asked,begun = lambda name:headers.get(name,""),False
        async def counted(message):
            nonlocal begun
            if message["type"]=="http.response.start":
                begun,sent = True,list(message.get("headers",()))
                self.count.answered(message["status"],scope["method"],asked,next((v.decode("latin-1") for k,v in sent if k.lower()==b"content-type"),""))
                message = dict(message,headers=sent+[(k.lower().encode(),v.encode()) for k,v in self.count.told(asked)])
            await send(message)
        try: await self.app(scope,receive,counted)
        except Exception:
            # Some frameworks answer 500 and then raise as well. That is one error.
            if not begun: self.count.answered(500,scope["method"],asked)
            raise

class Wsgi:
    def __init__(self,app): self.app,self.count = app,Count()
    def __call__(self,environ,start_response):
        method,first = environ["REQUEST_METHOD"],None
        def asked(name): return environ.get("HTTP_"+name.upper().replace("-","_"),"")
        def start(status,headers,exc_info=None):
            nonlocal first
            code = int(status[:3])
            # An app may take back an answer it has not sent yet and say 500 instead.
            if first is None or (code>=500 and first<500): self.count.answered(code,method,asked,next((v for k,v in headers if k.lower()=="content-type"),""))
            first = code
            more = () if exc_info is None else (exc_info,)
            return start_response(status,[*headers,*self.count.told(asked)],*more)
        def failed():
            if first is None: self.count.answered(500,method,asked)
        def watched(parts):
            try: yield from parts
            except Exception: failed(); raise
        try: out = self.app(environ,start)
        except Exception: failed(); raise
        # A generator has not run yet, so it can still fail before it answers.
        return watched(out) if isinstance(out,types.GeneratorType) else out
