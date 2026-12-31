from pathlib import Path
import io
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import git_memory as mem
from session import check, resume, main
from test_git_memory import note


SHA = 'c' * 40
KEY = 'trial-20261230'
PATH = mem.FOLDER + KEY + '.md'
DRAFT = note(KEY)[PATH]


class Session(unittest.TestCase):
    def test_open_notes_and_topic(self):
        files = {**note(), PATH: DRAFT}
        report = resume(SHA, files, 'TRIAL')
        self.assertEqual(report['open'], ['git-memory-20261229', KEY])
        self.assertEqual([n['ID'] for n in report['matching']], [KEY])
        self.assertEqual(resume(SHA, files)['matching'], [])

    def test_review_replay_and_race(self):
        files = note()
        self.assertEqual(check(SHA, files, SHA, DRAFT), 'review')
        self.assertEqual(check(SHA, files, 'd'*40, DRAFT), 'stale')
        both = {**files, PATH: DRAFT}
        self.assertEqual(check(SHA, both, SHA, DRAFT+'\n'), 'duplicate')
        self.assertEqual(check(SHA, both, SHA, DRAFT+' again'), 'conflict')

    def test_an_archived_id_is_not_used_again(self):
        files = {**note(), mem.ARCHIVE + KEY + '.md': DRAFT}
        self.assertEqual(resume(SHA, files)['open'], ['git-memory-20261229'])
        self.assertEqual(check(SHA, files, SHA, DRAFT), 'duplicate')
        self.assertEqual(check(SHA, files, SHA, DRAFT + ' again'), 'conflict')
        self.assertEqual(check(SHA, files, SHA, DRAFT.replace(KEY, KEY.upper())), 'conflict')

    def test_windows_and_cli_replay(self):
        files = {**note(), PATH: DRAFT}
        other = DRAFT.replace(KEY, KEY.upper())
        self.assertEqual(check(SHA, files, SHA, other), 'conflict')
        with self.assertRaises(ValueError):
            resume(SHA, {**files, PATH.replace(KEY, KEY.upper()): other})
        with (patch.object(mem, 'pin', return_value=SHA), patch.object(mem, 'read', return_value=files),
              patch('sys.argv', ['session.py', '--check', SHA]), patch('sys.stdin', io.StringIO(DRAFT)),
              patch('sys.stdout', new_callable=io.StringIO) as output):
            self.assertNotEqual(main(), 0)
            self.assertEqual(output.getvalue().strip(), 'duplicate')

    def test_reject_invalid_or_sensitive(self):
        for body in ('', DRAFT+'\nID: other', DRAFT+'a'*8193,
                     DRAFT.replace(KEY, 'trial-20261345'), DRAFT.replace(KEY, 'undated'), DRAFT+' ghp_'+'a'*30):
            with self.assertRaises(ValueError):
                check(SHA, note(), SHA, body)

    def test_two_fresh_reads_at_different_commits(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mem, 'ROOT', Path(tmp)):
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=tmp).strip()
            git('init', '-q')
            def save(files):
                for name, body in files.items():
                    path = Path(tmp, name)
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_text(body, encoding='utf8')
                git('add', 'process')
                git('-c','user.name=Test','-c','user.email=test@example.invalid',
                    '-c','commit.gpgSign=false','commit','-qm','trial')
                return mem.pin('HEAD')
            start = save(note())
            newer = save({PATH: DRAFT})
            self.assertNotIn(KEY, resume(start, mem.read(start))['open'])
            self.assertIn(KEY, resume(newer, mem.read(newer))['open'])
            self.assertEqual(mem.compare(mem.read(start), mem.read(newer)), [KEY])
