"""Check that GitHub is told about every outside version Atlas pins, so none goes stale unseen (DEPS-01).

  python process/updates.py    list what .github/dependabot.yml misses. Exit code 1 if anything does
"""
import re, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from copies import ROOT, files

PIN = re.compile(r"^([\w.-]+)(?:\[[^\]]*\])? *== *([^\s;]+)",re.M)
INSTALL = re.compile(r"\b(?:pipx?|uv|npm|npx)\b.*(?:==|\w@v?\d)")   # A version written into a command, which Dependabot does not read.


def covered(text):
    """The kinds and folders the settings file names. It reads only the shape that file has, one line per setting."""
    out = set()
    for entry in re.split(r"(?m)^\s*- package-ecosystem: *",text)[1:]:
        folders = re.search(r"(?m)^\s*directories: *\[(.*?)\]",entry)
        out |= {(entry.split()[0],folder) for folder in re.findall(r'"([^"]+)"',folders[1] if folders else "")}
    return out


def pinned(root=ROOT):
    """The kinds and folders that hold a pinned version, by the names Dependabot looks for."""
    out = set()
    for path in files(root):
        name = path.name.lower(); folder = "/"+path.relative_to(root).parent.as_posix().strip(".")
        kind = ("docker" if "dockerfile" in name or "containerfile" in name else
                "npm" if name=="package.json" else
                "docker-compose" if re.search(r"compose.*\.ya?ml$",name) else
                "uv" if re.search(r"requirements.*\.(txt|in)$",name) or name=="pyproject.toml" else
                "github-actions" if path.parent==root/".github/workflows" or name in ("action.yml","action.yaml") else None)
        if not kind or not path.is_file(): continue
        text = path.read_text(encoding="utf8")
        if kind=="docker-compose" and not re.search(r"\bimage:(?! *\$\{COMPOSE_PROJECT_NAME\}-)",text): continue   # One named after the project is built here.
        out.add((kind,"/" if path.parent==root/".github/workflows" else folder))
    return out


def pins(text): return {re.sub(r"[-_.]+","-",name.lower()):version for name,version in PIN.findall(text)}


def gaps(root=ROOT):
    """What to put right, one sentence each."""
    root = Path(root); read = lambda name: (root/name).read_text(encoding="utf8")
    out = [f"{folder} pins something for {kind}, and .github/dependabot.yml does not name it" for kind,folder in sorted(pinned(root)-covered(read(".github/dependabot.yml")))]
    for path in files(root):
        if path.parent!=root/".github/workflows" and "dockerfile" not in path.name.lower(): continue
        text = path.read_text(encoding="utf8").replace("\\\n"," ")   # A command may go on over several lines.
        if INSTALL.search(text): out.append(f"{path.name} pins a package itself. Name it in a list that .github/dependabot.yml covers")
        if path.parent==root/".github/workflows" and re.search(r"(?m)^\s*(?:image|container): *[^\s#]",text): out.append(f"{path.name} names an image, which GitHub does not propose updates for")
    made = pins(read("atlas/requirements.txt"))
    out += [f"atlas/requirements.txt does not hold {name} {version}. Make it again as atlas/requirements.in says" for name,version in pins(read("atlas/requirements.in")).items()
            if made.get(name)!=version]
    return out


if __name__ == "__main__":
    missing = gaps()
    print("\n".join(missing) or "GitHub is told about every pinned version")
    sys.exit(bool(missing))
