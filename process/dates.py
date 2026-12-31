"""Every Markdown file says when it was last edited, because a reader cannot see Git's dates.

  python process/dates.py          list files with no date or an old one. Exit code 1 if there are any
  python process/dates.py --write  put today's date on the files this branch changed, then build the guide and the list of states again

The line sits under the title: *Last edited 29 December 2026.* A change to that line alone is not an edit.
Without Git history, as in the hosted check, only missing dates are found.
"""
import re, subprocess, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from copies import ROOT, files

MONTHS = "January February March April May June July August September October November December".split()
LINE = re.compile(r"(?m)^(?:\*|<!-- )Last edited (\d{1,2}) ("+"|".join(MONTHS)+r") (\d{4})\.?(?:\*| -->)$\n*")
OWNER = timezone(timedelta(hours=-5))   # the owner's day, also when the computer runs on UTC
BRIEF = "process/BRIEF.md"              # has its own Date field, and changes only with a new revision
NOTES = ("process/handoffs/","docs/history/handoffs/")   # never edited after they are added, so the date is in the name
JOINED = "Human Read-Me/Complete-Guide.md"   # combine.py gives it the newest date of its pages
BUILT = (JOINED,"process/STATUS.md","atlas/SWITCHES.md")          # a program sets the date of these
HIDDEN = ".github/pull_request_template.md"  # a visible line would end up in every pull request


def day(text):
    """The date a file shows, or None."""
    m = LINE.search(text)
    try: return date(int(m[3]),MONTHS.index(m[2])+1,int(m[1])) if m else None
    except ValueError: return None


def shown(when, hidden=False):
    text = f"Last edited {when.day} {MONTHS[when.month-1]} {when.year}"
    return f"<!-- {text} -->" if hidden else f"*{text}.*"


def stamped(text, when, hidden=False):
    """The text with this date: in place of the old line, else under the title, else at the end."""
    line = shown(when,hidden)
    if LINE.search(text): return LINE.sub(lambda m:line+m[0][len(m[0].rstrip("\n")):],text,count=1)
    if hidden: return line+"\n"+text
    title = re.search(r"(?m)^# .+\n+",text)
    if not title: return text.rstrip("\n")+f"\n\n{line}\n"
    return text[:title.end()].rstrip("\n")+f"\n\n{line}\n\n"+text[title.end():]


def git(root, *args):
    done = subprocess.run(["git",*args],cwd=root,capture_output=True)
    return done.stdout.decode("utf8") if done.returncode==0 else None


def edited(root, names, today):
    """The files whose text this branch changed, with the day of the last change."""
    try: base = git(root,"merge-base","origin/main","HEAD")
    except OSError: return {}
    if not base: return {}
    base,out = base.strip(),{}
    bare = lambda text: re.sub(r"\n+","\n",LINE.sub("",text or "")).strip()   # the line brings empty lines with it
    for name in (git(root,"diff","--name-only","-z",base) or "").split("\0")+(git(root,"ls-files","-z","--others","--exclude-standard") or "").split("\0"):
        if name not in names: continue
        now = (root/name).read_text("utf8")
        if bare(git(root,"show",f"{base}:{name}"))==bare(now): continue
        saved = git(root,"show",f"HEAD:{name}")
        stamp = git(root,"log","-1","--format=%at",f"{base}..HEAD","--",name)
        out[name] = today if saved is None or bare(saved)!=bare(now) or not stamp else datetime.fromtimestamp(int(stamp),OWNER).date()
    return out


def named(root):
    return [p.relative_to(root).as_posix() for p in files(root) if p.suffix==".md" and p.is_file()]


def problems(root=ROOT, today=None):
    root,out = Path(root),[]
    names = named(root)
    changed = edited(root,set(names),today or datetime.now(OWNER).date())
    for name in names:
        if name.startswith(NOTES):
            if not re.search(r"20\d{6}",name): out.append(f"{name} needs a date in its name, such as topic-20261229.md")
            continue
        text = (root/name).read_text("utf8")
        if name==BRIEF:
            if not re.search(r"(?m)^Date \d{4}-\d\d-\d\d$",text): out.append(f"{name} has no Date field")
        elif not (when := day(text)): out.append(f"{name} does not say when it was last edited. Run python process/dates.py --write")
        elif name not in BUILT and name in changed and when<changed[name]:
            out.append(f"{name} was edited after the date it shows. Run python process/dates.py --write")
    return out


def write(root=ROOT, today=None):
    root,today = Path(root),today or datetime.now(OWNER).date()
    names = [n for n in named(root) if n not in (BRIEF,*BUILT) and not n.startswith(NOTES)]
    changed = edited(root,set(names),today)
    for name in names:
        text = (root/name).read_text("utf8")
        old,need = day(text),changed.get(name)
        if old and not (need and old<need): continue
        (root/name).write_text(stamped(text,need or today,name==HIDDEN),"utf8",newline="\n")


if __name__=="__main__":
    if sys.argv[1:]==["--write"]:
        write()
        subprocess.run([sys.executable,str(ROOT/"Human Read-Me"/"combine.py"),"--write"],check=True)
        subprocess.run([sys.executable,str(ROOT/"process"/"status.py"),"--write"],check=True)
    elif sys.argv[1:]: sys.exit(__doc__)
    late = problems()
    print("\n".join(late) or "Every Markdown file shows its date")
    sys.exit(bool(late))
