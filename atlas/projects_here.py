"""Which projects agents may work on at this computer, and what a job's words for them mean here (TEAM-01).

  python projects_here.py list                 the projects, their tests and which commit each copy stands on
  python projects_here.py refresh NAME         make a new copy from the project's own source and use it from now on

ATLAS_PROJECTS names a JSON file that only the person at this computer writes:
  {"sample": {"from": "https://github.com/someone/sample.git", "branch": "main", "folder": "/srv/atlas-copies",
              "tests": {"unit": ["python3", "-B", "-m", "unittest"]}, "protect": ["tests", ".github"]}}
A pass needs the proof that the tests ran. unittest and pytest are known. For another test program, "proof" says what it prints at the end, with one
group around the number of tests, and it can ask for more than one test: "proof": {"unit": {"says": "^([0-9]+) checks passed$", "least": 12}}
"named" protects files by a rule for their names, wherever they lie, such as "named": ["test_*.py"]. It is worked out from each copy, so a test that is
new on the branch is protected as soon as the copy has it. A job may not add a file that such a rule fits either, except a test.
A test for tests that are written before the work has {file} in its command, for the name of the ticket's own file (LINE-03).
refresh adds "copy", the folder that agents work from. It never touches an older copy, because a result that nobody has taken
over yet may exist nowhere else. A job only names a project and a test. It can never bring a folder or a command.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
from dataclasses import dataclass, replace
from pathlib import Path
import isolated, proof
from isolated import Ended, git, inside
from settings import setting

PAUSE = 2      # seconds before a copy is looked at again that seemed damaged
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
RULE = re.compile(r"[A-Za-z0-9_.-]*\*?[A-Za-z0-9_.-]+\*?[A-Za-z0-9_.-]*")      # so never only a star
FIELDS = {"from","branch","folder","tests","protect","named","copy","proof"}

class Unknown(Exception):
    """This computer cannot do a job for that project or test. The words say what is missing."""

@dataclass(frozen=True)
class Project:
    name:str
    source:str
    branch:str
    folder:Path
    tests:dict          # each name with its command, as a list
    proof:dict          # what each test must print to count (proof.py)
    protect:tuple       # paths that no job may change
    named:tuple         # rules for the names of more such files, with * for any part of a name
    copy:Path|None      # what agents work from, or None before the first refresh

def where():
    named = setting("PROJECTS")
    if not named: raise Unknown("Set ATLAS_PROJECTS to the file that lists this computer's projects")
    return Path(named)
def words(v): return isinstance(v,str) and v!="" and "\0" not in v
def one(name,said):
    if not NAME.fullmatch(name): raise Unknown(f"{name[:40]!r} is not a name for a project. Use small letters, digits and dashes")
    if not isinstance(said,dict) or set(said)-FIELDS: raise Unknown(f"{name} has something that does not belong in the list of projects")
    source,branch,folder,tests,protect,copy = said.get("from"),said.get("branch","main"),said.get("folder"),said.get("tests"),said.get("protect"),said.get("copy")
    if not words(source) or source.startswith("-") or "::" in source: raise Unknown(f"{name} does not say where it comes from")
    if not words(branch) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*",branch) or ".." in branch: raise Unknown(f"The branch of {name} is not a plain name")
    if not words(folder) or not Path(folder).is_absolute() or copy is not None and not (words(copy) and Path(copy).is_absolute()): raise Unknown(f"Give the folders of {name} in full")
    if not (isinstance(tests,dict) and tests and all(NAME.fullmatch(k) and isinstance(v,list) and v and all(map(words,v)) for k,v in tests.items())): raise Unknown(f"{name} needs at least one test, each with a name and a command as a list")
    shows = said.get("proof",{})
    if not isinstance(shows,dict) or set(shows)-set(tests): raise Unknown(f"The proof of {name} names a test that is not there")
    try: shows = {k:proof.asked(shows.get(k,{})) for k in tests}
    except proof.Wrong as e: raise Unknown(f"{name}: {e}") from None
    # Without a protected file an agent could pass by changing the test. So the list has to be there, even if it is short.
    if not (isinstance(protect,list) and protect and all(map(words,protect))): raise Unknown(f"Say which files of {name} no job may change, its tests first of all")
    try: protect = tuple(inside(p) for p in protect)
    except Ended as e: raise Unknown(f"{name}: {e}") from None
    if any(re.search(r"[*?\[\\]|^:",p) for p in protect): raise Unknown(f"Name the protected files and folders of {name} in full. A pattern protects nothing here. It belongs under named")
    named = said.get("named",[])
    if not isinstance(named,list) or not all(words(x) and RULE.fullmatch(x) for x in named): raise Unknown(f"A rule under named in {name} is the name of a file, with * for any part of it, such as test_*.py")
    return Project(name,source,branch,Path(folder),{k:list(v) for k,v in tests.items()},shows,protect,tuple(named),Path(copy) if copy else None)
def read():
    try: said = json.loads(where().read_text(encoding="utf-8"))
    except (OSError,ValueError,RecursionError): raise Unknown("The list of this computer's projects cannot be read") from None
    if not isinstance(said,dict): raise Unknown("The list of this computer's projects is not in the form that projects_here.py describes")
    return said
def find(name,test):
    """The project, the test's command and what it must print, for a job's two names. Anything unknown starts nothing."""
    said = read()
    if name not in said: raise Unknown(f"The project {name} is not set up on this computer")
    p = one(name,said[name])
    if test not in p.tests: raise Unknown(f"The project {name} has no test called {test} on this computer")
    if p.copy is None or not p.copy.is_dir(): raise Unknown(f"The project {name} has no copy on this computer yet. Run projects_here.py refresh {name}")
    # An update of Atlas can bring a new list before the newest project could be fetched. The older copy keeps its tests at other places.
    if gone := [x for x in p.protect if not (p.copy/x).exists()]: raise Unknown(f"The copy of {name} on this computer is older than its list of protected files: it has no {gone[0]}. The next refresh makes a new one")
    try: named = meant(p,p.copy)
    except Ended: raise Unknown(f"The copy of {name} on this computer cannot be read, so nothing starts in it. The next refresh makes a new one") from None
    return replace(p,protect=p.protect+named),p.tests[test],p.proof[test]
def meant(p,copy):
    """The files that the rules for names mean in this copy. A rule that fits none is a mistake, as it would protect nothing."""
    files = [f for f in git(copy,"ls-files","-z").split("\0") if f] if p.named else []; out = []
    for rule in p.named:
        fits = isolated.called(rule); found = [f for f in files if fits.fullmatch(f.rsplit("/",1)[-1])]
        if not found: raise Unknown(f"No file of {p.name} is called {rule}, so that rule protects nothing. Correct the list")
        out += found
    return tuple(f for f in dict.fromkeys(out) if not any(f==x or f.startswith(x+"/") for x in p.protect))

def commit(copy): return git(copy,"rev-parse","HEAD").strip()
# What Git only disapproves of in files that a job may write. That is no damage, and the commit would come along into each new copy.
# The two called Missing come from a repository inside a job's folder of that name. A file that is truly lost is still found, as a missing blob.
STYLE = [x for id in "gitmodulesUrl gitmodulesName gitmodulesPath gitmodulesUpdate gitmodulesParse gitmodulesLarge gitmodulesBlob gitmodulesSymlink gitmodulesMissing gitattributesMissing gitattributesLineLength gitattributesLarge gitattributesBlob".split() for x in ("-c",f"fsck.{id}=ignore")]
def sound(copy): git(copy,*STYLE,"fsck","--no-dangling","--no-progress"); return True
def whole(copy,head):
    """Whether a copy stands on that commit and nothing in it is damaged. A power cut can leave files empty. Asked twice, as a job that starts or ends just then looks the same."""
    for again in (True,False):
        try:
            if isolated.usable(copy) is None and commit(copy)==head and not git(copy,"status","--porcelain","--untracked-files=no").strip() and sound(copy): return True
        except Ended: pass
        if again: time.sleep(PAUSE)
    return False
def source(p,*args):
    """Ask the project's own source. The person's own Git settings apply here, such as a proxy or a sign-in for a private project. Nothing of the project runs."""
    try: r = subprocess.run(["git","-c","core.logAllRefUpdates=false","-c","core.hooksPath=/dev/null","-c","protocol.ext.allow=never",*args],
        capture_output=True,text=True,errors="replace",stdin=subprocess.DEVNULL,env={**os.environ,"GIT_TERMINAL_PROMPT":"0","GIT_LFS_SKIP_SMUDGE":"1"},timeout=600)
    except subprocess.TimeoutExpired: raise Unknown(f"{p.name} could not be copied from its source in ten minutes") from None
    if r.returncode: raise Unknown(f"{p.name} could not be copied from its source. Git ended with {r.returncode}")      # its own words can hold an address with a sign-in
    return r.stdout
def fits(p,at):
    """Refuse a list that protects nothing in this copy."""
    if gone := [x for x in p.protect if not (at/x).exists()]: raise Unknown(f"{p.name} has no {gone[0]}, so naming it protects nothing. Correct the list")
    if x := isolated.linked(at,p.protect+meant(p,at)): raise Unknown(f"{p.name}: {isolated.LINKED.format(x)}")
def along(old,copy):
    """Bring the results that wait in an older copy, so that the next job of their workflow can still be built on them."""
    try: bring(old,copy,"+refs/heads/atlas/*:refs/heads/atlas/*"); return
    except Ended: pass
    try: refs = git(old,"for-each-ref","--format=%(refname)","refs/heads/atlas/").split()
    except Ended: return
    bring(old,copy,*(f"+{r}:{r}" for r in refs))
def bring(old,copy,*refs):
    """Fetch these from another copy, and where that fails, one by one. Of a damaged copy that brings what can still be read. Returns what did not come."""
    fetch = lambda *some:git(copy,"-c","protocol.file.allow=always","fetch","-q","--no-tags","--no-write-fetch-head","--",str(old),*some); left = []
    if not refs: return left
    try: fetch(*refs); return left
    except Ended:
        if "*" in refs[0]: raise
    for r in refs:
        try: fetch(r)
        except Ended: left.append(r)
    return left
def refresh(name):
    """Use a copy of the newest commit, without a remote, from now on. Returns the project and whether that copy is new. Nothing is copied while the one in use is the newest and whole."""
    said = read()
    if name not in said: raise Unknown(f"The project {name} is not set up on this computer")
    p = one(name,said[name]); p.folder.mkdir(parents=True,exist_ok=True)
    for left in p.folder.glob(".making-*"):      # half a clone of a run that was killed. A day later none is still being made
        if time.time()-left.stat().st_mtime>86400: shutil.rmtree(left,ignore_errors=True)
    now = source(p,"ls-remote","-q","--exit-code","--",p.source,"refs/heads/"+p.branch).splitlines(); now = next((at for at,_,ref in (x.partition("\t") for x in now) if ref=="refs/heads/"+p.branch),None)      # Git also finds names that only end like this
    if now is None: raise Unknown(f"{p.name} could not be copied from its source. It has no branch {p.branch}")
    if p.copy and p.copy.is_dir() and whole(p.copy,now): fits(p,p.copy); return p,False
    with tempfile.TemporaryDirectory(prefix=".making-",dir=p.folder) as d:
        made = Path(d)/"copy"
        source(p,"clone","-q","--no-hardlinks","--no-tags","--single-branch","--branch",p.branch,"--",p.source,str(made))      # the source stays out of the copy's own records, as it can hold a sign-in
        git(made,"remote","set-head","origin","--delete"); git(made,"remote","remove","origin"); git(made,"config","atlas.disposable","true"); fits(p,made)
        head = commit(made); n = 1
        # A copy that no longer stands on its own commit, or is damaged, is left alone, and the new one gets a number.
        while (copy := p.folder/(f"{name}-{head[:12]}"+(f"-{n}" if n>1 else ""))).exists() and not whole(copy,head): n += 1
        new = not copy.exists()
        if new:
            if not whole(made,head): raise Unknown(f"The new copy of {p.name} is damaged, so the one before stays in use. Look at the disk")      # and not one more each time
            os.rename(made,copy)
    isolated.usable(copy)
    if p.copy and p.copy!=copy and p.copy.is_dir(): along(p.copy,copy)
    file,said = where().resolve(),read()      # read again, so that a change made meanwhile is kept
    if name not in said: raise Unknown(f"The project {name} is not set up on this computer")
    said[name]["copy"] = str(copy)
    held,fresh = tempfile.mkstemp(dir=file.parent,prefix=file.name)      # nobody else can read it, as the list may hold a sign-in
    with os.fdopen(held,"w",encoding="utf-8") as f: f.write(json.dumps(said,indent=2)+"\n")
    shutil.copymode(file,fresh); os.replace(fresh,file)
    return one(name,said[name]),new

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    do = p.add_subparsers(dest="do",required=True); do.add_parser("list"); do.add_parser("refresh").add_argument("name")
    a = p.parse_args()
    try:
        if a.do=="refresh": made,new = refresh(a.name); print(f"{made.name} now works from {made.copy}"+("" if new else ". Nothing newer was there")); return
        for name,said in read().items():
            x = one(name,said); print(f"{name}: tests {', '.join(x.tests)}. "+(f"Copy {x.copy} on {commit(x.copy)[:12]}" if x.copy and x.copy.is_dir() else "No copy yet"))
    except (Unknown,Ended,OSError) as e: sys.exit(str(e))
    except subprocess.SubprocessError: sys.exit("Git did not finish")

if __name__=="__main__": main()
