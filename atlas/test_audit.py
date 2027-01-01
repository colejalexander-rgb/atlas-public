"""Denied requests stay traceable without letting anyone flood the audit log."""
import os, sqlite3, unittest
from contextlib import closing
from unittest.mock import patch
import test_worker

class Audit(unittest.TestCase):
    for method in ('issue','create','claim','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def setUp(self):
        test_worker.Worker.setUp(self)
        self.reader=self.issue('reader',['read'])

    def denied(self,**filters):
        query=''.join(f'&{k}={v}' for k,v in filters.items())
        return self.get('audit?kind=denied'+query).json()
    def rows(self):
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c:
            return c.execute("SELECT count(*) FROM audit WHERE action='denied'").fetchone()[0]

    def test_known_identity_is_named(self):
        self.post('tasks/j/accept',dict(revision=1,request_id='x'),self.reader)
        row,=self.denied()
        self.assertEqual((row['actor'],row['status'],row['route']),('reader',403,'/v1/tasks/{id}/accept'))

    def test_conflict_names_the_client(self):
        self.claim('j',99,'stale')
        self.post('tasks/j/accept',dict(revision=1,request_id='early'))
        self.assertEqual({(r['actor'],r['status']) for r in self.denied()},{('a',409),('owner',409)})

    def test_revoked_identity_is_named(self):
        self.post('identities/reader/revoke',dict(request_id='r'))
        r=self.get('overview',self.reader)
        self.assertEqual((r.status_code,r.json()['detail']),(401,'Unknown or revoked identity'))
        self.assertEqual([(r['actor'],r['status']) for r in self.denied()],[('reader',401)])

    def test_anonymous_flood_is_combined(self):
        for _ in range(300): self.get('overview',{})
        self.assertLessEqual(self.rows(),2)
        rows=self.denied()
        self.assertEqual({r['actor'] for r in rows},{'unverified'})
        self.assertEqual(sum(r['count'] for r in rows),300)
        self.assertLessEqual(self.rows(),2)
        self.assertEqual(sum(r['count'] for r in self.denied()),300)

    def test_without_a_sign_in_every_route_counts_as_one(self):
        """HARD-13."""
        for path in ('overview','audit','identities/reader','tasks/j'): self.get(path,{}); self.get(path,{'Authorization':'Bearer made-up-and-unknown'})
        self.assertLessEqual(self.rows(),1)
        rows=self.denied()
        self.assertEqual({(r['actor'],r['route']) for r in rows},{('unverified','any route')}); self.assertGreaterEqual(sum(r['count'] for r in rows),4)

    def test_flood_does_not_need_the_write_lock(self):
        self.get('overview',{})
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c:
            c.execute('BEGIN IMMEDIATE')
            with self.assertNoLogs(level='WARNING'):
                for _ in range(20): self.assertEqual(self.get('overview',{}).status_code,401)

    def test_combined_denials_survive_shutdown(self):
        with self.c:
            for _ in range(5): self.get('overview',{})
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c:
            total=sum(__import__('json').loads(r[0])['count'] for r in c.execute("SELECT result FROM audit WHERE action='denied'"))
        self.assertEqual(total,5)

    def test_later_denials_get_a_new_time(self):
        import denials
        with patch('denials.clock',return_value=100): self.get('overview',{})
        with patch('denials.clock',return_value=101+denials.WINDOW): self.get('overview',{})
        self.assertEqual(self.rows(),2)

    def test_owner_can_filter(self):
        self.get('overview',{})
        self.post('tasks/j/accept',dict(revision=1,request_id='x'),self.reader)
        every=self.get('audit').json()
        events=self.get('audit?kind=events').json()
        self.assertTrue(any(r['action']=='denied' for r in every))
        self.assertTrue(events and all(r['action']!='denied' for r in events))
        self.assertEqual([r['actor'] for r in self.denied(actor='reader')],['reader'])
        self.assertEqual(self.get('audit?kind=other').status_code,422)
        self.assertEqual(self.get('audit?kind=denied',self.reader).status_code,403)

    def test_overview_tells_the_page_what_it_may_ask_for(self):
        self.assertEqual(self.get('overview',self.reader).json()['identity'],dict(name='reader',scopes=['read']))
        self.assertIn('worker',self.get('overview').json()['identity']['scopes'])
