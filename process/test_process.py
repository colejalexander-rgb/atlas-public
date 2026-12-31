import json
import re
import unittest
from pathlib import Path
import memory as m
from check import blockers


class Process(unittest.TestCase):
    def test_evidence(self):
        r = json.loads(Path('example.json').read_text(encoding='utf8'))
        self.assertTrue(blockers(r, 'abc123abc123'))
        r.update(commit='abc123abc123', review=dict(by='other', approved=True, commit='abc123abc123', evidence='SPEC.md'),
                 demo='demo', handoff='note', owner_accepted_commit='abc123abc123')
        for key in r['criteria']:
            r['checks'][key] = dict(commit='abc123abc123', actual='ok', evidence='process/test_process.py',
                                    environment='simulation', status='pass')
        self.assertEqual([], blockers(r,'abc123abc123'))
        self.assertTrue(blockers(r,'abc123abc123',True))
        self.assertIn('FLOW-1', blockers(r,'later'))
        for check in r['checks'].values():
            check['environment']='live'
        r['deployment']=dict(commit=r['commit'],prior_commit='def456def456',live_evidence='SPEC.md')
        r['rollback']=dict(from_commit=r['commit'],commit=r['commit'],live_evidence='SPEC.md')
        self.assertEqual(['rollback'],blockers(r,r['commit'],True))
        r['deployment']['prior_commit']=r['rollback']['commit']='def456def456'
        self.assertEqual([],blockers(r,r['commit'],True))
        r['review']['by'] = r['author']
        r['deviations'] = ['pending']
        r['checks']['MEM-1']['status'] = 'skipped'
        del r['checks']['TRACE-1']
        self.assertEqual(set(blockers(r,'abc123abc123')), {'independent review','unresolved deviations','MEM-1','TRACE-1'})

    def test_register(self):
        expected = set('DEPS-01 GATE-03 GATE-02 GATE-01 ORBIT-01 ALERT-01 ALERT-02 SERV-05 JOB-12 JOB-09 INCOME-02 PAGE-01 SAFE-01 SAFE-02 JOB-08 ONE-01 JOB-07 FIN-04 JOB-06 FIN-03 FIN-06 FIN-07 DEV-02 DEV-01 BURBLE-03 BURBLE-02 JOB-05 JOB-04 JOB-03 FIN-01 FIN-02 FIN-05 BURBLE-01 GIG-03 GIG-02 SYNC-03 POOL-01 CONTINUITY-01 DESKTOP-01 LOC-01 AG5a AG5b AG5c NET FLOW-1 TRACE-1 MEM-1 JOB-02 HOME-01 FUEL-01 CREW-01 LOOP-01 MAP-01 MAP-02 MAP-03 CREW-02 CHECK-01 FUEL-02 GIVE-01 READ-01 OWN-01 OWN-02 OWN-03 OWN-04 BOX-01 SIGN-01 CHAT-01 CHAT-02 SERV-01 SERV-02 SERV-03 SERV-04 NET-01 UI-01 DASH-01 AGENT-01 ARCH-01 INSTALL-01 MEM-02 PILOT DASH P1 P2 HOME RUN ENTRY DRILL'.split())
        for name, count in zip('A B C D E F AG G M R V H'.split(),[4,5,8,5,7,6,6,9,4,5,8,3]):
            expected.update(name+str(i+1) for i in range(count))
        expected |= {'INCOME-03','INCOME-04','INCOME-05'}      # on a line of its own, so that changes made at the same time do not collide
        for line in Path('REQUIREMENTS.md').read_text(encoding='utf8').splitlines():
            if not line.startswith('| ') or line.startswith('| ID '):
                continue
            key, scope, source, link, gap, spec, state, deviation = map(str.strip,line.split('|')[1:-1])
            expected.remove(key)
            self.assertTrue(scope and source and gap and spec and state and deviation)
            self.assertTrue(Path(re.search(r'\((.+)\)', link)[1]).is_file(), link)
        self.assertFalse(expected, expected)

    def setUp(self):
        self.lines = ''
        self.calls = []
        self.note = m.propose(self.read(m.JOURNAL),'one','2026-12-28','first')

    def read(self, name):
        self.calls.append(name)
        return dict(text='\n'.join((m.PROJECTS,m.DECISIONS,m.JOURNAL)) if name == m.START else self.lines,
                    revisionId=str(len(self.lines)),format='native')

    def append(self, name, text, revision):
        self.assertEqual(name,m.JOURNAL)
        self.assertEqual(revision,str(len(self.lines)))
        self.lines += text

    def write(self, note):
        return m.publish(self.read,self.append,note,note,'writer','writer')

    def test_scope(self):
        self.calls.clear()
        m.resume(self.read,lambda: [])
        self.assertEqual(self.calls,[m.START,m.PROJECTS,m.DECISIONS,m.JOURNAL,m.BRIEF])
        with self.assertRaises(ValueError):
            m.resume(lambda name: dict(text='wrong',format='native'),lambda: [])

    def test_conflicts_and_restore(self):
        for actor,approval in [('reader',self.note),('writer',None)]:
            with self.assertRaises(PermissionError):
                m.publish(self.read,self.append,self.note,approval,actor,'writer')
        self.assertEqual(self.write(self.note),'recorded')
        self.assertEqual(self.write(self.note),'duplicate')
        self.assertEqual(self.write(('0','[one] other')),'conflict')
        self.assertEqual(self.write(('0','[two] new')),'stale')
        for key, change in [('two','correct one'),('three','restore one')]:
            self.assertEqual(self.write(m.propose(self.read(m.JOURNAL),key,'2026-12-28',change)),'recorded')
        self.assertEqual(self.lines.count('['),3)

    def test_racing_writer(self):
        def race(*args):
            raise RuntimeError('requiredRevisionId mismatch')
        with self.assertRaises(RuntimeError):
            m.publish(self.read,race,self.note,self.note,'writer','writer')
        self.assertFalse(self.lines)

