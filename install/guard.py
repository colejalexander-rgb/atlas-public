"""UPDATE-01 v5: the way back for a new updater that does not work. A copy of this file in the updater's folder, outside the
checkout, runs every five minutes. No update changes that copy, so a broken version cannot take it along.

After an update that brought a new version of the updater or its backup, on-trial.json lies beside this file until the new
programs have looked at main, reached Atlas and made a backup. If they have not after six runs, which is half an hour with
the computer on, the checkout goes back to the commit before and reverted.json says so. Containers and data stay as they are.
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
TRIES = 6

def git(root,*args):
    said = subprocess.run([shutil.which("git") or "git","-C",root,*args],capture_output=True,text=True,timeout=120,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if said.returncode: raise RuntimeError(said.stderr.strip()[-300:])
    return said.stdout.strip()
def main(folder):
    folder = Path(folder); (folder/"guard-seen").write_text(str(time.time()),encoding="ascii")      # the updater trusts the way back only while this is fresh
    path = folder/"on-trial.json"
    try: trial = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError: return 0
    trial["tries"] = trial.get("tries",0)+1
    if trial["tries"]<TRIES: path.write_text(json.dumps(trial),encoding="utf-8"); return 0
    if git(trial["root"],"rev-parse","HEAD")==trial["new"]:
        git(trial["root"],"reset","--quiet","--keep",trial["old"])      # --keep refuses to lose a change made by hand
        (folder/"reverted.json").write_text(json.dumps(dict(old=trial["old"],commit=trial["new"])),encoding="utf-8")
        with open(folder/"log.txt","a",encoding="utf-8") as log: log.write(f"The new updater did not report in. The programs are back at {trial['old'][:12]}\n")
    path.unlink()
    return 0

if __name__=="__main__": sys.exit(main(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parent))
