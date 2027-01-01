"""The files a check should read. A project made from tools/template/ gets a copy of this file."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