class Regression(unittest.TestCase):
    def test_backup_scope(self):
        rows = Path('REQUIREMENTS.md').read_text(encoding='utf8').splitlines()
        for key, words in [('C6',('second healthy disk', 'away from it','password manager')),
                           ('C7',('Home Assistant','Jellyfin','48 hours')),
                           ('C8',('matching record counts','saved password or account','destination is unavailable'))]:
            row = next(r for r in rows if r.startswith('| '+key+' |'))
            for phrase in words:
                self.assertIn(phrase,row)

    def test_markdown(self):
        def read(name):
            return dict(text='## '+m.PROJECTS+'\n## '+m.DECISIONS+'\n## '+m.JOURNAL+'\n\\[one\\] 2026-12-28 first',revisionId='1',format='drive')
        m.resume(read,lambda: [])
        note=m.propose(read(m.JOURNAL),'one','2026-12-28','first')
        self.assertEqual(m.publish(read,self.fail,note,note,'w','w'),'duplicate')

    def test_invalid(self):
        r=json.loads(Path('example.json').read_text(encoding='utf8'))
        r.update(review={'by':' chatgpt','approved':True,'commit':'abc123abc123','evidence':'trust me'},
                 criteria={'fake':'fake'},spec='missing',baseline='wrong')
        errors=blockers(r,'abc123abc123')
        for reason in ('independent review','criteria','spec','baseline'):
            self.assertIn(reason,errors)
        r.update(review=None,checks=[])
        self.assertTrue(blockers(r,'abc123abc123'))

    def test_real_revision_race(self):
        doc = dict(revisionId='1',text='',format='native')
        def read(name):
            return doc.copy()
        def append(name,text,rev):
            if rev != doc['revisionId']:
                raise ValueError('stale revision')
            doc.update(text=doc['text']+text,revisionId=str(int(rev)+1))
        first, second = [m.propose(doc,k,'2026-12-28',k) for k in ('one','two')]
        def race(name,text,rev):
            m.publish(read,append,first,first,'w','w')
            append(name,text,rev)
        with self.assertRaisesRegex(ValueError,'stale revision'):
            m.publish(read,race,second,second,'w','w')
        self.assertEqual(m.publish(read,append,second,second,'w','w'),'stale')
        self.assertEqual(doc['text'].strip(),first[1])

    def test_command_line(self):
        import subprocess, sys
        result=subprocess.run([sys.executable,'check.py','example.json','abc123abc123'],
                              capture_output=True,text=True)
        self.assertEqual(result.returncode,1)
        self.assertIn('owner decision',result.stdout)


HEAD = 'abc123abc123'


def drive(text):
    """Escape text the way the Drive reader does. It escapes a backslash as well as Markdown punctuation."""
    return re.sub(r'([\\\[\]_#~*])',r'\\\1',text)


