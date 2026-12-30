"""Bring the older finance app's records into Atlas, then read every one back and compare.

  python ledger_import.py FOLDER                 check a copy and say what is in it. Changes nothing
  python ledger_import.py FOLDER --url ADDRESS   import into the Atlas at that address

FOLDER is a finished copy of the older app's data folder, made while that app was closed. It is only read. Only the
six record files are opened. Everything else is named and left closed, so sign-ins, keys and bank connections are
never read. What a bank connection said about itself is left out of the record files too.
The address has to be https, or this computer. The owner's sign-in comes from ATLAS_OWNER_TOKEN, so it is not in the
command. Only counts are printed, never an amount, a name, a description or a transaction ID.
The same copy again adds nothing. A newer copy is refused, unless --replace is given to take it in place of the first.
A copy without a file, account or transaction where Atlas holds them is refused either way. Any other section it empties
is named, before the copy is sent and after it is stored.
"""
import argparse, os, re, sys, urllib.parse, uuid
from pathlib import Path
import httpx
import ledger_shape as shape
from ledger_shape import FILES, RECORDS, Problem
from screen import visible

# The older app fills these in from its own code when they were never saved, so a copy without them does not hold them.
BUILT_IN = ("employerMatch","reimbursementBelow","autoWorkTravel","sourceInstitution")

def read(folder):
    """The record files of a finished copy, the names of everything else, which stays closed, and what was left out of the files."""
    folder = Path(folder)
    if not folder.is_dir(): raise Problem("There is no folder at that path")
    if (roaming := os.environ.get("APPDATA")) and folder.resolve().parent==Path(roaming).resolve(): raise Problem("This is where apps keep their own data. Close the older app, copy its folder somewhere else and give the copy")
    names = sorted(p.name for p in folder.iterdir())
    if "lockfile" in names: raise Problem("The older app was open when this was copied, or is open now. Close it and copy again")
    if any(n.endswith(".tmp") for n in names): raise Problem("A file was half saved when this was copied. Close the older app and copy again")
    if RECORDS+".json" not in names: raise Problem(f"The folder has no {RECORDS}.json")
    here = [f for f in FILES if f+".json" in names]
    try: data = [[(folder/(f+".json")).read_bytes() for f in here] for _ in range(2)]
    except OSError as error: raise Problem(f"A file cannot be read: {error.strerror or type(error).__name__}") from None
    if data[0]!=data[1]: raise Problem("A file is being changed, so this is not a finished copy")
    files = {}
    for file,content in zip(here,data[0]):
        try: files[file] = shape.load(content.decode())
        except UnicodeDecodeError: raise Problem(f"{file}.json is not readable text") from None
        except Problem as why: raise Problem(f"{file}.json {why}") from None
    files,left = shape.leave_out(files)
    shape.lay(files)
    plain = lambda name:visible(name).encode("ascii","backslashreplace").decode()      # any screen can show it
    return files,[plain(n)+("/" if (folder/n).is_dir() else "") for n in names if n not in {f+".json" for f in FILES}],left

def remarks(files,closed,left):
    """What the owner should know about this copy, in counts and field names."""
    records,settings = files[RECORDS],files.get("analysis-settings",{})
    out = [f"Left out and not opened: {', '.join(closed) or 'nothing'}. Sign-ins, keys and bank connections are never carried over"]
    if left: out.append("Left out of the record files: "+", ".join(f"{n} {name}" for name,n in left.items()))
    if absent := [f for f in FILES if f not in files]: out.append("Not in this copy: "+", ".join(absent))
    if n := sum(t["accountId"] not in records["accounts"] for t in records["transactions"].values()): out.append(f"{n} transactions belong to an account that is not in the copy")
    if n := sum(id not in records["transactions"] for id in files.get("transaction-overrides",{})): out.append(f"{n} edits belong to a transaction that is not in the copy. They are kept")
    profile = settings.get("profile") if isinstance(settings.get("profile"),dict) else {}
    if absent := [f for f in BUILT_IN if f not in profile]: out.append("The older app uses a value from its own code for: "+", ".join(absent)+". Save its setup page once and copy again, or Atlas will not have them")
    return out

