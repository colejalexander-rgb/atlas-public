"""ARCHITECTURE.md finding 3. An Atlas module is named once, in app.MODULES. Forgetting it fails here, not on an old database."""
import ast, importlib, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from fastapi import APIRouter
import app

HERE = Path(__file__).parent
OWN = {"app","core"}   # app.py sets these two up by name, ahead of the others
HOW = "Add its name to MODULES in atlas/app.py"

def offers(path):
    """What a file defines itself: tables, a router, both or neither. Read, not run."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = {"tables"} if any(isinstance(n,ast.FunctionDef) and n.name=="tables" for n in tree.body) else set()
    calls = (n.func for n in ast.walk(tree) if isinstance(n,ast.Call))
    if any(getattr(f,"id",getattr(f,"attr",None))=="APIRouter" for f in calls): found.add("router")
    return found
def forgotten(folder,named):
    return sorted(p.stem for p in Path(folder).glob("*.py") if p.stem not in OWN and p.stem not in named and offers(p))

class Modules(unittest.TestCase):
    def test_every_module_is_named(self):
        self.assertEqual([],forgotten(HERE,app.MODULES),HOW)
    def test_each_is_named_once_and_has_something_to_set_up(self):
        self.assertEqual(len(set(app.MODULES)),len(app.MODULES))
        self.assertEqual([],[n for n in app.MODULES if not offers(HERE/f"{n}.py")])
    def test_every_router_is_served(self):
        # Also catches a router under another name, which naming the module alone would not serve.
        served = list(app.app.openapi()["paths"])
        for name in app.MODULES:
            for router in [v for v in vars(importlib.import_module(name)).values() if isinstance(v,APIRouter)]:
                for route in router.routes: self.assertTrue(any(p.endswith(route.path) for p in served),f"{name}: {route.path} is not served")
    def test_a_forgotten_module_is_found(self):
        with tempfile.TemporaryDirectory() as d:
            for name,text in dict(rooms="def tables(c): pass",doors="import fastapi\nrouter = fastapi.APIRouter()",
                                  named="def tables(c): pass",helper="def other(): pass").items(): (Path(d)/f"{name}.py").write_text(text)
            self.assertEqual(["doors","rooms"],forgotten(d,["named"]))
    def test_a_database_is_not_opened_before_its_tables_are_known(self):
        """core.py starts without app.py, which alone knows every module. A database opened then would lack tables."""
        with tempfile.TemporaryDirectory() as d:
            done = subprocess.run([sys.executable,"-B","-W","ignore","-c","import core\nwith core.store(): pass"],cwd=HERE,env={**os.environ,"ATLAS_DB":d+"/x.db"},capture_output=True,text=True)
            self.assertIn("RuntimeError: The database was opened before its tables were known",done.stderr); self.assertEqual([],os.listdir(d))

if __name__=="__main__": unittest.main()