def complete():
    """A record that passes, so each test can break one thing."""
    r = json.loads(Path('example.json').read_text(encoding='utf8'))
    r.update(commit=HEAD, review=dict(by='Claude',approved=True,commit=HEAD,evidence='SPEC.md'),
             demo='demo', handoff='note', owner_accepted_commit=HEAD)
    for key in r['criteria']:
        r['checks'][key] = dict(commit=HEAD,actual='ok',evidence='SPEC.md',environment='live',status='pass')
    r['deployment'] = dict(commit=HEAD,prior_commit='def456def456',live_evidence='SPEC.md')
    r['rollback'] = dict(from_commit=HEAD,commit='def456def456',live_evidence='SPEC.md')
    return r


class Recheck(unittest.TestCase):
    """Gaps found when Claude rechecked fe9c315c8cf2."""
    def test_disguised_self_review(self):
        self.assertEqual([],blockers(complete(),HEAD,True))
        for name in ('ChatGPT\u200b','Chat GPT','ChatGPT.','\uff23hatGPT','...'):
            r = complete()
            r['review']['by'] = name
            with self.subTest(ascii(name)):
                self.assertEqual(['independent review'],blockers(r,HEAD,True))

    def test_odd_evidence_names_the_blocker(self):
        for value in ('a\0b','a'*5000,'.','/etc/hosts','../outside',['SPEC.md'],None):
            r = complete()
            r['checks']['FLOW-1']['evidence'] = value
            with self.subTest(repr(value)[:20]):
                self.assertEqual(['FLOW-1'],blockers(r,HEAD,True))

    def test_the_same_addresses_count_as_in_atlas(self):
        for value, ok in (('https://github.com/colejalexander-rgb/Atlas/pull/21',True),('https://docs.google.com/document/d/x/edit',False),
                          ('https://www.google.com/amp/s/docs.google.com/x',False),('https://user:pw@example.org/x',False),
                          ('https://example.org/x?key=1',False)):
            r = complete()
            r['checks']['FLOW-1']['evidence'] = value
            with self.subTest(value):
                self.assertEqual([] if ok else ['FLOW-1'],blockers(r,HEAD,True))

    def test_rollback_restores_the_prior_release(self):
        for change in (dict(commit=HEAD),dict(commit='ebaecbf3a576'),dict(commit='def456def456ffff'),
                       dict(commit=None),dict(from_commit='def456def456')):
            r = complete()
            r['rollback'].update(change)
            with self.subTest(change):
                self.assertEqual(['rollback'],blockers(r,HEAD,True))
        full = HEAD+'0'*28
        r = json.loads(json.dumps(complete()).replace(HEAD,full))
        self.assertEqual([],blockers(r,full,True))
        r['deployment']['prior_commit'] = r['rollback']['commit'] = full[:12]
        self.assertEqual(['rollback'],blockers(r,full,True))
        for prior in (None,'nonsense',HEAD):
            r = complete()
            r['deployment']['prior_commit'] = r['rollback']['commit'] = prior
            with self.subTest(prior=prior):
                self.assertIn('rollback',blockers(r,HEAD,True))

    def test_accepted_deviation(self):
        r = complete()
        r['deviations'] = [dict(reason='spec landed with code',evidence='SPEC.md',owner_accepted_commit=HEAD)]
        self.assertEqual([],blockers(r,HEAD))
        r['deviations'][0]['owner_accepted_commit'] = 'older'
        self.assertEqual(['unresolved deviations'],blockers(r,HEAD))

    def test_prior_release_must_be_in_history(self):
        import subprocess, tempfile
        from check import in_history
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.run(['git','-c','user.name=t','-c','user.email=t@example.com',*args],cwd=d,
                                      check=True,capture_output=True,text=True).stdout.strip()
            git('init','-q')
            commits = []
            for n in 'ab':
                git('commit','-q','--allow-empty','-m',n)
                commits.append(git('rev-parse','HEAD'))
            self.assertTrue(in_history(commits[0],commits[1],d))
            self.assertFalse(in_history(commits[1],commits[0],d))
            for bad in ('def456def456',None,'--all'):
                self.assertFalse(in_history(bad,commits[1],d))

    def test_unreadable_record(self):
        import subprocess, sys, tempfile
        with tempfile.TemporaryDirectory() as d:
            broken = Path(d)/'broken.json'
            broken.write_text('{',encoding='utf8')
            for record in (broken,Path(d)/'missing.json'):
                done = subprocess.run([sys.executable,'check.py',str(record),HEAD],capture_output=True,text=True)
                self.assertEqual(done.returncode,1)
                self.assertIn('Blocked by unreadable record',done.stdout)
                self.assertNotIn('Traceback',done.stderr)

    def test_drive_reader_escapes(self):
        """The Drive reader puts a backslash before Markdown punctuation anywhere in a line."""
        for key, note in [('one','PR 11 • my_file https://docs.google.com/document/d/1dt_R18/edit'),('two_b','plain'),
                          ('three','#3 ~x *y* C:\\Users')]:
            store = dict(text='',revisionId='1')
            def read(name):
                return dict(store,text=drive(store['text']),format='drive')
            def append(name,text,revision):
                store['text'] += text
            entry = m.propose(read(m.JOURNAL),key,'2026-12-28',note)
            with self.subTest(key):
                self.assertEqual('recorded',m.publish(read,append,entry,entry,'w','w'))
                self.assertEqual('duplicate',m.publish(read,self.fail,entry,entry,'w','w'))
                other = m.propose(read(m.JOURNAL),key,'2026-12-28','changed')
                self.assertEqual('conflict',m.publish(read,self.fail,other,other,'w','w'))

    def test_register_commits(self):
        """Each merged PR is cited at one known commit, so a changed hash fails."""
        known = dict(zip(range(1,12),('939fec987ecc 27699b81a2f1 0f24486a9d92 249cfe76743f 285ba70681f0 cf859fc17ed3 '
                                      '47c098a1ef13 51ae3d05a539 cc333d1525ba e0427e5557bd 3a74167d5f72').split()))
        text = Path('REQUIREMENTS.md').read_text(encoding='utf8')
        cited = {(int(a),b) for a,b in re.findall(r'(\d+) · ([0-9a-f]{12})\b',text)}
        self.assertEqual(set(known.items()),cited)


