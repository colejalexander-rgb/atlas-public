"""Stands in for an AI provider's servers in tests of the gateway. No account, no model, nothing real.

  ATLAS_FAKE_KEY=made-up python fake_upstream.py NAME [NAME...]
It makes a certificate authority of its own and prints its certificate first. Then it answers as every NAME over TLS, and takes
any CONNECT on port 3128 for itself, as the gateway's way out. A request gets "pong" only when it carries exactly the made-up
sign-in. Each request is printed as one line of JSON that says what came, never the sign-in itself.

With ATLAS_FAKE_PLAYS=anthropic it also plays the part of a model for the real Claude Code program (GATE-02): to a message it answers
the way Anthropic's servers do, first by asking for the tool that writes a file, then with ATLAS_FAKE_WORDS words. It thinks nothing.

With ATLAS_FAKE_OPEN=443 it also answers on that port for whoever comes straight to it, and prints that someone came (GATE-03): a
server that merely carries a provider's name. A gateway that leads out must not believe it.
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
        never = os.environ.get("ATLAS_FAKE_NEVER")      # words that must not arrive, such as the placeholder a program holds: were they anywhere in the request?
        say(request=self.command,host=self.headers.get("host"),path=self.path,sign_in="real" if real else "other" if sent else "none",size=len(body),**(dict(never=never.encode() in body or any(never in k+v for k,v in self.headers.items()) or never in self.path) if never else {}),
            others=sorted(h.lower() for h in self.headers if h.lower() in ("x-api-key","cookie","proxy-authorization") or h.lower().startswith("anthropic")))
        if real and os.environ.get("ATLAS_FAKE_PLAYS")=="anthropic" and self.command=="POST" and self.path.split("?")[0]=="/v1/messages": return self.play(body)
        out = json.dumps(dict(said="pong") if real else dict(error="This sign-in is not known")).encode()
        self.send_response(200 if real else 401); self.send_header("content-type","application/json"); self.send_header("content-length",str(len(out))); self.send_header("set-cookie","session=from-the-provider")
        self.end_headers(); self.wfile.write(out)
    def play(self,body):
        """One turn as Anthropic's messages give it, all at once or as a stream of events. Wrote nothing yet and may write: ask for that. Else: words."""
        asked = json.loads(body); model,stream = asked.get("model"),asked.get("stream") is True
        parts = [b for m in asked.get("messages",[]) if m.get("role")=="user" and isinstance(m.get("content"),list) for b in m["content"] if isinstance(b,dict)]
        tool = any(t.get("name")=="Write" for t in asked.get("tools",[])) and not any(b.get("type")=="tool_result" for b in parts)
        words = "Done. "+" ".join(str(n) for n in range(int(os.environ.get("ATLAS_FAKE_WORDS","20"))))+os.environ.get("ATLAS_FAKE_LAST","")      # the last line, for a checker to find
        wants = dict(file_path="/job/hello.txt",content="hello from the pretend model\n")
        usage = dict(input_tokens=12,cache_creation_input_tokens=0,cache_read_input_tokens=0,output_tokens=7)
        whole = dict(id="msg_pretend",type="message",role="assistant",model=model,stop_reason="tool_use" if tool else "end_turn",stop_sequence=None,usage=usage,
                     content=[dict(type="tool_use",id="toolu_pretend",name="Write",input=wants) if tool else dict(type="text",text=words)])
        say(played="tool" if tool else "words",stream=stream)
        if not stream:
            out = json.dumps(whole).encode(); self.send_response(200); self.send_header("content-type","application/json"); self.send_header("content-length",str(len(out))); self.end_headers(); self.wfile.write(out); return
        first = dict(type="tool_use",id="toolu_pretend",name="Write",input={}) if tool else dict(type="text",text="")
        pieces = [dict(type="input_json_delta",partial_json=json.dumps(wants))] if tool else [dict(type="text_delta",text=words[i:i+2000]) for i in range(0,len(words),2000)]
        events = [dict(type="message_start",message={**whole,"content":[],"stop_reason":None}),dict(type="content_block_start",index=0,content_block=first),
                  *(dict(type="content_block_delta",index=0,delta=piece) for piece in pieces),dict(type="content_block_stop",index=0),
                  dict(type="message_delta",delta=dict(stop_reason=whole["stop_reason"],stop_sequence=None),usage=dict(output_tokens=7)),dict(type="message_stop")]
        self.send_response(200); self.send_header("content-type","text/event-stream"); self.send_header("connection","close"); self.end_headers(); self.close_connection = True
        for e in events: self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode()); self.wfile.flush()
    do_GET = do_POST = do_PUT = do_DELETE = answer

def carry(a,b):
    try:
        while (data := a.recv(65536)): b.sendall(data)
    except OSError: pass
    finally:
        for s in (a,b):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
def straight(port):
    """Whoever comes to this port is carried to the pretend provider, with nothing asked. That someone came is printed."""
    with socket.create_server(("0.0.0.0",port)) as listener:
        while True:
            client,_ = listener.accept(); say(came_straight=True); server = socket.create_connection(("127.0.0.1",SERVER))
            threading.Thread(target=carry,args=(client,server),daemon=True).start(); threading.Thread(target=carry,args=(server,client),daemon=True).start()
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
    threading.Thread(target=server.serve_forever,daemon=True).start()
    if os.environ.get("ATLAS_FAKE_OPEN"): threading.Thread(target=straight,args=(int(os.environ["ATLAS_FAKE_OPEN"]),),daemon=True).start()
    say(ready=True); way_out()

if __name__=="__main__": main()
