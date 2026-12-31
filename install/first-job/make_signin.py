"""Make the gateway's sign-in with `claude setup-token`, so that it is never shown, printed or passed on a command line.

  python make_signin.py WORK_FOLDER KEYS_FOLDER
It starts the program's own sign-in, writes the address its owner must open into WORK_FOLDER/address.txt, waits for the one-time
code in WORK_FOLDER/code.txt, types it in, and writes the sign-in that the program then shows into KEYS_FOLDER/claude, readable by
this user alone. WORK_FOLDER/status.txt says how far it is, in words that never include the sign-in.
"""
import os, pty, re, select, sys, time
from pathlib import Path
WORK,KEYS = Path(sys.argv[1]),Path(sys.argv[2])
WAIT = 45*60
KIND = re.compile(r"sk-ant-oat01-[A-Za-z0-9_-]{40,1000}")
def status(text): (WORK/"status.txt").write_text(text+"\n")
def clean(raw): return re.sub(rb"\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b\[[0-9;?<>=]*[A-Za-z]|\x1b[=>]",b" ",raw).decode(errors="replace")      # a space, so that words stay apart
os.umask(0o077); WORK.mkdir(parents=True,exist_ok=True); KEYS.mkdir(parents=True,exist_ok=True); os.chmod(KEYS,0o700)
for old in ("address.txt","code.txt","status.txt"): (WORK/old).unlink(missing_ok=True)
pid,fd = pty.fork()
if pid==0:
    os.environ.update(TERM="xterm",COLUMNS="2000",LINES="60"); os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN",None)
    os.execvp("claude",["claude","setup-token"])
out,typed,end,address,over = b"",False,time.time()+WAIT,None,False
def said(text): return re.sub(r"[^ -~]"," ",re.sub(r"\s+"," ",text))[-300:]
status("starting")
while time.time()<end:
    ready,_,_ = select.select([fd],[],[],1)
    if ready:
        try: data = os.read(fd,65536)
        except OSError: data = b""
        if data: out += data
        else: over,ready = True,[]      # the program has ended, and what it said before is still to be read here
    if over and not typed: status("the program ended before it took a code. It said: "+said(clean(out))); break
    if address is None:
        found = re.search(rb"\x1b\]8;[^;]*;(https://[^\x07\x1b]+)",out) or re.search(rb"(https://claude\.ai/oauth/[A-Za-z0-9._~:/?#@!$&()*+,;=%-]+)",out)
        if found and "Paste" in clean(out): address = found[1].decode(); (WORK/"address.txt").write_text(address+"\n"); status("waiting for the code")
    elif not typed and (WORK/"code.txt").exists():
        code = (WORK/"code.txt").read_text().strip(); (WORK/"code.txt").unlink()
        if not re.fullmatch(r"[A-Za-z0-9_#.~-]{8,400}",code): status("that is not a code: it has a space or a character that does not belong in one"); continue
        os.write(fd,code.encode()); time.sleep(.5); os.write(fd,b"\r"); typed,out,since = True,b"",time.time(); status("code typed in, waiting for the sign-in")
    elif typed:
        text = clean(out).replace(code,"[the code]"); found = KIND.search(text) or KIND.search(re.sub(r"\s+","",text))
        if found and not ready:      # all of it has arrived once nothing more comes
            (KEYS/"claude").write_text(found[0]); os.chmod(KEYS/"claude",0o600)
            status(f"done: a sign-in of {len(found[0])} characters with the expected beginning is in its file"); break
        if not found and not ready and (over or time.time()-since>20):      # the program has had its say and showed no sign-in of the kind expected
            shapes = ", ".join(w[:7]+"... ("+str(len(w))+" characters)" for w in re.findall(r"[A-Za-z0-9_-]{40,}",re.sub(r"\s+","",text))[:5])
            status("no sign-in of the expected kind was shown. "+("Shapes seen: "+shapes if shapes else "The program said: "+said(text))); break
else: status("gave up waiting")
try: os.kill(pid,9)
except OSError: pass
