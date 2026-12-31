"""Work out what a list of short memory lines says today. Local files only. No network, no private address.

  python process/recent.py view FILE [EARLIER...]   what is current, unconfirmed, in conflict, expired or removed
  python process/recent.py add FILE [EARLIER...]    add the one line given on standard input, if it is safe to
  python process/recent.py lost OLD NEW [EARLIER...]  name the lines of OLD that NEW dropped or changed

A line is  - ID | date | topic | who | text  with at most one of  | replaces X  and  | forget X, and  | until DATE.
X is the ID of an earlier line, or a topic file such as household.md for a fact that is only there.
EARLIER files hold lines that were already folded into the topics. Results name IDs. Only view prints texts.
A line that cannot be read is reported by its number and never hides the others.
Reuse: the ideas are those of git_memory.py and atlas/handoff.py, which take technical notes only.
"""
import argparse, re, sys
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"atlas"))
import screen

ID = r"[0-9]{8}-[a-z0-9]{3,12}"
FILE = r"[a-z0-9-]+\.md"
OPTION = re.compile(rf"(replaces|forget) ({ID}|(?:topics/)?{FILE})|(until) ([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})",re.I)
WHO = re.compile(r"(Cole via|guess by|import from) \S.*")
LIMIT = 400   # one fact, not a transcript


class Refused(ValueError):
    pass


def entry(line):
    """One line as a dict. Raises Refused with a reason that never quotes the line."""
    parts = [p.strip() for p in re.sub(r"^\s*[-*]?\s*","",line.strip()).split(" | ")]
    if len(parts)<5: raise Refused("needs ID, date, topic, who and text")
    key,day,topic,who,text = parts[:5]
    key = key.lower()
    if not re.fullmatch(ID,key): raise Refused("has no valid ID")
    out = dict(id=key,date=day,topic=topic.lower().removeprefix("topics/").removesuffix(".md"),who=who,text=text,replaces=None,forget=None,until=None)
    for option in parts[5:]:
        m = OPTION.fullmatch(option)
        name = m and (m[1] or m[3]).lower()
        if not m or out[name]: raise Refused(f"{key} has an unknown or repeated ending")
        out[name] = (m[2] or m[4]).lower().removeprefix("topics/")
    try:
        for value in (day,out["until"] or day):
            date.fromisoformat(value)
    except ValueError: raise Refused(f"{key} has an invalid date") from None
    if not WHO.fullmatch(who): raise Refused(f"{key} must say 'Cole via', 'guess by' or 'import from'")
    if not topic or not text or len(text)>LIMIT: raise Refused(f"{key} has no topic, no text or too much text")
    if out["replaces"] and out["forget"]: raise Refused(f"{key} both replaces and forgets")
    if key in (out["replaces"],out["forget"]): raise Refused(f"{key} points at itself")
    if screen.secret(line): raise Refused(f"{key} looks like it holds a credential")
    return out


def written(e):
    """The one standard form of a line."""
    return "- "+" | ".join([e["id"],e["date"],e["topic"],e["who"],e["text"],*(f"{k} {e[k]}" for k in ("replaces","forget","until") if e[k])])


def read(*texts):
    """({ID: every version of that line}, [(reason with its line number, the line)]). Every list line is read or reported."""
    found,bad = {},[]
    for text in texts:
        for number,line in enumerate(text.splitlines(),1):
            if not (re.match(r"\s*[-*]\s",line) or line.count(" | ")>2): continue
            try: e = entry(line)
            except Refused as why:
                bad.append((f"line {number} {why}",line)); continue
            versions = found.setdefault(e["id"],[])
            if e not in versions: versions.append(e)
    return found,bad


def forgets(found):
    """What the owner wants no longer used. A guess forgets nothing."""
    return [e for versions in found.values() for e in versions if e["forget"] and not e["who"].startswith("guess")]


