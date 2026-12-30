"""Historical MEM-02 compatibility fixtures only. Use git_memory.py for live Git reads. Supply authenticated read(title) and append(title, text, requiredRevisionId).

read returns text, revisionId and format. format is native for the Docs connector or drive for the Drive reader.
"""
from datetime import date
import re

START = '00 — Start Here'
PROJECTS = '07 — Active Projects'
DECISIONS = '08 — Decision Log'
JOURNAL = '09 — Session Journal'
BRIEF = 'Atlas Project Brief'
FIELDS = ('Project', 'Base', 'ID', 'Evidence', 'Next')


class Recovery(ValueError):
    """Start-up cannot be trusted. steps says what a person should do, one line per source."""
    def __init__(self, steps):
        self.steps = steps
        super().__init__('\n'.join(steps))


def decode(line):
    """Undo the Drive reader, which adds heading marks and a backslash before punctuation, itself included."""
    return re.sub(r'\\([!-/:-@\[-`{-~])', r'\1', re.sub(r'^#{1,6}\s+', '', line))


def lines(doc):
    """Stripped lines. Only text marked as coming from the Drive reader is decoded."""
    if doc.get('format') not in ('native', 'drive'):
        raise ValueError('Mark the reader format as native or drive')
    plain = [line.strip() for line in doc['text'].splitlines()]
    return [decode(line) for line in plain] if doc['format'] == 'drive' else plain


def fetch(read, name):
    """One document, or a plain instruction. read may return None, or a list when a title was found more than once."""
    try:
        doc = read(name)
        if isinstance(doc, list):
            if len(doc) > 1:
                return None, f'{name}: found {len(doc)} times. Open the one linked from 00 in the authorized folder and paste its text.'
            doc = doc[0] if doc else None
        if not doc:
            return None, f'{name}: not found. Look in the authorized folders, including Archive, or ask Cole for the link.'
        lines(doc)
        return doc, None
    except (LookupError, OSError):
        return None, f'{name}: could not be read. Reconnect Drive, or open it in a browser and paste its text.'
    except (ValueError, TypeError, AttributeError):
        return None, f'{name}: the reader returned something unexpected. Say whether it is the native or drive reader, or paste the text.'


def note(doc):
    """The five fields of a handoff. A missing or repeated field is refused."""
    found = [line.partition(':') for line in lines(doc)]
    fields = [(k, v.strip()) for k, _, v in found if k in FIELDS]
    if sorted(k for k, _ in fields) != sorted(FIELDS) or not all(v for _, v in fields):
        raise ValueError('Not a five-field handoff')
    return dict(fields)


def claims(doc):
    """What a document says first about the plan and the merged commit. The project documents lead with the current state."""
    text = '\n'.join(lines(doc))
    plan = re.search(r'(?i)\b(?:plan|roadmap) v(\d+)', text)
    merged = re.search(r'(?i)\bmerged(?: into main)? at ([0-9a-f]{7,64})\b', text)
    revision = re.search(r'(?m)^Revision (\d+)\b', text)
    return dict(plan=plan and plan[1], main=merged and merged[1].lower(), revision=revision and revision[1])


def resume(read, handoffs, main=None):
    """Read what a development session needs and say where it disagrees. Never writes.

    handoffs() returns the project folder's handoff Docs, each also with title and created. main is the full commit
    ID of GitHub's main. Raises Recovery when a source cannot be trusted.
    """
    index, step = fetch(read, START)
    if step:
        raise Recovery([step])
    listed = lines(index)
    steps = [f'{name}: missing from the index in 00. Open 00 and check whether it was renamed.'
             for name in (PROJECTS, DECISIONS, JOURNAL) if name not in listed]
    if steps:
        raise Recovery(steps)
    docs = {}
    for name in (PROJECTS, DECISIONS, JOURNAL, BRIEF):
        docs[name], step = fetch(read, name)
        if step:
            steps.append(step)
    try:
        notes = sorted(handoffs(), key=lambda d: d['created'])
    except (LookupError, OSError, TypeError):
        notes, step = [], 'Handoffs: could not be listed. Open the project folder, sort by date and paste the newest one.'
        steps.append(step)
    latest = notes[-1] if notes else None
    if len(notes) > 1 and notes[-2]['created'] == latest['created']:
        steps.append(f"Handoffs: {notes[-2]['title']} and {latest['title']} have the same date. Read both and say which is newer.")
    if steps:
        raise Recovery(steps)
    return dict(documents=docs, handoff=latest, warnings=compare(docs, latest, main))


