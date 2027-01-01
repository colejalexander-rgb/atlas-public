"""Run the portable gates in a disposable copy with no inherited app credentials."""
import argparse, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent
python = sys.executable
unit = [python, "-B", "-m", "unittest", "-v"]
def names(folder,pattern): return [p.name for p in sorted((root/folder).glob(pattern))]
def modules(folder): return [n[:-3] for n in names(folder,"test_*.py")]
def script(folder,name): return (folder,[python,"-B",name])
def node(folder,*words): return (folder,["node",*words])
# A test or a browser check is found by its name, so a new file runs without an entry here. Keep one entry to a line, so that two branches can each add one.
# Atlas's own tests are split so they run side by side. Every test file belongs to exactly one of these.
alone = [
    "test_agents",
    "test_burble_weather",
    "test_hostile",
    "test_isolated",
    "test_loop",
    "test_workflow",
]
others = [n for n in modules("atlas") if n not in alone]
atlas = [("atlas",unit+[name]) for name in alone]+[("atlas",unit+others[i::4]) for i in range(4)]
# These smoke files need no browser and run with the other gates. Every other atlas/smoke_*.py is a browser check.
NO_BROWSER = [
    "smoke_worker.py",
    "smoke_pool.py",
    "smoke_workflow.py",
    "smoke_gaming.py",
]
SAFARI = "smoke_safari.py"   # Needs WebKit instead of Chromium.
def browser_gates(): return [script("atlas",n) for n in names("atlas","smoke_*.py") if n not in NO_BROWSER and n!=SAFARI]
gates = [
    ("tools", unit),
    *atlas,
    *((*g,{"ATLAS_TS_HOST":"atlas.example.ts.net"}) for g in atlas),
    *(script("atlas",n) for n in NO_BROWSER),
    script("atlas","acceptance.py"),
    *(node("atlas",n) for n in names("atlas","test_*.*js")),
    script("install/host-readiness","static_validate.py"),
    ("apps/jobs", unit),
    ("apps/experiments", unit),
    node("apps/gigcheck","test.js"),
    node("apps/burble","test.js"),
    ("apps/finance", unit),
    script("apps/finance","demo.py"),
    *(node("apps/finance",n) for n in names("apps/finance","test_*.*js")),
    ("apps/bridge", unit),
    script("home/home-assistant","validate.py"),
    ("home/home-assistant", unit),
    ("home/network", unit),
    node("home/monitoring","--test","test.mjs"),
    ("home/monitoring", unit),
    ("apps/sdr", unit),
    ("apps/media", unit),
    ("apps/parked", unit),
    ("linux", unit+["test_backup"]),
    ("linux", unit+[n for n in modules("linux") if n!="test_backup"]),
    ("tools/migration", unit),
    ("install", unit),
    ("tools/template", unit),
]
# About how many seconds the slow ones take at GitHub, only to share the work out evenly. A wrong number costs time, not coverage.
SECONDS = {
    "install":60,
    "apps/jobs":18,
    "smoke_agents.py":9,
    "smoke_balance.py":8,
    "smoke_browser.py":13,
    "smoke_chain.py":12,
    "smoke_changes.py":25,
    "smoke_chat.py":42,
    "smoke_crewmap.py":15,
    "smoke_finance.py":15,
    "smoke_frame.py":45,
    "smoke_gaming.py":10,
    "smoke_gig.py":11,
    "smoke_income.py":25,
    "smoke_jobapply.py":14,
    "smoke_jobday.py":14,
    "smoke_joblimits.py":12,
    "smoke_jobs.py":42,
    "smoke_jobsearch.py":13,
    "smoke_layout.py":18,
    "smoke_orbit.py":6,
    "smoke_panel.py":16,
    "smoke_passkeys.py":9,
    "smoke_pool.py":14,
    "smoke_push.py":15,
    "smoke_real.py":11,
    "smoke_search.py":12,
    "smoke_states.py":12,
    "smoke_today.py":14,
    "smoke_versions.py":22,
    "test_agents":35,
    "test_backup":8,
    "test_burble_weather":18,
    "test_hostile":38,
    "test_isolated":14,
    "test_loop":15,
    "test_readiness":30,
    "test_workflow":5,
}
def seconds(gate): return SECONDS.get(gate[0]) or sum(SECONDS.get(word,2 if word.startswith("test_") else 0) for word in gate[1]) or 5
# These compare a page of docs with the code.
NEED_DOCS = ("tools","tools/template","home/home-assistant","home/network","install","install/host-readiness","apps/finance")
def share(gates,part,parts):
    """One computer's share of the gates, slowest first. Together the shares hold every gate once."""
    shares = [[] for _ in range(parts)]
    for gate in sorted(gates,key=seconds,reverse=True): min(shares,key=lambda s:sum(map(seconds,s))).append(gate)
    return shares[part-1]
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser",action="store_true")
    parser.add_argument("--browser-only",action="store_true",help="leave out every other gate")
    parser.add_argument("--part",default="1/1",help="run one share of the gates, such as 2/3, so computers can divide them")
    chosen = parser.parse_args()
    part,parts = map(int,chosen.part.split("/"))
    if not 1<=part<=parts: parser.error("--part counts from 1, such as 2/3")
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character the gates print.
    folders = sorted({g[0].split("/")[0] for g in gates})   # All of them: Atlas reads files in other folders.
    if chosen.browser_only: gates = []
    if chosen.browser or chosen.browser_only:
        gates += browser_gates()
        # GitHub runs this one as a job of its own. The gates have another home folder, where Playwright's copy is not found.
        if os.environ.get("WEBKIT_PATH"): gates.append(script("atlas",SAFARI))
        else: print("Left out: the pages in Safari's engine. Set WEBKIT_PATH to WebKit's pw_run.sh to run them.")
    if twice := {str(g) for g in gates if gates.count(g)>1}: sys.exit(f"These checks are listed twice: {sorted(twice)}")
    sys.path.insert(0,str(root/"tools"))
    from copies import differences
    if drift := differences(): sys.exit("Copied files need attention:\n"+"\n".join(drift))
    from private import found, private_words
    if leaks := found(words=private_words()): sys.exit("This looks private and does not belong in Git:\n"+"\n".join(leaks))
    from combine import outdated
    if late := outdated(): sys.exit("\n".join(late))
    from dates import problems
    if undated := problems(): sys.exit("\n".join(undated))
    from status import problems as unsaid
    if stale := unsaid(): sys.exit("\n".join(stale))
    from docs import problems as astray
    if wrong := astray(): sys.exit("\n".join(wrong))
    from updates import gaps
    if unwatched := gaps(): sys.exit("\n".join(unwatched))
    # Slowest first, so nothing long is left waiting at the end.
    gates = share(gates,part,parts)
    if not gates: sys.exit("This share is empty. Use fewer parts.")
    failures = []
    skip = shutil.ignore_patterns("*.db*",".env*","__pycache__",".venv","node_modules")
    def run(gate):
        """One gate in its own copy of the source, so gates can run side by side."""
        folder,cmd,*extra = gate; began = time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            env = {k:os.environ[k] for k in ("PATH","SYSTEMROOT","PATHEXT","LD_LIBRARY_PATH","LANG","CHROMIUM_PATH","WEBKIT_PATH") if k in os.environ}
            env.update(HOME=tmp,USERPROFILE=tmp,TMPDIR=tmp,TEMP=tmp,TMP=tmp,PYTHONDONTWRITEBYTECODE="1",NO_PROXY="127.0.0.1,localhost")
            shutil.copy(root/"compose.yaml",tmp)
            if folder == "tools":
                for doc in ("README.md", "verify.py", ".dockerignore", ".gitattributes"): shutil.copy(root/doc, tmp)
            if folder == "tools/template":   # A new project takes these from Atlas.
                shutil.copy(root/".gitattributes",tmp)
                shutil.copytree(root/".github",Path(tmp)/".github")
            if folder in NEED_DOCS: shutil.copytree(root/"docs",Path(tmp)/"docs",ignore=skip)
            for name in folders: shutil.copytree(root/name,Path(tmp)/name,ignore=skip)
            try:
                done = subprocess.run(cmd,cwd=Path(tmp)/folder,env={**env,**(extra[0] if extra else {})},timeout=600,   # Far above the slowest gate, so only one that hangs is stopped.
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                return done.stdout, done.returncode and f"exit status {done.returncode}", time.monotonic()-began
            except subprocess.TimeoutExpired as error: return error.stdout or b"", "timed out", time.monotonic()-began
            except OSError as error: return b"", str(error), 0
    # Many gates mostly wait, so two fit on two processors. Browser gates are heavier and keep one there.
    least = 1 if chosen.browser or chosen.browser_only else 2
    # ATLAS_JOBS sets another number, as GitHub's computers do.
    with ThreadPoolExecutor(int(os.environ.get("ATLAS_JOBS") or min(4,max(least,(os.cpu_count() or 2)//2)))) as pool:
        for (folder,cmd,*extra),(output,problem,took) in zip(gates,pool.map(run,gates)):
            print("Checking",folder,*cmd,*extra,f"{took:.0f}s","FAILED: "+problem if problem else "")
            print(output.decode(errors="replace"),flush=True)
            if problem: failures.append((folder,cmd[-1],problem))
    print(len(gates)-len(failures),"of",len(gates),"gates passed",failures)
    sys.exit(bool(failures))
