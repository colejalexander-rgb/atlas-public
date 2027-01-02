"""SPEED-05: what the day's picks and the search rules keep in memory is never old, and gives the answers it gave before. Every record is made up."""
import json, sqlite3, unittest
from unittest.mock import patch
import core, job_day, job_list, job_store, storage
from adapters.jobsearch import gate
from api_case import ApiCase
import test_job_day as day_tests
from test_job_day import TODAY, fit, id, many
from test_job_search import own

class Kept(ApiCase):
    begin,send,finish,about,decide,undo,hold,day,picks = (getattr(day_tests.Day,n) for n in ("begin","send","finish","about","decide","undo","hold","day","picks"))
    def setUp(self):
        super().setUp(); self.hold(postings=many(1,2,3),ratings=[fit(1,40,family="shop"),fit(2,60,family="shop"),fit(3,50,family="shop")]); self.settings(own())
    def settings(self,given):
        revision = self.get("owner","job-search/settings")["revision"]; self.ok("owner","job-search/settings",revision=revision,settings=json.dumps(given))
    def looks(self): return self.get("owner","job-search/looks")
    def counted(self,module,name):
        """How often the program calls it from here on."""
        asked = []; real = getattr(module,name)
        p = patch.object(module,name,lambda *a,**k:(asked.append(a),real(*a,**k))[1]); p.start(); self.addCleanup(p.stop)
        return asked
    def test_read_once_until_a_job_is_written(self):
        """KEEP-1. Writes to other tables keep the list. A write of this program to a job table, and of another program to any, do not."""
        built = self.counted(job_list,"shown")
        self.assertEqual([2,3,1],self.picks()); self.assertEqual([2,3,1],self.picks()); self.looks(); self.assertEqual(1,len(built),"it is kept")
        self.ok("owner","tasks",id="t",title="Something else"); self.picks(); self.assertEqual(1,len(built),"another part of Atlas was written")
        self.decide(2,status="passed",reasons=[]); before = len(built)                  # deciding reads for itself
        self.assertEqual([3,1],self.picks()); self.picks(); self.assertEqual(before+1,len(built),"read once after the decision")
        self.undo(2); self.assertEqual([2,3,1],self.picks())
        with core.store() as c: c.execute("UPDATE job_ratings SET rank=99 WHERE id=?",(id(1),))      # as a fetch writes, without a request
        self.assertEqual([1,2,3],self.picks())
    def test_another_program(self):
        """KEEP-1. At once after a write of this program, so that the file's time says nothing."""
        self.assertEqual([2,3,1],self.picks())
        for n,rank in enumerate((70,30,71,31,72,32)):
            self.ok("owner","tasks",id=f"t{n}",title="Something else"); self.sql("UPDATE job_ratings SET rank=? WHERE id=?",rank,id(1))
            self.assertEqual([1,2,3] if rank>60 else [2,3,1],self.picks(),rank)
        self.sql("UPDATE job_ratings SET rank=99 WHERE id=?",id(3)); self.ok("owner","tasks",id="last",title="A write of this program right after"); self.assertEqual(3,self.picks()[0])
    def test_another_program_as_a_write_ends(self):
        """KEEP-1. Between the commit of a write of this program and the note of it."""
        self.assertEqual([2,3,1],self.picks()); real = storage._wrote
        with patch.object(storage,"_wrote",lambda tables:(real(tables),self.sql("UPDATE job_ratings SET rank=99 WHERE id=?",id(1)))):
            self.ok("owner","tasks",id="t",title="Something else")
        self.assertEqual([1,2,3],self.picks())
    def test_the_file_is_another(self):
        """KEEP-1. A database that took this one's place is read."""
        self.picks(); other = self.path+".new"
        with sqlite3.connect(self.path) as a, sqlite3.connect(other) as b: a.backup(b); b.execute("UPDATE job_ratings SET rank=99 WHERE id=?",(id(1),))
        __import__("os").replace(other,self.path); self.assertEqual([1,2,3],self.picks())
    def test_where_nothing_can_be_told(self):
        built = self.counted(job_list,"shown")
        with patch.object(storage,"unchanged_since",lambda *a:None): self.picks(); self.picks()
        self.assertEqual(2,len(built))
    def test_changed_settings(self):
        """KEEP-1 and KEEP-3. A title is searched once while the title settings stay."""
        asked = self.counted(gate,"title_exclusion"); job_day._titles = (None,{})
        self.picks(); self.looks(); self.picks(); self.assertEqual(["Seed Packer"],[a[0] for a in asked])
        given = own(); given["titles"]["exclude"] = [r"\bpacker\b"]; given["titles"]["families"] = {"other":["gardener"]}; given["titles"]["exclude_unless_in_lane"] = []; given["titles"]["in_lane"] = []; given["titles"]["context"] = []
        self.settings(given); d = self.day(); self.assertEqual(([],dict(limit_title=3)),(d["picks"],d["left_out"])); self.assertEqual(2,len(asked))
        self.settings(own()); self.assertEqual([2,3,1],self.picks())
    def test_the_same_answers(self):
        """KEEP-2. With the list kept and read anew, also after it was sorted, cut and added to by earlier answers."""
        self.decide(3,status="shortlisted"); self.decide(2,status="applied")
        asks = [TODAY+f"&size=5&sort={s}" for s in ("best","pay","drive","newest")]+[TODAY+"&size=1&start=1",TODAY+"&size=5&industry=1",TODAY+"&size=5&role=1","job-search/looks","job-search/looks/answers"]
        with patch.object(storage,"unchanged_since",lambda *a:None): anew = [self.get("owner",a) for a in asks]
        for _ in range(2): self.assertEqual(anew,[self.get("owner",a) for a in asks])
    def test_what_the_list_is_read_from(self):
        """KEEP-1. Only tables whose names begin with job_, which is what is watched."""
        read = set()
        with core.store(False) as c:
            c.set_authorizer(lambda action,name,*_:(read.add(name) if action==sqlite3.SQLITE_READ else None,sqlite3.SQLITE_OK)[1])
            job_list.shown(c); job_day.facts(c); c.set_authorizer(None)
        self.assertTrue(read and all(t.startswith("job_") for t in read-{"json_each"}),read)

if __name__=="__main__": unittest.main()
