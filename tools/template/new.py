"""Start a new project from this template (DEV-03). It makes a folder on this computer and sends nothing anywhere.

  python tools/template/new.py ../trip-log --name "Trip log" --outcome "See what each trip cost" --private

The checks, design rules and pinned actions come from Atlas itself, so a new project starts with today's.
"""
import argparse, os, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ATLAS = HERE.parent.parent
sys.path.insert(0,str(ATLAS/"tools"))
from dates import OWNER, stamped

# Where each file goes. The rules have another name here, so that an assistant working on Atlas does not follow them.
FILES = {"README.md":"README.md","RULES.md":"AGENTS.md","CLAUDE.txt":"CLAUDE.md","SPEC.md":"SPEC.md","DESIGN.md":"DESIGN.md","gitignore.txt":".gitignore",
         "verify.py":"verify.py","app.py":"app.py","index.html":"index.html","test_app.py":"test_app.py","github/pull_request_template.txt":".github/pull_request_template.md"}
PUBLIC = {"github/verify.yml":".github/workflows/verify.yml","github/dependabot.yml":".github/dependabot.yml"}
FROM_ATLAS = {".gitattributes":".gitattributes","tools/files.py":"tools/files.py","tools/private.py":"tools/private.py","tools/shapes.py":"tools/shapes.py"}
WHO = {"name":"Claude","email":"noreply@anthropic.com"}   # Never the owner's own address: anyone can read it in a public history.
BLANK = re.compile(r"\{\{atlas:([a-z]+)\}\}")


def one(pattern, name):
    """The one place in an Atlas file that this template relies on."""
    found = re.search(pattern,(ATLAS/name).read_text("utf8"),re.M|re.S)
    if not found: raise ValueError(f"{name} no longer has what the template takes from it. Correct tools/template/new.py")
    return found[1]


def blanks(name, outcome, public):
    action = lambda which: one(rf"uses: (actions/{which}@[0-9a-f]{{40}} # v[\d.]+)$",".github/workflows/verify.yml")
    return {"name":name,"outcome":outcome,"checkout":action("checkout"),"python":action("setup-python"),
            "directive":one(r"^## Cole's directive\n+(.+)","docs/ai/DESIGN.md").rstrip(),
            "checks":(HERE/"files"/("checks-public.txt" if public else "checks-private.txt")).read_text("utf8").rstrip()}


def make(folder, name, outcome, public):
    """Write the project's files. The folder must not hold anything yet."""
    fill = blanks(name,outcome,public); today = datetime.now(OWNER).date()
    for source,target in {**FILES,**(PUBLIC if public else {})}.items():
        text = BLANK.sub(lambda m:fill[m[1]],(HERE/"files"/source).read_text("utf8"))
        if target.endswith(".md") and "/" not in target: text = stamped(text,today)
        path = folder/target; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(text,"utf8",newline="\n")
    for source,target in FROM_ATLAS.items():
        path = folder/target; path.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ATLAS/source,path)


def refusal(folder):
    """Why nothing can be made here, or None."""
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())): return f"{folder} already holds something. Choose a new folder"
    near = next(p for p in (folder,*folder.parents) if p.exists())
    if not near.is_dir(): return f"{near} is a file, so nothing can be made below it"
    # Git keeps quiet about a repository of another account, so look for one as well.
    if any((p/".git").exists() for p in (folder,*folder.parents)) or subprocess.run(["git","rev-parse","--git-dir"],cwd=near,capture_output=True).returncode==0:
        return f"{folder} is inside another repository. Choose a place outside it"


def main():
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--name",required=True,help="letters, digits, spaces and . _ - only")
    parser.add_argument("--outcome",required=True,help="one sentence: what you can do once it works")
    seen = parser.add_mutually_exclusive_group(required=True)
    seen.add_argument("--public",action="store_true",help="anyone may read it, and GitHub checks it for free")
    seen.add_argument("--private",action="store_true",help="only you may read it, and you run its checks yourself")
    chosen = parser.parse_args()
    sys.stdout.reconfigure(errors="replace"); sys.stderr.reconfigure(errors="replace")   # A Windows console cannot show every character.
    outcome = " ".join(chosen.outcome.split())
    if not re.fullmatch(r"[A-Za-z0-9][\w .-]{0,59}",chosen.name,re.A): parser.error("--name takes up to 60 letters, digits, spaces and . _ -")
    if not outcome or BLANK.search(outcome): parser.error("--outcome needs one sentence")
    folder = chosen.folder.resolve()
    if why := refusal(folder): sys.exit(why)
    if chosen.public and not os.environ.get("ATLAS_PRIVATE_WORDS"): print("Careful: no private word list was given (ATLAS_PRIVATE_WORDS). Set it and start again before this project is sent to GitHub.",file=sys.stderr)
    make(folder,chosen.name.strip(),outcome,chosen.public)

    def git(*args): subprocess.run(["git",*args],cwd=folder,check=True,env={**os.environ,**{f"GIT_{role}_{key.upper()}":value for role in ("AUTHOR","COMMITTER") for key,value in WHO.items()}})
    try:
        git("init","-q","-b","main")
        for role in ("user","author","committer"):   # Git prefers the last two where the computer has them.
            for key,value in WHO.items(): git("config",f"{role}.{key}",value)
        subprocess.run([sys.executable,"-B","verify.py"],cwd=folder,check=True)
        git("-c","core.excludesFile=","add","-A"); git("-c","commit.gpgsign=false","commit","-q","-m","Start from the Atlas template")
    except subprocess.CalledProcessError as error:
        sys.exit(f"{' '.join(map(str,error.cmd[:2]))} failed, so nothing was committed. Correct the cause above, delete {folder} and start again")
    print(f"\n{chosen.name} is ready in {folder} and is only on this computer.\nTry it: python app.py\nNext: {'Public' if chosen.public else 'Private'} project, in docs/ai/setup/template.md of Atlas")


if __name__=="__main__": main()
