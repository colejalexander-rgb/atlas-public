"""Open a pull request for work that the owner accepted in Atlas (LINE-04). No AI, no Git and nothing of a change is run.

  python deliver.py          ask Atlas every minute, in the container `deliver` (atlas/compose.deliver.yaml)
  python deliver.py --key    take the owner's key for GitHub, hidden, try what it may do and keep it (install/connect_github.py)

It takes the change as the owner read it, puts it on the newest main in memory, and checks every file against the name that Git
gave its contents. Then it makes one branch and one pull request. It holds two secrets, each in a file that only this container
has: its sign-in to Atlas, which can only ask for this work and say how it went, and the key for GitHub. GitHub has no right for
opening branches that does not also allow merging, so WRITES below is all it ever sends there. Standard library only.
"""
import argparse, base64, datetime, getpass, hashlib, json, os, re, signal, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

PROJECT,TO = "atlas","colejalexander-rgb/atlas-public"      # the project as jobs name it, and the one repository it goes to
MAIN,OURS = "main","agents/"
API,ATLAS = "https://api.github.com","http://atlas:8000"
KEYS = Path(os.environ.get("ATLAS_DELIVER_KEYS","/keys")); EVERY,AGAIN = 60,300      # seconds between two looks, and after trouble
WRITES = ("git/blobs","git/trees","git/commits","git/refs","pulls")      # each only as a POST, which makes something new
PLAIN,MARK = ("100644","100755"),"Atlas-Change: "
KIND = re.compile(r"github_pat_[A-Za-z0-9_]{30,250}")

# What an assistant or an editor reads by itself, as instructions or settings, wherever it lies. Such files are the owner's to change.
LOADED = re.compile(r"(claude|agents|codex|gemini)(\.[a-z]+)?\.(md|mdc|json|toml)|(agent|conventions|copilot-instructions|skill)\.(md|mdc)|mcp\.json|(warp|qwen|crush)\.md|opencode\.jsonc?|.+\.code-workspace",re.I)
PLAIN_DOTS = {".gitignore",".gitattributes",".gitmodules",".gitkeep",".dockerignore",".editorconfig",".env.example",".python-version",".nvmrc",".prettierignore",".eslintignore"}      # plain lists and values, which no assistant or editor reads as orders
def steering(path):
    """Whether a file at this path is read as instructions or settings for an assistant or an editor. isolated.py asks the same."""
    *folders,name = [p.rstrip(". ") for p in path.split("/")]
    return any(p.startswith(".") for p in folders) or name.startswith(".") and name.lower() not in PLAIN_DOTS or bool(LOADED.fullmatch(name))

class Trouble(Exception):
    """Something outside this work, so it is tried again later. The word is one that Atlas knows."""
class Unfit(Exception):
    """This work cannot be sent as it is. The words say why, for the owner."""
class Changed(Exception):
    """The owner stopped it or took it back while it was being prepared."""

# ─── The change ──────────────────────────────────────────────────────────
def named(data): return hashlib.sha1(b"blob %d\0"%len(data)+data).hexdigest()
def path(text,side):
    """A plain path from a line of a diff. Git puts any other in quotes, and those are not sent by itself."""
    if not text.startswith(side): raise Unfit("The change has a file name that is not plain, so it cannot be sent by itself")
    p = text[len(side):]
    if not re.fullmatch(r"[\x20-\x7e]+",p) or any(x in ("",".","..") or x.lower()==".git" for x in p.split("/")) or "\\" in p: raise Unfit("The change has a file name that is not plain, so it cannot be sent by itself")
    if p.split("/")[0].lower()==".github": raise Unfit("The change touches .github, which decides what GitHub checks. That is never sent by itself")
    if steering(p): raise Unfit(f"The change touches {p[:150]}, which an assistant or an editor reads by itself. That is never sent by itself")
    return p
