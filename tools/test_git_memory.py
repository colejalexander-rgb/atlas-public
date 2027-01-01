import unittest
from pathlib import Path
from git_memory import ARCHIVE, FOLDER, inspect, compare


def note(key='git-memory-20261229', folder=FOLDER, more=''):
    return {folder+key+'.md': f'Project: ATLAS\nID: {key}\nEvidence: checked\nNext: review'+more}


class GitMemory(unittest.TestCase):
    def test_old_notes_still_count(self):
        path = FOLDER+'git-memory-20261229.md'
        self.assertEqual(inspect({path: note()[path].replace('Project: ATLAS', 'Project: RELAY\nBase: 7')}), ['git-memory-20261229'])

    def test_the_repositorys_own_notes_can_be_read(self):
        root = Path(__file__).resolve().parents[1]
        inspect({FOLDER+n.name: n.read_text('utf-8') for n in (root/FOLDER).glob('*.md')})

    def test_one_choice_line_and_no_other_extra(self):
        inspect(note(more='\nChoice: kept it simple'))
        for extra in ('\nNote: other', '\nChoice:', '\nChoice: a\nChoice: b'):
            with self.assertRaises(ValueError):
                inspect(note(more=extra))

    def test_new_and_unchanged_notes(self):
        self.assertEqual(compare({}, note()), ['git-memory-20261229'])
        self.assertEqual(compare(note(), note()), [])
        self.assertEqual(compare(note(), {**note(), **note('a'), **note('b')}), ['a','b'])

    def test_a_changed_or_lost_note_is_refused(self):
        for after in ({FOLDER+'git-memory-20261229.md': 'changed'}, note(more='\nChoice: other'), {}, note('next')):
            with self.assertRaises(ValueError):
                compare(note(), after)

    def test_a_finished_note_moves_to_the_archive_unchanged(self):
        key = 'done-20261230'
        before, after = note(key), note(key, ARCHIVE)
        self.assertEqual(compare(before, after), [])
        self.assertEqual(compare(after, after), [])
        both = {**before, **after}
        other_case = {ARCHIVE+'Done-20261230.md': before[FOLDER+key+'.md']}
        for wrong in (note(key, ARCHIVE, ' changed'), both, {}, other_case):
            with self.assertRaises(ValueError):
                compare(before, wrong)
        for wrong in (before, both, {}, note(key, ARCHIVE, ' changed'), {**after, **note(key, more=' again')}):
            with self.assertRaises(ValueError):
                compare(after, wrong)

    def test_a_file_in_either_folder_must_be_a_note_of_its_name(self):
        for wrong in ({ARCHIVE+'free-text-20261230.md': 'anything'}, {FOLDER+'wrong.md': note()[FOLDER+'git-memory-20261229.md']},
                      {**note('a'), **note('A')}):
            with self.assertRaises(ValueError):
                inspect(wrong)
