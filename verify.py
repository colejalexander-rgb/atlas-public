"""Run the portable gates in a disposable copy with no inherited app credentials."""
import argparse, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent
python = sys.executable
unit = [python, "-B", "-m", "unittest", "-v"]
# Atlas's own tests are split so they run side by side. Every test file belongs to exactly one of these.
alone = ["test_agents","test_burble_weather","test_hostile","test_isolated","test_loop","test_workflow"]
others = [p.stem for p in sorted((root/"atlas").glob("test_*.py")) if p.stem not in alone]
atlas = [("atlas",unit+[name]) for name in alone]+[("atlas",unit+others[i::4]) for i in range(4)]
gates = [
    ("process", unit),
    *atlas, *((*g,{"ATLAS_TS_HOST":"atlas.example.ts.net"}) for g in atlas),
    ("atlas", [python,"-B","smoke_worker.py"]), ("atlas", [python,"-B","smoke_pool.py"]), ("atlas", [python,"-B","smoke_workflow.py"]), ("atlas", [python,"-B","smoke_gaming.py"]),
    ("atlas", [python,"-B","acceptance.py"]),
    ("host-readiness", [python,"-B","static_validate.py"]),
    ("jobs", unit), ("experiments", unit), ("gigcheck", ["node","test.js"]), ("burble", ["node","test.js"]),
    ("finance", unit), ("finance", [python,"-B","demo.py"]), ("finance", ["node","test_figures.js"]), ("finance", ["node","test_plan.js"]), ("finance", ["node","test_pace.js"]), ("finance", ["node","test_subscriptions.js"]),
    ("bridge", unit), ("home", [python,"-B","validate.py"]), ("home", unit), ("network", unit),
    ("monitoring", ["node","--test","test.mjs"]), ("monitoring", unit), ("sdr", unit), ("media", unit), ("parked", unit), ("linux", unit+["test_backup"]), ("linux", unit+["test_readiness","test_reporter","test_energy","test_dns_reporter","test_checkin","test_service_reporter","test_changes_reader","test_usage"]), ("migration", unit), ("install", unit), ("template", unit),
    ("atlas", ["node","test_ui.cjs"]), ("atlas", ["node","test_today.js"]), ("atlas", ["node","test_chain.js"]), ("atlas", ["node","test_history.js"])
]
# About how many seconds the slow ones take at GitHub, only to share the work out evenly. A wrong number costs time, not coverage.
SECONDS = {"test_agents":35,"test_burble_weather":18,"test_hostile":38,"test_isolated":14,"test_loop":15,"test_workflow":5,
    "install":60,"jobs":18,"test_backup":8,"test_readiness":30,"smoke_pool.py":14,"smoke_gaming.py":10,"smoke_jobs.py":42,"smoke_chat.py":42,"smoke_changes.py":25,"smoke_updates.py":15,"smoke_versions.py":22,"smoke_finance.py":15,
    "smoke_crewmap.py":15,"smoke_browser.py":13,"smoke_jobsearch.py":13,"smoke_layout.py":18,"smoke_orbit.py":6,"smoke_today.py":14,"smoke_agents.py":9,"smoke_chain.py":12,"smoke_balance.py":8,"smoke_panel.py":16,"smoke_states.py":12,"smoke_search.py":12,"smoke_gig.py":11,"smoke_real.py":11,"smoke_passkeys.py":9,"smoke_push.py":15}
def seconds(gate): return SECONDS.get(gate[0]) or sum(SECONDS.get(word,2 if word.startswith("test_") else 0) for word in gate[1]) or 5
def share(gates,part,parts):
    """One computer's share of the gates, slowest first. Together the shares hold every gate once."""
    shares = [[] for _ in range(parts)]
    for gate in sorted(gates,key=seconds,reverse=True): min(shares,key=lambda s:sum(map(seconds,s))).append(gate)
    return shares[part-1]
if __name__ == "__main__":
    named = {w for g in gates if g[0]=="linux" for w in g[1]}
    if missed := [p.name for p in (root/"linux").glob("test_*.py") if p.stem not in named]:
        sys.exit(f"These linux tests belong to no gate: {missed}")
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser",action="store_true")
    parser.add_argument("--browser-only",action="store_true",help="leave out every other gate")
    parser.add_argument("--part",default="1/1",help="run one share of the gates, such as 2/3, so computers can divide them")
    chosen = parser.parse_args()
    part,parts = map(int,chosen.part.split("/"))
    if not 1<=part<=parts: parser.error("--part counts from 1, such as 2/3")
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character the gates print.
    folders = sorted({g[0] for g in gates})   # All of them: Atlas reads files in other folders.
    if chosen.browser_only: gates = []
    if chosen.browser or chosen.browser_only:
