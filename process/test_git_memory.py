import unittest
from pathlib import Path
from git_memory import ARCHIVE, BRIEF, FOLDER, inspect, compare


def snapshot(n=8, key='git-memory-20261229'):
    return {BRIEF: f'Revision {n}\nHandoff {key}\nCheckpoint ' + 'a'*40,
            FOLDER+key+'.md': f'Project: ATLAS\nBase: {n-1}\nID: {key}\nEvidence: checked\nNext: review'}


class GitMemory(unittest.TestCase):
    def test_body_is_not_metadata(self):
        s = snapshot()
        s[BRIEF] += 'a'*24 + '\n\nRevision 7 was the last baseline.'
        self.assertEqual(inspect(s)[0], 8)

    def test_a_note_from_before_the_rename_still_counts(self):
        old = {k: v.replace('Project: ATLAS', 'Project: RELAY') for k, v in snapshot().items()}
        self.assertEqual(compare(old, {**old, **snapshot(9,'next')}), [])

    def test_the_repositorys_own_notes_can_be_read(self):
        root = Path(__file__).resolve().parents[1]
        files = {p: (root/p).read_text('utf-8') for p in [BRIEF, *(FOLDER+n.name for n in (root/FOLDER).glob('*.md'))]}
        self.assertGreater(len(files), 1)
        inspect(files)

    def test_one_choice_line_and_no_other_extra(self):
        path = FOLDER+'git-memory-20261229.md'
        with_line = lambda extra: {**snapshot(), path: snapshot()[path]+extra}
        self.assertEqual(inspect(with_line('\nChoice: kept it simple'))[0], 8)
        for extra in ('\nNote: other', '\nChoice:', '\nChoice: a\nChoice: b'):
            with self.assertRaises(ValueError):
                inspect(with_line(extra))

    def test_import_and_replay(self):
        self.assertEqual(compare({}, snapshot()), [])
        self.assertEqual(compare(snapshot(), snapshot()), [])

    def test_conflicting_and_deleted_history(self):
        for edit in ({FOLDER+'git-memory-20261229.md': 'changed'}, {}):
            with self.assertRaises(ValueError):
                compare(snapshot(), {**snapshot(9,'next'), **edit})

    def test_a_finished_note_moves_to_the_archive_unchanged(self):
        name, done = 'done-20261230.md', snapshot(9, 'done-20261230')[FOLDER+'done-20261230.md']
        before = {**snapshot(), FOLDER+name: done}
        after = {**snapshot(), ARCHIVE+name: done}
        self.assertEqual(compare(before, before), ['done-20261230'])
        self.assertEqual(compare(before, after), [])
        self.assertEqual(compare(after, after), [])
        for wrong in ({**snapshot(), ARCHIVE+name: done+' changed'}, {**after, FOLDER+name: done}, snapshot(), {**snapshot(), ARCHIVE+'Done-20261230.md': done}):
            with self.assertRaises(ValueError):
                compare(before, wrong)
        for wrong in (before, snapshot(), {**after, ARCHIVE+name: 'changed'}, {**after, FOLDER+name: done}, {**after, FOLDER+name: done+' again'}):
            with self.assertRaises(ValueError):
                compare(after, wrong)

    def test_a_new_file_in_the_archive_must_be_a_note(self):
        with self.assertRaises(ValueError):
            inspect({**snapshot(), ARCHIVE+'free-text-20261230.md': 'anything'})

    def test_parallel_proposals(self):
        old = snapshot()
        both = {**snapshot(9,'a'), **snapshot(9,'b'), **old}
        self.assertEqual(compare(old, both), ['a','b'])
        first = {**both, **snapshot(9,'a')}
        self.assertEqual(compare(both, first), [])
        with self.assertRaises(ValueError):
            compare(first, {**both, **snapshot(9,'b')})

    def test_restore_requires_new_note(self):
        first = {**snapshot(), **snapshot(9,'fix')}
        self.assertEqual(compare(first,{**first, **snapshot(10,'restore')}), [])
        with self.assertRaises(ValueError):
            compare(first,{**first, **snapshot()})

    def test_missing_ambiguous_or_mismatched(self):
        s = snapshot()
        for bad in ({}, {BRIEF:s[BRIEF]}, {**s,BRIEF:s[BRIEF]+'\nRevision 8'},
                    {**s,FOLDER+'wrong.md':list(s.values())[1]}):
            with self.assertRaises(ValueError):
                inspect(bad)
