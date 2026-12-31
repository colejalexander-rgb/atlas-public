"""Every check of this project, in one command. A result only counts for the files as they are now.

  python verify.py
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"tools"))
from files import files
from private import found, private_words

DATE = re.compile(r"(?m)^\*Last edited \d{1,2} [A-Z][a-z]+ \d{4}\.\*$")


def problems():
    out = [f"{line}. It does not belong in Git" for line in found(ROOT,private_words())]
    for path in files(ROOT):
        if not path.is_file() or b"\0" in (data := path.read_bytes()): continue
        name,text = path.relative_to(ROOT).as_posix(),data.decode("utf8","replace")
        if blank := re.search(r"\{\{(name|outcome|checks|checkout|python|directive)\}\}",text): out.append(f"{name} still has the blank {blank[0]}")
        if name.endswith(".md") and not name.startswith(".github/") and not DATE.search(text): out.append(f"{name} does not say when it was last edited")
    return out


if __name__=="__main__":
    if sys.version_info<(3,12): sys.exit("This needs Python 3.12 or newer. An older one counts no tests as a pass")
    sys.stdout.reconfigure(errors="replace")   # A Windows console cannot show every character.
    wrong = problems()
    print("\n".join(wrong) or "Nothing looks private, every blank is filled in and every document has its date",flush=True)
    tests = subprocess.run([sys.executable,"-B","-m","unittest","-v"],cwd=ROOT).returncode
    print("FAILED" if wrong or tests else "All checks passed")
    sys.exit(bool(wrong or tests))
