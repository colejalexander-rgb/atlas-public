"""A device reading is only trusted while it is recent, and never across a restore."""
import os, sqlite3, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import test_worker
from recovery import check

class Device(unittest.TestCase):
    setUp = test_worker.Worker.setUp
    for method in ('issue','create','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def act(self,action,revision,key=None):
        return self.post('home',dict(action=action,revision=revision,request_id=key or f'{action}-{revision}'))
    def device(self):
        return self.get('overview').json()['device']

    def test_recent_reading_is_shown_with_its_time(self):
        with patch('core.now',return_value=1000):
            self.act('observe-running',1)
        with patch('core.now',return_value=1060):
            d=self.device()
        self.assertEqual((d['state'],d['stale'],d['observed_at']),('running',False,'1970-01-01T00:16:40+00:00'))
        self.assertGreater(d['max_age_seconds'],60)

    def test_old_reading_becomes_unknown_and_blocks_restart(self):
        from core import DEVICE_MAX_AGE
        with patch('core.now',return_value=1000):
            self.act('observe-running',1)
        with patch('core.now',return_value=1001+DEVICE_MAX_AGE):
            d=self.device()
            self.assertEqual((d['state'],d['stale']),('unknown',True))
            self.assertEqual(self.act('restart',2).status_code,409)
            self.act('observe-running',2)
            self.assertEqual(self.act('restart',3).json()['state'],'starting')

    def test_old_off_reading_blocks_start(self):
        with patch('core.now',return_value=1000):
            self.act('observe-off',1)
        with patch('core.now',return_value=99999):
            self.assertEqual(self.act('start',2).status_code,409)

    def test_unrelated_action_does_not_refresh_a_reading(self):
        from core import DEVICE_MAX_AGE
        with patch('core.now',return_value=1000):
            self.act('observe-running',1)
        with patch('core.now',return_value=990+DEVICE_MAX_AGE):
            self.act('light-on',2)
        with patch('core.now',return_value=1001+DEVICE_MAX_AGE):
            self.assertEqual(self.device()['state'],'unknown')

    def test_reading_from_the_future_is_not_trusted(self):
        with patch('core.now',return_value=5000):
            self.act('observe-running',1)
        with patch('core.now',return_value=1000):
            self.assertEqual(self.device()['state'],'unknown')
            self.assertEqual(self.act('restart',2).status_code,409)

    def test_restored_copy_starts_unknown(self):
        self.act('observe-running',1)
        source=Path(os.environ['ATLAS_DB'])
        copy=source.with_suffix('.restored')
        check(source,copy)
        self.assertEqual(self.device()['state'],'running')
        os.environ['ATLAS_DB']=str(copy)
        self.assertEqual(self.device()['state'],'unknown')
        # The command prepared against the old reading must not apply either.
        self.assertEqual(self.act('restart',2).status_code,409)
        self.assertEqual(self.act('restart',self.device()['revision']).status_code,409)

    def test_database_from_before_observation_times(self):
        with closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c, c:
            c.execute('DROP TABLE device_state')
            c.execute('CREATE TABLE device_state(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL, light INTEGER NOT NULL)')
            c.execute("INSERT INTO device_state VALUES(1,7,'running',1)")
        source=Path(os.environ['ATLAS_DB'])
        copy=source.with_suffix('.restored')
        check(source,copy)
        for path in (source,copy):
            with self.subTest(path=path.suffix):
                os.environ['ATLAS_DB']=str(path)
                with patch('storage._initialized',None):
                    d=self.device()
                self.assertEqual((d['state'],d['light']),('unknown',True))
                self.assertEqual(self.act('restart',d['revision']).status_code,409)