<<<<<<< HEAD
        gates += [("atlas",[python,"-B","smoke_browser.py"]),("atlas",[python,"-B","smoke_layout.py"]),("atlas",[python,"-B","smoke_orbit.py"]),("atlas",[python,"-B","smoke_today.py"]),("atlas",[python,"-B","smoke_agents.py"]),("atlas",[python,"-B","smoke_chain.py"]),("atlas",[python,"-B","smoke_balance.py"]),("atlas",[python,"-B","smoke_panel.py"]),("atlas",[python,"-B","smoke_followups.py"]),("atlas",[python,"-B","smoke_features.py"]),("atlas",[python,"-B","smoke_changes.py"]),("atlas",[python,"-B","smoke_states.py"]),("atlas",[python,"-B","smoke_services.py"]),("atlas",[python,"-B","smoke_search.py"]),("atlas",[python,"-B","smoke_crewmap.py"]),("atlas",[python,"-B","smoke_fuel.py"]),("atlas",[python,"-B","smoke_jobs.py"]),("atlas",[python,"-B","smoke_versions.py"]),("atlas",[python,"-B","smoke_place.py"]),("atlas",[python,"-B","smoke_tasks.py"]),("atlas",[python,"-B","smoke_modes.py"]),("atlas",[python,"-B","smoke_apps.py"]),("atlas",[python,"-B","smoke_passkeys.py"]),("atlas",[python,"-B","smoke_chat.py"]),("atlas",[python,"-B","smoke_gig.py"]),("atlas",[python,"-B","smoke_jobsearch.py"]),("atlas",[python,"-B","smoke_jobfetch.py"]),("atlas",[python,"-B","smoke_finance.py"]),("atlas",[python,"-B","smoke_bank.py"]),("atlas",[python,"-B","smoke_ledger_edit.py"]),("atlas",[python,"-B","smoke_burble.py"]),("atlas",[python,"-B","smoke_ownapps.py"]),("atlas",[python,"-B","smoke_real.py"]),("atlas",[python,"-B","smoke_resale.py"]),("atlas",[python,"-B","smoke_push.py"])]
        # GitHub runs this one as a job of its own. The gates have another home folder, where Playwright's copy is not found.
        if os.environ.get("WEBKIT_PATH"): gates.append(("atlas",[python,"-B","smoke_safari.py"]))
        else: print("Left out: the pages in Safari's engine. Set WEBKIT_PATH to WebKit's pw_run.sh to run them.")
=======
        gates += [("atlas",[python,"-B","smoke_browser.py"]),("atlas",[python,"-B","smoke_layout.py"]),("atlas",[python,"-B","smoke_orbit.py"]),("atlas",[python,"-B","smoke_today.py"]),("atlas",[python,"-B","smoke_agents.py"]),("atlas",[python,"-B","smoke_chain.py"]),("atlas",[python,"-B","smoke_balance.py"]),("atlas",[python,"-B","smoke_panel.py"]),("atlas",[python,"-B","smoke_followups.py"]),("atlas",[python,"-B","smoke_features.py"]),("atlas",[python,"-B","smoke_changes.py"]),("atlas",[python,"-B","smoke_updates.py"]),("atlas",[python,"-B","smoke_states.py"]),("atlas",[python,"-B","smoke_services.py"]),("atlas",[python,"-B","smoke_search.py"]),("atlas",[python,"-B","smoke_crewmap.py"]),("atlas",[python,"-B","smoke_fuel.py"]),("atlas",[python,"-B","smoke_jobs.py"]),("atlas",[python,"-B","smoke_versions.py"]),("atlas",[python,"-B","smoke_place.py"]),("atlas",[python,"-B","smoke_tasks.py"]),("atlas",[python,"-B","smoke_modes.py"]),("atlas",[python,"-B","smoke_apps.py"]),("atlas",[python,"-B","smoke_passkeys.py"]),("atlas",[python,"-B","smoke_chat.py"]),("atlas",[python,"-B","smoke_gig.py"]),("atlas",[python,"-B","smoke_jobsearch.py"]),("atlas",[python,"-B","smoke_jobfetch.py"]),("atlas",[python,"-B","smoke_finance.py"]),("atlas",[python,"-B","smoke_bank.py"]),("atlas",[python,"-B","smoke_ledger_edit.py"]),("atlas",[python,"-B","smoke_burble.py"]),("atlas",[python,"-B","smoke_ownapps.py"]),("atlas",[python,"-B","smoke_real.py"]),("atlas",[python,"-B","smoke_resale.py"]),("atlas",[python,"-B","smoke_push.py"])]
>>>>>>> button
    sys.path.insert(0,str(root/"process"))
    from copies import differences
    if drift := differences(): sys.exit("Copied files need attention:\n"+"\n".join(drift))
    from private import found, private_words
    if leaks := found(words=private_words()): sys.exit("This looks private and does not belong in Git:\n"+"\n".join(leaks))
    sys.path.insert(0,str(root/"Human Read-Me"))
    from combine import outdated
    if late := outdated(): sys.exit("\n".join(late))
    from dates import problems
    if undated := problems(): sys.exit("\n".join(undated))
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
            if folder == "process":
                for doc in ("HOST.md", "SPEC.md", "ROADMAP-STATUS.md", "ARCHITECTURE.md", "HOME.md", "README.md", ".dockerignore", ".gitattributes"):
                    shutil.copy(root/doc, tmp)
            if folder == "template":   # A new project takes these from Atlas.
                for name in ("DESIGN.md",".gitattributes"): shutil.copy(root/name,tmp)
                shutil.copytree(root/".github",Path(tmp)/".github")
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
