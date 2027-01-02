"""Run the portable gates in a disposable copy with no inherited app credentials."""
import argparse, os, re, shutil, subprocess, sys, tempfile, time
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
# Many small groups, so that no single one decides how long a computer takes.
atlas = [("atlas",unit+[name]) for name in alone]+[("atlas",unit+others[i::10]) for i in range(10)]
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
    *atlas,      # Once. No setting of this computer reaches a test, so one that depends on the server's settings sets them itself.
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
    "install":110,
    "apps/jobs":29,
    "smoke_advisors.py":8,
    "smoke_balance.py":5,
    "smoke_balances.py":10,
    "smoke_bank.py":39,
    "smoke_browser.py":17,
    "smoke_speed.py":30,
    "smoke_burble.py":50,
    "smoke_burble_loads.py":15,
    "smoke_chain.py":14,
    "smoke_changes.py":14,
    "smoke_chat.py":35,
    "smoke_crewmap.py":18,
    "smoke_endday.py":12,
    "smoke_whatif.py":8,
    "smoke_features.py":10,
    "smoke_finance.py":21,
    "smoke_food.py":12,
    "smoke_frame.py":14,
    "smoke_gaming.py":14,
    "smoke_income.py":11,
    "smoke_jobapply.py":13,
    "smoke_jobday.py":42,
    "smoke_jobdraft.py":13,
    "smoke_jobfetch.py":30,
    "smoke_joblimits.py":20,
    "smoke_joblooks.py":63,
    "smoke_joboptions.py":13,
    "smoke_jobplaces.py":25,
    "smoke_jobs.py":45,
    "smoke_jobsearch.py":32,
    "smoke_jobset.py":25,
    "smoke_jobshow.py":13,
    "smoke_jobtalks.py":11,
    "smoke_layout.py":24,
    "smoke_live.py":14,
    "smoke_ownapps.py":34,
    "smoke_panel.py":20,
    "smoke_passkeys.py":11,
    "smoke_pool.py":18,
    "smoke_push.py":20,
    "smoke_real.py":55,
    "smoke_resale.py":16,
    "smoke_search.py":14,
    "smoke_states.py":28,
    "smoke_today.py":16,
    "smoke_versions.py":22,
    "test_agents":70,
    "test_backup":11,
    "test_bank":30,
    "test_burble_weather":20,
    "test_first":30,
    "test_hostile":85,
    "test_isolated":55,
    "test_job_fetch":30,
    "test_job_known":25,
    "test_loop":36,
    "test_readiness":30,
    "test_workflow":20,
}
def seconds(gate): return SECONDS.get(gate[0]) or sum(SECONDS.get(word,6 if word.startswith("test_") else 0) for word in gate[1]) or 5
def share(gates,part,parts):
    """One computer's share of the gates, slowest first. Together the shares hold every gate once."""
    shares = [[] for _ in range(parts)]
    for gate in sorted(gates,key=seconds,reverse=True): min(shares,key=lambda s:sum(map(seconds,s))).append(gate)
    return shares[part-1]
def preflight():
    """Everything that can be said without running a test. All of it at once, so that one run shows every problem."""
    sys.path.insert(0,str(root/"tools"))
    from copies import differences
    from private import found, private_words
    from dates import problems as undated
    from status import problems as unsaid
    from docs import problems as astray, changed, unsaid as unpaged
    from updates import gaps
    wrong = []
    if drift := differences(): wrong += ["Copied files need attention:",*drift]
    if leaks := found(words=private_words()): wrong += ["This looks private and does not belong in Git:",*leaks]
    for check in (undated,unsaid,astray,gaps): wrong += check()
    for said_ in unpaged(changed()): print("warning: "+said_)      # never a failure (issue 206)
    return wrong
