"""Give Atlas the private settings its finance figures need, then read them back and compare.

  python ledger_settings.py FILE                 check the file. Changes nothing
  python ledger_settings.py FILE --url ADDRESS   store it in the Atlas at that address, in place of what it held

FILE has the form of apps/finance/owner.sample.json with the owner's own words in it. docs/ai/apps/FIGURES.md says what each one
does. Keep the file out of Git, where apps/finance/owner.json is ignored. The address has to be https, or this computer.
The owner's sign-in comes from ATLAS_OWNER_TOKEN, so it is not in the command. Only a count is printed, never a word.
Where Node is installed, the file is first tried on apps/finance/figures.js, and refused if a part of it could not be used.
"""
import argparse, json, os, shutil, subprocess, sys, uuid
from pathlib import Path
import httpx
import ledger_shape as shape
from ledger_import import address, sign_in
from ledger_shape import Problem

FIGURES = Path(__file__).resolve().parent.parent/"apps/finance/figures.js"
TRY = """const {figures}=require(process.argv[1]);let t='';process.stdin.on('data',d=>t+=d).on('end',()=>{
try{const f=figures({'finance-data':{accounts:{},transactions:{}}},JSON.parse(t),{now:new Date()});console.log(JSON.stringify(f.refused.length?{refused:f.refused[0]}:{missing:f.missing}))}catch(e){console.log(JSON.stringify({refused:e.message}))}})"""

def read(path):
    try: text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError,UnicodeDecodeError) as error: raise Problem(f"The file cannot be read: {type(error).__name__}") from None
    try: return shape.load(text)
    except Problem as why: raise Problem(f"The file {why}") from None
def tried(given):
    """What figures.js says about these settings: the names still missing, or None without Node."""
    if not (node := shutil.which("node")) or not FIGURES.is_file(): return None
    done = subprocess.run([node,"-e",TRY,str(FIGURES)],input=json.dumps(given),capture_output=True,text=True,encoding="utf-8",timeout=60)
    try: said = json.loads(done.stdout)
    except ValueError: return None
    if "refused" in said: raise Problem("These settings cannot be used. "+said["refused"])
    return said["missing"]
def send(given,http,token):
    head = {"Authorization":"Bearer "+token}
    r = http.post("/v1/ledger/settings",headers=head,json=dict(request_id=str(uuid.uuid4()),settings=shape.write(given)))
    try: said = r.json()
    except ValueError: said = {}
    if r.status_code!=200: raise Problem("Atlas refused: "+(said["detail"] if isinstance(said,dict) and isinstance(said.get("detail"),str) else f"status {r.status_code}"))
    try: back = shape.load(http.get("/v1/ledger/settings",headers=head).json()["settings"])
    except (Problem,ValueError,KeyError,TypeError,httpx.HTTPError): back = None
    if back is None or not shape.same(back,given): raise Problem("Stored, but not verified. Run it again")
    return said["settings"]

def main(argv=None):
    p = argparse.ArgumentParser(description="Give Atlas the private settings of the finance figures")
    p.add_argument("file"); p.add_argument("--url")
    chosen = p.parse_args(argv)
    try:
        given = read(chosen.file); missing = tried(given)
        if missing is None: print("Not tried on figures.js, because Node is not here. The Finance page says if a setting cannot be used")
        else: print("figures.js accepts these settings. "+("Still missing: "+", ".join(missing) if missing else "None is missing"))
        if not chosen.url: print("Nothing was stored. Give --url to store them"); return 0
        with httpx.Client(base_url=address(chosen.url),timeout=60,trust_env=False) as http: n = send(given,http,sign_in())
    except httpx.InvalidURL: print("That is not an address",file=sys.stderr); return 1
    except httpx.HTTPError as error: print(f"Atlas did not answer: {type(error).__name__}. Run it again, storing twice does no harm",file=sys.stderr); return 1
    except Problem as error: print(error,file=sys.stderr); return 1
    print(f"Stored {n} settings and read them back")
    return 0

if __name__=="__main__": sys.exit(main())
