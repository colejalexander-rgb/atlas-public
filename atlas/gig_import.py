"""Bring the older GigCheck app's records into Atlas, then read every one back and compare.

  python gig_import.py COPY.sqlite                 read the copy and say what is in it. Changes nothing
  python gig_import.py COPY.sqlite --url ADDRESS   import into the Atlas at that address

Use a finished copy, never the file of a running app. That file is called local.sqlite, so a file of that name is
refused. The copy is only read. The address has to be https, or this computer. The owner's sign-in comes from
ATLAS_OWNER_TOKEN, so it is not in the command. Only counts and shift IDs are printed, never an amount.
Running it again adds nothing. Settings already changed in Atlas stay, unless --replace-settings is given.
"""
import argparse, json, os, sqlite3, sys, urllib.parse, uuid
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import httpx

ROW = {"id","day","platform","gross","miles","minutes","rate","net"}
PREFS = {"hourly","costPerMile","extraMiles"}
LIVE = "local.sqlite"

class Problem(Exception): pass

def hundredths(value,what):
    """12.5 as 1250. Decimal reads the number as it was written, so nothing is rounded without saying so."""
    if isinstance(value,bool) or not isinstance(value,(int,float)): raise Problem(f"{what} is not a number")
    n = Decimal(str(value))*100
    if not n.is_finite() or n!=n.to_integral_value(): raise Problem(f"{what} has more than two decimals")
    return int(n)

def shift(n,key,data):
    where = f"Shift {n} ({key})"
    try: row = json.loads(data)
    except (TypeError,ValueError): raise Problem(f"{where} cannot be read") from None
    if not isinstance(row,dict) or not ROW<=set(row)<=ROW|{"start"}: raise Problem(f"{where} does not have the expected fields")
    if row["id"]!=key: raise Problem(f"{where} is stored under another ID")
    # Atlas trims text, so such a row would not come back as it went in.
    if any(isinstance(v,str) and v!=v.strip() for v in row.values()): raise Problem(f"{where} has a space before or after a value")
    return dict(id=key,day=row["day"],start=row.get("start"),platform=row["platform"],minutes=row["minutes"],gross_cents=hundredths(row["gross"],where+" pay"),
        miles100=hundredths(row["miles"],where+" miles"),rate_cents=hundredths(row["rate"],where+" rate"),net_cents=hundredths(row["net"],where+" result"))

def preferences(data):
    try: p = json.loads(data)
    except (TypeError,ValueError): raise Problem("The settings cannot be read") from None
    if not isinstance(p,dict) or not PREFS<=set(p)<=PREFS|{"goal","vehicle"}: raise Problem("The settings do not have the expected fields")
    v = p.get("vehicle")
    if v is not None and (not isinstance(v,dict) or set(v)!={"gas","mpg","maintenance","depreciation"}): raise Problem("The vehicle does not have the expected fields")
    # The older app shows $500 until a weekly goal is saved.
    return dict(hourly_cents=hundredths(p["hourly"],"The hourly target"),cost_cents=hundredths(p["costPerMile"],"The cost per mile"),
        extra100=hundredths(p["extraMiles"],"The extra miles"),goal_cents=hundredths(p.get("goal",500),"The weekly goal"),
        vehicle=v and dict(gas_cents=hundredths(v["gas"],"Gas"),mpg100=hundredths(v["mpg"],"MPG"),upkeep_cents=hundredths(v["maintenance"],"Upkeep"),wear_cents=hundredths(v["depreciation"],"Depreciation")))

def read(path):
    """The copy's records in Atlas's units."""
    path = Path(path)
    if not path.is_file(): raise Problem("There is no file at that path")
    if path.name.lower()==LIVE: raise Problem(f"{LIVE} is the running app's own file name. Make a copy with the app's own backup, or give a finished copy another name")
    beside = [path.name+end for end in ("-wal","-journal") if Path(str(path)+end).exists()]
    if beside: raise Problem(f"{beside[0]} is beside the file, so an app may be using it or the copy is not finished. Make a copy with the app's own backup")
    try: data = path.read_bytes(); again = path.read_bytes()
    except OSError as error: raise Problem(f"The file cannot be read: {error.strerror or type(error).__name__}") from None
    if not data: raise Problem("The file is empty")
    if data!=again: raise Problem("The file is being changed, so it is not a finished copy")
    # Bytes 18 and 19 say that newer changes may be in a second file, which a copy can miss without a sign.
    if data[:16]==b"SQLite format 3\0" and 2 in data[18:20]: raise Problem("The copy may lack the newest changes. Make a copy with the app's own backup")
    try:
        # From memory: the file is neither locked nor written, and what is checked here is what is imported.
        with closing(sqlite3.connect(":memory:")) as c:
            c.deserialize(data)
            if c.execute("PRAGMA integrity_check").fetchone()!=("ok",): raise Problem("The copy is damaged")
            rows = c.execute("SELECT id,data FROM shifts ORDER BY rowid").fetchall()
            saved = c.execute("SELECT data FROM prefs WHERE id=1").fetchone()
    except sqlite3.Error as error: raise Problem(f"This is not a GigCheck file: {error}") from None
    return dict(shifts=[shift(n,*row) for n,row in enumerate(rows,1)],settings=preferences(saved[0]) if saved else None)