def parse(diff):
    """The files of a change, as Git wrote it with full names of their contents."""
    out,lines,n = [],diff.split("\n"),0
    if lines[-1]=="": lines.pop()
    def head(): return n<len(lines) and not lines[n].startswith("diff --git ")
    while n<len(lines):
        if not lines[n].startswith("diff --git a/"): raise Unfit("The change cannot be read, so it cannot be sent by itself")
        both = lines[n][11:]; n += 1; f = dict(old=None,new=None,mode=None,was=None,before=None,after=None,hunks=[],plus=[]); made = gone = False; sides = []
        while head() and not lines[n].startswith("@@ "):
            word = lines[n]; n += 1
            if m := re.fullmatch(r"new file mode (\d+)",word): f["mode"],made = m[1],True
            elif m := re.fullmatch(r"deleted file mode (\d+)",word): f["was"],gone = m[1],True
            elif m := re.fullmatch(r"old mode (\d+)",word): f["was"] = m[1]
            elif m := re.fullmatch(r"new mode (\d+)",word): f["mode"] = m[1]
            elif m := re.fullmatch(r"index ([0-9a-f]{40})\.\.([0-9a-f]{40})(?: (\d+))?",word):
                f["before"],f["after"] = m[1],m[2]
                if m[3]: f["was"] = f["mode"] = m[3]
            elif word.startswith("rename from "): f["old"] = path("a/"+word[12:],"a/")
            elif word.startswith("rename to "): f["new"] = path("b/"+word[10:],"b/")
            elif word.startswith("similarity index "): pass
            elif word.startswith(("--- ","+++ ")): sides.append(word)
            elif word.startswith(("Binary files ","GIT binary patch")): raise Unfit("The change holds a picture or another file that is not text, so it cannot be sent by itself")
            else: raise Unfit("The change cannot be read, so it cannot be sent by itself")
        if not f["old"]:
            half = len(both)//2; a,b = path(both[:half],"a/"),path(both[half+1:],"b/")
            if a!=b or both[half]!=" ": raise Unfit("The change has a file name that is not plain, so it cannot be sent by itself")
            f["old"],f["new"] = None if made else a,None if gone else a
        elif both!=f"a/{f['old']} b/{f['new']}": raise Unfit("The change cannot be read, so it cannot be sent by itself")
        if sides and [x.rstrip("\t") for x in sides]!=["--- "+(f"a/{f['old']}" if f["old"] else "/dev/null"),"+++ "+(f"b/{f['new']}" if f["new"] else "/dev/null")]: raise Unfit("The change cannot be read, so it cannot be sent by itself")
        for mode in (f["was"],f["mode"]):
            if mode is not None and mode not in PLAIN: raise Unfit(f"{f['new'] or f['old']} is a link or a project inside the project, which is never sent by itself")
        while head():
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",lines[n]); n += 1
            if not m: raise Unfit("The change cannot be read, so it cannot be sent by itself")
            left,right = int(m[2] or 1),int(m[4] or 1); a,b,last = [],[],""
            while left or right or n<len(lines) and lines[n].startswith("\\"):
                line = lines[n] if n<len(lines) else ""; n += 1; mark,text = line[:1],line[1:]+"\n"
                if line=="\\ No newline at end of file" and last:
                    for side in ((a,b) if last==" " else (a,) if last=="-" else (b,)): side[-1] = side[-1][:-1]
                    last = ""; continue
                # Nothing follows a last line without its end, or two lines that were read apart would become one.
                if not mark or mark not in " -+" or mark!="+" and a and a[-1][-1:]!="\n" or mark!="-" and b and b[-1][-1:]!="\n": raise Unfit("The change cannot be read, so it cannot be sent by itself")
                last = mark
                if mark!="+": a.append(text); left -= 1
                if mark!="-": b.append(text); right -= 1
                if mark=="+": f["plus"].append(text)
                if left<0 or right<0: raise Unfit("The change cannot be read, so it cannot be sent by itself")
            f["hunks"].append((int(m[1]),a,b))
        out.append(f)
    return out
def cut(data): return [x+"\n" for x in data.split("\n")[:-1]]+([data.rsplit("\n",1)[-1]] if not data.endswith("\n") and data else [])
def patched(data,f,exact):
    """The new contents. exact: the file is the one the change was made from, so every part is at its own line. Otherwise each part has to fit in one place only."""
    where = f["new"] or f["old"]; no = Unfit(f"{where} has changed on main since, and this change no longer fits there. Take the acceptance back and let it be done again")
    try: lines = cut(data.decode("utf-8"))
    except UnicodeDecodeError: raise Unfit(f"{where} is not plain text, so it cannot be sent by itself") from None
    out,at = [],0
    for start,a,b in f["hunks"]:
        if exact: n = start-1 if a else start
        else:
            fits = [k for k in range(len(lines)-len(a)+1) if lines[k:k+len(a)]==a] if a else []
            if len(fits)!=1: raise no
            n = fits[0]
        if n<at or lines[n:n+len(a)]!=a: raise no
        out += lines[at:n]+b; at = n+len(a)
    out += lines[at:]
    if any(x[-1:]!="\n" for x in out[:-1]): raise Unfit("The change cannot be read, so it cannot be sent by itself")
    return "".join(out).encode()
