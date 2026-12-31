"""A result can be traced to who recorded it and what was run."""
import os, sqlite3, unittest
from contextlib import closing
from unittest.mock import patch
import test_worker

class Evidence(unittest.TestCase):
    setUp = test_worker.Worker.setUp
    for method in ('issue','create','claim','finish','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def attempt(self,revision=1,h=None,**extra):
        body=dict(request_id=f'r{revision}{len(extra)}',revision=revision,provider='script',outcome='passed',evidence='trust me',**extra)
        return self.post('tasks/j/attempt',body,h)
    def last(self):
        return self.get('overview').json()['attempts'][-1]

    def test_pass_without_commit_or_command_is_refused(self):
        r=self.attempt()
        self.assertEqual((r.status_code,'commit or command' in r.json()['detail']),(422,True))
        self.assertEqual(self.get('overview').json()['attempts'],[])
        self.assertEqual(self.attempt(command='   ').status_code,422)
    def test_details_are_stored_and_the_recorder_cannot_be_chosen(self):
        phone=self.issue('phone',['read','task'])
        self.assertEqual(self.attempt(h=phone,recorder='owner',command='x').status_code,422)
        self.assertEqual(self.attempt(h=phone,commit='0bb2407',command='python verify.py').status_code,200)
        a=self.last()
        self.assertEqual((a['recorder'],a['commit'],a['command']),('phone','0bb2407','python verify.py'))
        self.assertEqual(self.post('tasks/j/accept',dict(request_id='ok',revision=2)).json()['status'],'accepted')
    def test_commit_must_look_like_one(self):
        for bad in ('main','0bb24','z'*40,'0bb2407; rm'):
            with self.subTest(bad): self.assertEqual(self.attempt(commit=bad).status_code,422)
    def test_failure_needs_no_command(self):
        r=self.post('tasks/j/attempt',dict(request_id='f',revision=1,provider='script',outcome='failed',evidence='crashed'))
        self.assertEqual(r.json()['status'],'failed')
        self.assertEqual(self.last()['recorder'],'owner')
    def test_worker_result_names_worker_and_adapter(self):
        lease=self.claim('j',1,'c').json()
        self.assertEqual(self.last()['recorder'],'a')
        self.finish(lease['lease_id'],'f')
        self.assertEqual((self.last()['recorder'],self.last()['command']),('a','adapter job-followup'))
        self.assertEqual(self.post('tasks/j/accept',dict(request_id='ok',revision=3)).status_code,200)
    def test_old_untraceable_result_is_not_accepted_but_can_be_retested(self):
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c, c:
            c.execute('DROP TABLE attempts')
            c.execute("CREATE TABLE attempts(task TEXT NOT NULL, number INTEGER NOT NULL, provider TEXT NOT NULL, model TEXT, outcome TEXT NOT NULL, evidence TEXT NOT NULL, fresh_tokens INTEGER, cached_tokens INTEGER, output_tokens INTEGER, duration_ms INTEGER, simulated INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(task,number))")
            c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence) VALUES('j',1,'claude','passed','trust me')")
            c.execute("UPDATE tasks SET status='review',revision=2 WHERE id='j'")
        with patch('storage._initialized',None):
            self.assertIsNone(self.last()['recorder'])
        r=self.post('tasks/j/accept',dict(request_id='no',revision=2))
        self.assertEqual((r.status_code,'no commit or command' in r.json()['detail']),(409,True))
        self.assertEqual(self.attempt(revision=2,command='python verify.py').json()['status'],'review')
        self.assertEqual(self.post('tasks/j/accept',dict(request_id='yes',revision=3)).status_code,200)
        self.assertEqual(len(self.get('overview').json()['attempts']),2)
