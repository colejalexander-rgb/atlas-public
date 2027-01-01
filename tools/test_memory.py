"""MEM-02. Start-up, disagreements, corrections, restores and writes whose answer was lost. Disposable text only."""
import re, unittest
import memory as m

MAIN = '83f6c2ff3060'+'0'*28
# How the project documents read on 28 December 2026, cut to their status lines. No links or personal topics.
BRIEF = """Atlas project brief
Revision 6 • 28 December 2026 • Project ATLAS
Current state • Working plan v9 governs. Pull requests 1 to 10 are merged into main at 1b39be6.
Next • Run python verify.py --browser on main.
Roadmap addition: Development-Roadmap.md working plan v8 adds track R."""
PROJECTS = """# 07 — Active Projects
## Development
28 December 2026 • Atlas PRs 1–11 merged. PR 11 reviewed at 3a74167d5f72 and merged at 83f6c2ff3060. No deployment.
## Shared memory
Use roadmap v11 in PR 11 for stabilization. The revision 6 brief references historical v9."""
JOURNAL = """# 09 — Session Journal
[atlas-p0-20261228] 2026-12-28 ChatGPT • Atlas PR 11 b5bd4da18feb.
[atlas-merge11-20261228] 2026-12-28 ChatGPT • PR 11 merged at 83f6c2ff3060. No deployment."""

def handoff(title,key,created,base=6):
    return dict(title=title,created=created,revisionId='1',format='native',
                text=f'Project: ATLAS\n\nBase: {base}\n\nID: {key}\n\nEvidence: tests: passed\n\nNext: review')

def drive(text): return re.sub(r'([\\\[\]_#~*])',r'\\\1',text)


class Folder:
    """The Docs a session may read, with a revision guard on the journal."""
    def __init__(self,**change):
        self.docs = {m.START:'\n'.join((m.PROJECTS,m.DECISIONS,m.JOURNAL)),m.PROJECTS:PROJECTS,m.DECISIONS:'Recorded choices',
                     m.JOURNAL:JOURNAL,m.BRIEF:BRIEF,**change}
        self.notes = [handoff('Claude-Handoff-10','claude-handoff-10-20261228','2026-12-28T19:28Z'),
                      handoff('Atlas-Handoff-PR11','atlas-merge11-20261228','2026-12-28T19:29Z')]
        self.revision,self.form,self.writes = 1,'native',0
    def read(self,name):
        doc = self.docs.get(name)
        if isinstance(doc,Exception): raise doc
        if not isinstance(doc,str): return doc
        return dict(text=drive(doc) if self.form=='drive' else doc,revisionId=str(self.revision),format=self.form)
    def append(self,name,text,revision):
        if revision!=str(self.revision): raise RuntimeError('requiredRevisionId mismatch')
        self.docs[name] += text; self.revision += 1; self.writes += 1
    def resume(self,main=MAIN): return m.resume(self.read,lambda: self.notes,main)
    def journal(self): return self.read(m.JOURNAL)
    def publish(self,p,append=None): return m.publish(self.read,append or self.append,p,p,'w','w')


class StartUp(unittest.TestCase):
    """MEM-2."""
    def test_reads_decisions_and_the_newest_handoff(self):
        for form in ('native','drive'):
            f = Folder(); f.form = form
            with self.subTest(form):
                got = f.resume()
                self.assertEqual(list(got['documents']),[m.PROJECTS,m.DECISIONS,m.JOURNAL,m.BRIEF])
                self.assertEqual(got['handoff']['title'],'Atlas-Handoff-PR11'); self.assertEqual(f.writes,0)
    def test_reports_what_really_disagreed_on_28_december(self):
        self.assertEqual(Folder().resume()['warnings'],[
            'Atlas Project Brief says main is 1b39be6. GitHub says 83f6c2ff3060. Trust GitHub.',
            'Plan versions differ: Atlas Project Brief says v9, 07 — Active Projects says v11. Use ROADMAP-STATUS.md on main and propose a correction.'])
    def test_agreeing_documents_give_no_warning(self):
        f = Folder(**{m.BRIEF:'Revision 6 • today\nWorking plan v11 governs. Merged into main at 83f6c2f.'})
        self.assertEqual(f.resume()['warnings'],[])
        self.assertIn('GitHub main was not checked',f.resume(None)['warnings'][0])
        self.assertEqual(len(f.resume('a'*40)['warnings']),2)
    def test_stale_or_unlisted_handoff(self):
        f = Folder(); f.notes.append(handoff('Claude-Handoff-11','claude-handoff-11','2026-12-28T19:50Z',base=5))
        said = f.resume()['warnings']
        self.assertIn('Claude-Handoff-11 was written for brief revision 5. The brief says 6.',said)
        self.assertIn('Claude-Handoff-11 has no pointer in 09 — Session Journal.',said)
        f.notes[-1]['text'] += '\nID: another'
        self.assertIn('Claude-Handoff-11 is not in the five-field handoff format. Read it in full.',f.resume()['warnings'])
        f.notes = []
        self.assertIn('No handoff was found in the project folder.',f.resume()['warnings'])
    def test_every_unusable_source_is_named_at_once(self):
        doc = dict(text='x',revisionId='1',format='native')
        f = Folder(**{m.PROJECTS:None,m.DECISIONS:[doc,doc],m.JOURNAL:PermissionError(),m.BRIEF:dict(doc,format='markdown')})
        f.notes[0]['created'] = f.notes[1]['created']
        with self.assertRaises(m.Recovery) as caught: f.resume()
        steps = caught.exception.steps
        for name,word in ((m.PROJECTS,'not found'),(m.DECISIONS,'found 2 times'),(m.JOURNAL,'could not be read'),(m.BRIEF,'native or drive'),('Handoffs','same date')):
            with self.subTest(name): self.assertEqual(1,sum(s.startswith(name) and word in s for s in steps),steps)
        self.assertEqual(len(steps),5)
    def test_a_missing_index_or_entry_stops_first(self):
        for change,word in (({m.START:TimeoutError()},'could not be read'),({m.START:m.PROJECTS+'\n'+m.JOURNAL},m.DECISIONS)):
            with self.subTest(word), self.assertRaisesRegex(m.Recovery,word): Folder(**change).resume()
        f = Folder()
        def refused(): raise PermissionError
        with self.assertRaisesRegex(m.Recovery,'could not be listed'): m.resume(f.read,refused,MAIN)
        f.docs[m.PROJECTS] = [f.read(m.PROJECTS)]
        self.assertTrue(f.resume(),'A list with one document is that document')