def differences(given,here,settings=None):
    """What Atlas holds that is not what the copy holds. Removed shifts are still held."""
    held = {r["id"]:r for r in (*here["shifts"],*here["removed"])}
    out = [f"Shift {n} ({r['id']}) "+("is missing" if r["id"] not in held else "differs") for n,r in enumerate(given["shifts"],1) if held.get(r["id"])!=r]
    ids = {r["id"] for r in given["shifts"]}
    gone = {r["id"] for r in here["removed"]}
    if [r["id"] for r in here["shifts"] if r["id"] in ids]!=[r["id"] for r in given["shifts"] if r["id"] not in gone]: out.append("The shifts are in another order")
    if settings in ("imported","same") and {k:v for k,v in here["settings"].items() if k!="revision"}!=given["settings"]: out.append("The settings differ")
    return out

def bring(given,http,token,replace=False):
    """Import and compare. http is anything with httpx's get and post."""
    head = {"Authorization":"Bearer "+token}
    def answer(r):
        try: said = r.json()
        except ValueError: raise Problem(f"That address does not answer like Atlas: status {r.status_code}") from None
        if r.status_code==200:
            if not isinstance(said,dict) or "settings" not in said: raise Problem("That address does not answer like Atlas")
            return said
        why = said.get("detail") if isinstance(said,dict) else None
        why = why or f"status {r.status_code}"
        raise Problem(f"Atlas refused: {why}")
    done = answer(http.post("/v1/gig/import",headers=head,json=dict(request_id=str(uuid.uuid4()),records=json.dumps(given),replace_settings=replace)))
    here = answer(http.get("/v1/gig/shifts",headers=head))
    if wrong := differences(given,here,done["settings"]): raise Problem("Atlas does not hold the same records:\n"+"\n".join(wrong[:20]))
    ids = {r["id"] for r in given["shifts"]}
    return dict(done,removed=sum(r["id"] in ids for r in here["removed"]))

def safe(url):
    """The owner's sign-in and the records must not cross the network in the clear."""
    try: parts = urllib.parse.urlsplit(url); parts.port
    except ValueError: return False
    return bool(parts.hostname) and (parts.scheme=="https" or (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")))

def main(argv=None):
    p = argparse.ArgumentParser(description="Bring the older GigCheck app's records into Atlas")
    p.add_argument("copy"); p.add_argument("--url"); p.add_argument("--replace-settings",action="store_true")
    chosen = p.parse_args(argv)
    try:
        given = read(chosen.copy)
        print(f"The copy holds {len(given['shifts'])} shifts and "+("saved settings" if given["settings"] else "no saved settings"))
        if not chosen.url: print("Nothing was imported. Give --url to import"); return 0
        if not safe(chosen.url): raise Problem("The address has to start with https://, or with http://localhost on this computer")
        token = os.environ.get("ATLAS_OWNER_TOKEN","")
        if not token: raise Problem("Set ATLAS_OWNER_TOKEN to the owner's sign-in first")
        with httpx.Client(base_url=chosen.url,timeout=60,trust_env=False) as http: done = bring(given,http,token,chosen.replace_settings)
    except httpx.InvalidURL: print("That is not an address",file=sys.stderr); return 1
    except httpx.HTTPError as error: print(f"Atlas did not answer: {type(error).__name__}. Run it again, nothing is counted twice",file=sys.stderr); return 1
    except Problem as error: print(error,file=sys.stderr); return 1
    print(f"{done['added']} added, {done['already']} already there. Every shift matches")
    if done["removed"]: print(f"{done['removed']} of them were removed in Atlas and count in no total there")
    print(dict(imported="The settings were imported and match",same="The settings match",none="The copy holds no saved settings",
        kept="THE SETTINGS DIFFER. Atlas kept its own. Give --replace-settings to take the copy's")[done["settings"]])
    return 0

if __name__=="__main__": sys.exit(main())
