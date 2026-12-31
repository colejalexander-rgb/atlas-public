"""Files kept in two places on purpose, so that a package can run alone. Edit the first one, then refresh the second.

  python process/copies.py          say what differs. Exit code 1 if anything does
  python process/copies.py --write  copy each original over its copy
"""
import hashlib, shutil, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from files import ROOT, files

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
    "atlas/adapters/jobsearch/local.py":"jobs/local.py",
    "atlas/adapters/jobsearch/example_searches.json":"jobs/example_searches.json",
    "atlas/rules.py":"process/rules.py",
    "atlas/shapes.py":"process/shapes.py",
}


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