def apply(files,read,diff):
    """Put one change on files, a dict of path to (mode, name of the contents). read gives the contents. Returns {path: (mode, contents) or None} and whether a file had moved on."""
    out,moved = {},False
    for f in parse(diff):
        old,new = f["old"],f["new"]; now = files.get(old) if old else None
        no = lambda:Unfit(f"{old or new} has changed on main since, and this change no longer fits there. Take the acceptance back and let it be done again")
        if new and new!=old and new in files:
            if files[new][1]==f["after"] and (not old or old not in files): continue      # it is there already
            raise no()
        if not old: content = patched(b"",f,True); mode = f["mode"]
        elif not new:
            if not now: continue
            if now[1]!=f["before"]: raise no()
            out[old] = None; continue
        else:
            if not now or f["was"] and now[0]!=f["was"] and now[0]!=f["mode"]: raise no()
            mode = f["mode"] or now[0]
            if f["after"] and now[1]==f["after"] and now[0]==mode and new==old: continue
            exact = not f["before"] or now[1]==f["before"]
            content = patched(read(now[1]),f,exact) if f["hunks"] else read(now[1]); moved |= not exact
            if not exact: f["after"] = None
        if f["after"] and named(content)!=f["after"]: raise Unfit(f"{new} would not be exactly what was accepted, so nothing is sent")
        if old and old!=new: out[old] = None
        out[new] = (mode,content)
    return out,moved

# ─── The two it talks to ─────────────────────────────────────────────────
class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None      # a key follows no redirect
def ask(url,key,body=None,host=None,seconds=30):
    r = urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),headers={"Authorization":"Bearer "+key,"User-Agent":"atlas-deliver","Accept":"application/json" if host else "application/vnd.github+json","Content-Type":"application/json",
        **({"Host":host} if host else {"X-GitHub-Api-Version":"2022-11-28"})})
    with urllib.request.build_opener(Stay,urllib.request.ProxyHandler({})).open(r,timeout=seconds) as f: return json.loads(f.read(64<<20) or b"null"),f.headers
class GitHub:
    def __init__(self,key,api=API): self.key,self.api,self.headers = key,api,{}
    def go(self,what,body=None,missing=False,taken=False):
        """One question about TO, or one of WRITES. missing: nothing there is an answer. taken: so is a no to what it says."""
        if body is not None and what not in WRITES or what=="git/refs" and body is not None and not str(body.get("ref")).startswith("refs/heads/"+OURS): raise ValueError("This program never sends that")
        try: said,self.headers = ask(f"{self.api}/repos/{TO}"+(f"/{what}" if what else ""),self.key,body); return said
        except urllib.error.HTTPError as e:
            if e.code==404 and missing or e.code==422 and taken: return None
            if body is not None and e.code in (400,409,422): raise Unfit("GitHub refused this change") from None      # it is about this work, so the next one does not wait for it
            limited = e.code==429 or e.code==403 and (e.headers.get("x-ratelimit-remaining")=="0" or e.headers.get("retry-after"))
            raise Trouble("limit" if limited else "key" if e.code==401 else "right" if e.code in (403,404) else "unreachable" if e.code>=500 else "repository") from None
        except (OSError,ValueError): raise Trouble("unreachable") from None
class Atlas:
    def __init__(self,token,base=ATLAS): self.token,self.base = token,base
    def post(self,what,**body):
        try: return ask(f"{self.base}/v1/deliveries/{what}",self.token,body,"127.0.0.1")[0]
        except urllib.error.HTTPError as e: return dict(on=False,delivery=None,refused=e.code)      # work is stopped, or the sign-in ended
        except (OSError,ValueError): return dict(on=False,delivery=None,refused=0)
    def next(self,trouble=None): return self.post("next",trouble=trouble)
    def done(self,job,**said): return self.post(urllib.parse.quote(job["task"],safe="")+"/done",request_id=uuid.uuid4().hex,digest=job["digest"],**said)

