"""Checks the documents against the repository, and builds the list of switches (DOCS-01, DOC-3 to DOC-5).

  python tools/docs.py          say what is wrong. Exit code 1 if anything is
  python tools/docs.py --write  build docs/ai/SWITCHES.md again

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
ON_DEMAND = ("docs/human/Complete-Guide.html","docs/ai/STATUS.md")     # built when somebody wants them, never committed
SPEC = "docs/ai/SPEC.md"
FIXED = ("docs/ai/specs/","docs/ai/handoffs/","docs/ai/history/")   # true on their day, so at most their links are looked at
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
    "docs/human/HOME.md":3200,
    "docs/ai/HOST.md":9100,
    "docs/ai/SPEC.md":5700,
    "docs/ai/ACTIVATION.md":2850,
    "docs/ai/atlas.md":2500,
    "docs/ai/orbit/PRODUCT.md":1550,
    "docs/ai/apps/LOANS.md":1450,
    "docs/ai/apps/PACE.md":1850,
    "docs/ai/apps/PLAN.md":1700,
    "docs/ai/setup/home.md":2200,
    "docs/ai/apps/jobs.md":1850,
    "docs/ai/setup/SETUP.md":3600,
    "docs/ai/setup/PIHOLE.md":2150,
    "docs/human/2-Using-Atlas.md":1700,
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


def problems(root=ROOT):
    files = names(root)
    words,wrong = page(files,root),[*crowd(files)]
    for name in (f for f in files if f.casefold().endswith(MARKDOWN)): wrong += place(name,(root/name).read_text("utf8"))
    for name in (f for f in files if f.endswith(".md") and not f.startswith(ELSEWHERE_LINKS)):
        text = (root/name).read_text("utf8")
        if name.startswith(CLOSED): continue
        wrong += links(name,text,files,root)
        if name.startswith(FIXED) or name in BUILT: continue
        # The agreed sections of SPEC.md keep the folder names of their day.
        wrong += paths(name,re.sub(r"(?ms)^## [^\n]* v\d.*?(?=^## |\Z)","",text) if name==SPEC else text,files)
        wrong += limit(name,text)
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
    wrong = problems()
    print("\n".join(wrong) or "The documents agree with the repository")
    sys.exit(bool(wrong))
