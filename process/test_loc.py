import unittest
import loc


class Credits(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(loc.credit('Co-Authored-By: Claude Opus 5.6 <x>'), 'Claude Opus 5.6')
        self.assertEqual(loc.credit('AI-Provider: OpenAI'), 'OpenAI')
        self.assertEqual(loc.credit('AI-Model: a\nAI-Model: b'), 'Unknown')
        self.assertEqual(loc.credit('no credit'), 'Unknown')

    def test_replacement_and_deletion(self):
        data = loc.report([
            ('#1','A','a',[('a.py','@@ -0,0 +1,2 @@\n+x\n+y')]),
            ('#5','B','b',[('a.py','@@ -1,2 +1,2 @@\n-x\n+z\n y')]),
            ('#6','C','c',[('a.py','@@ -2 +1,0 @@\n-y')])])
        self.assertEqual(data['trend'], [2,2,1])
        self.assertEqual(data['rows'], [['B',1,1,1],['C',0,1,0],['Initial imports',2,0,0]])

    def test_a_moved_file_keeps_its_credits(self):
        data = loc.report([
            ('#1','A','a',[('old/a.py','@@ -0,0 +1,2 @@\n+x\n+y'),('old/b.py','@@ -0,0 +1 @@\n+p')]),
            ('#5','B','b',[('old/b.py','rename from old/a.py'),('old/b.py','@@ -1 +1 @@\n-x\n+z'),('old/a.py','rename from old/b.py')])])
        self.assertEqual((data['trend'],data['rows']), ([3,3],[['Initial imports',3,0,2],['B',1,1,1]]))

    def test_full_git_walk(self):
        import subprocess
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            def run(*args):
                return subprocess.check_output(['git', '-c', 'user.name=Test',
                    '-c', 'user.email=test@example.org', *args], cwd=tmp).decode()
            run('init', '-q', '-b', 'main')
            path = Path(tmp, 'sample.py')
            path.write_text('one\ntwo\n')
            run('add', '.')
            run('commit', '-qm', 'seed')
            run('switch', '-qc', 'topic')
            path.write_text('two\nthree\n')
            run('commit', '-qam', 'edit\n\nAI-Provider: OpenAI')
            run('switch', '-q', 'main')
            run('merge', '-q', '--no-ff', 'topic', '-m', 'Merge pull request #3 from topic')
            run('mv', 'sample.py', 'moved here.py')
            run('commit', '-qm', 'move\n\nAI-Provider: Other')
            with patch.object(loc, 'git', run):
                self.assertEqual(loc.report(loc.history('HEAD'))['rows'],
                                 [['OpenAI',1,1,1],['Unknown',2,0,1]])
