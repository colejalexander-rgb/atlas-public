"""Bring the older Burble app's settings and list of drop zones into Atlas, then read them back and compare.

  python burble_import.py --settings burble-settings.json --places dropzones.json                 check both. Changes nothing
  python burble_import.py --settings burble-settings.json --places dropzones.json --url ADDRESS   import into the Atlas at that address
  python burble_import.py --places dropzones.json --url ADDRESS                                   only the list. The settings in Atlas stay

burble-settings.json comes from the older page itself: Manage dropzones, then Export settings, in the browser that holds
the settings. dropzones.json is a copy of the file in the older app's web folder. Both are only read. The address has to
be https, or this computer. The owner's sign-in comes from ATLAS_OWNER_TOKEN, so it is not in the command. Only counts
and the names of fields are printed. Running it again changes nothing. What was changed in Atlas stays, unless
--replace is given.
"""
import argparse, json, os, sys, urllib.parse, uuid
from pathlib import Path
import httpx

WISHES = ("minimumCeilingFt","maximumWindKt","maximumPrecipChance","minimumVisibilitySm")
WEATHER = ("homeLat","homeLon","maxDistanceMi","preferences","hiddenDzIds","dzOverrides")
PLACE = {"name","dzId","lat","lon","state","geoConfidence"}

USUAL = 250

class Problem(Exception): pass

def load(path,what):
    path = Path(path)
    if not path.is_file(): raise Problem(f"There is no file with the {what} at that path")
    try: data = path.read_bytes(); again = path.read_bytes()
    except OSError as error: raise Problem(f"The file with the {what} cannot be read: {error.strerror or type(error).__name__}") from None
    if data!=again: raise Problem(f"The file with the {what} is being changed, so it is not a finished copy")
    def unknown(text): raise ValueError
    try: return json.loads(data.decode("utf-8-sig"),parse_constant=unknown)
    except (ValueError,RecursionError): raise Problem(f"The file with the {what} is empty, damaged or not finished") from None

def settings(d):
    """The older page's export in Atlas's shape. Atlas checks every value, so only the shape is checked here."""
    if not isinstance(d,dict) or d.get("version")!=1 or not isinstance(d.get("boards"),list) or not isinstance(d.get("weather"),dict): raise Problem("This is not a file from Export settings")
    w = d["weather"]
    if missing := [k for k in WEATHER if k not in w]: raise Problem("The settings lack "+", ".join(missing))
    if not isinstance(w["preferences"],dict) or not all(k in w["preferences"] for k in WISHES): raise Problem("The settings lack a preference")
    if w["homeLat"] is None or w["homeLon"] is None: raise Problem("The settings hold no home position. Enter it in the older app, save and export again")
    if d.get("columns") not in ("1","2","3"): raise Problem("The settings have an unknown number of columns")
    if not isinstance(w["dzOverrides"],dict) or not all(isinstance(o,dict) for o in w["dzOverrides"].values()): raise Problem("The corrected positions cannot be read")
    new = {k:w[k] for k in ("homeLat","homeLon","maxDistanceMi","hiddenDzIds")}
    # As the older app: any other distance counted as 250.
    if type(new["maxDistanceMi"]) in (int,float) and not 25<=new["maxDistanceMi"]<=1000: new["maxDistanceMi"] = USUAL
    # An older version kept more in the same place. The older page's own import leaves that out too.
    new.update(preferences={k:w["preferences"][k] for k in WISHES},boards=d["boards"],columns=int(d["columns"]),
        dzOverrides={k:dict(dict(label=None,icaoId=None),**o) for k,o in w["dzOverrides"].items()})
    return new
def places(d):
    if not isinstance(d,list) or not d: raise Problem("The list of drop zones is empty or not a list")
    for n,p in enumerate(d,1):
        if not isinstance(p,dict) or not {"name","dzId"}<=set(p)<=PLACE: raise Problem(f"Drop zone {n} does not have the expected fields")
    return [{k:v for k,v in p.items() if v is not None} for p in d]
def read(settings_path,places_path):
    if settings_path is None: return dict(places=places(load(places_path,"drop zones")),distance_changed=False)
    raw = load(settings_path,"settings"); new = settings(raw)
    return dict(settings=new,places=places(load(places_path,"drop zones")),distance_changed=new["maxDistanceMi"]!=raw["weather"]["maxDistanceMi"])

