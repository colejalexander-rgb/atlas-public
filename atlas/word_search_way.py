"""Atlas's side of the line to the program for LinkedIn and Indeed, in a small process of its own. JOB-10, WORDS-8.

word_search.py starts it for one site in one run, and kills it when that is over or late. Everything the program can write to
ends here and nowhere else in Atlas: only pipes lead on, and through a pipe comes text and nothing more. So whatever is sent to
make a reader hang or run full hits this process, which holds nothing.

Tasks come on standard input. Each answer goes out as two lines: how many connections Atlas opened so far, and what the
program said. The program has no network. On one byte from it this opens a connection to its one site and hands over an end
of a pair of sockets, never the connection itself, which could be pointed elsewhere. The bytes are sealed: the program
checks the site's certificate.
"""
import os, socket, sys, threading, time

HOST = dict(linkedin="www.linkedin.com",indeed="apis.indeed.com")
LINE = 2<<20            # bytes in one answer. Atlas has little memory
CONNECT = 10            # seconds to reach the program or one address of the site
DIAL = 25               # seconds for all addresses of the site. The program waits longer than that
OPEN = 4                # connections open at once. The program asks one thing at a time

def dial(host):
    until,found = time.monotonic()+DIAL,None
    for family,kind,_,_,at in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        left = until-time.monotonic()
        if left<=0: break
        s = None
        try: s = socket.socket(family,kind); s.settimeout(min(CONNECT,left)); s.connect(at); s.settimeout(None); return s
        except OSError as error:      # also a computer without that kind of address. The next one may do
            found = error
            if s: s.close()
    raise found or OSError("no address in time")

class Carried:
    """One connection. `done` is set when both ends are closed."""
    def __init__(self,site,here):
        self.ends,self.done = (site,here),threading.Event(); threading.Thread(target=self.both,daemon=True).start()
    def both(self):
        a,b = self.ends; back = threading.Thread(target=self.one,args=(b,a),daemon=True); back.start(); self.one(a,b); back.join()
        for s in self.ends: s.close()
        self.done.set()
    def one(self,a,b):
        try:
            while data := a.recv(1<<16): b.sendall(data)
        except OSError: pass
        for s,how in ((b,socket.SHUT_WR),(a,socket.SHUT_RD)):
            try: s.shutdown(how)
            except OSError: pass
    def end(self):
        for s in self.ends:
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        return self.done.wait(2)

class Way:
    def __init__(self,name,most,until):
        self.host,self.most,self.until,self.opened,self.live = HOST[name],most,until,0,[]
        self.mine,self.theirs = socket.socketpair()
    def serve(self):
        """One byte asks for a connection. The answer is one byte, with the end when there is one. After the last one agreed,
        nothing is answered any more."""
        with self.mine:
            while self.mine.recv(1) and self.opened<self.most and time.monotonic()<self.until:
                self.live = [c for c in self.live if not c.done.is_set()]
                if len(self.live)>=OPEN and not self.live.pop(0).end(): return      # it holds on to one, so it gets no other
                self.opened += 1
                try: site = dial(self.host)
                except OSError: self.mine.sendall(b"n"); continue
                here,there = socket.socketpair(); self.live.append(Carried(site,here))
                with there: socket.send_fds(self.mine,[b"y"],[there.fileno()])

def quietly(work):
    try: work()
    except (OSError,ValueError): pass

def main(at,name,most,seconds):
    line,way = socket.socket(socket.AF_UNIX),Way(name,int(most),time.monotonic()+float(seconds))
    line.settimeout(CONNECT); line.connect(at); line.settimeout(None); socket.send_fds(line,[b"w"],[way.theirs.fileno()]); way.theirs.close()
    def tasks():
        while data := os.read(0,1<<16): line.sendall(data)
        os._exit(0)      # Atlas is gone
    for work in (tasks,way.serve): threading.Thread(target=quietly,args=(work,),daemon=True).start()
    out = sys.stdout.buffer; out.write(b"ready\n"); out.flush()
    said = line.makefile("rb")
    while (answer := said.readline(LINE)).endswith(b"\n"): out.write(b"%d\n"%way.opened); out.write(answer); out.flush(); del answer

if __name__=="__main__":
    try: main(*sys.argv[-4:])
    except OSError: pass
    os._exit(0)      # waits for nobody
