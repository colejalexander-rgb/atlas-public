from pathlib import Path
import io
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import git_memory as mem
from session import check, resume, main
from test_git_memory import snapshot


SHA = 'c' * 40
KEY = 'trial-20261230'
PATH = mem.FOLDER + KEY + '.md'
DRAFT = snapshot(9, KEY)[PATH]


class Session(unittest.TestCase):
    def test_acceptance_and_topic(self):
        files = {**snapshot(), PATH: DRAFT}
        report = resume(SHA, files, 'TRIAL')
        self.assertEqual(report['accepted']['ID'], 'git-memory-20261229')
        self.assertEqual(report['pending'], [KEY])
        self.assertEqual(report['proposals_for_review'][0]['ID'], KEY)
        self.assertEqual(resume(SHA, files)['proposals_for_review'], [])
        self.assertTrue(report['checkpoint_differs'])
        with self.assertRaises(ValueError):
            resume(SHA, {**files, PATH: DRAFT.replace('Base: 8', 'Base: 9')})

    def test_review_replay_and_race(self):
        files = snapshot()
        self.assertEqual(check(SHA, files, SHA, DRAFT), 'review')
        self.assertEqual(check(SHA, files, 'd'*40, DRAFT), 'stale')
        both = {**files, PATH: DRAFT}
        self.assertEqual(check(SHA, both, SHA, DRAFT+'\n'), 'duplicate')
        self.assertEqual(check(SHA, both, SHA, DRAFT+' again'), 'conflict')
        changed = {**both, **snapshot(9, 'other')}
        self.assertIn(KEY, resume(SHA, changed)['historical_or_stale'])
        self.assertEqual(check(SHA, changed, SHA, DRAFT.replace('trial','new')), 'stale')

    def test_an_archived_id_is_not_used_again(self):
        files = {**snapshot(), mem.ARCHIVE + KEY + '.md': DRAFT}
        self.assertEqual(resume(SHA, files)['pending'], [])
        self.assertEqual(check(SHA, files, SHA, DRAFT), 'duplicate')
        self.assertEqual(check(SHA, files, SHA, DRAFT + ' again'), 'conflict')
        self.assertEqual(check(SHA, files, SHA, DRAFT.replace(KEY, KEY.upper())), 'conflict')

    def test_windows_and_cli_replay(self):
        files = {**snapshot(), PATH: DRAFT}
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
                check(SHA, snapshot(), SHA, body)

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
            start = save(snapshot())
            newer = save({PATH: DRAFT})
            self.assertEqual(resume(start, mem.read(start))['pending'], [])
            self.assertEqual(resume(newer, mem.read(newer))['pending'], [KEY])
            self.assertEqual(mem.compare(mem.read(start), mem.read(newer)), [KEY])
