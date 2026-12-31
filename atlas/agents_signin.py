"""Make the gateway's sign-in with `claude setup-token` and put it where only the loop's container reads it (TEAM-03).

install/connect_agents.py runs this in a container of its own, where the owner sits at the keyboard. It shows the address to
open, takes the one-time code without showing it, and writes the sign-in into KEYS/claude. The sign-in is never shown.
"""
import fcntl, getpass, os, pty, re, select, struct, sys, termios, time
from pathlib import Path

KEYS = Path(os.environ.get("KEYS","/keys")); WAIT = 600      # seconds for one step of the program
KIND = re.compile(r"sk-ant-oat01-[A-Za-z0-9_-]{40,1000}(?![A-Za-z0-9_-])")
CUT = re.compile(r"[ \t]*(\r*\n|\r+)[ \t]*[A-Za-z0-9_-]+[ \t]*([\r\n]|$)")      # the next line is one more run of the same characters, so the sign-in was broken over two
def clean(raw): return re.sub(rb"\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b\[[0-9;?<>=]*[A-Za-z]|\x1b[=>]",b" ",raw).decode(errors="replace")      # a space, so that words stay apart
def safe(text): return re.sub(r"[A-Za-z0-9_#~-]{30,}","[left out]",re.sub(r"[^ -~]"," ",re.sub(r"\s+"," ",text)))[-300:]

def main():
    os.umask(0o077); pid,fd = pty.fork()
    if pid==0:
        # The program goes by the terminal's own size, not by COLUMNS. In a narrow one it would break the sign-in over two lines.
        fcntl.ioctl(0,termios.TIOCSWINSZ,struct.pack("HHHH",60,2000,0,0)); os.environ.update(TERM="xterm",COLUMNS="2000",LINES="60"); os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN",None)
        os.execvp("claude",["claude","setup-token"])
    out,over = b"",False
    def until(found,quiet=False,most=WAIT):
        """Read what the program says until found(raw) gives something. quiet: only once nothing more comes."""
        nonlocal out,over
        end = time.monotonic()+most
        while time.monotonic()<end:
            ready = select.select([fd],[],[],.5)[0]
            if ready:
                try: data = os.read(fd,65536)
                except OSError: data = b""
                out += data; over = not data
            if (not quiet or not ready or over) and (got := found(out)): return got
            if over: return None
    def address(raw):
        at = re.search(rb"\x1b\]8;[^;]*;(https://[^\x07\x1b]+)",raw) or re.search(rb"(https://claude\.(?:ai|com)/[A-Za-z0-9._~:/?#@!$&()*+,;=%-]+)",raw)
        return at and "Paste" in clean(raw) and at[1].decode()
    try:
        at = until(address)
        if not at: sys.exit("The sign-in program did not show an address. It said: "+safe(clean(out)))
        print("\nOpen this address in your browser, sign in with your Claude subscription and allow it:\n\n"+at+"\n",flush=True)
        for _ in range(5):
            code = getpass.getpass("Then paste the code it shows you here and press Enter. It stays hidden: ").strip()
            if re.fullmatch(r"[A-Za-z0-9_#.~-]{8,400}",code): break
            print("That is not the whole code. Copy it again.",flush=True)
        else: sys.exit("No code was given, so there is no sign-in yet")
        out = b""; os.write(fd,code.encode()); time.sleep(.5); os.write(fd,b"\r")
        def signin(raw): return KIND.search(clean(raw).replace(code," "))
        found = until(signin,quiet=True,most=90)
        if not found: sys.exit("The sign-in program gave no sign-in for a subscription. It said: "+safe(clean(out).replace(code," ")))
        if CUT.match(found.string,found.end()): sys.exit("The sign-in came broken over two lines, so it was not kept. Remove it in your account's settings on claude.ai, and tell whoever looks after Atlas")
        new = KEYS/"claude.new"; new.write_text(found[0]); os.replace(new,KEYS/"claude"); print("The sign-in is in its place.",flush=True)
    finally:
        try: os.kill(pid,9)
        except OSError: pass

if __name__=="__main__": main()
