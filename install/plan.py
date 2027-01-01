"""Turn the facts from Start-AtlasPlan.ps1 into an ordered plan that is safe to share. Reads only.

  plan.py -                      facts on standard input, plan on standard output
  plan.py coverage FILE APP...   run on a Linux host: does the backup settings file include each app that moved there?

Exit codes: 0 ready for a Docker rehearsal, 10 something blocks it or is unknown, 1 the facts could not be read.
"""
import json, re, sys
from pathlib import Path

GB = 1024**3
FREE_GB,PORT,MAX_HOURS = 20,8876,48
OURS = ("atlas-review_state","atlas-sandbox_state")
CANNOT_KNOW = ["Whether a backup restores: only a restore proves it","Whether E: is healthy inside: read its SMART data with the maker's tool",
    "Whether the backup password you saved is the right one: the restore test proves it","Battery, charger, heat and power recovery",
    "Whether the phone can reach Atlas","Which program is allowed to write each database"]

def table(x): return x if isinstance(x,dict) else {}
def rows(x): return x if isinstance(x,list) else [x] if isinstance(x,dict) else []
def count(x): return x if isinstance(x,int) and not isinstance(x,bool) and x>=0 else None
def version(tool):
    v = re.match(r"\d+(\.\d+){0,3}",str(table(tool).get("version") or ""))
    return v[0] if table(tool).get("present") is True and v else None

