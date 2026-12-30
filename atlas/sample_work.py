"""A disposable repository and a scripted worker for it. The first attempt is wrong on purpose."""
import os, subprocess, sys
from pathlib import Path

TEST = """import unittest
from followup import add
class Test(unittest.TestCase):
    def test_same_request_twice(self):
        saved = []
        add(saved, 'r1'); add(saved, 'r1')
        self.assertEqual(saved, ['r1'])
if __name__ == '__main__': unittest.main()
"""
WRONG = "def add(saved, request):\n    saved.append(request)\n"
RIGHT = "def add(saved, request):\n    if request not in saved:\n        saved.append(request)\n"
EXPLAINED = "def add(saved, request):\n    \"\"\"A repeated request is ignored, so a retry never adds a second reminder.\"\"\"\n    if request not in saved:\n        saved.append(request)\n"

def make(folder):
    folder = Path(folder)
    folder.mkdir(parents=True)
    git = lambda *a: subprocess.run(["git","-C",str(folder),"-c","user.name=Sample","-c","user.email=sample@example.invalid",*a],check=True,capture_output=True)
    (folder/"followup.py").write_text("def add(saved, request):\n    raise NotImplementedError\n")
    (folder/"test_followup.py").write_text(TEST)
    git("init","-q","-b","main"); git("config","atlas.disposable","true")
    git("add","."); git("commit","-qm","Sample starting point")
    return folder

if __name__=="__main__":
    if sys.argv[1:2]==["make"]: print(make(sys.argv[2]))
    else:
        first = os.environ["ATLAS_ATTEMPT"]=="1"
        Path("followup.py").write_text(WRONG if first else RIGHT)
        print("Scripted worker wrote", "the version with the bug" if first else "the fixed version")
