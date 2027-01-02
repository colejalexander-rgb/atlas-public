"""The checks are found by name (REF-4)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import verify

class Checks(unittest.TestCase):
    def test_a_new_browser_check_runs_without_an_entry(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'atlas').mkdir()
            for name in ('smoke_new.py','smoke_pool.py','smoke_safari.py','test_new.py'):
                (Path(d)/'atlas'/name).touch()
            with mock.patch.object(verify,'root',Path(d)):
                self.assertEqual(['smoke_new.py'],[command[-1] for _,command in verify.browser_gates()])

    def test_every_check_belongs_to_exactly_one_gate(self):
        gates = verify.gates+verify.browser_gates()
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


class Ignored(unittest.TestCase):
    def test_the_built_list_stays_out_of_git(self):
        self.assertIn('/docs/ai/STATUS.md',(ROOT/'.gitignore').read_text('utf8').splitlines())
        self.assertTrue(verify.said('atlas',['python','x.py'],b'Skipped, so unverified: x','',0)[0].endswith('\n    Skipped, so unverified: x'))


if __name__ == '__main__':
    unittest.main()