def plan(facts):
    """Checks in the order to work through them. Every text is written here: nothing from the computer is repeated but numbers."""
    f,out = table(facts),[]
    def add(id,state,reason,next="",needed=True): out.append(dict(id=id,state=state,reason=reason,next=next,needed=needed))
    got = table(f.get("collected")); tools = table(f.get("tools")); owner = table(f.get("owner")); docker = table(got.get("docker"))

    for name,why,get in (("git","It proves which version you install.","Install Git for Windows."),("python","The checks run on it.","Install Python 3.12 from python.org."),
                         ("node","Two of the checks run on it.","Install Node 24 from nodejs.org.")):
        v = version(tools.get(name))
        if not v: add(name,"blocked",f"{name.capitalize()} did not answer. {why}",get)
        elif name=="python" and tuple(map(int,v.split(".")[:2]))<(3,12): add(name,"blocked",f"Python {v} is too old.",get)
        else: add(name,"ready",f"{name.capitalize()} {v} answers.")

    c = table(f.get("checkout")); dirty = count(c.get("dirty_entries"))
    if c.get("status")!="observed" or dirty is None: add("checkout","unknown","This folder could not be read as a Git checkout.","Clone Atlas again into a new folder outside every existing app.")
    elif dirty: add("checkout","blocked",f"{dirty} files here differ from the reviewed version.","Do not clean it up. Clone Atlas into another new folder and run the plan there.")
    else: add("checkout","ready",f"Clean, at {(re.match('[0-9a-f]{12}',str(c.get('head'))) or ['an unread commit'])[0]}.","Compare this with the reviewed commit.")

    if not version(tools.get("docker")): add("docker","blocked","Docker did not answer.","Install or start Docker Desktop, then run this again.")
    elif docker.get("status")!="observed": add("docker","unknown","Docker is installed, but its engine did not answer or is not this computer's own.","Start Docker Desktop and unset DOCKER_HOST and DOCKER_CONTEXT. Do not force another engine.")
    else: add("docker","ready",f"The local engine answers, with {len(rows(docker.get('containers')))} containers. They are left alone.")
    v = version(tools.get("compose"))
    add("compose","ready",f"Docker Compose {v} answers.") if v else add("compose","blocked","Docker Compose did not answer.","Update Docker Desktop.")

    ports = table(f.get("listening"))
    if ports.get("status")!="observed": add("port","unknown",f"Could not tell whether port {PORT} is free.","Run the plan again. If this repeats, look in Resource Monitor, Network.")
    elif PORT in [count(p) for p in rows_any(ports.get("ports"))]: add("port","blocked",f"Port {PORT} is already in use.","Find out what uses it before stopping anything. It may be an earlier Atlas.")
    else: add("port","ready",f"Port {PORT} is free.")

    disks = {str(d.get("letter")).upper():d for d in rows(f.get("storage")) if isinstance(d,dict)}
    # Docker Desktop keeps images and volumes on the system drive unless it was moved.
    for id,letter,what in dict.fromkeys((("space","C","The system drive"),("checkout_space",str(f.get("checkout_drive")).upper(),"The checkout's drive"))):
        if id=="checkout_space" and letter=="C": continue
        d = table(disks.get(letter)); free = count(d.get("free_bytes"))
        if free is None: add(id,"unknown",f"{what}'s free space could not be read.",f"Check it by hand. It needs {FREE_GB} GB.")
        elif free<FREE_GB*GB: add(id,"blocked",f"{what} has {free//GB} GB free and needs {FREE_GB}.","Free some space yourself. Never delete a Docker volume to do it.")
        elif d.get("health")!="Healthy": add(id,"blocked",f"Windows does not call {what.lower()} healthy.","Stop and back up what is on it first.")
        else: add(id,"ready",f"{what} has {free//GB} GB free.")

    e,said = table(got.get("e_drive")),owner.get("e_drive")
    good = e.get("health")=="Healthy" and e.get("disk_health")=="Healthy" and e.get("disk_read_only") is False and e.get("disk_offline") is False
    if said=="NotUsed": add("e_drive","ready","You said nothing new will be stored on E:.","Keep to that until roadmap C3 is closed.")
    elif good and said=="Checked": add("e_drive","ready","Windows reports E: healthy and you said you read its SMART data.")
    elif good: add("e_drive","blocked","Windows reports E: healthy, but that is only a basic check.","Read its SMART data, then add -EDrive Checked. Or add -EDrive NotUsed.")
    else: add("e_drive","blocked" if e else "unknown","E: could not be read." if not e else "Windows does not report E: as healthy and writable.","Do not repair it. Copy off what matters, then add -EDrive NotUsed.")

    projects = [table(p) for p in rows(got.get("projects"))]; seen = [p for p in projects if p.get("status")=="observed"]
    gits = [table(p.get("git")) for p in seen]; edited = sum(bool(count(g.get("dirty_entries"))) for g in gits); unread = sum(g.get("status")!="observed" for g in gits)
    if not projects or not seen: add("projects","unknown","No known project folder was found.","Give the real folders with -ProjectRoot.")
    else: add("projects","note",f"{len(seen)} project folders found, {edited} with unsaved Git changes, {unread} without readable Git.","Save those changes in their own repositories before any of these apps is moved. Nothing here touches them.",False)
    if any(re.search(r"(?i)[\\/]controller$",str(p.get("root"))) for p in seen): add("controller","note","The retired controller is still here.","Leave it alone and do not reuse it.",False)

    dbs = [table(d) for d in rows(f.get("databases"))]; n = sum(count(d.get("databases")) or 0 for d in dbs); busy = sum(count(d.get("with_unmerged_writes")) or 0 for d in dbs)
    if not dbs: add("databases","unknown","No project folder could be searched for databases.","Find each app's database before moving that app.",False)
    else: add("databases","note",f"{n} databases found near the top of those folders, {busy} still being written to.","Others may be deeper or inside Docker volumes. Use each app's own export, never a plain file copy while it runs.",False)
    v = table(f.get("docker_volumes")); names = [x for x in rows_any(v.get("names")) if isinstance(x,str)]
    if v.get("status")!="observed": add("volumes","unknown","Docker volumes could not be listed.","Start Docker Desktop and run this again.")
    elif any(x in OURS for x in names): add("volumes","blocked","An Atlas volume from an earlier run exists.","Keep it. Decide whether it matters before a rehearsal uses the same project name.")
    else: add("volumes","ready",f"{len(names)} volumes exist and none is Atlas's. Leave them all.")

    b = table(f.get("backup")); hours = b.get("newest_copy_hours")
    if b.get("status")!="present": add("backup_folder","blocked" if b.get("status") in ("missing","not_given") else "unknown",
        {"missing":"The backup folder is missing or its drive is not connected.","not_given":"No backup folder was named."}.get(b.get("status"),"The backup folder could not be read."),
        "Connect the drive, or make an empty folder on a healthy internal drive that is not E:, then add -BackupFolder. docs/ai/setup/SETUP.md step 12 shares it later." if b.get("status") in ("missing","not_given")
        else "Once docs/ai/setup/SETUP.md step 12 has locked it, only an administrator can read it. Run the plan in an administrator window.")
    elif str(b.get("drive")).upper()=="E" and said!="Checked": add("backup_folder","blocked","The backup folder is on E:, whose health is not settled.","Choose another internal drive.")
    elif str(b.get("drive")).upper() not in disks: add("backup_folder","unknown","The backup folder is there, but not which internal drive it is on.","Give its full path with the drive letter, such as D:\\AtlasBackup, without links or a network path.")
    else: add("backup_folder","ready","The backup folder is there.")
    if b.get("status")=="present":
        if not isinstance(hours,(int,float)) or isinstance(hours,bool): add("backup_age","note","No encrypted copy was found in it yet.","Expected until the first encrypted backup.",False)
        elif not 0<=hours<=MAX_HOURS: add("backup_age","blocked",f"The newest copy is {int(hours)} hours old. The limit is {MAX_HOURS}.","Find out why backups stopped before changing anything.")
        else: add("backup_age","ready",f"The newest copy is {int(hours)} hours old.")
    if owner.get("backup_password_saved") is True: add("backup_password","ready","You said the backup password is in your password manager.")
    else: add("backup_password","blocked","You have not confirmed that the backup password is saved.","Make a long random one in your password manager now, then add -BackupPasswordSaved. docs/ai/setup/SETUP.md step 12 uses it. Never type it here.")
    s = table(f.get("share")); others = count(s.get("other_open_shares"))
    if s.get("status")=="missing": add("backup_share","note","The backup share does not exist yet.","Only a Linux host needs it. Make it with docs/ai/setup/SETUP.md step 12.",False)
    elif s.get("status")!="observed" or others is None: add("backup_share","unknown","Who can open the backup share could not be read.","Run Get-SmbShareAccess AtlasBackup in an administrator window.",False)
    elif s.get("only_backup_account") is not True: add("backup_share","blocked","Accounts other than atlas-backup can open the backup share.","Remove them. The copies are encrypted, but anyone with access could delete them.")
    elif others: add("backup_share","blocked",f"{others} other shared folders are open to every account, so the backup account can open them too.","Restrict or stop sharing them.")
    else: add("backup_share","ready","Only the backup account can open the backup share.")

    services = {str(x.get("Name")).lower():x.get("Status") for x in rows(got.get("service_presence")) if isinstance(x,dict)}
    up = lambda n: services.get(n) in ("Running",4)
    add("remote_access","note",f"Tailscale is {'running' if up('tailscale') else 'not seen running'}. Chrome Remote Desktop is {'running' if up('chromoting') else 'not seen running'}.",
        "Test both after a restart, before signing in to Windows.",False)
    if missed := len(rows(got.get("errors")))+len(rows(f.get("errors"))): add("unread","note",f"{missed} readings failed or were refused.","The private report names them. A failed reading is not a pass.",False)
    stops = [x["id"] for x in out if x["needed"] and x["state"]!="ready"]
    return dict(schema=1,made_for="an isolated Docker rehearsal with sample data",ready=not stops,first=stops[0] if stops else None,stops=stops,checks=out,
                cannot_know=CANNOT_KNOW,after="Follow HOST.md section 3." if not stops else "Fix the first one, then run the same command again. It changes nothing.")

def rows_any(x): return x if isinstance(x,list) else [] if x is None else [x]

def coverage(settings,apps):
    """Apps that moved to the server but are not in its backup settings."""
    include = table(table(settings).get("include"))
    return [a for a in apps if a not in include]

def main(argv):
    try:
        if argv[:1]==["coverage"] and len(argv)>2:
            missing = coverage(json.loads(Path(argv[1]).read_text(encoding="utf-8")),argv[2:])
            print("Not in the backup: "+", ".join(missing) if missing else "Every named app is in the backup"); return 10 if missing else 0
        if argv!=["-"]: print(__doc__,file=sys.stderr); return 1
        facts = json.loads(sys.stdin.buffer.read().decode("utf-8-sig",errors="replace"))
        if table(facts).get("schema")!=1: raise ValueError
    except (OSError,ValueError): print("The facts could not be read. Nothing was changed.",file=sys.stderr); return 1
    found = plan(facts); print(json.dumps(found,indent=1)); return 0 if found["ready"] else 10

if __name__=="__main__": sys.exit(main(sys.argv[1:]))
