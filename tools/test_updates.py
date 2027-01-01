"""The check that no pinned version is left out of GitHub's update proposals (DEPS-01)."""
import tempfile, unittest
from pathlib import Path
from updates import gaps

SETTINGS = '''updates:
  - package-ecosystem: uv   # a note
    directories: ["/atlas"]
  - package-ecosystem: docker
    directories: ["/atlas", "/other"]
  - package-ecosystem: github-actions
    directories: ["/"]
'''


class Gaps(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.root = Path(folder.name)
        self.put(".github/dependabot.yml",SETTINGS); self.put(".github/workflows/verify.yml","- run: pip install -r atlas/requirements.txt\n")
        self.put("atlas/requirements.in","PyJWT==2.0\n"); self.put("atlas/requirements.txt","pyjwt==2.0\n    # via -r requirements.in\nidna==3.0 ; sys_platform == 'win32'\n")
        self.put("atlas/box.Dockerfile","FROM python:3.12\n")

    def put(self, name, text):
        path = self.root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(text,encoding="utf8")

    def test_nothing_missing(self):
        self.put("atlas/compose.yaml","services: {atlas: {build: .}}\n")   # Built here, so it pins nothing.
        self.put("atlas/compose.more.yaml","  more:\n    image: ${COMPOSE_PROJECT_NAME}-atlas   # the same one\n")
        self.assertEqual(gaps(self.root),[])

    def test_a_new_folder_is_named(self):
        for name,text,kind in (("tool/package.json","{}","npm"),("tool/Dockerfile","FROM x\n","docker"),("tool/compose.yaml","  a:\n    image: x:1\n","docker-compose"),
                               ("tool/compose.yml","services: {a: {image: 'x:1'}}\n","docker-compose"),
                               ("tool/compose.yaml","  a:\n    image: ${COMPOSE_PROJECT_NAME}-a\n  b:\n    image: x:1\n","docker-compose"),("tool/requirements.txt","a==1\n","uv"),
                               ("tool/pyproject.toml","","uv"),("tool/action.yml","","github-actions")):
            with self.subTest(kind):
                self.put(name,text); found = gaps(self.root); (self.root/name).unlink()
                self.assertEqual(len(found),1); self.assertIn("/tool pins something for "+kind+",",found[0])

    def test_a_package_pinned_in_a_command(self):
        for line in ("pip install -r atlas/requirements.txt tool==1.0","pip install \\\n    tool==1.0","npm install -g @maker/tool@1.0"):
            for name,start in ((".github/workflows/more.yml","- run: "),("atlas/box.Dockerfile","FROM python:3.12\nRUN ")):
                with self.subTest(line=line,name=name):
                    self.put(name,start+line+"\n"); self.assertEqual(len(gaps(self.root)),1); self.put(name,"\n")

    def test_an_image_in_a_workflow(self):
        self.put(".github/workflows/verify.yml","jobs:\n  a:\n    container: tool:1.0\n")
        self.assertEqual(len(gaps(self.root)),1)

    def test_a_list_that_was_not_made_again(self):
        self.put("atlas/requirements.in","PyJWT[crypto]==2.1\nnew-one==1.0\n")
        self.assertEqual(len(gaps(self.root)),2)


if __name__ == "__main__": unittest.main()
