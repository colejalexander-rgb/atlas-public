"""Stands in for an AI provider's servers in tests of the gateway. No account, no model, nothing real.

  ATLAS_FAKE_KEY=made-up python fake_upstream.py NAME [NAME...]
It makes a certificate authority of its own and prints its certificate first. Then it answers as every NAME over TLS, and takes
any CONNECT on port 3128 for itself, as the gateway's way out. A request gets "pong" only when it carries exactly the made-up
sign-in. Each request is printed as one line of JSON that says what came, never the sign-in itself.
"""
import http.server, json, os, socket, ssl, subprocess, sys, tempfile, threading

PROXY,SERVER = 3128,8443

def certificates(names,folder):
    run = lambda *a:subprocess.run(["openssl",*a],check=True,capture_output=True,cwd=folder)
    run("req","-x509","-newkey","rsa:2048","-nodes","-days","3","-subj","/CN=Pretend authority","-addext","basicConstraints=critical,CA:TRUE","-keyout","ca.key","-out","ca.pem")
    run("req","-newkey","rsa:2048","-nodes","-subj","/CN="+names[0],"-keyout","server.key","-out","server.csr")
    (folder/"ext").write_text("subjectAltName="+",".join("DNS:"+n for n in names))
    run("x509","-req","-in","server.csr","-CA","ca.pem","-CAkey","ca.key","-CAcreateserial","-days","3","-extfile","ext","-out","server.pem")
    return (folder/"ca.pem").read_text()
def say(**line): print(json.dumps(line),flush=True)

class Provider(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self,*a): pass
    def answer(self):
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        sent = self.headers.get_all("authorization") or []
        real = sent==["Bearer "+os.environ["ATLAS_FAKE_KEY"]]
        say(request=self.command,host=self.headers.get("host"),path=self.path,sign_in="real" if real else "other" if sent else "none",size=len(body),
            others=sorted(h.lower() for h in self.headers if h.lower() in ("x-api-key","cookie","proxy-authorization") or h.lower().startswith("anthropic-")))
        out = json.dumps(dict(said="pong") if real else dict(error="This sign-in is not known")).encode()
        self.send_response(200 if real else 401); self.send_header("content-type","application/json"); self.send_header("content-length",str(len(out))); self.send_header("set-cookie","session=from-the-provider")
        self.end_headers(); self.wfile.write(out)
    do_GET = do_POST = do_PUT = do_DELETE = answer

def carry(a,b):
    try:
        while (data := a.recv(65536)): b.sendall(data)
    except OSError: pass
    finally:
        for s in (a,b):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
def way_out():
    """Every CONNECT ends at the pretend provider here, whatever name it asks for. The name is printed."""
    with socket.create_server(("0.0.0.0",PROXY)) as listener:
        while True:
            client,_ = listener.accept(); head = b""
            try:
                while b"\r\n\r\n" not in head and len(head)<65536:
                    more = client.recv(4096)
                    if not more: break
                    head += more
                words = head.split(b"\r\n")[0].decode(errors="replace").split()
                if len(words)<2 or words[0]!="CONNECT": client.close(); continue
                say(connect=words[1]); server = socket.create_connection(("127.0.0.1",SERVER)); client.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
            except OSError: client.close(); continue
            for pair in ((client,server),(server,client)): threading.Thread(target=carry,args=pair,daemon=True).start()
def main():
    names = sys.argv[1:] or ["api.example.test"]
    with tempfile.TemporaryDirectory() as d:
        from pathlib import Path
        print(certificates(names,Path(d)),flush=True)
        server = http.server.ThreadingHTTPServer(("127.0.0.1",SERVER),Provider)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(d+"/server.pem",d+"/server.key"); server.socket = tls.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start(); say(ready=True); way_out()

if __name__=="__main__": main()
