"""Checks the documents against the repository, and builds the list of switches (DOCS-01, DOC-3 to DOC-5).

  python tools/docs.py          say what is wrong. Exit code 1 if anything is
  python tools/docs.py --write  build docs/ai/SWITCHES.md again

It also keeps old text from piling up again (issue 206): all of docs has one word budget, a spec of a live
feature is deleted, no history folder comes back, and nothing retired is called current. A change to code
whose page was left alone is only warned about.

A bold name inside a sentence of the owner's guides is a button or section of the page, and the check looks it up there.
For a part that changes write three dots: **Try version ...**. Bold at the start of a line is a small heading and is not looked up.
"""
import re, subprocess, sys
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from dates import LINE, shown

ROOT = Path(__file__).resolve().parent.parent
GUIDES = re.compile(r"docs/human/(README|\d-[^/]+)\.md")     # what is written about the page, so its buttons are looked up
SWITCHES = "docs/ai/SWITCHES.md"
BUILT = (SWITCHES,)
ON_DEMAND = ("docs/ai/STATUS.md",)     # built when somebody wants them, never committed
SPEC = "docs/ai/SPEC.md"
FIXED = ("docs/ai/specs/","docs/ai/handoffs/")   # true on their day, so at most their links are looked at
CLOSED = FIXED[1:]                                             # not even those: a note may not be edited when a file moves
# Files a new project gets. Their links work in that project, not here.
ELSEWHERE_LINKS = "tools/template/files/"
# Buttons of GitHub, Docker and Windows that the guides name.
ELSEWHERE = {"Create a merge commit","Pull requests","pencil","Commit changes","Create a new branch","Propose changes","Create pull request","Download ZIP","Download raw file"}
# Files that exist on the owner's computer or in another repository, named on purpose.
AWAY = {"relay/home-evidence.md","config/profile.example.yaml","apps/burble/dropzones.json","apps/finance/owner.json","tools/private.py","docs/ai/handoffs/ID.md","docs/ai/specs/ID.md","docs/ai/designs/ID.md"}
# Every document lies in docs (DOCS-02). These few stay outside, and a README.md that says shortly what its folder holds.
TOP = ("README.md","AGENTS.md","CLAUDE.md")
PLACES = ("docs/human/","docs/ai/",ELSEWHERE_LINKS,".github/issue_template/")
GITHUB = {f".github/{n}.md" for n in ("pull_request_template","contributing","security","support","code_of_conduct","copilot-instructions")}   # what GitHub reads
MARKDOWN = (".md",".markdown",".mdx",".mdown")
LABEL = 150     # words
FOLDERS = 8     # at the top, .github aside
# Words allowed in a document. A new one gets USUAL. Raise a number only with a reason in the pull request.
USUAL = 1200
LIMITS = {   # one per line, so that two branches can each change theirs
    "AGENTS.md":1600,
    "docs/ai/ARCHITECTURE.md":2400,
    "docs/ai/DESIGN.md":2200,
    "docs/ai/DEVELOPMENT.md":2000,
    "docs/human/HOME.md":2100,
    "docs/ai/HOST.md":5300,
    "docs/ai/SPEC.md":5700,
    "docs/ai/ACTIVATION.md":2550,
    "docs/ai/atlas.md":2500,
    "docs/ai/apps/LOANS.md":1450,
    "docs/ai/apps/PACE.md":1850,
    "docs/ai/apps/PLAN.md":1720,
    "docs/ai/setup/home.md":1950,
    "docs/ai/apps/jobs.md":1850,
    "docs/ai/setup/SETUP.md":3000,
    "docs/ai/setup/PIHOLE.md":2000,
    "docs/human/2-Using-Atlas.md":1500,
}
# Words in all of docs together. Raise it only on purpose, with the reason in the pull request.
TOTAL = 102100     # raised from 101000 for the specs of SPEED-05, SERV-06 and FIN-19, which go once they are found live
# What was retired, as text that would call it current. Retiring something adds a line.
RETIRED = (
    (r"\bruns?\b[^.\n]{0,30}\bon (the owner's |your |a |the )?Windows (desktop|computer|PC)\b","Atlas runs on the Linux server. The Windows desktop is only the way back"),
    (r"\b(is a container|hosted|installed|running)\b[^.\n]{0,30}\bon (the owner's |your |a |the )?Windows (desktop|computer|PC)\b","Atlas runs on the Linux server. The Windows desktop is only the way back"),
    (r"\bolder (Job Search )?apps? (are still |still |keeps? )(run|read|fetch|bring)","every older app is switched off"),
)
# Pages that may speak of the desktop: the way back and a second computer.
WAY_BACK = {f"docs/ai/setup/{n}.md" for n in ("WAY-BACK","install","host-readiness","migration")}
# The notes of each area, one page each, and the role files (ROLE-01). A page x-y.md has the role owner-x-y.md.
AREA_PAGES,ROLES,ROOM = "docs/human/areas/","docs/ai/roles/",8000     # characters of one area page
HELPERS = ("product-owner","documentation","code-review","updater")
PROVIDERS = re.compile(r"(?i)\b(claude|codex|chatgpt|anthropic|openai|gemini|copilot|opus|sonnet|haiku|fable|gpt|grok)\b")
PAST = re.compile(r"(?i)(^|/)(history|archive)/")
# Code, and the pages that describe it. A change to the first without the second is a warning, never a failure.
DESCRIBES = {
    ("apps/jobs/","atlas/job_"):("docs/ai/apps/jobs.md","docs/ai/apps/jobs-screen.md"),
    ("apps/finance/","atlas/ledger","atlas/bank"):("docs/ai/apps/RECORDS.md","docs/ai/apps/PLAN.md","docs/ai/apps/PACE.md","docs/ai/apps/LOANS.md","docs/ai/apps/FIGURES.md","docs/ai/apps/SUBSCRIPTIONS.md"),
    ("apps/experiments/","atlas/income","atlas/resale","atlas/auctions","atlas/strategy_lab","atlas/lab_engine"):("docs/ai/apps/experiments.md",),
    ("atlas/food",):("docs/ai/apps/FOOD.md",),
    ("atlas/burble",):("docs/ai/apps/burble.md",),
    ("linux/","install/"):("docs/ai/HOST.md","docs/ai/setup/SERVER.md","docs/ai/setup/SETUP.md","docs/ai/setup/monitoring.md"),
}

