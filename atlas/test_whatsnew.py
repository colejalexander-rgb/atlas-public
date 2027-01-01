"""NEWS-01. What is new: one entry for what the owner has not seen, closed once for every device."""
import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import whatsnew

class Notes(unittest.TestCase):
    def test_every_note_of_this_version_is_valid(self):
        for path in whatsnew.FOLDER.iterdir():
            with self.subTest(path.name): whatsnew.read(path)
    def test_a_bad_note_is_named(self):
        good = dict(title="T",text="X")
        with tempfile.TemporaryDirectory() as d:
            for name,body in (("news.json",good),("2027-13-01-a.json",good),("2027-01-01-a.json",dict(title="T")),
                              ("2027-01-01-b.json",dict(good,more=1)),("2027-01-01-c.json",dict(good,title="x"*61)),("2027-01-01-d.json",dict(good,text="a\nb"))):
                path = Path(d)/name; path.write_text(json.dumps(body),encoding="utf-8")
                with self.subTest(name),self.assertRaises(ValueError): whatsnew.read(path)
            (Path(d)/"2027-01-02-ok.json").write_text(json.dumps(good),encoding="utf-8")
            with patch.object(whatsnew,"FOLDER",Path(d)): self.assertEqual(["2027-01-02-ok.json"],list(whatsnew.notes()))

class News(ApiCase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.folder = Path(folder.name)
        p = patch.object(whatsnew,"FOLDER",self.folder); p.start(); self.addCleanup(p.stop)
    def write(self,name,title): (self.folder/f"{name}.json").write_text(json.dumps(dict(title=title,text="Said.")),encoding="utf-8")
    def look(self): return self.ok("owner","whats-new/look")["entries"]
    def shown(self,entries): return [([n["title"] for n in e["notes"]],e["closed"]) for e in entries]

    def test_one_entry_newest_first_and_closed_once(self):
        self.assertEqual([],self.look())
        self.write("2027-01-01-a","A"); self.write("2027-01-02-b","B")
        first = self.look(); self.assertEqual([(["B","A"],False)],self.shown(first)); self.assertEqual(first,self.look())
        for _ in range(2): after = self.ok("owner","whats-new/close",upto=first[0]["id"])["entries"]
        self.assertEqual([(["B","A"],True)],self.shown(after))
        self.write("2027-01-03-c","C"); self.assertEqual([(["C"],False),(["B","A"],True)],self.shown(self.look()))
    def test_closing_leaves_what_came_after(self):
        self.write("2027-01-01-a","A"); first = self.look()[0]["id"]
        self.write("2027-01-02-b","B"); self.look()
        after = self.ok("owner","whats-new/close",upto=first)["entries"]
        self.assertEqual([(["B"],False),(["A"],True)],self.shown(after))
    def test_an_older_version_lists_only_its_own(self):
        self.write("2027-01-01-a","A"); self.look(); self.write("2027-01-02-b","B"); self.look()
        (self.folder/"2027-01-02-b.json").unlink(); self.assertEqual([(["A"],False)],self.shown(self.look()))
        self.write("2027-01-02-b","B"); self.assertEqual(2,len(self.look()),"it is not told as a new one")
    def test_only_the_owner(self):
        self.scoped("phone","read","task")
        self.refused(403,"phone","whats-new/look"); self.refused(403,"phone","whats-new/close",upto=1)

if __name__=="__main__": unittest.main()
