"""Files kept in two places on purpose, so that a package can run alone. Edit the first one, then refresh the second.

  python process/copies.py          say what differs. Exit code 1 if anything does
  python process/copies.py --write  copy each original over its copy
"""
import hashlib, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COPIES = {
    "bridge/finance.py":"finance/finance.py",
    "bridge/gig-core.js":"gigcheck/core.js",
    "atlas/adapters/jobsearch/jobsearch.py":"jobs/jobsearch.py",
    "atlas/adapters/jobsearch/report.py":"jobs/report.py",
    "atlas/adapters/jobsearch/synthetic_jobs.json":"jobs/synthetic_jobs.json",
    "atlas/adapters/jobsearch/posting.py":"jobs/posting.py",
    "atlas/adapters/jobsearch/example_settings.json":"jobs/example_settings.json",
    "atlas/adapters/jobsearch/gate.py":"jobs/gate.py",
    "atlas/adapters/jobsearch/rating.py":"jobs/rating.py",
    "atlas/adapters/jobsearch/example_searches.json":"jobs/example_searches.json",
    "atlas/rules.py":"process/rules.py",
}
SKIP = {".git","__pycache__","node_modules",".venv"}


def files(root):
    """The files in Git, or every file when this is an unpacked copy without Git."""
    try:
        done = subprocess.run(["git","ls-files","-z","--cached","--others","--exclude-standard"],cwd=root,capture_output=True)
        # A folder inside some other repository is not this one.
        top = subprocess.run(["git","rev-parse","--show-toplevel"],cwd=root,capture_output=True,text=True)
        if done.returncode==0 and Path(top.stdout.strip()).resolve()==Path(root).resolve():
            return sorted({root/n for n in done.stdout.decode("utf8").split("\0") if n})
    except OSError:
        pass
    return [p for p in sorted(root.rglob("*")) if not SKIP&set(p.relative_to(root).parts) and not any(x in p.name for x in (".db",".env"))]


def differences(root=ROOT):
    """Copies that are missing or differ, and identical files that nobody declared."""
    root,out = Path(root),[]
    for copy,original in COPIES.items():
        a,b = root/original,root/copy
        if not a.is_file() or not b.is_file():
            out.append(f"{copy if a.is_file() else original} is missing")
        elif a.read_bytes()!=b.read_bytes():
            out.append(f"{copy} differs from {original}. Edit {original}, then run python process/copies.py --write")
    same = {}
    for p in files(root):
        if p.is_file() and p.stat().st_size:   # an empty file is not a copy of anything
            same.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(),[]).append(p.relative_to(root).as_posix())
    for names in same.values():
        extra = [n for n in names if n not in COPIES]
        if len(extra)>1:
            out.append(f"{' and '.join(extra)} are identical. Remove one, or declare it in process/copies.py")
    return out


def write(root=ROOT):
    for copy,original in COPIES.items():
        shutil.copyfile(Path(root)/original,Path(root)/copy)


if __name__=="__main__":
    if sys.argv[1:]==["--write"]:
        write()
    elif sys.argv[1:]:
        sys.exit(__doc__)
    found = differences()
    print("\n".join(found) or f"{len(COPIES)} copies match, and nothing else is duplicated")
    sys.exit(bool(found))
