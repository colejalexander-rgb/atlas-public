"""Refuse text that looks private before it reaches Git. Atlas is meant to be readable by anyone.

  python process/private.py    list what looks private. Exit code 1 if anything does

It knows shapes, not facts: a name, an employer or a pay figure passes. To check those too, keep a private file
outside this repository with one word or phrase per line and name it in ATLAS_PRIVATE_WORDS. Matches are reported
by line number only, so the words are never printed.
"""
import os, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from files import ROOT, files
from shapes import reasons


def private_words():
    """The private list. A path that cannot be read stops the check, because passing would be false comfort."""
    path = os.environ.get("ATLAS_PRIVATE_WORDS")
    if not path: return ()
    lines = Path(path).read_text(encoding="utf8").splitlines()
    return tuple(w.strip().lower() for w in lines if w.strip() and not w.startswith("#"))


def found(root=ROOT, words=()):
    out = []
    for path in files(Path(root)):
        if not path.is_file(): continue
        data = path.read_bytes()
        if b"\0" in data: continue   # pictures: look at them yourself
        name = path.relative_to(root).as_posix()
        for why in reasons(name,words): out.append(f"a file name holds {why}")
        for n,line in enumerate(data.decode("utf8",errors="replace").splitlines(),1):
            out += [f"{name}:{n} holds {why}" for why in reasons(line,words)]
    return out


if __name__=="__main__":
    if sys.argv[1:]: sys.exit(__doc__)
    problems = found(words=private_words())
    if not os.environ.get("ATLAS_PRIVATE_WORDS"): print("No private word list was given (ATLAS_PRIVATE_WORDS), so only shapes were checked.",file=sys.stderr)
    print("\n".join(problems) or "Nothing looks private. Names, employers, pay and pictures still need your eyes")
    sys.exit(bool(problems))