# What a value means where the Compose file has no comment beside it.
MEANS = {"ATLAS_OWNER_TOKEN":"The owner's key. Without it nothing can be changed","ATLAS_OTHER_TOKEN":"The owner's key of a second Atlas, to try a rebuild",
         "ATLAS_TS_HOST":"The private Tailscale address Atlas answers at","ATLAS_JELLYFIN_BIND":"The address Jellyfin listens at","ATLAS_MEDIA_DIR":"The folder with films and music",
         "ATLAS_TZ":"The time zone of the home programs","PIHOLE_LAN_IP":"This computer's address at home","PIHOLE_TZ":"The time zone of Pi-hole","PIHOLE_WEB_PASSWORD":"The password of Pi-hole's settings"}


def names(root=ROOT):
    """Every file of the repository, also a new one that is not added yet."""
    return [n for n in subprocess.check_output(["git","ls-files","-z","-co","--exclude-standard"],cwd=root,text=True,encoding="utf8").split("\0") if n and (root/n).is_file()]


def prose(text): return re.sub(r"(?ms)^ *(```|~~~).*?^ *\1[^\n]*$","",text)


def anchors(text):
    """The addresses GitHub gives to the headings of a page."""
    seen,out = {},set(re.findall(r'<a (?:id|name)="([^"]+)"',text))
    for head in re.findall(r"(?m)^#{1,6} +(.+?)\s*#*$",prose(text)):
        head = re.sub(r"\[([^\]]*)\]\([^)]*\)",r"\1",head)
        slug = re.sub(r"[^\w\- ]","",head.lower()).replace(" ","-")
        count = seen[slug] = seen.get(slug,-1)+1
        out.add(f"{slug}-{count}" if count else slug)
    return out


def links(name,text,files,root=ROOT):
    """Links to a file or heading that does not exist."""
    known = set(files)|{p.as_posix() for f in files for p in Path(f).parents}
    text = re.sub(r"`[^`\n]*`","",prose(text))
    for link in re.findall(r"\]\(<?([^)\s>]+)>?(?: \"[^\"]*\")?\)",text)+re.findall(r"(?m)^ {0,3}\[[^\]^][^\]]*\]: *<?([^\s>]+)",text)+re.findall(r'<img[^>]*\ssrc="([^"]+)"',text):
        if re.match(r"[a-z][a-z+.-]*:",link): continue
        target,_,anchor = link.replace("%20"," ").partition("#")
        path = (root/name).parent/target if target else root/name
        try: inside = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError: inside = ""
        if inside not in known: yield f"{name} links to {link}, which is not there"
        elif anchor and inside.endswith(".md") and anchor not in anchors((root/inside).read_text("utf8")): yield f"{name} links to the heading {link}, which is not there"


