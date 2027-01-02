"""Small protections: browser headers, private recovery files and a list of identities."""
import base64, hashlib, os, re, stat, unittest
from pathlib import Path
import test_worker
from recovery import check

class Hardening(unittest.TestCase):
    setUp = test_worker.Worker.setUp
    for method in ('issue','create','get','post'):
        locals()[method] = getattr(test_worker.Worker,method)

    def test_browser_headers_on_every_answer(self):
        for r in (self.c.get('/'),self.get('overview'),self.get('overview',{}),self.c.get('/nothing'),self.c.get('/',headers={'Host':'bad'})):
            with self.subTest(status=r.status_code,url=str(r.url)):
                self.assertEqual(r.headers['x-content-type-options'],'nosniff')
                self.assertEqual(r.headers['x-frame-options'],'DENY')
                self.assertEqual(r.headers['referrer-policy'],'no-referrer')
                self.assertEqual(r.headers['cross-origin-opener-policy'],'same-origin')
                page=r.url.path=='/' and r.status_code==200
                self.assertEqual(r.headers['cache-control'],'no-cache' if page else 'no-store')
                self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy'])
    def test_the_page_alone_may_be_kept_and_is_asked_about(self):
        # SPEED-05. The tag comes from the page's bytes, so a changed page is sent again and an unchanged one is not.
        first=self.c.get('/'); tag=first.headers['etag']
        self.assertEqual(tag,'"'+hashlib.sha256(first.content).hexdigest()[:32]+'"')
        for sent in (tag,'W/'+tag,'"old", '+tag):
            r=self.c.get('/',headers={'If-None-Match':sent})
            self.assertEqual((r.status_code,r.content,r.headers['etag'],r.headers['cache-control']),(304,b'',tag,'no-cache'))
        old=self.c.get('/',headers={'If-None-Match':'"an-older-page"'}); self.assertEqual((old.status_code,old.content),(200,first.content))
        self.assertEqual(self.c.get('/',headers={'If-None-Match':tag,'Host':'bad'}).status_code,400)
        data=self.get('overview',{}); self.assertNotIn('etag',data.headers)
    def test_only_the_page_script_may_run(self):
        r=self.c.get('/')
        policy=dict(p.strip().split(' ',1) for p in r.headers['content-security-policy'].split(';'))
        script,=re.findall(r'<script>([\s\S]*?)</script>',r.text)
        expected=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertEqual(policy['script-src'],f"'sha256-{expected}'")
        self.assertEqual((policy['default-src'],policy['connect-src'],policy['manifest-src']),("'none'","'self'","'self'"))
    @unittest.skipIf(os.name=='nt','POSIX permissions')
    def test_recovery_copy_is_private_and_noted(self):
        source=Path(os.environ['ATLAS_DB']); copy=source.with_suffix('.restored')
        old=os.umask(0o022)
        try: check(source,copy)
        finally: os.umask(old)
        self.assertEqual(stat.S_IMODE(copy.stat().st_mode),0o600)
        os.environ['ATLAS_DB']=str(copy)
        top=self.get('audit').json()[0]
        self.assertEqual((top['actor'],top['action']),('recovery','recover'))
        os.environ['ATLAS_DB']=str(source)
        self.assertNotIn('recover',{r['action'] for r in self.get('audit').json()})
    def test_owner_can_list_identities(self):
        self.post('identities/a/revoke',dict(request_id='r'))
        r=self.get('identities')
        self.assertEqual(r.json(),[dict(name='a',scopes=['worker'],revoked=True),dict(name='b',scopes=['worker'],revoked=False)])
        self.assertNotIn(self.b['Authorization'][7:],r.text)
        self.assertEqual(self.get('identities',self.b).status_code,403)
        self.assertEqual(self.post('identities',dict(name='recovery',request_id='z',scopes=['read'])).status_code,409)