class Review09(unittest.TestCase):
    """Cases ChatGPT reported against 76d4a578495a."""
    def test_release_command_needs_a_different_prior_commit(self):
        """The same commit written short and in full is not a prior release."""
        import shutil, subprocess, sys, tempfile
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)/'repo'
            (repo/'process').mkdir(parents=True)
            shutil.copy('check.py',repo/'process')
            shutil.copy('rules.py',repo/'process')
            shutil.copy('../SPEC.md',repo)
            def git(*args):
                return subprocess.run(['git','-c','user.name=t','-c','user.email=t@example.com',*args],cwd=repo,
                                      check=True,capture_output=True,text=True).stdout.strip()
            def release(head,prior):
                r = json.loads(json.dumps(complete()).replace(HEAD,head))
                r['deployment']['prior_commit'] = r['rollback']['commit'] = prior
                record = Path(d)/'record.json'
                record.write_text(json.dumps(r),encoding='utf8')
                return subprocess.run([sys.executable,'-B','process/check.py',str(record),head,'--release'],
                                      cwd=repo,capture_output=True,text=True)
            git('init','-q')
            git('add','.')
            git('commit','-q','-m','first')
            first = git('rev-parse','HEAD')
            for head, prior in ((first[:12],first),(first,first[:12]),(first[:12],first[:16]),(first,first)):
                with self.subTest(head=len(head),prior=len(prior)):
                    done = release(head,prior)
                    self.assertEqual(1,done.returncode,done.stdout)
                    self.assertIn('prior release',done.stdout)
            git('commit','-q','--allow-empty','-m','second')
            second = git('rev-parse','HEAD')
            for head, prior in ((second,first),(second[:12],first),(second,first[:12]),(second[:12],first[:12])):
                with self.subTest(genuine=(len(head),len(prior))):
                    done = release(head,prior)
                    self.assertEqual(0,done.returncode,done.stdout+done.stderr)

    def test_path_changes_on_both_readers(self):
        paths = ['C:\\_archive','C:_archive','C:\\\\_archive','C:\\Users','\\\\nas\\#1','a\\','plain_name']
        for form, encode in (('native',str),('drive',drive)):
            for saved in paths:
                for sent in paths:
                    text = '[one] 2026-12-28 '+saved
                    read = lambda name: dict(text=encode(text),revisionId='1',format=form)
                    entry = m.propose(read(m.JOURNAL),'one','2026-12-28',sent)
                    with self.subTest(reader=form,saved=saved,sent=sent):
                        self.assertEqual('duplicate' if saved == sent else 'conflict',
                                         m.publish(read,self.fail,entry,entry,'w','w'))

    def test_native_text_is_never_decoded(self):
        for text in ('\\[one\\] 2026-12-28 first','## [one] 2026-12-28 first'):
            self.assertEqual([text],list(m.lines(dict(text=text,format='native'))))
            self.assertEqual(['[one] 2026-12-28 first'],list(m.lines(dict(text=text,format='drive'))))

    def test_unidentified_reader_is_refused(self):
        """Guessing could hide a conflict or append an entry twice, so nothing is written."""
        for extra in ({},dict(format=None),dict(format='markdown')):
            read = lambda name: dict(text='',revisionId='1',**extra)
            entry = ('1','[one] 2026-12-28 first')
            with self.subTest(extra), self.assertRaisesRegex(ValueError,'native or drive'):
                m.publish(read,self.fail,entry,entry,'w','w')


