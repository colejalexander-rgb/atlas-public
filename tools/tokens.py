"""Keep the token counts of AI sessions, by model, in the private memory repository (issue 229, LOC-01).

Counts only, never text. It reads no account and uses no network: the assistant copies the figures from its
session record. Which pull requests a session worked on comes from the Claude-Session trailers of Git.

  python tools/tokens.py add DIR SESSION --model NAME=INPUT,CACHE_WRITE,CACHE_READ,OUTPUT [--model ...]
                                         [--total INPUT,CACHE_WRITE,CACHE_READ,OUTPUT] [--provider NAME]
  python tools/tokens.py sessions PR     the sessions whose commits that merged pull request holds
  python tools/tokens.py report DIR [PR] totals by provider and model, of all sessions or those of one pull request

DIR is the folder `usage` of the private memory repository, one file per session. Never put counts in this one.
In Claude Code on the web, get_session without an ID gives a session's totals (--total, which catches a miscopied
figure), and list_events with kinds=["result"] gives them by model, in modelUsage of the newest result.

A count nobody read is unknown, never zero, and never estimated. The figures are what the session had used when
read, so later turns are missing. Subagents are included. A session with several pull requests is not split between
them. A restart that reset the counts may go unseen. ChatGPT and Codex work has no count yet.
"""
import argparse, json, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = "input", "cache_write", "cache_read", "output"
SESSION = re.compile(r"session_[A-Za-z0-9]{8,64}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,47}(\[1m\])?")


def counts(text):
    found = text.split(",")
    if len(found) != len(KEYS) or not all(re.fullmatch(r"\d{1,13}", x) for x in found):
        raise ValueError(f"Four whole numbers are needed: {','.join(KEYS)}")
    return dict(zip(KEYS, map(int, found)))


def read(folder, session):
    path = Path(folder) / f"{session}.json"
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else None


def add(folder, session, models, total=None, provider="Anthropic", at=None):
    """Append one reading. Every reading holds what the session had used up to then."""
    if not SESSION.fullmatch(session) or not NAME.fullmatch(provider):
        raise ValueError("Not a session ID or provider name")
    given = {}
    for item in models:
        name, _, values = item.partition("=")
        if not NAME.fullmatch(name) or name in given:
            raise ValueError("Each model is named once, as NAME=counts")
        given[name] = counts(values)
    if not given:
        raise ValueError("No model given")
    if total and counts(total) != {k: sum(m[k] for m in given.values()) for k in KEYS}:
        raise ValueError("The models do not add up to the session's total. Read both again")
    record = read(folder, session) or dict(session=session, provider=provider, readings=[])
    if not record["readings"] or record["readings"][-1]["models"] != given:
        record["readings"].append(dict(read=at or time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()),
                                       checked=bool(total), models=given))
        Path(folder).mkdir(parents=True, exist_ok=True)
        (Path(folder) / f"{session}.json").write_text(json.dumps(record, indent=1)+"\n", encoding="utf8")
    return record


def used(record):
    """Tokens per model over all readings. A count that fell means the session started counting again,
    so what it had before is kept. A fresh start that already passed the old figure cannot be seen."""
    sums, last = {}, {}
    for reading in record["readings"]:
        now = reading["models"]
        if any(now.get(m, {}).get(k, 0) < v[k] for m, v in last.items() for k in KEYS):
            for m, v in last.items():
                sums[m] = {k: sums.get(m, {}).get(k, 0)+v[k] for k in KEYS}
        last = now
    return {m: {k: sums.get(m, {}).get(k, 0)+last.get(m, {}).get(k, 0) for k in KEYS} for m in {*sums, *last}}


def pulls(ref="origin/main"):
    """The sessions behind each merge to main, by pull request number."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True, encoding="utf8")
    found = {}
    for row in git("log", "--first-parent", "--merges", "--format=%H%x09%s", ref).splitlines():
        sha, title = row.split("\t", 1)
        number = re.match(r"Merge pull request #(\d+) ", title)
        if number:
            about = git("log", f"{sha}^1..{sha}^2", "--format=%B")
            found[int(number[1])] = set(re.findall(r"^Claude-Session: https://claude\.ai/code/(session_\w+)\s*$", about, re.M))
    return found


def report(folder, behind, pr=None):
    paths = Path(folder).glob("session_*.json")
    records = {r["session"]: r for r in (json.loads(p.read_text(encoding="utf8")) for p in paths)}
    wanted = set(records) if pr is None else behind.get(pr, set())
    rows = {}
    for session in wanted & set(records):
        for model, n in used(records[session]).items():
            row = rows.setdefault((records[session]["provider"], model), dict.fromkeys(KEYS, 0) | dict(sessions=0))
            row["sessions"] += 1
            for k in KEYS:
                row[k] += n[k]
    lines = ["Provider | Model | Sessions | Input | Cache write | Cache read | Output", "--- | --- | --- | --- | --- | --- | ---"]
    lines += [" | ".join([*key, str(row["sessions"]), *(str(row[k]) for k in KEYS)]) for key, row in sorted(rows.items())]
    if pr is None:
        covered = [n for n, s in behind.items() if s and s <= set(records)]
        lines.append(f"Tokens known for every session of {len(covered)} of {len(behind)} merged pull requests.")
    else:
        others = sorted(n for n, s in behind.items() if n != pr and s & wanted)
        lines.append(f"Pull request {pr}: {len(wanted & set(records))} of {len(wanted)} sessions known."
                     + ("" if wanted else " No commit names a session, so its tokens are unknown."))
        if others:
            lines.append("These sessions also worked on " + ", ".join(f"#{n}" for n in others)
                         + ", and their counts are not split between them.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("add")
    p.add_argument("folder")
    p.add_argument("session")
    p.add_argument("--model", action="append", default=[])
    p.add_argument("--total")
    p.add_argument("--provider", default="Anthropic")
    sub.add_parser("sessions").add_argument("pr", type=int)
    p = sub.add_parser("report")
    p.add_argument("folder")
    p.add_argument("pr", type=int, nargs="?")
    a = parser.parse_args(argv)
    try:
        if a.command == "add":
            add(a.folder, a.session, a.model, a.total, a.provider)
            print("Recorded", a.session)
        elif a.command == "sessions":
            print("\n".join(sorted(pulls().get(a.pr, ()))) or "No commit names a session")
        else:
            print(report(a.folder, pulls(), a.pr))
    except ValueError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