def paths(name,text,files):
    """File names in running text that no file has. A path counts from the root, from the document's folder or from the end."""
    text = text.replace("%20"," ")
    known = "\n"+"\n".join(files)+"\n"
    text = re.sub(r"\]\([^)]*\)|https?://\S+","",prose(text))
    for path in sorted(set(re.findall(r"(?<![\w/\\.~$*<-])((?:[\w-]+/)+[\w.-]+\.(?:py|md|js|mjs|html|yml|yaml|json|ps1|sh|txt))\b(?![\w*])",text))):
        if path not in AWAY and f"\n{path}\n" not in known and f"/{path}\n" not in known: yield f"{name} names {path}, which is not there"


def page(files,root=ROOT):
    """Everything the page can say, on one line."""
    text = " ".join((root/f).read_text("utf8") for f in files if re.match(r"(atlas|home|linux)/.*\.(html|js|mjs|py)$",f) and not re.search(r"/(test_|smoke_)[^/]*$",f))
    text = re.sub(r"\\u([0-9a-f]{4})",lambda m:chr(int(m[1],16)),text).replace("\\'","'")
    return re.sub(r"\s+"," ",text)


def buttons(name,text,words):
    text = prose(text)
    for m in re.finditer(r"\*\*([^*\n]+)\*\*",text):
        if re.fullmatch(r"[\s>|\-*\d.]*",text[text.rfind("\n",0,m.start())+1:m.start()]) or m[1] in ELSEWHERE: continue
        if any(part.strip() not in words for part in m[1].rstrip(".:").split("...")): yield f"{name} names **{m[1]}**, which the page does not have"


def bare(text): return re.sub(r"\n{2,}","\n\n",LINE.sub("",text))
def same(root,new): return (root/SWITCHES).is_file() and bare((root/SWITCHES).read_text("utf8"))==bare(new)


def switches(root=ROOT,files=None):
    """The values the Compose files read, with their meaning and what holds without them."""
    found = {}
    for f in sorted((f for f in files or names(root) if re.search(r"(^|/)compose[^/]*\.ya?ml$",f)),key=lambda f: (f!="atlas/compose.yaml",f)):
        for line in (root/f).read_text("utf8").splitlines():
            code,_,said = line.partition("   # ")
            for name,sign,rest in re.findall(r"\$\{([A-Z][A-Z0-9_]*)(?::?([-?])([^}]*))?",code.partition(" #")[0] if code.lstrip()[:1]!="#" else ""):
                if name.startswith(("RELAY_","COMPOSE_")): continue
                default = "must be set" if sign=="?" else re.sub(r"^\$\{RELAY_[A-Z_]+:?-?","",rest) or "empty"
                if "RELAY_" in rest and ":?" in rest: default = "must be set"
                entry = found.setdefault(name,["",[]])
                entry[0] = entry[0] or said.strip()
                if sign or not any(g==f for g,_ in entry[1]): entry[1].append((f,default))      # a plain ${NAME} repeats the rule given before it
    rows = []
    for name,(means,uses) in sorted(found.items()):
        means = means or MEANS.get(name)
        if not means: raise ValueError(f"{uses[0][0]}: say in a comment beside {name} what it does")
        means = re.sub(r"(,| ) ?see [\w./-]+(?: section \d+)?$","",means)
        off = 'off' if '"on"' in means else 'empty'
        rows.append(f"| {name} | {means[:1].upper()+means[1:]} | "+"<br>".join(f"{off if d=='empty' else d} in {f}" for f,d in dict.fromkeys(uses))+" |")
    return ("# Switches and settings\n\n<!-- Built by tools/docs.py from the Compose files. Run: python tools/docs.py --write -->\n\n"
            "Atlas reads these from a file named .env beside the Compose file, or from the environment. [HOST.md](HOST.md) says how to switch each one on. Changing one needs the owner's yes.\n\n"
            "| Name | What it does | Without it |\n|---|---|---|\n"+"\n".join(rows)+"\n")


def limit(name,text):
    allowed,count = LIMITS.get(name,USUAL),len(text.split())
    if count>allowed: yield f"{name} has {count} words, {count-allowed} more than its limit of {allowed}. Shorten it, or link instead of repeating"


def place(name,text):
    """A document that lies outside docs and is not a label."""
    small = name.casefold()
    if name in TOP or name=="docs/README.md" or small in GITHUB or name.startswith(PLACES[:3]) or small.startswith(PLACES[3]): return
    where = "Documents lie in docs/human for people and in docs/ai for assistants. Move it there"
    if Path(name).name!="README.md": yield f"{name} is a document outside docs. {where}"
    elif (count := len(text.split()))>LABEL: yield f"{name} has {count} words. Outside docs a README.md only says what its folder holds, in {LABEL} at most. {where} and link to it"


def crowd(files):
    top = {f.split("/")[0] for f in files if "/" in f}-{".github"}
    if len(top)>FOLDERS: yield f"The repository has {len(top)} folders at the top, {len(top)-FOLDERS} more than its limit of {FOLDERS}. Put a new one inside: "+", ".join(sorted(top))


