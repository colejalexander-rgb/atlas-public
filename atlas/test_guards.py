"""Guards that the second review found untested. Each test fails if its guard is removed."""
import io, os, sqlite3, unittest, urllib.error
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import test_worker, worker
from recovery import check

class Guards(unittest.TestCase):
    setUp = test_worker.Worker.setUp
    for method in ('issue','create','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def test_recovery_rejects_a_damaged_index(self):
        # Every table is present and readable, so only the integrity check can notice.
        source=Path(os.environ['ATLAS_DB'])
        with closing(sqlite3.connect(source,isolation_level=None)) as c:
            c.execute('CREATE TABLE extra(value TEXT)')
            c.execute("INSERT INTO extra VALUES('one'),('two')")
            c.execute('CREATE INDEX extra_value ON extra(value)')
            c.execute('PRAGMA writable_schema=ON')
            c.execute("UPDATE sqlite_master SET sql='CREATE INDEX extra_value ON extra(value COLLATE NOCASE DESC)' WHERE name='extra_value'")
        target=source.with_suffix('.restored')
        with self.assertRaisesRegex(ValueError,'Integrity check failed'):
            check(source,target)
        self.assertFalse(target.exists())
        self.assertEqual(list(source.parent.glob('tmp*')),[])

    def test_worker_retries_after_503_with_the_same_request(self):
        busy=urllib.error.HTTPError('http://localhost',503,'busy',{},io.BytesIO(b'{}'))
        with patch('worker.urllib.request.build_opener') as factory, patch('worker.time.sleep'):
            send=factory.return_value.open
            send.side_effect=[busy,busy,io.BytesIO(b'{"ok":true}')]
            self.assertTrue(worker.post('http://localhost:8876','demo','claim',{})['ok'])
            self.assertEqual(len({call.args[0].data for call in send.call_args_list}),1)
            self.assertEqual(send.call_count,3)

    def test_only_the_owner_can_restart(self):
        helper=self.issue('helper',['home'])
        self.post('home',dict(action='observe-running',revision=1,request_id='see'))
        command=dict(action='restart',revision=2,request_id='go')
        refused=self.post('home',command,helper)
        self.assertEqual((refused.status_code,refused.json()['detail']),(403,'Owner required'))
        self.assertEqual(self.get('overview').json()['device']['state'],'running')
        self.assertEqual(self.post('home',command).json()['state'],'starting')
