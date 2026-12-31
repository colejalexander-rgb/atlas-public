"""Read the handoff notes from Git objects only. Never fetch, stage, execute notes or publish."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = 'process/handoffs/'            # work with a next step still open
ARCHIVE = 'docs/history/handoffs/'      # notes whose next step is done, unchanged
ID = r'[A-Za-z0-9_-]{1,64}'
FIELDS, MAY = {'Project', 'ID', 'Evidence', 'Next'}, {'Choice', 'Base'}   # Base counted the revisions of a brief that has ended


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8')


def pin(ref):
    return git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').strip()


def read(sha):
    paths = git('ls-tree', '-r', '--name-only', sha, '--', FOLDER, ARCHIVE).splitlines()
    return {p: git('show', sha + ':' + p) for p in paths}


def fields(text):
    found = {}
    for line in text.strip().splitlines():
        name, sep, value = line.partition(':')
        if not sep or not value.strip() or name in found:
            raise ValueError('Invalid handoff fields')
        found[name] = value.strip()
    if len(text) > 8192 or not FIELDS <= set(found) or set(found) - FIELDS - MAY:
        raise ValueError('Invalid handoff schema')
    return found


def inspect(files):
    """The IDs of the open notes. Every note, also an archived one, must be well formed and there once."""
    for path, text in files.items():
        note = fields(text)
        key = note['ID']
        if (not re.fullmatch(ID, key) or path not in (FOLDER + key + '.md', ARCHIVE + key + '.md')
                or note['Project'] not in ('ATLAS', 'RELAY')):
            raise ValueError('Invalid note identity')
    ids = [p.rpartition('/')[2].casefold() for p in files]
    if len(ids) != len(set(ids)):
        raise ValueError('A note is open or archived, never both, and an ID is used once')
    return sorted(p[len(FOLDER):-3] for p in files if p.startswith(FOLDER))


def compare(before, after):
    """The new open notes. Refuses a note that was changed, lost or taken back out of the archive."""
    opened = inspect(after)
    for path, body in before.items():
        # A finished note may move to the archive, with the same bytes.
        moved = ARCHIVE + path.removeprefix(FOLDER)
        if [after[p] for p in {path, moved} if p in after] != [body]:
            raise ValueError('Preserve the original handoff')
    return [key for key in opened if FOLDER + key + '.md' not in before]


def main(ref, base=None):
    sha = pin(ref)
    files = read(sha)
    opened = inspect(files)
    if base:
        prior = pin(base)
        git('merge-base', '--is-ancestor', prior, sha)
        compare(read(prior), files)
    print('Atlas', sha)
    print('\n'.join(opened) or 'No open notes')


if __name__ == '__main__':
    main(*sys.argv[1:])