def live(name,text):
    if name.startswith("docs/ai/specs/") and re.search(r"(?m)^\*State: installed\.",text.partition("\n## ")[0]):
        yield f"{name} says its feature is live. Move the rules that still bind to its app's page and delete it"


def retired(name,text):
    for pattern,now in RETIRED:
        for found in re.finditer(pattern,text,re.I): yield f"{name} says \"{found[0]}\", but {now}"


def areas(files,root=ROOT):
    pages = [f for f in files if f.startswith(AREA_PAGES) and f!=AREA_PAGES+"README.md"]
    for name in pages:
        count = len((root/name).read_text("utf8"))
        if count>ROOM: yield f"{name} has {count} characters, {count-ROOM} more than an area page holds. Shorten it"
    wanted = [f"owner-{Path(f).stem.lower()}" for f in pages]+list(HELPERS) if pages else []
    yield from (f"{ROLES}{role}.md is missing" for role in wanted if f"{ROLES}{role}.md" not in files)
    for name in (f for f in files if f.startswith(ROLES)):
        if found := PROVIDERS.search((root/name).read_text("utf8")): yield f"{name} names {found[0]}. A role file names no AI provider"


def unsaid(changed):
    """Pages that may have fallen behind the code."""
    changed = [f for f in changed if not re.search(r"(^|/)(test_|smoke_)[^/]*$",f)]
    for code,pages in DESCRIBES.items():
        touched = [f for f in changed if f.startswith(code)]
        if touched and not set(pages)&set(changed): yield f"{touched[0]} changed and {' or '.join(pages)} did not. Correct the page, or say in the pull request why it stays"


def changed(root=ROOT):
    """What this branch changes, or nothing where Git cannot tell."""
    def git(*args): return subprocess.run(["git",*args],cwd=root,capture_output=True,text=True,encoding="utf8")
    base = git("merge-base","origin/main","HEAD")
    return [] if base.returncode else git("diff","--name-only",base.stdout.strip()).stdout.split("\n")


def problems(root=ROOT):
    files = names(root)
    words,wrong = page(files,root),[*crowd(files)]
    total = 0
    for name in (f for f in files if f.casefold().endswith(MARKDOWN)):
        text = (root/name).read_text("utf8")
        wrong += place(name,text)
        if name.startswith("docs/"): total += len(text.split())
        if PAST.search(name): wrong.append(f"{name} lies in a folder for old pages. Delete it: Git keeps it")
    wrong += areas(files,root)
    if total>TOTAL: wrong.append(f"docs has {total} words, {total-TOTAL} more than its budget of {TOTAL}. Delete what is finished or repeated")
    for name in (f for f in files if f.endswith(".md") and not f.startswith(ELSEWHERE_LINKS)):
        text = (root/name).read_text("utf8")
        if name.startswith(CLOSED): continue
        found = links(name,text,files,root)
        # A spec keeps its agreed words, so its link to a spec deleted later stays.
        if name.startswith(FIXED[0]): found = (f for f in found if not re.search(r" links to (?:\.\./specs/)?[A-Z]+-\d+\.md(#\S+)?, ",f))
        wrong += found
        wrong += live(name,text)
        if name.startswith(FIXED) or name in BUILT: continue
        # The agreed sections of SPEC.md keep the folder names of their day.
        wrong += paths(name,re.sub(r"(?ms)^## [^\n]* v\d.*?(?=^## |\Z)","",text) if name==SPEC else text,files)
        wrong += limit(name,text)
        # The agreed sections of SPEC.md speak of their day.
        if name not in WAY_BACK: wrong += retired(name,re.sub(r"(?ms)^## [^\n]* v\d.*?(?=^## |\Z)","",text) if name==SPEC else text)
        if GUIDES.fullmatch(name): wrong += buttons(name,text,words)
    try:
        if not same(root,switches(root,files)): wrong.append(f"{SWITCHES} is out of date. Run python tools/docs.py --write")
    except ValueError as error: wrong.append(str(error))
    wrong += [f"{name} is built on demand. Take it out of Git: git rm --cached {name}" for name in ON_DEMAND if name in files]
    wrong += [f"tools/docs.py has a limit for {name}, which is not there" for name in LIMITS if name not in files]
    return wrong


if __name__=="__main__":
    if sys.argv[1:]==["--write"] and not same(ROOT,new:=switches()):
        (ROOT/SWITCHES).write_text(new.replace("\n\n",f"\n\n{shown(date.today())}\n\n",1),"utf8",newline="\n")
    for said in unsaid(changed()): print(f"::warning::{said}")
    wrong = problems()
    print("\n".join(wrong) or "The documents agree with the repository")
    sys.exit(bool(wrong))