def compare(docs, latest, main):
    """Disagreements for a person to settle. Finding none does not prove the documents agree."""
    out = []
    said = {name: claims(docs[name]) for name in (BRIEF, PROJECTS)}
    if main:
        for name, claim in said.items():
            if not claim['main']:
                out.append(f'{name} names no merged commit. GitHub main is {main[:12]}.')
            elif not main.startswith(claim['main']):
                out.append(f"{name} says main is {claim['main']}. GitHub says {main[:12]}. Trust GitHub.")
    else:
        out.append('GitHub main was not checked. Run git ls-remote origin main before trusting any status.')
    plans = {claim['plan'] for claim in said.values()}
    if len(plans) > 1:
        out.append('Plan versions differ: ' + ', '.join(f"{n} says {'v'+c['plan'] if c['plan'] else 'nothing'}" for n, c in said.items())
                   + '. Use ROADMAP-STATUS.md on main and propose a correction.')
    if not latest:
        return out + ['No handoff was found in the project folder.']
    try:
        fields = note(latest)
    except ValueError:
        return out + [f"{latest['title']} is not in the five-field handoff format. Read it in full."]
    revision = said[BRIEF]['revision']
    if fields['Base'] != revision:
        out.append(f"{latest['title']} was written for brief revision {fields['Base']}. The brief says {revision or 'nothing'}.")
    if not any(line.startswith(f"[{fields['ID']}] ") for line in lines(docs[JOURNAL])):
        out.append(f"{latest['title']} has no pointer in {JOURNAL}.")
    return out


def propose(snapshot, key, day, note, limit=1500):
    if not re.fullmatch('[A-Za-z0-9_-]{1,64}', key) or not note.strip() or len(note)>limit:
        raise ValueError('Invalid proposal')
    if len(note.splitlines()) != 1 or '[' in note or ']' in note or note != note.strip():
        raise ValueError('Use one plain line')
    return (snapshot['revisionId'], f'[{key}] {date.fromisoformat(day)} {note}')


def entry(snapshot, key):
    """The text of one earlier journal entry. Refused unless exactly one line has that key."""
    old = [line for line in lines(snapshot) if line.startswith(f'[{key}] ')]
    if len(old) != 1:
        raise ValueError(f'{key} is in the journal {len(old)} times')
    parts = old[0].split(' ', 2)
    if len(parts) != 3 or not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', parts[1]):
        raise ValueError(f'{key} has no date or no text, so it cannot be quoted whole. Restore it by hand')
    return parts[2]


def correct(snapshot, key, day, prior, note):
    """A new entry that corrects an earlier one. The earlier line stays."""
    entry(snapshot, prior)
    return propose(snapshot, key, day, f'Corrects {prior}: {note}')


def restore(snapshot, key, day, prior):
    """A new entry that brings back an earlier decision, word for word."""
    text = f'Restores {prior}: {entry(snapshot, prior)}'
    return propose(snapshot, key, day, text, len(text))   # an entry already in the journal is never too long to bring back


def publish(read, append, proposal, approved, actor, writer):
    """Approval binds the full proposal. Caller authenticates writer and review."""
    if not writer or actor != writer or approved != proposal:
        raise PermissionError('Reviewed writer required')
    revision, line = proposal
    current = read(JOURNAL)
    same = line.strip()
    prefix = same.split(' ', 1)[0] + ' '
    before = [s for s in lines(current) if s]
    old = [s for s in before if s.startswith(prefix)]
    if old:
        return 'duplicate' if old == [same] else 'conflict'
    if not revision or current['revisionId'] != revision:
        return 'stale'
    lost = None
    try:
        append(JOURNAL, '\n'+line+'\n', revision)
    except Exception as error:  # The answer may be lost although the text arrived, so look before deciding.
        lost = error
    after = [s for s in lines(read(JOURNAL)) if s]
    if lost and same not in after:
        raise lost
    if after.count(same) != 1 or after[:len(before)] != before:
        raise RuntimeError('Verify journal before retry')
    return 'recorded'
