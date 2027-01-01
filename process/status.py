"""The one list of what Atlas can do and what is still open, built from the specs (DOCS-01, DOC-1).

  python process/status.py          say what is wrong or out of date. Exit code 1 if anything is
  python process/status.py --write  build process/STATUS.md again

Each spec says under its date, above the text that was agreed:  *State: off. Waits for the owner's key.*
"""
import re, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from dates import LINE, day, shown

ROOT = Path(__file__).resolve().parent.parent
LIST = "process/STATUS.md"
STATES = {
    "installed":"on the owner's desktop",
    "off":"on the desktop, or ready for it, and waits for the owner to switch it on",
    "practice":"works on made-up data, with nothing real behind it yet",
    "development":"about how Atlas is built and tested, not something to use",
    "aside":"works and is set aside for now",
    "planned":"agreed and not finished",
}
AREAS = {"Job Search":"JOB","Finance":"FIN SUBS","Other apps":"BURBLE GIG INCOME","Status, services and alerts":"SERV ALERT PAGE DASH","Home network":"NET",
         "Backups and updates":"SAFE ONE UPDATE INSTALL HOME DESKTOP","The page and signing in":"ORBIT FRAME UI SIGN CHAT",
         "Agents":"AGENT CREW LOOP MAP CHECK FUEL GIVE READ OWN BOX GATE PROOF TEAM LINE ADVISE OWNER NOTES POOL STICK","Development":"DEV DEPS ARCH REF SAFARI SPEED MEM DOCS"}
# Agreed text that shares a page with other text has no page of its own to carry the line. Do not add to this list: a new spec gets its own file.
SHARED = {
    "JOB-01":("Weekly response rates","../SPEC.md#job-01-v1","practice","an independent audit"),
    "SYNC-03":("Personal memory shared by ChatGPT and Claude","SHARED-MEMORY.md","installed","a try in the phone apps"),
    "DESKTOP-01":("Atlas hosted on the Windows desktop","../SPEC.md#desktop-01-v2","installed","steps 6, 7 and 9 of HOME.md"),
    "CONTINUITY-01":("Atlas takes over the owner's older software","../SPEC.md#continuity-01-v1","planned","the older apps to be retired one at a time"),
    "LOC-01":("Lines of code over time","../SPEC.md#loc-01-v4","installed",""),
    "AG5a":("Reports on AI use","../SPEC.md#ag5a-local-reports-v1","installed","a comparison with the providers' own records"),
    "P0":("The rules for accepting a change","../SPEC.md#p0-v1--28-december-2026","development",""),
}
SAYS = re.compile(r"(?m)^\*State: ([a-z]+)\.(?: Waits for (.+)\.)?\*$")


def specs(root=ROOT):
    order = lambda p: (p.stem.rpartition("-")[0],int(re.sub(r"\D","",p.stem.rpartition("-")[2]) or 0),p.stem)
    return sorted((root/"process"/"specs").glob("*.md"),key=order)


def read(path):
    """The title, state, open step and date of one spec. The state must stand above the agreed text."""
    text = path.read_text("utf8")
    top = text.partition("\n## ")[0]
    found = SAYS.findall(top)
    if len(found)!=1 or len(re.findall(r"(?mi)^\W*State\b",top))!=1 or found[0][0] not in STATES or "|" in found[0][1]:
        raise ValueError(f"process/specs/{path.name} needs one line under its date such as *State: installed.* or *State: off. Waits for the owner's key.* States: {', '.join(STATES)}")
    if not any(path.stem.rpartition("-")[0] in kinds.split() for kinds in AREAS.values()):
        raise ValueError(f"process/specs/{path.name} belongs to no area. Add its first word to AREAS in process/status.py")
    title = re.search(r"(?m)^# (?:"+re.escape(path.stem)+r" v\d+ · )?(.+)$",top)
    if not title: raise ValueError(f"process/specs/{path.name} needs a title")
    return title[1],found[0][0],found[0][1],day(text)


def built(root=ROOT):
    all_ = {p.stem:read(p) for p in specs(root)}
    newest = max(when for *_,when in all_.values())
    out = ["# What Atlas can do and what is open",shown(newest),
           "<!-- Built by process/status.py from the line under the date of each spec. Edit that line, then run: python process/status.py --write -->",
           "Everything here is built and merged unless it says planned. What the owner's own copy holds is in the private notes.",
           "\n".join(f"- **{name}**: {means}" for name,means in STATES.items())]
    for area,kinds in AREAS.items():
        rows = [(k,*v) for k,v in all_.items() if k.rpartition("-")[0] in kinds.split()]
        if rows: out += [f"## {area}","| Spec | What | State | Waits for |\n|---|---|---|---|\n"+"\n".join(
            f"| [{k}](specs/{k}.md) | {title} | {state} | {waits[:1].upper()+waits[1:]} |" for k,title,state,waits,_ in rows)]
    out += ["## Agreed in a shared page","| Spec | What | State | Waits for |\n|---|---|---|---|\n"+"\n".join(
        f"| [{k}]({link}) | {title} | {state} | {waits[:1].upper()+waits[1:]} |" for k,(title,link,state,waits) in SHARED.items())]
    return "\n\n".join(out)+"\n"


def problems(root=ROOT):
    wrong = []
    for path in specs(root):
        try: read(path)
        except ValueError as error: wrong.append(str(error))
    if wrong: return wrong
    path = root/LIST
    # The date is left out: it follows the specs, and a branch behind main would differ in nothing else.
    bare = lambda text: LINE.sub("",text)
    if not path.is_file() or bare(path.read_text("utf8"))!=bare(built(root)): return [f"{LIST} is out of date. Run python process/status.py --write"]
    return []


if __name__=="__main__":
    if sys.argv[1:]==["--write"]: (ROOT/LIST).write_text(built(),"utf8",newline="\n")
    elif sys.argv[1:]: sys.exit(__doc__)
    late = problems()
    print("\n".join(late) or "The list of states is up to date")
    sys.exit(bool(late))
