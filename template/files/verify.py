"""Every check of this project, in one command. A result only counts for the files as they are now.

  python verify.py
"""
import os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"tools"))
from files import files
from private import found, private_words

DATE = re.compile(r"(?m)^\*Last edited \d{1,2} [A-Z][a-z]+ \d{4}\.\*\r?$")


def problems():
    out = [f"{line}. It does not belong in Git" for line in found(ROOT,private_words())]
    for path in files(ROOT):
        if not path.is_file() or b"\0" in (data := path.read_bytes()): continue
        name,text = path.relative_to(ROOT).as_posix(),data.decode("utf8","replace")
        if blank := re.search(r"\{\{atlas:[a-z]+\}\}",text): out.append(f"{name} still has the blank {blank[0]}")
        if name.endswith(".md") and not name.startswith(".github/") and not DATE.search(text): out.append(f"{name} does not say when it was last edited")
        if name.endswith("_test.py"): out.append(f"{name} would not run, because Python looks for names that start with test_")
        if re.fullmatch(r"test_.*\.py",path.name) and any(not (folder/"__init__.py").is_file() for folder in path.parents if folder!=ROOT and folder.is_relative_to(ROOT)):
            out.append(f"{name} would not run, because a folder above it has no __init__.py. Put it beside test_app.py")
    return out


if __name__=="__main__":
    if sys.version_info<(3,12): sys.exit("This needs Python 3.12 or newer. An older one counts no tests as a pass")
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character.
    wrong = problems()
    print("\n".join(wrong) or "Nothing looks private, every blank is filled in and every document has its date",flush=True)
    if not os.environ.get("ATLAS_PRIVATE_WORDS"): print("No private word list was given (ATLAS_PRIVATE_WORDS), so only the shapes of private text were checked",flush=True)
    tests = subprocess.run([sys.executable,"-B","-m","unittest","-v"],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",errors="replace",env={**os.environ,"PYTHONIOENCODING":"utf8"})
    print(tests.stdout)
    skipped = re.search(r"skipped=(\d+)",tests.stdout.rsplit("\nRan ",1)[-1])
    print("FAILED" if wrong or tests.returncode else f"Passed, but {skipped[1]} skipped and so not checked" if skipped else "All checks passed")
    sys.exit(bool(wrong or tests.returncode))