class FrozenSpecs(unittest.TestCase):
    """JOB-02 criteria JOB-1 and JOB-4. The checker holds a record to the spec as it was agreed."""
    def job02(self, head=HEAD):
        r = json.loads(Path('example-job-02.json').read_text(encoding='utf8'))
        r.update(commit=head,review=dict(by='ChatGPT',approved=True,commit=head,evidence='SPEC.md'),
                 demo='demo',handoff='note',owner_accepted_commit=head)
        for key in r['criteria']:
            r['checks'][key] = dict(commit=head,actual='ok',evidence='SPEC.md',environment='simulation',status='pass')
        return r

    def test_example_record_for_job_02(self):
        example = json.loads(Path('example-job-02.json').read_text(encoding='utf8'))
        found = blockers(example,HEAD)
        for reason in ('spec','baseline','criteria'):
            self.assertNotIn(reason,found)
        for reason in ('independent review','owner decision','JOB-2'):
            self.assertIn(reason,found)
        self.assertEqual([],blockers(self.job02(),HEAD))

    def test_a_new_commit_reopens_checks_review_and_owner_decision(self):
        new = 'def456def456'
        r = self.job02()
        self.assertIn('implementation',blockers(r,new))
        r['commit'] = new
        self.assertEqual({'JOB-1','JOB-2','JOB-3','JOB-4','JOB-5','independent review','owner decision'},set(blockers(r,new)))

    def test_every_spec_file_is_registered_and_listed(self):
        from check import SPECS
        files = {'process/specs/'+p.name for p in Path('specs').glob('*.md')}
        self.assertEqual(files,{s for s in SPECS if s.startswith('process/specs/')})
        index = Path('../SPEC.md').read_text(encoding='utf8')
        for name in files:
            self.assertIn('('+name+')',index)

    def test_changed_spec_text_is_noticed(self):
        """Any edit to the agreed text blocks, wherever it is, and so does a checkout without the baseline."""
        import subprocess, tempfile
        from unittest import mock
        import check
        name = 'process/specs/X.md'
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.run(['git','-c','user.name=t','-c','user.email=t@example.com','-c','commit.gpgsign=false',*args],cwd=d,
                                      check=True,capture_output=True,text=True).stdout.strip()
            path = Path(d)/name
            path.parent.mkdir(parents=True)
            text = '# T\n\n## X v1\n\n1. X-1. Expect one.\n'
            path.write_text(text,encoding='utf8')
            git('init','-q')
            git('add','.')
            git('commit','-q','-m','spec')
            base = git('rev-parse','HEAD')[:12]
            with mock.patch.dict(check.SPECS,{name:(base,'X v1',{'X-1'})}):
                self.assertTrue(check.frozen(name,d))
                path.write_text(text+'\n## Notes\n\nLater.\n',encoding='utf8')
                self.assertTrue(check.frozen(name,d),'text outside the agreed section may change')
                path.write_text(text.replace('one','two'),encoding='utf8')
                self.assertFalse(check.frozen(name,d))
            with mock.patch.dict(check.SPECS,{name:('0'*12,'X v1',{'X-1'})}):
                self.assertFalse(check.frozen(name,d))
        self.assertFalse(check.frozen('unknown'))