def view(found, today, folded=()):
    """Sort every ID into one state. Only 'replaces' and 'forget' retire a line, never its place in the list.

    folded names the lines that are only in an earlier file. The topic holds those facts now, so none of them is current.
    """
    said = {k:[e for e in v if not e["who"].startswith("guess")] for k,v in found.items()}   # a guess retires nothing
    after = {}   # old ID -> the IDs that replace it
    for key,versions in said.items():
        for e in versions:
            old,seen = e["replaces"],set()
            while old and old not in seen:   # confirming a guess also retires what the guess wanted to replace
                seen.add(old); after.setdefault(old,set()).add(key)
                old = found[old][0]["replaces"] if old in found and not said[old] else None
    gone,done,todo = set(),set(),[(e["forget"],True) for e in forgets(found)]
    while todo:
        # Forgetting a line takes out what it replaced and what replaced it, so no value of that fact comes back.
        key,forward = step = todo.pop()
        if step in done or key not in found: continue
        done.add(step); gone.add(key)
        todo += [(e["replaces"],False) for e in said[key] if e["replaces"]]
        if forward: todo += [(k,True) for k in after.get(key,())]

    def expired(key): return all(e["until"] and date.fromisoformat(e["until"])<today for e in found[key])
    def ends(key, seen=frozenset()):
        """The lines that stand at the end of a chain of corrections. None in the set marks a circle."""
        if key in seen: return {None}
        return set().union(*(ends(k,seen|{key}) for k in after[key])) if key in after else {key}
    rivals,circle = set(),set()
    for old,new in after.items():
        last = ends(old)
        if None in last: circle.add(old)
        live = {k for k in last if k and k not in gone and not expired(k)}
        if len(live)>1 and re.fullmatch(ID,old): rivals |= live   # one topic file may well have two corrections

    state = {}
    for key,versions in found.items():
        if key in gone: state[key] = "removed"
        elif any(e["forget"] for e in versions): state[key] = "note" if said[key] else "unconfirmed"
        elif key in circle: state[key] = "conflict"
        elif key in after: state[key] = "replaced"
        elif expired(key): state[key] = "expired"
        elif len(versions)>1 or key in rivals: state[key] = "conflict"
        elif not said[key]: state[key] = "unconfirmed"
        elif key in folded: state[key] = "folded"
        else: state[key] = "current"
    return state


def add(text, line, earlier=(), today=None):
    """(result, new text). Results: saved, duplicate, conflict, stale, removed. Only saved changes the text."""
    if len(line.strip().splitlines())!=1: raise Refused("give exactly one line")
    e = entry(line)
    found,bad = read(*earlier,text)
    if any(e["id"] in line.lower() for _,line in bad): raise Refused(f"{e['id']} is named in a line that cannot be read. Repair that line first")
    state = view(found,today or date.today())
    if state.get(e["id"])=="removed" or any(f["forget"]==e["id"] for f in forgets(found)): return "removed",text
    if e["id"] in found: return ("duplicate" if found[e["id"]]==[e] else "conflict"),text
    target = e["replaces"] or e["forget"]
    if target and re.fullmatch(ID,target):
        if target not in found: raise Refused(f"{e['id']} points at {target}, which is not here")
        if state[target] in ("replaced","removed","note"): return "stale",text
    return "saved",text.rstrip("\n")+("\n" if re.search(r"(?m)^- .*\Z",text.rstrip("\n")) else "\n\n")+written(e)+"\n"


def lost(old, new, earlier=()):
    """What NEW dropped or changed: IDs, and the line numbers of lines in OLD that cannot be read."""
    before,bad = read(old)
    after,_ = read(*earlier,new)
    kept = {line.strip() for text in (*earlier,new) for line in text.splitlines()}
    return sorted(k for k,versions in before.items() if after.get(k)!=versions)+[why for why,line in bad if line.strip() not in kept]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command",choices=("view","add","lost"))
    parser.add_argument("files",nargs="+",type=Path)
    parser.add_argument("--today",type=date.fromisoformat,default=None)
    args = parser.parse_args(argv)
    today = args.today or date.today()
    for stream in (sys.stdin,sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"): stream.reconfigure(encoding="utf-8")   # Windows would garble accents
    try:
        texts = [p.read_text(encoding="utf-8") for p in args.files]
        if args.command=="view":
            found,_ = read(*texts[1:],texts[0])
            state = view(found,today,set(found)-set(read(texts[0])[0]))
            bad = [f"{path.name} {why}" for path,text in zip(args.files,texts) for why,_ in read(text)[1]]
            for name in ("current","unconfirmed","conflict","note"):
                for key,versions in found.items():
                    for e in versions if state[key]==name else ():
                        if name!="note": print(f"{name}: {e['text']} ({e['topic']}, {e['who']}, {e['date']}, {key})")
                        elif e["forget"].endswith(".md"): print(f"do not use from {e['forget']}: {e['text']} ({key})")
            for name in ("folded","expired","replaced","removed"):
                if keys := [k for k in found if state[k]==name]: print(f"{name}: {', '.join(keys)}")
            for why in bad: print(f"cannot read: {why}")
            return int("conflict" in state.values() or bool(bad))
        if args.command=="add":
            result,text = add(texts[0],sys.stdin.read(2000),texts[1:],today)
            if result=="saved": args.files[0].write_text(text,encoding="utf-8",newline="\n")
            print(result)
            return int(result not in ("saved","duplicate"))
        if len(texts)<2: parser.error("lost needs OLD and NEW")
        gone = lost(texts[0],texts[1],texts[2:])
        print("lost or changed: "+", ".join(gone) if gone else "nothing lost")
        return int(bool(gone))
    except (OSError,UnicodeError): print("Cannot read or write the file. Nothing was saved.",file=sys.stderr)
    except Refused as why: print(f"Refused: {why}. Nothing was saved.",file=sys.stderr)
    return 2


if __name__=="__main__":
    sys.exit(main())
