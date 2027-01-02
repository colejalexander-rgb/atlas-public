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
        limits = mock.patch.object(docs,"LIMITS",{"docs/ai/LONG.md":2000})
        limits.start()
        self.addCleanup(limits.stop)
        self.put("docs/ai/LONG.md","# Long\n\n## What is (next)?\n")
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
        self.assertEqual([],self.wrong("docs/ai/a.md","[x](LONG.md#what-is-next) [web](https://example.com/a/b.md) `[y](z)` atlas/page/a.js\n\n```\n[y](z) c/d.py\n```\n"))

    def test_folder_links_use_forward_slashes(self):
        self.put("atlas/page/scripts/app.js","")
        said = self.wrong("docs/ai/a.md","[scripts](../../atlas/page/scripts/) [missing](../../atlas/page/missing/)")
        self.assertEqual(["docs/ai/a.md links to ../../atlas/page/missing/, which is not there"],said)

    def test_a_lost_file_or_heading_is_named(self):
        self.assertIn("gone.md",self.wrong("docs/ai/a.md","[x](gone.md)")[0])
        self.assertIn("#gone",self.wrong("docs/ai/a.md","[x](LONG.md#gone)")[0])
        self.assertIn("gone.md",self.wrong("docs/ai/a.md","[x][y]\n\n[y]: gone.md")[0])
        self.assertIn("gone.svg",self.wrong("docs/ai/a.md",'<img alt="x" src="gone.svg">')[0])
        self.assertIn("../../../etc",self.wrong("docs/ai/a.md","[x](../../../etc)")[0])

    def test_a_second_heading_of_the_same_name_has_its_own_address(self):
        self.assertEqual({"one","one-1"},docs.anchors("# One\n\n```\n# Not a heading\n```\n\n## [One](x.md)\n"))

    def test_a_named_file_must_exist_except_in_a_spec(self):
        self.assertIn("atlas/gone.py",self.wrong("docs/ai/a.md","Run atlas/gone.py now.")[0])
        (self.root/"docs/ai/a.md").unlink()
        self.assertEqual([],self.wrong("docs/ai/specs/A-1.md","Run atlas/gone.py now."))
        self.assertIn("gone.md",self.wrong("docs/ai/specs/A-1.md","[x](gone.md)")[0])

    def test_an_agreed_section_keeps_the_names_of_its_day(self):
        self.assertEqual([],self.wrong(docs.SPEC,"# S\n\n## OLD-1 v1\n\nRun atlas/gone.py now.\n"))
        self.assertIn("atlas/gone.py",self.wrong(docs.SPEC,"# S\n\n## OLD-1 v1\n\nText.\n\n## Now\n\nRun atlas/gone.py now.\n")[0])

    def test_a_closed_note_never_stops_a_renamed_file(self):
        self.assertEqual([],self.wrong("docs/ai/handoffs/a.md","[x](../../gone.py)"))

    def test_a_guide_names_only_what_the_page_has(self):
        guide = "docs/human/1-A.md"
        self.assertEqual([],self.wrong(guide,"**A heading.** Press **Fetch now**, then **Switch to ...**.\n- **Point:** text"))
        self.assertIn("**Fetch later**",self.wrong(guide,"Press **Fetch later**.")[0])

    def test_an_area_page_is_short_and_has_its_roles(self):
        said = self.wrong("docs/human/areas/Job-Search.md","x"*8001)
        self.assertIn("docs/human/areas/Job-Search.md has 8001 characters, 1 more than an area page holds. Shorten it",said)
        self.assertIn("docs/ai/roles/owner-job-search.md is missing",said)
        self.assertIn("docs/ai/roles/updater.md is missing",said)
        for role in ("owner-job-search",*docs.HELPERS): self.put(f"docs/ai/roles/{role}.md","# Role\n")
        self.assertEqual([],self.wrong("docs/human/areas/Job-Search.md","x"*8000))
        self.assertIn("docs/ai/roles/updater.md names Codex. A role file names no AI provider",self.wrong("docs/ai/roles/updater.md","Ask Codex."))

    def test_a_long_document_says_by_how_much(self):
        self.assertIn("1250 words, 50 more",self.wrong("docs/ai/a.md","word "*1250)[0])
        (self.root/"docs/ai/a.md").unlink()
        self.assertEqual([],self.wrong("docs/ai/LONG.md","word "*1250))

    def test_a_document_outside_docs_is_told_where_it_belongs(self):
        for name in ("README.md","AGENTS.md","CLAUDE.md",".github/pull_request_template.md",".github/ISSUE_TEMPLATE/a.md","docs/README.md","tools/template/files/SPEC.md","apps/README.md","apps/one/README.md"):
            self.assertEqual([],self.wrong(name,"word "*docs.LABEL),name)
        said = self.wrong("apps/one/README.md","word "*(docs.LABEL+1))
        self.assertEqual(1,len(said))
        self.assertIn("docs/ai",said[0])
        (self.root/"apps/one/README.md").unlink()
        for name in ("GOALS.md","apps/one/notes.md","docs.md","docs/loose.md","apps/GUIDE.MD","apps/guide.markdown",".github/notes.md"):
            said = self.wrong(name,"# Short\n")
            self.assertEqual([name+" is a document outside docs. Documents lie in docs/human for people and in docs/ai for assistants. Move it there"],said)
            (self.root/name).unlink()

    def test_a_ninth_folder_at_the_top_is_refused(self):
        for n in range(docs.FOLDERS-2): self.put(f"folder{n}/a.py","")      # beside docs and atlas
        self.assertEqual([],self.wrong(".github/a.yml",""))
        self.assertIn("1 more than its limit of 8",self.wrong("another/a.py","")[0])

    def test_all_of_docs_has_one_budget(self):
        with mock.patch.object(docs,"TOTAL",100):
            self.assertIn("more than its budget of 100",self.wrong("docs/ai/a.md","word "*200)[0])

    def test_a_spec_of_a_live_feature_is_to_be_deleted(self):
        self.assertIn("is live",self.wrong("docs/ai/specs/A-1.md","# A\n\n*State: installed.*\n")[0])
        self.assertEqual([],self.wrong("docs/ai/specs/A-1.md","# A\n\n*State: off.*\n\n## A-1 v1\n\n*State: installed.*\n"))

    def test_a_spec_may_still_link_to_a_deleted_spec(self):
        self.assertEqual([],self.wrong("docs/ai/specs/A-1.md","[x](B-2.md) [y](../specs/C-3.md#c)"))
        self.assertIn("B-2.md",self.wrong("docs/ai/a.md","[x](specs/B-2.md)")[0])

    def test_no_folder_for_old_pages(self):
        self.assertIn("folder for old pages",self.wrong("docs/ai/history/a.md","# A\n")[0])

    def test_nothing_retired_is_called_current(self):
        said = "Atlas runs on the owner's Windows desktop. The older app still reads it."
        self.assertEqual(2,len(self.wrong("docs/ai/a.md",said)))
        (self.root/"docs/ai/a.md").unlink()
        self.assertEqual([],self.wrong("docs/ai/setup/WAY-BACK.md",said))

    def test_code_without_its_page_is_named(self):
        self.assertIn("atlas/food.py",next(docs.unsaid(["atlas/food.py"])))
        self.assertEqual([],list(docs.unsaid(["atlas/food.py","docs/ai/apps/FOOD.md","atlas/test_food.py","atlas/app.py"])))

    def test_the_switches_follow_the_compose_files(self):
        text = docs.switches(self.root)
        self.assertIn('| ATLAS_CHAT | "on" lets the chat ask | off in compose.yaml |',text)
        self.assertIn("must be set in compose.yaml",text)
        self.assertIn("out of date",self.wrong("compose.yaml","    A: ${ATLAS_CHAT:-on}   # \"on\" lets the chat ask\n")[0])
        self.assertIn("| ATLAS_V2_KEY | A key | one in compose.yaml |",docs.switches(self.put("compose.yaml","    A: ${ATLAS_V2_KEY-one}   # a key\n") or self.root))
        self.assertIn("beside ATLAS_NEW",self.wrong("compose.yaml","    A: ${ATLAS_NEW:-}\n")[0])


if __name__=="__main__": unittest.main()