DONE = re.compile(r" \.\.\. (ok|skipped .*)$")
def said(folder,cmd,output,problem,took):
    """What one gate has to say. A pass is one line with its counts. A failure is shown without the tests that passed."""
    text = output.decode(errors="replace")
    ran = sum(map(int,re.findall(r"(?m)^Ran (\d+) tests? in ",text)))
    skipped = sum(map(int,re.findall(r"(?m)^(?:OK|FAILED) \(.*?skipped=(\d+)",text)))
    words = [w for w in cmd[1:] if w not in ("-B","-m","unittest","-v")]
    name = " ".join([folder,*words[:3],*([f"and {len(words)-3} more"] if len(words)>3 else [])])
    line = f"{'FAILED' if problem else 'ok'}  {name}  {took:.0f}s"+(f"  {ran} tests" if ran else "")+(f", {skipped} skipped" if skipped else "")
    if not problem: line += "".join("\n    "+l for l in text.splitlines() if l.startswith("Skipped, so unverified"))   # Never hidden.
    else:
        line += "\n"+problem+" in "+folder+": "+" ".join(cmd)+"\n"+"\n".join(l for l in text.splitlines() if not DONE.search(l))
    return line, ran, skipped
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser",action="store_true")
    parser.add_argument("--browser-only",action="store_true",help="leave out every other gate")
    parser.add_argument("--part",default="1/1",help="run one share of the gates, such as 2/3, so computers can divide them")
    parser.add_argument("--quick",action="store_true",help="before a push: the checks that need no long test, and the tests of tools")
    parser.add_argument("--loud",action="store_true",help="show everything each gate printed, also when it passed")
    chosen = parser.parse_args()
    part,parts = map(int,chosen.part.split("/"))
    if not 1<=part<=parts: parser.error("--part counts from 1, such as 2/3")
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character the gates print.
    folders = ["docs",*sorted({g[0].split("/")[0] for g in gates})]   # All of them: Atlas reads files in other folders, and tests compare pages with the code.
    if chosen.browser_only: gates = []
    if chosen.browser or chosen.browser_only:
        gates += browser_gates()
        # GitHub runs this one as a job of its own. The gates have another home folder, where Playwright's copy is not found.
        if os.environ.get("WEBKIT_PATH"): gates.append(script("atlas",SAFARI))
        else: print("Left out: the pages in Safari's engine. Set WEBKIT_PATH to WebKit's pw_run.sh to run them.")
    if twice := {str(g) for g in gates if gates.count(g)>1}: sys.exit(f"These checks are listed twice: {sorted(twice)}")
    if wrong := preflight(): sys.exit("\n".join(wrong))
    if chosen.quick: gates = [g for g in gates if g[0]=="tools"]
    # Slowest first, so nothing long is left waiting at the end.
    gates = share(gates,part,parts)
    if not gates: sys.exit("This share is empty. Use fewer parts.")
    failures = []
    skip = shutil.ignore_patterns("*.db*",".env*","__pycache__",".venv","node_modules")
    def run(gate):
        """One gate in its own copy of the source, so gates can run side by side."""
        folder,cmd = gate; began = time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            env = {k:os.environ[k] for k in ("PATH","SYSTEMROOT","PATHEXT","LD_LIBRARY_PATH","LANG","CHROMIUM_PATH","WEBKIT_PATH") if k in os.environ}
            env.update(HOME=tmp,USERPROFILE=tmp,TMPDIR=tmp,TEMP=tmp,TMP=tmp,PYTHONDONTWRITEBYTECODE="1",NO_PROXY="127.0.0.1,localhost")
            shutil.copy(root/"compose.yaml",tmp)
            if folder in ("tools","atlas"):   # Atlas's tests too: what its agents may not change must be there (test_agents_home).
                for doc in ("README.md", "verify.py", ".dockerignore", ".gitattributes", ".gitignore"): shutil.copy(root/doc, tmp)
            if folder == "atlas": shutil.copytree(root/".github",Path(tmp)/".github")
            if folder == "tools/template":   # A new project takes these from Atlas.
                shutil.copy(root/".gitattributes",tmp)
                shutil.copytree(root/".github",Path(tmp)/".github")
            for name in folders: shutil.copytree(root/name,Path(tmp)/name,ignore=skip)
            try:
                done = subprocess.run(cmd,cwd=Path(tmp)/folder,env=env,timeout=600,   # Far above the slowest gate, so only one that hangs is stopped.
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                return done.stdout, done.returncode and f"exit status {done.returncode}", time.monotonic()-began
            except subprocess.TimeoutExpired as error: return error.stdout or b"", "timed out", time.monotonic()-began
            except OSError as error: return b"", str(error), 0
    # Many gates mostly wait, so two fit on two processors. Browser gates are heavier and keep one there.
    least = 1 if chosen.browser or chosen.browser_only else 2
    # ATLAS_JOBS sets another number, as GitHub's computers do.
    with ThreadPoolExecutor(int(os.environ.get("ATLAS_JOBS") or min(4,max(least,(os.cpu_count() or 2)//2)))) as pool:
        tests = skips = 0
        for (folder,cmd),(output,problem,took) in zip(gates,pool.map(run,gates)):
            line,ran,skipped = said(folder,cmd,output,problem,took); tests += ran; skips += skipped
            print(line,flush=True)
            if chosen.loud and not problem: print(output.decode(errors="replace"),flush=True)
            if problem: failures.append((folder,cmd[-1],problem))
    print(len(gates)-len(failures),"of",len(gates),"gates passed,",tests,"tests,",skips,"skipped",failures or "")
    sys.exit(bool(failures))
