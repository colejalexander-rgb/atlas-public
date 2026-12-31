"""Writes queue for a while, reads stay quick and a worker does not abandon finished work."""
import io, json, os, sqlite3, threading, time, unittest, urllib.error
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch
import api_case, storage, test_worker, worker

def http_error(code):
    return urllib.error.HTTPError('http://localhost',code,'x',{},io.BytesIO(b'{}'))

class SlowDisk(api_case.ApiCase):
    def test_the_shared_setup_waits_for_a_slow_save(self):
        """A read during another's save, on a disk slower than a page read may wait. Without this, checks failed by chance."""
        self.get('owner','overview')
        c=sqlite3.connect(self.path,check_same_thread=False,isolation_level=None); c.execute('BEGIN EXCLUSIVE')
        timer=threading.Timer(.6,lambda:(c.execute('ROLLBACK'),c.close())); timer.start(); self.addCleanup(timer.join)
        self.get('owner','overview')

class Busy(unittest.TestCase):
    setUp = test_worker.Worker.setUp
    for method in ('issue','create','claim','finish','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def hold_lock(self,seconds):
        c=sqlite3.connect(os.environ['ATLAS_DB'],check_same_thread=False,isolation_level=None)
        c.execute('BEGIN IMMEDIATE')
        timer=threading.Timer(seconds,lambda:(c.execute('ROLLBACK'),c.close()))
        timer.start()
        self.addCleanup(timer.join)

    def test_write_outwaits_a_short_lock(self):
        self.hold_lock(0.8)
        self.assertEqual(self.post('tasks',dict(id='z',title='t',request_id='z')).status_code,200)

    def test_a_page_read_gives_up_soon(self):
        self.get('overview')
        with closing(sqlite3.connect(os.environ['ATLAS_DB'],isolation_level=None)) as c:
            c.execute('BEGIN EXCLUSIVE')
            start=time.monotonic()
            r=self.get('overview')
        self.assertEqual((r.status_code,r.headers['retry-after']),(503,'1'))
        self.assertLess(time.monotonic()-start,2)

    def test_write_wait_is_limited(self):
        with patch('storage.WRITE_WAIT',0.1), closing(sqlite3.connect(os.environ['ATLAS_DB'])) as c:
            c.execute('BEGIN IMMEDIATE')
            start=time.monotonic()
            r=self.post('tasks',dict(id='z',title='t',request_id='z'))
        self.assertEqual((r.status_code,r.headers['retry-after']),(503,'1'))
        self.assertLess(time.monotonic()-start,2)

    def test_a_write_that_waits_for_another_here_is_limited_too(self):
        with storage.db(), patch('storage.WRITE_WAIT',.1), ThreadPoolExecutor(1) as pool:
            r=pool.submit(self.post,'tasks',dict(id='z',title='t',request_id='z')).result()
        self.assertEqual((r.status_code,r.headers['retry-after']),(503,'1'))
        self.assertEqual(self.post('tasks',dict(id='z',title='t',request_id='z')).status_code,200)

    def test_burst_of_writes_all_land(self):
        def write(i): return self.post('tasks',dict(id=f'b{i}',title='t',request_id=f'b{i}')).status_code
        with ThreadPoolExecutor(16) as pool:
            self.assertEqual(set(pool.map(write,range(150))),{200})

    def test_writes_go_in_the_order_they_asked(self):
        """Also when the one that just wrote wants to write again at once."""
        done=[]
        def write(i):
            for _ in range(3):
                with storage.db(): done.append(i)
        def asked(n):
            while len(storage._turn.waiting)<n: time.sleep(.001)
        with patch('storage.WRITE_WAIT',60), ThreadPoolExecutor(8) as pool:
            with storage.db():
                for i in range(8): pool.submit(write,i); asked(i+2)     # the one that writes now is in the line too
        self.assertEqual((24,list(range(8))),(len(done),done[:8]))

    def test_one_that_gave_up_leaves_the_line(self):
        line=storage.Line(); self.assertTrue(line.acquire(1)); self.assertFalse(line.acquire(.01)); line.release()
        self.assertTrue(line.acquire(1)); line.release(); self.assertEqual(0,len(line.waiting))

    def lease(self,seconds):
        return dict(lease_id='x',adapter='job-followup',attempt=2,started_epoch=1000.0,expires_epoch=1000.0+seconds)
    def drive(self,seconds,replies):
        """Run a worker against scripted finish replies on a fake clock."""
        clock=[50.0]; sent=[]
        def sleep(s): clock[0]+=s
        def reply(request,timeout):
            if request.full_url.endswith('claim'): return io.BytesIO(json.dumps(self.lease(seconds)).encode())
            sent.append(request.data)
            answer=replies(len(sent))
            if isinstance(answer,Exception): raise answer
            return io.BytesIO(answer)
        with patch('worker.urllib.request.build_opener') as opener, patch('worker.time.sleep',sleep), patch('worker.time.monotonic',lambda:clock[0]):
            opener.return_value.open.side_effect=reply
            try: return worker.run('http://localhost:8876','demo','j',1),sent,clock[0]-50
            except urllib.error.HTTPError as error: return error.code,sent,clock[0]-50

    def test_finish_keeps_retrying_while_the_lease_lasts(self):
        result,sent,_=self.drive(30,lambda n:b'{"status":"review"}' if n==9 else http_error(503))
        self.assertEqual(result,{'status':'review'})
        self.assertEqual((len(sent),len(set(sent))),(9,1))

    def test_finish_stops_when_the_lease_expires(self):
        result,sent,elapsed=self.drive(5,lambda n:http_error(503))
        self.assertEqual(result,503)
        self.assertGreater(len(sent),3)
        self.assertLessEqual(elapsed,5)

    def test_finish_does_not_retry_a_refusal(self):
        result,sent,_=self.drive(30,lambda n:http_error(409))
        self.assertEqual((result,len(sent)),(409,1))