# ─── One pull request ────────────────────────────────────────────────────
def made(hub,job,base):
    """The commits of this work on a commit of main, or None when main holds all of it. The same work on the same commit always gets the same names."""
    tree = hub.go(f"git/commits/{base}")["tree"]["sha"]; said = hub.go(f"git/trees/{tree}?recursive=1")
    if said["truncated"]: raise Unfit("The project has too many files to be read at once, so nothing is sent by itself")
    files,known = {x["path"]:(x["mode"],x["sha"]) for x in said["tree"] if x["type"]!="tree"},{}; tip,moved = base,False
    def read(name):
        if name not in known:
            data = base64.b64decode(hub.go(f"git/blobs/{name}")["content"])
            if named(data)!=name: raise Trouble("unreachable")
            known[name] = data
        return known[name]
    when = datetime.datetime.fromtimestamp(job["at"],datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for part in job["parts"]:
        new,late = apply(files,read,part["diff"]); moved |= late
        if not new: continue
        there = {n for _,n in files.values()}      # what GitHub has already goes by its name, also a picture that only moved
        if any(x and not x[1] for x in new.values()): hub.go("git/blobs",dict(content="",encoding="utf-8")); there.add(named(b""))
        entries = [dict(path=p,mode=files[p][0],type="blob",sha=None) if x is None else dict(path=p,mode=x[0],type="blob",**(dict(sha=named(x[1])) if named(x[1]) in there else dict(content=x[1].decode()))) for p,x in new.items()]
        tree = hub.go("git/trees",dict(base_tree=tree,tree=entries))["sha"]
        for p,x in new.items():
            if x is None: files.pop(p)
            else: known[named(x[1])] = x[1]; files[p] = (x[0],named(x[1]))
        whole = hub.go(f"git/trees/{tree}?recursive=1")
        if whole["truncated"] or {x["path"]:(x["mode"],x["sha"]) for x in whole["tree"] if x["type"]!="tree"}!=files: raise Unfit("GitHub did not store exactly what was accepted, so nothing was opened")
        who = re.fullmatch(r"(.+) <(.+)>",part["author"]); who = dict(name=who[1],email=who[2],date=when)
        tip = hub.go("git/commits",dict(message=part["text"].rstrip("\n")+f"\nAtlas-Base: {base}\n",tree=tree,parents=[tip],author=who,committer=who))["sha"]
    return None if tip==base else (tip,moved)
def send(hub,atlas,job):
    """Open it once. Whatever was lost or cut short, a second time finds what the first one made. Returns what to tell Atlas."""
    if job["branch"]!=OURS+re.sub("[^A-Za-z0-9_-]","-",job["task"])+f"-{job['number']}-{job['digest'][:8]}": raise Unfit("The branch has no name that this program uses")
    repo = hub.go("")
    if repo["full_name"].lower()!=TO.lower() or repo["default_branch"]!=MAIN: raise Trouble("repository")
    find = lambda:hub.go("pulls?state=all&head="+urllib.parse.quote(f"{TO.split('/')[0]}:{job['branch']}",safe=""))
    def ours(had):
        if MARK+job["digest"] not in (had[0]["body"] or "").split("\n"): raise Unfit(f"GitHub has pull request {had[0]['number']} for that branch with other work, so nothing was opened")
        return dict(state="opened",pull=had[0]["number"])
    if had := find(): return ours(had)
    ref = hub.go(f"git/ref/heads/{job['branch']}",missing=True); moved = False
    if ref:
        # Its own branch from a try that was cut short names the main it began at, and the same work from there has the same name.
        tip = ref["object"]["sha"]; began = re.search(r"^Atlas-Base: ([0-9a-f]{40})$",hub.go(f"git/commits/{tip}")["message"],re.M); again = began and made(hub,job,began[1])
        if not again or again[0]!=tip: raise Unfit(f"GitHub has a branch {job['branch']} with other work, so nothing was opened")
        moved = again[1]
    else:
        base = hub.go(f"git/ref/heads/{MAIN}")["object"]["sha"]; new = made(hub,job,base)
        if not new: return dict(state="there")
        tip,moved = new
    now = atlas.next()
    if not now["on"] or not now["delivery"] or now["delivery"]["digest"]!=job["digest"]: raise Changed()
    if not ref and hub.go("git/refs",dict(ref=f"refs/heads/{job['branch']}",sha=tip),taken=True) is None: raise Unfit("GitHub refused the branch for this change")
    note = "\n\nMain had moved on since this was made. Each part went where its surrounding lines were found once, so look at it once more." if moved else ""
    opened = hub.go("pulls",dict(title=job["title"],head=job["branch"],base=MAIN,body=f"{job['body']}{note}\n\n{MARK}{job['digest']}"),taken=True)
    if opened: return dict(state="opened",pull=opened["number"])
    if had := find(): return ours(had)
    raise Unfit("GitHub refused the pull request for this change")

def secret(name):
    try: return (KEYS/name).read_text(encoding="ascii").strip()
    except (OSError,ValueError): return ""
LEFT = []      # what became of a job, when Atlas could not be told
def tell(atlas):
    """Atlas has to know of every pull request, also when work was stopped the moment it was opened."""
    while LEFT and atlas.done(LEFT[0][0],**LEFT[0][1]).get("refused") not in (0,401,403,500,502,503): LEFT.pop(0)
def turn(trouble,say=lambda text:print(text,flush=True),atlas=None,hub=None):
    """One look. Returns the trouble there is and how long to wait."""
    atlas = atlas or Atlas(secret("atlas")); hub = hub or (GitHub(key) if (key := secret("github")) else None); tell(atlas); said = atlas.next(trouble or (None if hub else "key"))
    if not (job := said.get("delivery")): return None,EVERY
    if not hub: return "key",AGAIN
    try: ended = send(hub,atlas,job)
    except Changed: return None,EVERY
    except Unfit as e: ended = dict(state="stopped",why=str(e)[:400])
    except Trouble as e: say(f"{job['task']}: not now ({e})"); atlas.next(str(e)); return str(e),AGAIN
    except Exception as e: say(f"{job['task']}: {type(e).__name__}"); ended = dict(state="stopped",why="The program could not work with this change, so nothing was sent")      # never its words, which could hold anything
    LEFT.append((job,ended)); tell(atlas); say(f"{job['task']}: {ended['state']} {ended.get('pull') or ''}".strip()); return None,0

# ─── The owner's key ─────────────────────────────────────────────────────
def tried(key,api=API):
    """What this key may do, without making anything that anyone sees. Returns when it ends, or stops with the reason."""
    if not KIND.fullmatch(key): raise Unfit("That is not a fine-grained key. It starts with github_pat_. An older kind reaches every repository, so it is not taken")
    hub = GitHub(key,api)
    try: hub.go("")
    except Trouble as e: raise Unfit({"key":"GitHub does not know this key","unreachable":"GitHub could not be reached"}.get(str(e),f"This key does not reach {TO}")) from None
    ends = hub.headers.get("github-authentication-token-expiration")
    try: others,_ = ask(f"{api}/user/repos?visibility=private&per_page=1",key)
    except (OSError,ValueError): raise Unfit("GitHub did not say which other repositories this key reaches. Try again") from None
    if others: raise Unfit("This key also reaches a private repository. Make one with Only select repositories, and select atlas-public alone")
    try: hub.go("git/blobs",dict(content="",encoding="utf-8"))
    except Trouble as e: raise Unfit("The key may not write Contents. Give it Contents: Read and write" if str(e)=="right" else "GitHub did not answer. Try again") from None
    try: hub.go("pulls",dict(title="x",head=OURS+"no-such-branch-"+uuid.uuid4().hex,base=MAIN),taken=True)      # refused as there is no such branch, which shows that it may ask
    except Trouble as e: raise Unfit("The key may not open pull requests. Give it Pull requests: Read and write" if str(e)=="right" else "GitHub did not answer. Try again") from None
    return ends
def take(owner=10004,api=API):
    for _ in range(3):
        key = getpass.getpass("Paste the key here and press Enter. It stays hidden: ").strip()
        try: ends = tried(key,api); break
        except Unfit as e: print(f"{e}.",flush=True)
    else: sys.exit("No key was kept")
    new = KEYS/"github.new"
    with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),"w",encoding="ascii") as f: f.write(key)
    if os.geteuid()==0: os.chown(new,owner,owner)
    os.replace(new,KEYS/"github"); print("The key works and is in its place."+(f" It ends on {ends[:10]}." if ends else ""),flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--key",action="store_true")
    if p.parse_args().key: return take()
    def stop(*_): raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop); trouble = None
    while True:
        try: trouble,wait = turn(trouble)
        except Exception as e: print(f"This look failed: {type(e).__name__}",flush=True); trouble,wait = None,AGAIN      # never its words, which could hold anything. It does not end, or an update of Atlas would fail
        time.sleep(wait)

if __name__=="__main__": main()
