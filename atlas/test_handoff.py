"""Staged notes can be listed, go stale and recover, and be marked merged."""
import os, sqlite3, subprocess, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
from isolation import isolate
import handoff

def text(key,base=5,evidence='sample'):
    return f'Project: ATLAS\nBase: {base}\nID: {key}\nEvidence: {evidence}\nNext: review'

class Handoff(unittest.TestCase):
    def setUp(self):
        isolate(self)
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir=Path(d.name)
        os.environ['ATLAS_DB']=d.name+'/x.db'
    def states(self,current):
        return {(row[0],row[2]) for row in handoff.inbox(current)}

    def test_mistyped_revision_does_no_lasting_harm(self):
        handoff.stage(text('a'),5)
        self.assertEqual(handoff.stage(text('b'),44),'stale')
        self.assertEqual(self.states(44),{('a','stale'),('b','stale')})
        self.assertEqual(self.states(5),{('a','review'),('b','review')})
    def test_a_note_carrying_a_credential_is_refused(self):
        with self.assertRaisesRegex(ValueError,'password manager'):
            handoff.stage(text('s',evidence='token: abcdef123456'),5)
        self.assertEqual(self.states(5),set())
    def test_true_conflict_stays_a_conflict(self):
        handoff.stage(text('a'),5)
        self.assertEqual(handoff.stage(text('a',evidence='other'),5),'conflict')
        for revision in (5,6):
            self.assertEqual([r[2] for r in handoff.inbox(revision)],['conflict','conflict'])
        with self.assertRaisesRegex(ValueError,'conflict'): handoff.merged('a',5)
    def test_merged_note_stays_merged(self):
        handoff.stage(text('a'),5)
        handoff.merged('a',5)
        self.assertEqual(self.states(5)|self.states(6),{('a','merged')})
        self.assertEqual(handoff.stage(text('a'),6),'duplicate')
        self.assertEqual(handoff.stage(text('a',evidence='edited later'),6),'conflict')
        self.assertEqual(sorted(r[2] for r in handoff.inbox(6)),['conflict','merged'])
    def test_only_a_current_note_can_be_merged(self):
        handoff.stage(text('a',base=4),5)
        with self.assertRaisesRegex(ValueError,'stale'): handoff.merged('a',5)
        with self.assertRaisesRegex(ValueError,'No staged note'): handoff.merged('zzz',5)
    def test_notes_marked_stale_by_the_old_version_recover(self):
        handoff.stage(text('a'),5); handoff.stage(text('b'),5); handoff.stage(text('b',evidence='two'),5)
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c, c: c.execute("UPDATE inbox SET status='conflict'")
        self.assertEqual(self.states(5),{('a','review'),('b','conflict')})
    def test_commands(self):
        note=self.dir/'n.md'; note.write_text(text('a'))
        def run(*args): return subprocess.run([sys.executable,'-B','handoff.py',*map(str,args)],capture_output=True,text=True)
        self.assertEqual(run(note,5).stdout.strip(),'review')
        self.assertEqual(run('stage',note,5).stdout.strip(),'duplicate')
        self.assertIn('a  base 5  review',run('list',5).stdout)
        self.assertEqual(run('merged','a',5).stdout.strip(),'merged')
        self.assertIn('a  base 5  merged',run('list',6).stdout)
        bad=run('merged','a',5)
        self.assertEqual((bad.returncode,'Traceback' in bad.stderr),(1,False))
