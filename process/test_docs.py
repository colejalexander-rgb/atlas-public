import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import docs

PAGE = "const a='Fetch now',b='Switch to '+name;"


class Docs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        subprocess.run(["git","init","-q",str(self.root)],check=True)
        limits = mock.patch.object(docs,"LIMITS",{"LONG.md":2000})
        limits.start()
        self.addCleanup(limits.stop)
        self.put("LONG.md","# Long\n\n## What is (next)?\n")
        self.put("docs/ai/HOST.md","# Host\n")
        self.put("atlas/page/a.js",PAGE)
        self.put("compose.yaml","    A: ${ATLAS_CHAT:-}   # \"on\" lets the chat ask, see HOST.md\n    B: ${ATLAS_OWNER_TOKEN:?set it}\n")
        self.put(docs.SWITCHES,docs.switches(self.root))

    def put(self,name,text):
        path = self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,"utf8")

    def wrong(self,name,text):
        self.put(name,text)
        return docs.problems(self.root)

    def test_good_documents_pass(self):
        self.assertEqual([],self.wrong("a.md","[x](LONG.md#what-is-next) [web](https://example.com/a/b.md) `[y](z)` atlas/page/a.js\n\n```\n[y](z) c/d.py\n```\n"))

    def test_a_lost_file_or_heading_is_named(self):
        self.assertIn("gone.md",self.wrong("a.md","[x](gone.md)")[0])
        self.assertIn("#gone",self.wrong("a.md","[x](LONG.md#gone)")[0])
        self.assertIn("gone.md",self.wrong("a.md","[x][y]\n\n[y]: gone.md")[0])
        self.assertIn("gone.svg",self.wrong("a.md",'<img alt="x" src="gone.svg">')[0])
        self.assertIn("../../etc",self.wrong("a.md","[x](../../etc)")[0])

    def test_a_second_heading_of_the_same_name_has_its_own_address(self):
        self.assertEqual({"one","one-1"},docs.anchors("# One\n\n```\n# Not a heading\n```\n\n## [One](x.md)\n"))

    def test_a_named_file_must_exist_except_in_a_spec(self):
        self.assertIn("atlas/gone.py",self.wrong("a.md","Run atlas/gone.py now.")[0])
        (self.root/"a.md").unlink()
        self.assertEqual([],self.wrong("docs/ai/specs/A-1.md","Run atlas/gone.py now."))
        self.assertIn("gone.md",self.wrong("docs/ai/specs/A-1.md","[x](gone.md)")[0])

    def test_a_closed_note_never_stops_a_renamed_file(self):
        self.assertEqual([],self.wrong("docs/ai/handoffs/a.md","[x](../../gone.py)"))
        self.assertEqual([],self.wrong("docs/ai/history/a.md","[x](../gone.py)"))

    def test_a_guide_names_only_what_the_page_has(self):
        guide = "docs/human/1-A.md"
        self.assertEqual([],self.wrong(guide,"**A heading.** Press **Fetch now**, then **Switch to ...**.\n- **Point:** text"))
        self.assertIn("**Fetch later**",self.wrong(guide,"Press **Fetch later**.")[0])

    def test_a_long_document_says_by_how_much(self):
        self.assertIn("1250 words, 50 more",self.wrong("a.md","word "*1250)[0])
        (self.root/"a.md").unlink()
        self.assertEqual([],self.wrong("LONG.md","word "*1250))

    def test_the_switches_follow_the_compose_files(self):
        text = docs.switches(self.root)
        self.assertIn('| ATLAS_CHAT | "on" lets the chat ask | off in compose.yaml |',text)
        self.assertIn("must be set in compose.yaml",text)
        self.assertIn("out of date",self.wrong("compose.yaml","    A: ${ATLAS_CHAT:-on}   # \"on\" lets the chat ask\n")[0])
        self.assertIn("| ATLAS_V2_KEY | A key | one in compose.yaml |",docs.switches(self.put("compose.yaml","    A: ${ATLAS_V2_KEY-one}   # a key\n") or self.root))
        self.assertIn("beside ATLAS_NEW",self.wrong("compose.yaml","    A: ${ATLAS_NEW:-}\n")[0])


if __name__=="__main__": unittest.main()