class Writing(unittest.TestCase):
    """MEM-3. Repeated keys, Windows paths, escapes, two writers and stale revisions are also in test_process.py."""
    def test_correct_and_restore_name_the_earlier_entry(self):
        for form in ('native','drive'):
            f = Folder(); f.form = form
            with self.subTest(form):
                note = m.correct(f.journal(),'fix-1','2026-12-28','atlas-merge11-20261228','Merged at 83f6c2ff3060 from C:\\Folders\\x_y')
                self.assertEqual(f.publish(note),'recorded'); self.assertEqual(f.publish(note),'duplicate')
                self.assertEqual(f.publish(m.restore(f.journal(),'back-1','2026-12-29','atlas-merge11-20261228')),'recorded')
                self.assertTrue(f.docs[m.JOURNAL].startswith(JOURNAL))
                self.assertEqual(m.entry(f.journal(),'back-1'),'Restores atlas-merge11-20261228: ChatGPT • PR 11 merged at 83f6c2ff3060. No deployment.')
    def test_an_unknown_or_repeated_earlier_entry_is_refused(self):
        f = Folder(); f.docs[m.JOURNAL] += '\n[twice] 2026-12-01 a\n[twice] 2026-12-02 b'
        for prior in ('missing','twice'):
            with self.subTest(prior):
                with self.assertRaisesRegex(ValueError,'in the journal'): m.restore(f.journal(),'n','2026-12-28',prior)
                with self.assertRaisesRegex(ValueError,'in the journal'): m.correct(f.journal(),'n','2026-12-28',prior,'x')
        self.assertEqual(f.publish(m.propose(f.journal(),'twice','2026-12-01','a')),'conflict'); self.assertEqual(f.writes,0)
    def test_a_full_length_entry_can_be_restored(self):
        f = Folder(); self.assertEqual(f.publish(m.propose(f.journal(),'long','2026-12-28','x'*1500)),'recorded')
        self.assertEqual(f.publish(m.restore(f.journal(),'back','2026-12-29','long')),'recorded')
        self.assertEqual(m.entry(f.journal(),'back'),'Restores long: '+'x'*1500)
        with self.assertRaises(ValueError): m.propose(f.journal(),'more','2026-12-28','x'*1501)
    def test_an_entry_without_a_date_is_refused_not_cut(self):
        f = Folder(); f.docs[m.JOURNAL] += '\n[undated] ChatGPT merged PR 11\n[short] text'
        for prior in ('undated','short'):
            with self.subTest(prior), self.assertRaisesRegex(ValueError,'no date'): m.restore(f.journal(),'n','2026-12-28',prior)
    def test_a_lost_answer_is_checked_before_any_retry(self):
        f = Folder(); note = m.propose(f.journal(),'new','2026-12-28','text')
        def lost(*args): f.append(*args); raise TimeoutError
        self.assertEqual(f.publish(note,lost),'recorded')
        self.assertEqual(f.publish(note),'duplicate'); self.assertEqual(f.writes,1)
        def never(*args): raise TimeoutError
        with self.assertRaises(TimeoutError): f.publish(m.propose(f.journal(),'other','2026-12-28','text'),never)
        self.assertEqual(f.writes,1)
    def test_a_write_that_harms_earlier_text_is_reported(self):
        def replaces(name,text,revision): f.docs[name] = text
        def twice(name,text,revision): f.docs[name] += text+text
        def silent(name,text,revision): pass
        for bad in (replaces,twice,silent):
            f = Folder()
            with self.subTest(bad.__name__), self.assertRaisesRegex(RuntimeError,'Verify journal'):
                f.publish(m.propose(f.journal(),'new','2026-12-28','text'),bad)

if __name__=='__main__': unittest.main()
