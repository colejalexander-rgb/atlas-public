"""The checks are found by name, and the joined guide merges page by page (REF-4)."""
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import combine
import verify

# Turns each line into a line. The real converter is not installed where the checks run, and marks and merges do not depend on it.
PLAIN = types.SimpleNamespace(markdown=lambda text,**_: text)


class Checks(unittest.TestCase):
    def test_a_new_browser_check_runs_without_an_entry(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'atlas').mkdir()
            for name in ('smoke_new.py','smoke_pool.py','smoke_safari.py','test_new.py'):
                (Path(d)/'atlas'/name).touch()
            with mock.patch.object(verify,'root',Path(d)):
                self.assertEqual(['smoke_new.py'],[command[-1] for _,command in verify.browser_gates()])

    def test_every_check_belongs_to_exactly_one_gate(self):
        gates = [g for g in verify.gates if len(g)==2]+verify.browser_gates()   # Atlas's own tests run a second time with a host name.
        for folder,pattern in (('atlas','smoke_*.py'),('atlas','test_*.py'),('atlas','test_*.*js'),('linux','test_*.py'),('apps/finance','test_*.js')):
            words = [w for f,command in gates if f==folder for w in command]
            files = [p.name for p in (ROOT/folder).glob(pattern) if p.name!=verify.SAFARI]
            self.assertTrue(files)
            for name in files:
                self.assertEqual(1,sum(w in (name,name.removesuffix('.py')) for w in words),name)

    def test_the_shares_hold_every_gate_once(self):
        for gates in (verify.gates,verify.browser_gates()):
            for parts in (1,3,4):
                shared = [g for part in range(parts) for g in verify.share(gates,part+1,parts)]
                self.assertEqual(sorted(map(repr,gates)),sorted(map(repr,shared)))


class Guide(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.here = Path(folder.name)
        (self.here/'images').mkdir()
        (self.here/'images'/'a.svg').write_text('<svg/>','utf8')
        for name,title in (('README.md','Start'),('1-One.md','One'),('2-Two.md','Two'),('3-Three.md','Three')):
            (self.here/name).write_text(f'# {title}\n\n*Last edited 30 December 2026.*\n\n## Where\n\nText of {title}.\n','utf8')
        for patch in (mock.patch.object(combine,'HERE',self.here),mock.patch.dict(sys.modules,markdown=PLAIN)):
            patch.start()
            self.addCleanup(patch.stop)
        self.build()

    def build(self):
        (self.here/'Complete-Guide.html').write_text(combine.web(),'utf8')

    def change(self, name, old, new):
        path = self.here/name
        text = path.read_text('utf8')
        self.assertIn(old,text)
        path.write_text(text.replace(old,new),'utf8')

    def late(self): return [m.split(' ')[0].split('/')[-1] for m in combine.outdated()]

    def test_the_built_pages_stay_out_of_git(self):
        ignored = (ROOT/'.gitignore').read_text('utf8').splitlines()
        for name in ('/docs/human/Complete-Guide.html','/docs/ai/STATUS.md'): self.assertIn(name,ignored)
        self.assertTrue(verify.said('atlas',['python','x.py'],[],b'Skipped, so unverified: x','',0)[0].endswith('\n    Skipped, so unverified: x'))

    def test_whatever_is_not_built_again_is_noticed(self):
        self.assertEqual([],self.late())
        html = self.here/'Complete-Guide.html'
        good = html.read_text('utf8')
        parts = combine.PART.split(good)
        marks = [m[0] for m in combine.PART.finditer(good)]
        whole = [mark+text for mark,text in zip(marks,parts[4::4])]
        self.assertEqual(5,len(whole))
        for what,text in {'an edited page':good.replace('Text of Two','Other'),'an edited contents':good.replace('- [','+ [',1),
                          'a missing part':good.replace(whole[2],''),'a part twice':good.replace(whole[2],whole[2]*2),
                          'another order':good.replace(whole[2]+whole[3],whole[3]+whole[2]),'a lost mark':good.replace(marks[3],''),
                          'text before the parts':good.replace(marks[0],'Hello\n'+marks[0]),'an edited style':good.replace('color-scheme','x',1),
                          'an edited end':good.replace('class="top"','class="x"'),'nothing':''}.items():
            with self.subTest(what):
                self.assertNotEqual(good,text)
                html.write_text(text,'utf8')
                self.assertEqual(['Complete-Guide.html'],self.late())
        html.write_text(good,'utf8')
        self.change('2-Two.md','Text','Word')
        self.assertEqual(['Complete-Guide.html'],self.late())
        self.build()
        (self.here/'images'/'a.svg').write_text('<svg />','utf8')
        self.assertEqual(['Complete-Guide.html'],self.late())
        self.build()
        (self.here/'3-Three.md').unlink()
        self.assertEqual(['Complete-Guide.html'],self.late())

    @unittest.skipUnless(shutil.which('git'),'needs git')
    def test_changes_to_two_pages_merge_and_one_that_moves_a_link_is_noticed(self):
        def git(*args):
            return subprocess.run(['git','-c','user.name=t','-c','user.email=t@example.com','-c','commit.gpgsign=false',*args],cwd=self.here,
                                  capture_output=True,text=True)
        def branch(name, *changes):
            git('switch','-q','-c',name,'start')
            for change in changes: self.change(*change)
            self.build()
            git('commit','-qam',name)
        def merged(one, two):
            git('switch','-q','--detach',one)
            return git('merge','-q','--no-edit',two).returncode
        git('init','-q')
        git('add','.')
        git('commit','-qm','start')
        git('branch','start')
        day = ('30 December','31 December')
        branch('one',('1-One.md','Text of One.','Other text.'),('1-One.md',*day))
        branch('two',('2-Two.md','# Two\n','# Two\n\nFirst.\n'),('2-Two.md',*day))
        self.assertEqual(0,merged('one','two'))
        self.assertEqual([],self.late())
        # Each adds the same heading. In the merged guide the second gets another name, which neither branch could know.
        branch('three',('1-One.md','Text of One.','## New\n\nA.'))
        branch('four',('3-Three.md','Text of Three.','## New\n\nB.'))
        self.assertEqual(0,merged('three','four'))
        self.assertEqual(['Complete-Guide.html'],self.late())
        self.build()
        self.assertEqual([],self.late())


if __name__ == '__main__':
    unittest.main()
