"""REF-1. The page is one document again when its parts are joined, and no part is left out."""
import re, shutil, subprocess, unittest
from pathlib import Path
import page_parts

HERE = Path(page_parts.__file__).parent

class Parts(unittest.TestCase):
    def test_every_file_has_a_place_in_the_page(self):
        """A part whose name has no number in front would be left out without a word."""
        held = [p.relative_to(HERE/"page").as_posix() for p in (HERE/"page").rglob("*") if p.is_file()]
        self.assertGreater(len(held),20)
        named = re.compile(r"libraries\.json|style/\d{3}-[a-z-]+\.css|script/\d{3}-[a-z-]+\.js")
        self.assertEqual([],[n for n in held if not named.fullmatch(n)])
        page = page_parts.joined()
        for name in held:
            if name!="libraries.json": self.assertIn((HERE/"page"/name).read_text(encoding="utf-8"),page,name)

    def test_each_part_ends_its_last_line(self):
        """Without it the next part would go on in the same line, perhaps inside a comment."""
        for p in (HERE/"page").rglob("*-*.*"): self.assertTrue(p.read_bytes().endswith(b"\n"),p.name)

    def test_one_style_block_and_one_script(self):
        """The page's script is allowed by its hash, so there can only be one."""
        page = page_parts.joined()
        for tag in ("<style>","</style>","<script>","</script>"): self.assertEqual(1,page.count(tag),tag)
        for mark in ("/*STYLE*/","/*SCRIPT*/"): self.assertNotIn(mark,page)

    def test_no_two_functions_have_one_name(self):
        """The later one would take the place of the earlier without a word."""
        names = [n for p in (HERE/"page/script").glob("*.js") for n in re.findall(r"^(?:async )?function (\w+)",p.read_text(encoding="utf-8"),re.M)]
        self.assertEqual([],sorted({n for n in names if names.count(n)>1}))

    def test_every_token_is_used(self):
        page = page_parts.joined()
        self.assertEqual([],[t for t in sorted(set(re.findall(r"[{;](--[a-z-]+):",page))) if "var("+t not in page])

    @unittest.skipUnless(shutil.which("node") and (HERE/"page_parts.cjs").is_file(),"Node or its file is not here, as in the image")
    def test_the_checks_in_node_read_the_same_page(self):
        said = subprocess.run(["node",str(HERE/"page_parts.cjs")],capture_output=True,check=True).stdout
        self.assertEqual(page_parts.joined(),said.decode("utf-8"))

    @unittest.skipUnless(shutil.which("node"),"Node is not here, as in the image")
    def test_each_part_of_the_script_can_be_read_alone(self):
        """A part is never cut inside a function, so a mistake is reported in its own file."""
        for p in sorted((HERE/"page/script").glob("*.js")):
            done = subprocess.run(["node","--check",str(p)],capture_output=True,text=True)
            self.assertEqual(0,done.returncode,done.stderr)

if __name__=="__main__": unittest.main()