def tidy(value):
    """Atlas trims the ends of a text. Nothing else may differ."""
    if isinstance(value,str): return value.strip()
    if isinstance(value,list): return [tidy(v) for v in value]
    return {k:tidy(v) for k,v in value.items()} if isinstance(value,dict) else value

def bring(given,http,token,replace=False):
    """Import and compare. http is anything with httpx's get and post."""
    head = {"Authorization":"Bearer "+token}
    def answer(r):
        try: said = r.json()
        except ValueError: raise Problem(f"That address does not answer like Atlas: status {r.status_code}") from None
        if r.status_code==200:
            if not isinstance(said,dict) or not {"settings","places"}<=set(said): raise Problem("That address does not answer like Atlas")
            return said
        why = said.get("detail") if isinstance(said,dict) else None
        raise Problem("Atlas refused: "+(why if isinstance(why,str) else f"status {r.status_code}"))
    alone = "settings" not in given
    if alone: given = dict(given,settings=answer(http.get("/v1/burble",headers=head))["settings"])   # handed back as they are, so nothing changes
    done = answer(http.post("/v1/burble/import",headers=head,json=dict(request_id=str(uuid.uuid4()),settings=json.dumps(given["settings"]),places=json.dumps(given["places"]),replace=replace)))
    if alone and done["settings"]!="same": raise Problem("The settings were changed in Atlas at the same moment. Look at them on the page")
    here = answer(http.get("/v1/burble",headers=head))
    if wrong := [k for k in ("settings","places") if done[k]!="kept" and here[k]!=tidy(given[k])]: raise Problem(f"Atlas does not hold the same {' and '.join(wrong)}")
    return {k:done[k] for k in ("settings","places") if not (alone and k=="settings")}

def safe(url):
    """The owner's sign-in and the settings must not cross the network in the clear."""
    try: parts = urllib.parse.urlsplit(url); parts.port
    except ValueError: return False
    return bool(parts.hostname) and (parts.scheme=="https" or (parts.scheme=="http" and parts.hostname in ("127.0.0.1","localhost")))

def main(argv=None):
    p = argparse.ArgumentParser(description="Bring the older Burble app's settings and drop zones into Atlas")
    p.add_argument("--settings"); p.add_argument("--places",required=True); p.add_argument("--url"); p.add_argument("--replace",action="store_true")
    chosen = p.parse_args(argv)
    try:
        given = read(chosen.settings,chosen.places)
        s = given.get("settings")
        if s is None: print(f"The file holds a list of {len(given['places'])} drop zones. The settings in Atlas stay as they are")
        else: print(f"The files hold {len(s['boards'])} boards, {len(s['hiddenDzIds']) if isinstance(s['hiddenDzIds'],list) else 0} hidden, {len(s['dzOverrides'])} corrected positions and a list of {len(given['places'])} drop zones")
        if given["distance_changed"]: print(f"The distance is outside 25 to 1,000 miles. The older app used {USUAL} then, so {USUAL} is taken")
        if not chosen.url: print("Nothing was imported. Give --url to import. Atlas checks each value then"); return 0
        if not safe(chosen.url): raise Problem("The address has to start with https://, or with http://localhost on this computer")
        token = os.environ.get("ATLAS_OWNER_TOKEN","")
        if not token: raise Problem("Set ATLAS_OWNER_TOKEN to the owner's sign-in first")
        with httpx.Client(base_url=chosen.url,timeout=60,trust_env=False) as http: done = bring(given,http,token,chosen.replace)
    except httpx.InvalidURL: print("That is not an address",file=sys.stderr); return 1
    except httpx.HTTPError as error: print(f"Atlas did not answer: {type(error).__name__}. Run it again, a second run changes nothing",file=sys.stderr); return 1
    except Problem as error: print(error,file=sys.stderr); return 1
    for what,how in done.items():
        print(f"The {what} "+dict(imported="were imported and match",same="were already there and match",kept="DIFFER. Atlas kept its own. Give --replace to take the copy's")[how])
    print("Delete both files now. They say where you jump" if s else "Delete the copy of the list now")
    return 0

if __name__=="__main__": sys.exit(main())
