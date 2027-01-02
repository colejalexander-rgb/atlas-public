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

    def test_a_file_is_placed_by_its_path(self):
        places = {'Tests':('atlas/test_bank.py','atlas/smoke_fuel.py','atlas/api_case.py','apps/finance/test_plan.js','apps/gigcheck/browser-test.js','home/monitoring/test.mjs'),
            'Documentation':('SPEC.md','docs/ai/atlas.md','docs/human/1-What-Is-Atlas.md','docs/ai/specs/DEV-02.md'),
            'Atlas core':('atlas/app.py','atlas/gate.py','atlas/page/script/110-agent-job.js','atlas/page/style/100-charts.css'),
            'Job Search':('atlas/job_fetch.py','apps/jobs/local.py','atlas/page/script/203-jobapply.js','atlas/adapters/jobsearch/gate.py'),
            'Finance':('atlas/bank.py','apps/finance/plan.js','atlas/page/script/216-loans.js','atlas/page/style/070-finance.css'),
            'Food':('atlas/food.py','atlas/food_book.py','atlas/page/script/235-food.js','atlas/page/style/095-food.css'),
            'Income experiments':('atlas/income.py','apps/experiments/lab.py','atlas/page/script/195-income.js'),
            'Burble':('atlas/burble_weather.py','apps/burble/weather.js'),'GigCheck':('atlas/gig.py','atlas/page/script/240-forecast.js'),
            'Tools and setup':('install/updater.py','tools/loc.py','verify.py','.github/x.sh'),
            'Not sorted yet':('newapp/main.py','loose.py')}
        for name, paths in places.items():
            for path in paths:
                self.assertEqual(loc.area(path), name, path)

    def test_every_file_of_the_repository_has_a_place(self):
        import subprocess
        root = loc.Path(__file__).resolve().parents[1]
        if not (root/'.git').exists():
            self.skipTest('needs a checkout')
        paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
        counted = [p for p in paths if p.endswith(loc.KINDS) and not p.startswith('docs/human/') or p.endswith('.md')]
        self.assertEqual([p for p in counted if loc.area(p) == loc.UNSORTED], [],
                         'Add the folder of each to AREAS in tools/loc.py, under the area it belongs to')

    def test_each_point_has_its_areas(self):
        seed = dict(commit='s', added={'A':2}, removed={'A':0}, trend=[[5,0],[10,2]], files={'atlas/a.py':[['A',2]]},
                    areas=['Atlas core','Documentation'], split=[[0,0],[2,7]])
        data = loc.report([('#1','B','b',[('apps/finance/plan.js','@@ -0,0 +1 @@\n+x'),('atlas/test_a.py','@@ -0,0 +1,3 @@\n+x\n+y\n+z')],20,5),
                           ('#2','B','c',[('apps/finance/plan.js','rename from atlas/a.py')],30,-2)], seed)
        self.assertEqual(data['areas'], ['Tests','Documentation','Finance','Atlas core'])
        self.assertEqual(data['split'], [[0,0,0,0],[0,7,0,2],[3,12,1,2],[3,10,2,0]])
        # Everything but the documentation adds up to the total above the chart.
        self.assertEqual([sum(x)-x[1] for x in data['split']], [n for _, n in data['trend']])

    def test_the_kept_areas_add_up(self):
        import json
        seed = json.loads(loc.SEED.read_text(encoding='utf8'))
        self.assertEqual(len(seed['split']), len(seed['trend']))
        self.assertLessEqual(set(seed['areas']), set(loc.NAMES))
        docs = seed['areas'].index('Documentation')
        self.assertEqual([sum(x)-x[docs] for x in seed['split']], [n for _, n in seed['trend']])

    def test_work_counts_what_stays_and_what_is_replaced_soon(self):
        day, monday = 86400, 1_798_416_000      # Monday 28 December 2026, UTC
        add = lambda path, *lines: (path, f'@@ -0,0 +1,{len(lines)} @@\n'+'\n'.join('+'+x for x in lines))
        data = loc.report([
            ('#3','A','a',[add('a.py','1','2','3','4'), add('test_a.py','t')], monday, 0, '', ['A','B'], {'a.py':{1:'A',2:'A',3:'B',4:'B'}}),
            # Six days later one of A's lines is edited, and eight days later one of B's.
            ('#4','C','b',[('a.py','@@ -1 +1 @@\n-1\n+x')], monday+6*day),
            ('#5','C','c',[('a.py','@@ -3 +3 @@\n-3\n+y')], monday+8*day),
            ('f'*40,'A','d',[add('b.py','z')], monday+9*day)])
        first, second = data['work']['week']
        # Each model's pull requests, app lines added, still there, test lines there and app lines replaced soon.
        self.assertEqual(first, ['2026-12-28', 2, [['A',1,2,1,1,1], ['B',1,2,1,0,0], ['C',1,1,1,0,0]]])
        self.assertEqual(second, ['2027-01-04', 1, [['A',0,1,1,0,0], ['C',1,1,1,0,0]]])
        self.assertEqual([m[:2] for m in data['work']['month']], [['2026-12-01',1], ['2027-01-01',2]])

    def test_each_line_is_credited_to_the_commit_that_wrote_it(self):
        import subprocess
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            def run(*args):
                return subprocess.check_output(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org', *args], cwd=tmp).decode()
            def commit(name, text, model):
                loc.Path(tmp, name).write_text(text)
                run('add', '.')
                run('commit', '-qm', 'change\n\nAI-Model: '+model)
            run('init', '-q', '-b', 'main')
            commit('seed.py', 'seed\n', 'Seed')
            run('switch', '-qc', 'topic')
            commit('both.py', 'one\ntwo\n', 'First')
            commit('own.py', 'own\n', 'First')
            # A name Git would otherwise write in quotes, worked on by two models.
            commit('é.py', 'a\n', 'First')
            commit('é.py', 'a\nb\n', 'Second')
            commit('both.py', 'one\ntwo\nthree\n', 'Second')
            run('switch', '-q', 'main')
            commit('main.py', 'main\n', 'Third')
            run('switch', '-q', 'topic')
            run('merge', '-q', '--no-ff', 'main', '-m', 'Take in main\n\nAI-Model: Fourth')
            run('switch', '-q', 'main')
            run('merge', '-q', '--no-ff', 'topic', '-m', 'Merge pull request #3 from topic')
            with patch.object(loc, 'GIT', ['git', '-C', tmp]), patch.object(loc, 'SEED', loc.Path(tmp, 'none')):
                data = loc.count()
            self.assertEqual({r[0]: r[3] for r in data['rows']}, {'First': 4, 'Second': 2, 'Seed': 1, 'Third': 1})
            # The merge of main is no work of its own, and what main brought is not this pull request's.
            self.assertEqual({m[0]: m[1] for m in data['work']['week'][0][2] if m[1]}, {'First': 1, 'Second': 1})
            self.assertEqual(data['work']['week'][0][1], 1)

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
        # A stretch keeps how many merges it holds, so none is lost from sight.
        self.assertEqual(sum(m[2] for m in data['merges']), len(rows))
        self.assertEqual([n for _, n in data['days']], [12*day for day in range(1, 51)])
        self.assertEqual(data['days'][:2], [('1970-01-01', 12), ('1970-01-02', 24)])
        # The areas are thinned with the trend, so each point keeps its own.
        self.assertEqual([sum(x) for x in data['split']], [n for _, n in data['trend']])
        old = loc.report([], dict(commit='s', added={}, removed={}, trend=[[1,1]], files={'a.py':[['A',1]]}))
        self.assertEqual([k for k in ('areas','split') if k in old], [], 'A kept history without areas shows the chart alone')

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
            # Documentation is added up merge by merge. The joined guide repeats its chapters, so it is left out.
            Path(tmp, 'Human Read-Me').mkdir()
            Path(tmp, 'notes.md').write_text('a\nb\nc\n')
            Path(tmp, 'Human Read-Me', 'Complete-Guide.md').write_text('a\n')
            run('add', '.')
            run('commit', '-qm', 'notes')
            Path(tmp, 'notes.md').write_text('a\n')
            run('commit', '-qam', 'shorter')
            with patch.object(loc, 'git', run), patch.object(loc, 'SEED', Path(tmp, 'none')):
                data = loc.count()
                self.assertEqual([row[5] for row in loc.history('HEAD')], [0, 0, 0, 3, -2])
                # Each merge carries the title of its pull request, and any other commit its own.
                self.assertEqual([row[6] for row in loc.history('HEAD')], ['seed', 'Merge pull request #3 from topic', 'move', 'notes', 'shorter'])
                self.assertEqual([m[:1] for m in data['merges']], [[0], [3], [0], [0], [0]])
                self.assertEqual([sum(x) for x in data['held']], [n for _, n in data['trend']])
                self.assertEqual((data['areas'][-2:], data['split'][-1][-2:], data['trend'][-1][1]), (['Documentation', 'Not sorted yet'], [1, 2], 2))
