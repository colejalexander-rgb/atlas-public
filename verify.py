"""Run the portable gates in a disposable copy with no inherited app credentials."""
import argparse, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(__file__).resolve().parent
python = sys.executable
unit = [python, "-B", "-m", "unittest", "-v"]
gates = [
    ("process", unit),
    ("atlas", unit), ("atlas", unit, {"ATLAS_TS_HOST":"atlas.example.ts.net"}),
    ("atlas", [python,"-B","smoke_worker.py"]), ("atlas", [python,"-B","smoke_pool.py"]), ("atlas", [python,"-B","smoke_workflow.py"]), ("atlas", [python,"-B","smoke_gaming.py"]),
    ("atlas", [python,"-B","acceptance.py"]),
    ("host-readiness", [python,"-B","static_validate.py"]),
    ("jobs", unit), ("experiments", unit), ("gigcheck", ["node","test.js"]), ("burble", ["node","test.js"]),
    ("finance", unit), ("finance", [python,"-B","demo.py"]), ("finance", ["node","test_figures.js"]),
    ("bridge", unit), ("home", [python,"-B","validate.py"]), ("home", unit), ("network", unit),
    ("monitoring", ["node","--test","test.mjs"]), ("monitoring", unit), ("sdr", unit), ("media", unit), ("parked", unit), ("linux", unit+["test_backup"]), ("linux", unit+["test_readiness","test_reporter","test_energy","test_dns_reporter","test_checkin","test_service_reporter","test_usage"]), ("migration", unit), ("install", unit),
    ("atlas", ["node","test_ui.cjs"])
]
if __name__ == "__main__":
    named = {w for g in gates if g[0]=="linux" for w in g[1]}
    if missed := [p.name for p in (root/"linux").glob("test_*.py") if p.stem not in named]:
        sys.exit(f"These linux tests belong to no gate: {missed}")
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser",action="store_true")
    parser.add_argument("--browser-only",action="store_true",help="leave out every other gate")
    chosen = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character the gates print.
    folders = sorted({g[0] for g in gates})   # All of them: Atlas reads files in other folders.
    if chosen.browser_only: gates = []
    if chosen.browser or chosen.browser_only:
        gates += [("atlas",[python,"-B","smoke_browser.py"]),("atlas",[python,"-B","smoke_layout.py"]),("atlas",[python,"-B","smoke_followups.py"]),("atlas",[python,"-B","smoke_features.py"]),("atlas",[python,"-B","smoke_states.py"]),("atlas",[python,"-B","smoke_services.py"]),("atlas",[python,"-B","smoke_search.py"]),("atlas",[python,"-B","smoke_crewmap.py"]),("atlas",[python,"-B","smoke_fuel.py"]),("atlas",[python,"-B","smoke_jobs.py"]),("atlas",[python,"-B","smoke_versions.py"]),("atlas",[python,"-B","smoke_place.py"]),("atlas",[python,"-B","smoke_tasks.py"]),("atlas",[python,"-B","smoke_modes.py"]),("atlas",[python,"-B","smoke_apps.py"]),("atlas",[python,"-B","smoke_passkeys.py"]),("atlas",[python,"-B","smoke_chat.py"]),("atlas",[python,"-B","smoke_gig.py"]),("atlas",[python,"-B","smoke_jobsearch.py"]),("atlas",[python,"-B","smoke_finance.py"]),("atlas",[python,"-B","smoke_burble.py"]),("atlas",[python,"-B","smoke_ownapps.py"])]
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
    # Slowest first, so nothing long is left waiting at the end.
    gates.sort(key=lambda g:g[0] not in ("linux","install"))
    failures = []
    skip = shutil.ignore_patterns("*.db*",".env*","__pycache__",".venv","node_modules")
    def run(gate):
        """One gate in its own copy of the source, so gates can run side by side."""
        folder,cmd,*extra = gate
        with tempfile.TemporaryDirectory() as tmp:
            env = {k:os.environ[k] for k in ("PATH","SYSTEMROOT","PATHEXT","LD_LIBRARY_PATH","LANG","CHROMIUM_PATH") if k in os.environ}
            env.update(HOME=tmp,USERPROFILE=tmp,TMPDIR=tmp,TEMP=tmp,TMP=tmp,PYTHONDONTWRITEBYTECODE="1",NO_PROXY="127.0.0.1,localhost")
            shutil.copy(root/"compose.yaml",tmp)
            if folder == "process":
                for doc in ("HOST.md", "SPEC.md", "ROADMAP-STATUS.md", "ARCHITECTURE.md", "HOME.md", "README.md", ".dockerignore", ".gitattributes"):
                    shutil.copy(root/doc, tmp)
            for name in folders: shutil.copytree(root/name,Path(tmp)/name,ignore=skip)
            try:
                done = subprocess.run(cmd,cwd=Path(tmp)/folder,env={**env,**(extra[0] if extra else {})},timeout=600,   # The atlas tests take 3.5 minutes on GitHub, and over 5 on a slow day.
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                return done.stdout, done.returncode and f"exit status {done.returncode}"
            except subprocess.TimeoutExpired as error: return error.stdout or b"", "timed out"
            except OSError as error: return b"", str(error)
    # Many gates mostly wait, so two fit on two processors. Browser gates are heavier and keep one there.
    least = 1 if chosen.browser or chosen.browser_only else 2
    with ThreadPoolExecutor(min(4,max(least,(os.cpu_count() or 2)//2))) as pool:
        for (folder,cmd,*extra),(output,problem) in zip(gates,pool.map(run,gates)):
            print("Checking",folder,*cmd,*extra,"FAILED: "+problem if problem else "")
            print(output.decode(errors="replace"),flush=True)
            if problem: failures.append((folder,cmd[-1],problem))
    print(len(gates)-len(failures),"of",len(gates),"gates passed",failures)
    sys.exit(bool(failures))
