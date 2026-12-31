"""Work out what a list of short memory lines says today. Local files only. No network, no private address.

  python process/recent.py view FILE [EARLIER...]   what is current, doubtful, conflicting, expired or removed
  python process/recent.py add FILE [EARLIER...]    add the one line given on standard input, if it is safe to
  python process/recent.py lost OLD NEW [EARLIER...]  name the lines of OLD that NEW dropped or changed

A line is  - ID | date | topic | who | text  with optional  | replaces ID  | forget ID  | until DATE  at the end.
EARLIER files hold lines that were already folded into the topics. Results name IDs. Only view prints texts.
Reuse: the ideas are those of git_memory.py and atlas/handoff.py, which take technical notes only.
"""
import argparse, re, sys
from datetime import date
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"atlas"))
import screen

ID = r"[0-9]{8}-[a-z0-9]{3,12}"
OPTION = re.compile(rf"(replaces|forget) ({ID})|(until) ([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})")
WHO = re.compile(r"(Cole via|guess by|import from) \S.*")
LIMIT = 400   # one fact, not a transcript


class Refused(ValueError):
    pass


def entry(line):
    """One line as a dict. Raises Refused with a reason that never quotes the line."""
    parts = [p.strip() for p in line.strip().removeprefix("- ").split(" | ")]
    if len(parts)<5: raise Refused("needs ID, date, topic, who and text")
    key,day,topic,who,text = parts[:5]
    if not re.fullmatch(ID,key): raise Refused("has no valid ID")
    out = dict(id=key,date=day,topic=topic,who=who,text=text,replaces=None,forget=None,until=None)
    for option in parts[5:]:
        m = OPTION.fullmatch(option)
        name = m and (m[1] or m[3])
        if not m or out[name]: raise Refused(f"{key} has an unknown or repeated ending")
        out[name] = m[2] or m[4]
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


def read(*texts):
    """Every entry in order. The same line twice counts once. One ID with two texts is kept as a clash."""
    entries,clash = {},set()
    for text in texts:
        for line in text.splitlines():
            if not re.match(r"- [0-9]{8}-",line): continue
            e = entry(line)
            if e["id"] in entries and entries[e["id"]]!=e: clash.add(e["id"])
            entries.setdefault(e["id"],e)
    return entries,clash


def view(entries, clash, today):
    """Sort every ID into one state. Nothing is decided by which line came last: only 'replaces' and 'forget' retire a line."""
    state = {}
    # Forgetting a line also retires what it replaced, so an old value cannot come back.
    gone,todo = set(),[e["forget"] for e in entries.values() if e["forget"]]
    while todo:
        key = todo.pop()
        if key in gone: continue
        gone.add(key)
        if key in entries and entries[key]["replaces"]: todo.append(entries[key]["replaces"])
    # An unconfirmed guess or a clash cannot retire something Cole said.
    by = {}
    for e in entries.values():
        if e["replaces"] and e["id"] not in gone and e["id"] not in clash and not e["who"].startswith("guess"):
            by.setdefault(e["replaces"],[]).append(e["id"])
    rivals = {k for new in by.values() if len(new)>1 for k in new}
    for key,e in entries.items():
        if e["forget"]: state[key] = "note"
        elif key in gone: state[key] = "removed"
        elif key in clash: state[key] = "conflict"
        elif key in by: state[key] = "replaced"
        elif e["until"] and date.fromisoformat(e["until"])<today: state[key] = "expired"
        elif key in rivals: state[key] = "conflict"
        elif e["who"].startswith("guess"): state[key] = "unconfirmed"
        else: state[key] = "current"
    return state


def add(text, line, earlier=(), today=None):
    """(result, new text). Results: saved, duplicate, conflict, stale. Only saved changes the text."""
    line = line.strip()
    if len(line.splitlines())!=1: raise Refused("give exactly one line")
    e = entry(line)
    entries,clash = read(*earlier,text)
    if e["id"] in entries: return ("duplicate" if entries[e["id"]]==e and e["id"] not in clash else "conflict"),text
    target = e["replaces"] or e["forget"]
    if target:
        if target not in entries: raise Refused(f"{e['id']} points at {target}, which is not here")
        state = view(entries,clash,today or date.today())[target]
        if state in ("replaced","removed","note"): return "stale",text
    return "saved",text.rstrip("\n")+"\n- "+line.removeprefix("- ")+"\n"


def lost(old, new, earlier=()):
    before,_ = read(old)
    after,clash = read(*earlier,new)
    return sorted(k for k,e in before.items() if after.get(k)!=e or k in clash)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command",choices=("view","add","lost"))
    parser.add_argument("files",nargs="+",type=Path)
    parser.add_argument("--today",type=date.fromisoformat,default=None)
    args = parser.parse_args(argv)
    today = args.today or date.today()
    try:
        texts = [p.read_text(encoding="utf-8") for p in args.files]
        if args.command=="view":
            entries,clash = read(*texts[1:],texts[0])
            state = view(entries,clash,today)
            for name in ("current","unconfirmed","conflict"):
                for key,e in entries.items():
                    if state[key]==name: print(f"{name}: {e['text']} ({e['topic']}, {e['who']}, {e['date']}, {key})")
            for name in ("expired","replaced","removed"):
                if keys := [k for k in entries if state[k]==name]: print(f"{name}: {', '.join(keys)}")
            return int("conflict" in state.values())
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
