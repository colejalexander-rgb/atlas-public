"""Read how much of the Claude and Codex allowance is left and tell Atlas, so that nobody has to type it in. FUEL-03.

  python install/allowance_reader.py --print
  python install/allowance_reader.py --provider claude

It asks the providers' own programs, which you have signed in, for the figures they show you: Claude Code's /usage and
Codex's account/rateLimits/read. No model is asked, so it uses none of the allowance. It never opens a sign-in file and
sends no account name. What cannot be read is not sent. Its sign-in in Atlas needs the "report" scope, and the owner
has to name it there first. Standard library only. HOST.md section 14 has the steps and the task that runs it.
"""
import argparse, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))      # behind atlas/, which has a usage.py of its own
import dns_reporter, reporter
from changes_reader import note

WAIT = 60                       # seconds for one program
OLDEST_CLAUDE = (2,1,277)       # before this the report could lack parts of a row
WEEK,SHORT = 7*24*60,5*60       # minutes, as Codex names its limits
MOST = 4_000_000                # characters of an answer that are looked at
# With one of these the program would answer for a paid key, or ask somewhere else.
PAID = re.compile(r"ANTHROPIC_|CLAUDE_CODE_USE_|OPENAI_|CODEX_(API_KEY|ACCESS_TOKEN)$",re.I)
OLD = re.compile(r"last-known|rate limited until|couldn't refresh|partial usage data|temporarily limited",re.I)

class Unread(Exception):
    """Why there is no reading, in words that name nothing private."""

# ─── Running a program ───────────────────────────────────────────────────────
def found(name):
    path = shutil.which(name) or shutil.which(name,path=str(Path.home()/".local/bin"))      # where Claude Code's own installer puts it, which a scheduled task may not have on its path
    if not path: raise Unread("its program was not found")
    return path
def start(args,folder,**more):
    alone = dict(creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) if os.name=="nt" else dict(start_new_session=True)
    try: return subprocess.Popen(args,cwd=folder,env={k:v for k,v in os.environ.items() if not PAID.match(k)},stderr=subprocess.DEVNULL,**alone,**more)
    except OSError: raise Unread("its program did not start") from None