def warnings(files,http,token):
    """What --replace would empty, asked before anything is sent."""
    try: now = shape.load(http.get("/v1/ledger/records",headers={"Authorization":"Bearer "+token}).json()["records"]); return sum(shape.emptied(now,files),[])
    except httpx.HTTPError: raise
    except Exception: raise Problem("Atlas did not say what it holds now, so nothing was sent. Check the address and the sign-in") from None
UNKNOWN = "Nobody knows whether Atlas stored the records, because its answer {}. Run it again, nothing is counted twice"
def bring(files,http,token,replace=False):
    """Import and compare. http is anything with httpx's get and post."""
    head = {"Authorization":"Bearer "+token}
    def said(r):
        try: return r.json() if isinstance(r.json(),dict) else {}
        except (ValueError,RecursionError): return {}
    try: r = http.post("/v1/ledger/import",headers=head,json=dict(request_id=str(uuid.uuid4()),records=shape.write(files),replace=replace))
    except (httpx.ConnectError,httpx.ConnectTimeout): raise      # nothing was sent
    except httpx.HTTPError as error: raise Problem(UNKNOWN.format(f"was lost: {type(error).__name__}")) from None
    done = said(r); why = done.get("detail")
    if r.status_code in (400,401,403,404,409,413,422,503) and why: raise Problem(f"Atlas refused: {why if isinstance(why,str) else f'status {r.status_code}'}")
    if r.status_code!=200 or done.get("result") not in ("imported","replaced","same") or not isinstance(done.get("changes"),list): raise Problem(UNKNOWN.format(f"cannot be read: status {r.status_code}"))
    try: wrong = shape.differences(files,shape.load(said(http.get("/v1/ledger/records",headers=head))["records"]))
    except Exception as error: raise Problem(f"Stored, but not verified. Run it again. Reading back failed: {type(error).__name__}") from None      # whatever went wrong, the records are in
    if wrong: raise Problem("Stored, but not verified. Run it again. Atlas does not hold the same records:\n"+"\n".join(wrong))
    return done

def safe(url):
    """The owner's sign-in and the records must not cross the network in the clear."""
    try: parts = urllib.parse.urlsplit(url); parts.port
    except ValueError: return False
    return bool(parts.hostname) and (parts.scheme=="https" or (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")))

def address(url):
    if not safe(url): raise Problem("The address has to start with https://, or with http://localhost on this computer")
    return url
def sign_in():
    token = os.environ.get("ATLAS_OWNER_TOKEN","")
    if not token: raise Problem("Set ATLAS_OWNER_TOKEN to the owner's sign-in first")
    if not re.fullmatch("[!-~]+",token): raise Problem("ATLAS_OWNER_TOKEN holds a space or a character that a sign-in cannot have. Copy the owner's sign-in again")
    return token

def main(argv=None):
    p = argparse.ArgumentParser(description="Bring the older finance app's records into Atlas")
    p.add_argument("folder"); p.add_argument("--url"); p.add_argument("--replace",action="store_true")
    chosen = p.parse_args(argv)
    try:
        files,closed,left = read(chosen.folder)
        rows,_ = shape.lay(files)
        print("The copy holds "+", ".join(f"{len(r)} {name}" for name,r in rows.items() if r))
        for line in remarks(files,closed,left): print(line)
        if not chosen.url: print("Nothing was imported. Give --url to import"); return 0
        url,token = address(chosen.url),sign_in()
        with httpx.Client(base_url=url,timeout=120,trust_env=False) as http:
            if chosen.replace and (lost := warnings(files,http,token)): print("This copy empties what Atlas holds: "+", ".join(lost))
            done = bring(files,http,token,chosen.replace)
    except httpx.InvalidURL: print("That is not an address",file=sys.stderr); return 1
    except httpx.HTTPError as error: print(f"Atlas did not answer: {type(error).__name__}. Nothing was sent",file=sys.stderr); return 1
    except Problem as error: print(error,file=sys.stderr); return 1
    if done["result"]=="replaced": print("Taken in place of the copy Atlas held. Before this: "+", ".join(map(str,done["changes"])))
    if done.get("emptied"): print("Emptied: "+", ".join(map(str,done["emptied"])))
    print(dict(imported="Imported.",replaced="Replaced.",same="Atlas already held this copy. Nothing was added.")[done["result"]]+" Every record was read back and matches")
    return 0

if __name__=="__main__": sys.exit(main())
