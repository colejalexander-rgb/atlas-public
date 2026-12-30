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
            ('#1','A','a',[('a.py','@@ -0,0 +1,2 @@\n+x\n+y')],10),
            ('#5','B','b',[('a.py','@@ -1,2 +1,2 @@\n-x\n+z\n y')],20),
            ('#6','C','c',[('a.py','@@ -2 +1,0 @@\n-y')],30)])
        self.assertEqual((data['revision'],data['at'],data['trend']), ('c',30,[[10,2],[20,2],[30,1]]))
        self.assertEqual(data['rows'], [['B',1,1,1],['C',0,1,0],['Initial imports',2,0,0]])

    def test_a_moved_file_keeps_its_credits(self):
        data = loc.report([
            ('#1','A','a',[('old/a.py','@@ -0,0 +1,2 @@\n+x\n+y'),('old/b.py','@@ -0,0 +1 @@\n+p')],10),
            ('#5','B','b',[('old/b.py','rename from old/a.py'),('old/b.py','@@ -1 +1 @@\n-x\n+z'),('old/a.py','rename from old/b.py')],20)])
        self.assertEqual(([n for _,n in data['trend']],data['rows']), ([3,3],[['Initial imports',3,0,2],['B',1,1,1]]))

    def test_model_names_share_a_row(self):
        self.assertEqual(loc.credit('AI-Model: claude-opus-5-6'), 'Claude Opus 5.6')

    def test_the_earlier_history_is_joined_on(self):
        seed = dict(commit='s', added={'A':2}, removed={'A':0}, trend=[[5,0],[10,2]], files={'a.py':[['A',2]]})
        data = loc.report([('#1','B','b',[('a.py','@@ -1 +1 @@\n-x\n+z')],20)], seed)
        self.assertEqual((data['joined'],data['trend'],data['rows']), (10,[[5,0],[10,2],[20,2]],[['A',2,0,1],['B',1,1,1]]))
        self.assertEqual(loc.report([], seed)['revision'], 's')

    def test_the_kept_history_adds_up(self):
        import json
        seed = json.loads(loc.SEED.read_text(encoding='utf8'))
        kept = sum(n for runs in seed['files'].values() for _, n in runs)
        self.assertEqual(kept, seed['trend'][-1][1])
        self.assertEqual(kept, sum(seed['added'].values()) - sum(seed['removed'].values()))

    def test_long_histories_stay_small(self):
        trend = [[n, n] for n in range(5000)]
        short = loc.thin(trend)
        self.assertLessEqual(len(short), loc.POINTS)
        self.assertEqual((short[0], short[-1]), ([0,0], [4999,4999]))
        self.assertEqual(short, sorted(short))

    def test_day_totals_survive_thinning(self):
        # Far more merges than points, two hours apart, each adding a line. Every day keeps its own closing total.
        rows = [(f'#{n+3}','A',str(n),[('a.py',f'@@ -{n},0 +{n+1} @@\n+x')],n*7200) for n in range(600)]
        data = loc.report(rows)
        self.assertLessEqual(len(data['trend']), loc.POINTS)
        self.assertEqual([n for _, n in data['days']], [12*day for day in range(1, 51)])
        self.assertEqual(data['days'][:2], [('1970-01-01', 12), ('1970-01-02', 24)])

    def test_full_git_walk(self):
        import json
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
                # A copy that holds the import commit is counted from the kept history, any other from its start.
                seed = dict(commit=run('rev-list','--max-parents=0','HEAD').strip(), added={'A':2}, removed={}, trend=[[1,2]], files={'sample.py':[['A',2]]})
                kept = Path(tmp, 'seed.json')
                for commit, rows in ((seed['commit'], [['A',2,0,1],['OpenAI',1,1,1]]), ('0'*40, [['OpenAI',1,1,1],['Unknown',2,0,1]])):
                    kept.write_text(json.dumps(dict(seed, commit=commit)))
                    with patch.object(loc, 'SEED', kept):
                        self.assertEqual(loc.count()['rows'], rows)
