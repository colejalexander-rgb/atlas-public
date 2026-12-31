"""Provider-neutral Atlas session start and close. No network or writes."""
from datetime import datetime
import argparse
import json
import re
import subprocess
import sys

import git_memory as memory


def fields(body):
    return {k: v.strip() for k, _, v in
            (line.partition(':') for line in body.strip().splitlines())}


def resume(sha, files, topic=''):
    revision, accepted, checkpoint, notes = memory.inspect(files)
    if len({key.casefold() for key in notes}) != len(notes):
        raise ValueError("Handoff IDs collide on a case-insensitive filesystem.")
    report = dict(commit=sha, revision=revision, checkpoint=checkpoint,
                  checkpoint_differs=checkpoint != sha, brief=files[memory.BRIEF],
                  pending=[], historical_or_stale=[], proposals_for_review=[])
    for key, base in sorted(notes.items()):
        note = fields(files[memory.FOLDER + key + '.md'])
        if key == accepted:
            report['accepted'] = note
        elif base > revision:
            raise ValueError('Future handoff base. Check the branch and brief together.')
        elif base < revision:
            report['historical_or_stale'].append(key)
        else:
            report['pending'].append(key)
            if topic.strip() and topic.strip().casefold() in ' '.join(note.values()).casefold():
                report['proposals_for_review'].append(note)
    return report


def taken(files, key):
    """The note that already has this ID, open or archived, in any capitals."""
    names = {p.casefold(): p for p in files if p != memory.BRIEF}
    return next((names[n] for n in ((f + key + '.md').casefold() for f in (memory.FOLDER, memory.ARCHIVE)) if n in names), None)


def check(sha, files, expected, body):
    """Check a proposed technical note from stdin without printing its contents."""
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'atlas'))
    import screen
    if screen.secret(body):
        raise ValueError('Review the draft privately. Possible credential.')
    revision, _, _, _ = memory.inspect(files)
    key = fields(body).get('ID', '')
    path = memory.FOLDER + key + '.md'
    candidate = {**files, path: body}
    _, _, _, notes = memory.inspect(candidate)
    if prior := taken(files, key):
        same = prior.endswith('/' + key + '.md') and fields(files[prior]) == fields(body)
        return 'duplicate' if same else 'conflict'
    if expected != sha or notes[key] != revision:
        return 'stale'
    if not re.search(r'-[0-9]{8}$', key):
        raise ValueError('Use an ID ending in -YYYYMMDD.')
    try:
        datetime.strptime(key[-8:], '%Y%m%d')
    except ValueError:
        raise ValueError('Invalid handoff date.') from None
    return 'review'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', default='origin/main')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--topic', default='', help='Literal search in pending handoffs')
    group.add_argument('--check', metavar='START_SHA', help='Read a technical draft from stdin')
    args = parser.parse_args()
    try:
        sha = memory.pin(args.ref)
        files = memory.read(sha)
        report = resume(sha, files, args.topic)
        if args.check is not None:
            state = check(sha, files, args.check, sys.stdin.read(8193))
            print(state)
            return 0 if state == 'review' else 1
        print(json.dumps(report, indent=2))
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(str(error) if isinstance(error, ValueError) and not isinstance(error, UnicodeError)
              else 'Cannot read the pinned revision.', file=sys.stderr)
        print('Stop writes. Open process/BRIEF.md and its handoff at the same GitHub commit.',
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