def end(p):
    """End the program and what it started. On Windows the first one is often only a small starter."""
    try:
        if os.name=="nt":
            if p.poll() is None: subprocess.run([str(Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/taskkill.exe"),"/T","/F","/PID",str(p.pid)],
                stdin=subprocess.DEVNULL,capture_output=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        else: os.killpg(p.pid,signal.SIGKILL)
    except (OSError,subprocess.SubprocessError): pass
    try: p.kill()
    except OSError: pass
    try: p.wait(5)
    except subprocess.TimeoutExpired: pass

def events(text):
    out = []
    for line in text.split("\n"):
        try: e = json.loads(line)
        except (ValueError,RecursionError): continue
        if isinstance(e,dict): out.append(e)
    return out

# ─── What the programs answer ────────────────────────────────────────────────
def left(used):
    if type(used) not in (int,float) or not 0<=used<=1000: raise Unread("a figure in its answer is no percentage")
    return round(max(0,100-used),2)
def reading(week,short):
    """The least that is left of each limit, from (used, reset) pairs."""
    week = [x for x in week if x[1]]
    # The five hours begin with the first use, so without a reset nothing may be used yet. Anything else must not go unsaid.
    if any(used!=0 and not reset for used,reset in short): raise Unread("its five-hour limit has no reset time")
    short = [x for x in short if x[1]]
    if not week: raise Unread("its answer has no weekly limit with a reset time")
    out = dict(zip(("left_pct","resets_at"),min((left(u),r) for u,r in week)))
    if short: out.update(zip(("short_left_pct","short_resets_at"),min((left(u),r) for u,r in short)))
    return out

def ask_claude(folder):
    # A file and not a pipe, because a program left behind could hold a pipe open for ever.
    with tempfile.TemporaryFile() as out:
        p = start([found("claude"),"-p","/usage","--output-format","stream-json","--verbose","--no-session-persistence","--safe-mode"],folder,stdin=subprocess.DEVNULL,stdout=out)
        try: code = p.wait(WAIT)
        except subprocess.TimeoutExpired: raise Unread("its program did not answer in time") from None
        finally: end(p)
        out.seek(0); return code,out.read(MOST).decode("utf-8","replace")
def moment(text):
    try:
        t = datetime.fromisoformat(text.replace("Z","+00:00"))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (ValueError,AttributeError,OverflowError): return None
def claude(answer):
    code,text = answer
    seen = events(text)
    first = next((e for e in seen if e.get("subtype")=="init"),{})
    last = next((e for e in reversed(seen) if e.get("type")=="result"),None)
    version = re.match(r"(\d+)\.(\d+)\.(\d+)",str(first.get("claude_code_version")))
    if version and tuple(map(int,version.groups()))<OLDEST_CLAUDE: raise Unread("Claude Code is too old. Update it")
    if code or last is None or last.get("is_error"): raise Unread("Claude Code reported an error")
    if last.get("num_turns")!=0: raise Unread("Claude Code may have asked a model. Stop this task and check")
    if OLD.search(json.dumps([last.get("result"),*(e.get("message") for e in seen if e.get("type")=="assistant")],ensure_ascii=False)): raise Unread("Claude Code only had older figures")
    report = next((e["usage_report"] for e in seen if e.get("type")=="assistant" and isinstance(e.get("usage_report"),dict)),{})
    rows = (report.get("rate_limits") or {}).get("limits") if isinstance(report.get("rate_limits") or {},dict) else None
    if not isinstance(rows,list): raise Unread("Claude Code gave no plan figures. Is it signed in with the subscription?")
    def of(kind): return [(r.get("percent"),moment(r.get("resets_at"))) for r in rows if isinstance(r,dict) and r.get("kind")==kind]
    return reading(of("weekly_all"),of("session"))

QUESTION = ({"id":0,"method":"initialize","params":{"clientInfo":{"name":"atlas_allowance","title":"Atlas allowance reader","version":"1"}}},
    {"method":"initialized"},{"id":1,"method":"account/rateLimits/read","params":{"excludeResetCreditDetails":True}})
def ask_codex(folder):
    p = start([found("codex"),"app-server"],folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    answer = []
    def listen():
        size = 0
        for line in p.stdout:
            size += len(line)
            for e in events(line.decode("utf-8","replace")):
                if e.get("id")==1 and "method" not in e: answer.append(e); return
            if size>MOST: return
    heard = threading.Thread(target=listen,daemon=True)
    try:
        # It answers only while its input stays open.
        p.stdin.write("".join(json.dumps(q)+"\n" for q in QUESTION).encode()); p.stdin.flush()
        heard.start(); heard.join(WAIT)
    except OSError: pass
    finally:
        try: p.stdin.close()
        except OSError: pass
        end(p)
        if not heard.is_alive(): p.stdout.close()
    if not answer: raise Unread("its program did not answer in time")
    return answer[0]
def codex(answer):
    result = answer.get("result")
    if not isinstance(result,dict): raise Unread("Codex gave no plan figures. Is it signed in with ChatGPT?")
    several = result.get("rateLimitsByLimitId")
    limits = several.get("codex") if isinstance(several,dict) and several.get("codex") else result.get("rateLimits")
    windows = [w for w in (limits.get("primary"),limits.get("secondary")) if isinstance(w,dict)] if isinstance(limits,dict) else []
    def of(minutes):
        out = []
        for w in windows:
            if w.get("windowDurationMins")!=minutes: continue
            try: reset = datetime.fromtimestamp(w["resetsAt"],timezone.utc)
            except (KeyError,TypeError,ValueError,OverflowError,OSError): reset = None
            out.append((w.get("usedPercent"),reset))
        return out
    got = reading(of(WEEK),of(SHORT))
    # Codex can be blocked for a reason that the percentages do not show. A limit that is used up says it by itself.
    blocked = result.get("ordinaryUsageAllowed") is False or limits.get("spendControlReached") is True or limits.get("rateLimitReachedType")
    if blocked and got["left_pct"] and got.get("short_left_pct",1): raise Unread("Codex says it may not be used now, whatever its limits show")
    return got

PROVIDERS = dict(claude=(ask_claude,claude),codex=(ask_codex,codex))
def read(name):
    ask,understand = PROVIDERS[name]
    at = datetime.now(timezone.utc)      # before the question, so that a slow answer never looks newer than it is
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder: answer = ask(folder)
    got = understand(answer)
    # A limit that reset while the question was under way is no longer this one.
    soon = datetime.now(timezone.utc)+timedelta(minutes=1)
    if got["resets_at"]<=soon: raise Unread("the week has just reset or is about to")
    if "short_resets_at" in got and got["short_resets_at"]<=soon:
        if not got["short_left_pct"]: raise Unread("its five-hour limit is used up and about to reset")
        del got["short_left_pct"],got["short_resets_at"]
    return {k:v.isoformat() if isinstance(v,datetime) else v for k,v in dict(observed_at=at,**got).items()}

# ─── One run ─────────────────────────────────────────────────────────────────
REFUSED = {"401":"Atlas no longer accepts this sign-in. A restore signs every limited sign-in out. Make a new one, as in HOST.md section 14",
           "403":"the owner has not named this sign-in for these readings, as in HOST.md section 14"}
def options(argv):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider",action="append",choices=list(PROVIDERS),help="read only this one. Repeatable. Without it both are read")
    p.add_argument("--token-file",default=str(Path.home()/"AtlasAllowance"/"token"),help="the reader's own sign-in to Atlas")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--print",action="store_true",help="show the readings without sending them")
    return p.parse_args(argv)
def work(a):
    """One run. Gives the line for the log and whether every provider was read."""
    token = None
    if not a.print:
        try: token = dns_reporter.secret(a.token_file,"token")
        except SystemExit as e: sys.exit(str(e.code).replace("AtlasReader","AtlasAllowance"))      # it names another reader's folder
    said,fine = [],True
    for name in dict.fromkeys(a.provider or PROVIDERS):
        try:
            got = read(name)
            if a.print: print(json.dumps({name:got},indent=1))
            else: reporter.send(a.base,token,dict(got,request_id=uuid.uuid4().hex),f"/v1/allowance/{name}/report")
            said.append(f"{name}: {got['left_pct']:g}% of the week left")
        except Unread as e: said.append(f"{name}: not read, {e}"); fine = False
        except reporter.Refused as e: said.append(f"{name}: not sent, {REFUSED.get(str(e.code).rsplit(' ',1)[-1],e.code)}"); fine = False
        except Exception as e: said.append(f"{name}: not read, {type(e).__name__}"); fine = False
    return "; ".join(said),fine
def main(argv=None):
    a = options(argv)
    # pythonw shows nothing, so the log is where a run says how it ended. --print writes nothing.
    log = None if a.print else Path(a.token_file).with_name("log.txt")
    try: said,fine = work(a)
    except SystemExit as e:
        if log and e.code: note(log,f"Failed: {e.code}")
        raise
    except Exception as e:
        if log: note(log,f"Failed: {type(e).__name__}")
        raise
    if log: note(log,said)
    if not fine: sys.exit(said)
    if not a.print: print(said)
if __name__=="__main__": main()
