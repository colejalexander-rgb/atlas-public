"""Read Git objects only. Never fetch, stage, execute notes or publish."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = 'process/BRIEF.md'
FOLDER = 'process/handoffs/'            # work with a next step still open
ARCHIVE = 'docs/history/handoffs/'      # notes whose next step is done, unchanged
ID = r'[A-Za-z0-9_-]{1,64}'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8')


def pin(ref):
    return git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').strip()


def read(sha):
    paths = git('ls-tree', '-r', '--name-only', sha, '--', BRIEF, FOLDER, ARCHIVE).splitlines()
    return {p: git('show', sha + ':' + p) for p in paths}


def inspect(files):
    brief = files.get(BRIEF, '')
    def field(key, pattern):
        values = [line for line in brief.partition('\n\n')[0].splitlines() if line.startswith(key + ' ')]
        if len(values) != 1 or not re.fullmatch(key + ' ' + pattern, values[0]):
            raise ValueError('Missing or ambiguous ' + key)
        return values[0].split()[1]

    revision = int(field('Revision', r'[1-9][0-9]{0,8}'))
    accepted = field('Handoff', ID)
    checkpoint = field('Checkpoint', '[0-9a-f]{40}(?:[0-9a-f]{24})?')
    notes = {}
    for path, text in files.items():
        if path == BRIEF:
            continue
        fields = {}
        for line in text.strip().splitlines():
            name, sep, value = line.partition(':')
            if not sep or not value.strip() or name in fields:
                raise ValueError('Invalid handoff fields')
            fields[name] = value.strip()
        if len(text) > 8192 or set(fields) - {'Choice'} != {'Project','Base','ID','Evidence','Next'}:
            raise ValueError('Invalid handoff schema')
        key = fields['ID']
        if (not re.fullmatch(ID, key) or path not in (FOLDER + key + '.md', ARCHIVE + key + '.md')
                or fields['Project'] not in ('ATLAS', 'RELAY') or not re.fullmatch('[1-9][0-9]{0,8}', fields['Base'])):
            raise ValueError('Invalid note identity or base')
        if path.startswith(FOLDER):
            notes[key] = int(fields['Base'])
    if accepted not in notes or notes[accepted] != revision - 1:
        raise ValueError('Missing or stale accepted handoff')
    return revision, accepted, checkpoint, notes


def compare(before, after):
    revision, accepted, _, notes = inspect(after)
    for path, body in before.items():
        # A finished note may move to the archive, with the same bytes.
        moved = ARCHIVE + path.removeprefix(FOLDER)
        if path != BRIEF and [after[p] for p in {path, moved} if p in after] != [body]:
            raise ValueError('Preserve the original handoff')
    ids = [p.rpartition('/')[2].casefold() for p in after if p != BRIEF]
    if len(ids) != len(set(ids)):
        raise ValueError('A note is open or archived, never both, and an ID is used once')
    if BRIEF in before:
        old = inspect(before)[0]
        if before[BRIEF] != after[BRIEF] and revision != old + 1:
            raise ValueError('Brief must advance one revision')
    elif revision != 8 or accepted != 'git-memory-20261229':
        raise ValueError('Unexpected migration baseline')
    return sorted(k for k, base in notes.items() if k != accepted and base == revision)


def main(ref, base=None):
    sha = pin(ref)
    files = read(sha)
    revision, key, checkpoint, notes = inspect(files)
    if base:
        prior = pin(base)
        git('merge-base', '--is-ancestor', prior, sha)
        compare(read(prior), files)
    print('Atlas', sha, 'revision', revision, 'accepted', key)
    if checkpoint != sha:
        print('Historical checkpoint differs. Verify current changes and open PRs.')
    for name, number in sorted(notes.items()):
        if name != key:
            print(name, 'pending' if number == revision else 'historical or stale')
    print(files[BRIEF], files[FOLDER + key + '.md'], sep='\n')


if __name__ == '__main__':
    main(*sys.argv[1:])
