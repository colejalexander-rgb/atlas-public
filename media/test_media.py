import hashlib, os, subprocess, sys, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
import media
from media import Refused, SamplePlayer, bring_in, index, play, savings

MP4 = b"\0\0\0\x18ftypisom"+b"synthetic"*100

class Imports(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.d = Path(d.name); self.q,self.lib = self.d/"q",self.d/"lib"
        (self.d/"in").mkdir()
    def file(self,name="Sample Film (2026).mp4",data=MP4):
        p = self.d/"in"/name; p.write_bytes(data); return p
    def bring(self,p,**kw): return bring_in(p,self.q,self.lib,**{"scan":lambda _:True,**kw})
    def refused(self,why,p,**kw):
        with self.assertRaisesRegex(Refused,why): self.bring(p,**kw)
        self.assertEqual(index(self.lib),{})
        self.assertFalse((self.lib/p.name).exists())

    def test_a_good_file_is_indexed_once(self):
        p = self.file()
        e = self.bring(p,size=len(MP4),sha256=hashlib.sha256(MP4).hexdigest().upper())
        self.assertEqual((e["title"],e["scanned"],list(self.q.iterdir())),("Sample Film (2026)",True,[]))
        with self.assertRaisesRegex(Refused,"already"): self.bring(p)
        self.assertEqual((self.lib/p.name).read_bytes(),MP4)
    def test_a_short_transfer_is_refused(self):
        self.refused("incomplete",self.file(data=MP4[:50]),size=len(MP4))
        self.refused("expected hash",self.file(data=MP4[:50]),sha256="0"*64)
    def test_a_file_still_arriving_is_refused(self):
        p = self.file()
        real = media.hashlib.sha256
        class Growing:
            def __init__(self): self.h,self.grown = real(),False
            def update(self,b):
                self.h.update(b)
                if not self.grown:
                    self.grown = True
                    with open(p,"ab") as f: f.write(b"more")
            def hexdigest(self): return self.h.hexdigest()
        with patch.object(media.hashlib,"sha256",Growing): self.refused("still arriving|changed",p)
    def test_wrong_kind_scanner_and_names(self):
        self.refused("do not match",self.file(data=b"MZ this is a program"))
        self.refused("rejected",self.file(),scan=lambda _:False)
        self.refused("no scanner",self.file(),scan=lambda _:None)
        self.refused("unsupported",self.file("run.exe"))
        self.refused("unsupported",self.file(".hidden.mp4"))
        link = self.d/"in"/"link.mp4"; link.symlink_to(self.file("real.mp4")); self.refused("ordinary",link)
    def test_unscanned_is_recorded_as_unscanned(self):
        self.assertFalse(self.bring(self.file(),scan=lambda _:None,allow_unscanned=True)["scanned"])
    def test_a_second_import_cannot_touch_the_first_copy(self):
        p = self.file()
        def scan(part):
            with self.assertRaises(Refused): bring_in(p,self.q,self.lib,scan=lambda _:False)
            return True
        self.assertEqual(self.bring(p,scan=scan)["size"],len(MP4))
        self.assertEqual((self.lib/p.name).read_bytes(),MP4)
        self.assertEqual(list(self.q.iterdir()),[])
    def test_a_file_too_large_to_scan_is_not_called_scanned(self):
        with patch.object(media,"SCANNABLE",10): self.assertIsNone(media.clamscan(self.file()))
    def scanned(self,out,code=1,name="Sample Film (2026).mp4"):
        p = self.file(name)
        said = types.SimpleNamespace(returncode=code,stdout=out.replace("PATH",str(p)).encode())
        with patch.object(media.subprocess,"run",lambda *a,**k:said): return media.clamscan(p)
    def test_only_the_signature_says_a_file_was_too_large(self):
        self.assertIsNone(self.scanned("PATH: Heuristics.Limits.Exceeded.MaxFileSize FOUND\n"))
        self.assertIs(False,self.scanned("PATH: Eicar-Test-Signature FOUND\n",name="Film Limits.Exceeded.mkv"))
        self.assertIs(False,self.scanned("/q/a: Heuristics.Limits.Exceeded.Max FOUND/x.mkv: Eicar-Test-Signature FOUND\n"))
        self.assertIs(False,self.scanned("PATH: Heuristics.Limits.Exceeded.MaxFileSize FOUND\nPATH: Eicar-Test-Signature FOUND\n"))
        self.assertIs(False,self.scanned("")); self.assertIs(False,self.scanned("",code=2)); self.assertTrue(self.scanned("PATH: OK\n",code=0))
    def test_a_killed_import_is_cleared_by_the_next_one(self):
        p = self.file()
        dying = "import os,sys;from media import bring_in;bring_in(*sys.argv[1:],scan=lambda _:os._exit(9))"
        for _ in range(2):
            self.assertEqual(subprocess.run([sys.executable,"-c",dying,str(p),str(self.q),str(self.lib)],cwd=Path(media.__file__).parent).returncode,9)
            self.assertEqual(len(list(self.q.iterdir())),1)
        self.bring(p); self.assertEqual(list(self.q.iterdir()),[])
    def test_clearing_leaves_a_running_import_alone(self):
        """The first import runs in another process and waits in its scan while a second one clears up."""
        p,other = self.file(),self.file("Other.mp4")
        waiting = "import sys;from media import bring_in;bring_in(*sys.argv[1:],scan=lambda _:print('scanning',flush=True) or bool(sys.stdin.readline()))"
        with subprocess.Popen([sys.executable,"-c",waiting,str(p),str(self.q),str(self.lib)],cwd=Path(media.__file__).parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as first:
            self.assertEqual(first.stdout.readline(),"scanning\n")
            self.bring(other)
            self.assertEqual([x.name.startswith(p.name) for x in self.q.iterdir()],[True])
            first.communicate("go\n")
        self.assertEqual(first.returncode,0); self.assertEqual((self.lib/p.name).read_bytes(),MP4)
        self.assertEqual(list(self.q.iterdir()),[])
    @unittest.skipUnless(media.fcntl,"Windows locks open files by itself")
    def test_a_drive_without_locks_still_imports_and_clears_nothing(self):
        self.q.mkdir(); (self.q/"Old.mkv.abcd1234.part").write_text("left behind")
        with patch.object(media.fcntl,"flock",side_effect=OSError("not supported")): self.bring(self.file())
        self.assertEqual([x.name for x in self.q.iterdir()],["Old.mkv.abcd1234.part"])
    def test_clearing_touches_only_its_own_leftovers(self):
        self.q.mkdir()
        (self.q/"notes.part").write_text("someone else's"); (self.q/"Film.mp4").write_text("not a part")
        (self.q/"Old.mkv.abcd1234.part").write_text("left behind")
        if os.name=="posix":
            (self.q/"Link.mp4.abcd1234.part").symlink_to(self.q/"Film.mp4"); os.mkfifo(self.q/"Pipe.mp4.abcd1234.part")
        self.bring(self.file())
        left = {x.name for x in self.q.iterdir()}
        self.assertNotIn("Old.mkv.abcd1234.part",left)
        self.assertEqual(left-{"Link.mp4.abcd1234.part","Pipe.mp4.abcd1234.part"},{"notes.part","Film.mp4"})
        if os.name=="posix": self.assertEqual(len(left),4)

class Play(unittest.TestCase):
    def test_exact_title_only_and_wake_is_checked_apart(self):
        tv = SamplePlayer(["Arrival","The Arrival"])
        self.assertEqual(play(tv,"arriv")["reason"],"not in the library")
        self.assertFalse(tv.awake)
        self.assertEqual(play(tv,"the arrival"),dict(awake=True,playing="The Arrival",reason=None))
        dead = SamplePlayer(["Arrival"],wakes=False)
        self.assertEqual(play(dead,"Arrival"),dict(awake=False,playing=None,reason="the screen did not wake"))
    def test_savings_count_only_cancellations(self):
        subs = [dict(monthly_cents=1500,cancelled_on="2026-12-01"),dict(monthly_cents=1200)]
        self.assertEqual(savings(subs,200),dict(monthly_saved_cents=1300,yearly_saved_cents=15600,still_possible_cents=1200))
        with self.assertRaises(ValueError): savings(subs,-1)
        self.assertEqual(savings([dict(monthly_cents=900,cancelled_on="2030-01-01")])["monthly_saved_cents"],0)

if __name__=="__main__": unittest.main()
