"""{{atlas:name}}. Run python app.py, then open http://127.0.0.1:8000 on the same computer."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).resolve().parent/"index.html"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Only this computer may ask, also when a website points its own name at this address.
        if self.headers.get("Host","").rsplit(":",1)[0] not in ("127.0.0.1","localhost"): self.answer(403,"text/plain",b"Only from this computer")
        elif self.path=="/": self.answer(200,"text/html",PAGE.read_bytes())
        elif self.path=="/health": self.answer(200,"application/json",json.dumps({"status":"ok"}).encode())
        else: self.answer(404,"text/plain",b"Not found")

    def answer(self, code, kind, body):
        self.send_response(code)
        for name,value in (("Content-Type",kind+"; charset=utf-8"),("Content-Length",str(len(body))),("Cache-Control","no-store")): self.send_header(name,value)
        self.end_headers(); self.wfile.write(body)


def server(port): return ThreadingHTTPServer(("127.0.0.1",port),Handler)


if __name__=="__main__":
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8000
    with server(port) as running:
        print(f"{{atlas:name}} is at http://127.0.0.1:{running.server_port}. Stop it with Ctrl+C",flush=True)
        try: running.serve_forever()
        except KeyboardInterrupt: pass
