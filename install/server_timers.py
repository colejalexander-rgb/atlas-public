"""Write the systemd files that run, on a Linux server, what Windows tasks run on the desktop. SAFE-05. Standard library only.

  sudo python3 install/server_timers.py /etc/systemd/system                 all five
  sudo python3 install/server_timers.py /etc/systemd/system updater         only the named ones
  sudo python3 install/server_timers.py /etc/systemd/system --user NAME     who runs the four that are not the updater

  checkin      tell the outside service every five minutes that this computer is on
  updater      keep the installed Atlas on the newest main
  changes      ask GitHub about the open pull requests, for Development
  allowance    ask Claude Code what is left of the week, once agents are set up
  nextdns      ask NextDNS how many names it looked up and blocked, once its key is there

The updater needs Docker, which amounts to full rights over the computer. So it runs as atlas-updater, an account that nobody
signs in to, which alone owns the checkout and so alone can change what it runs. The other four run as the person who typed
sudo, without Docker. It writes files and switches nothing on, and writes none while atlas/.env is open to other accounts. SERVER.md has the account, the sign-ins and the way back.
"""
import argparse, os, re, stat, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPDATER,UPDATER_HOME = "atlas-updater","/var/lib/atlas-updater"
# name: (what it is, seconds between runs, how long one may take, the command after Python)
JOBS = {
    "checkin":("Tell an outside service that this computer is on",300,"4min","{code}/install/desktop_checkin.py --day 0 24"),
    "updater":("Keep Atlas on the newest main",60,"2h","{code}/install/updater.py --backup {home}/AtlasUpdater/backups"),
    "changes":("Ask GitHub about the open pull requests",600,"9min","{code}/linux/changes_reader.py --live --token-file {home}/AtlasReader/token --state {home}/AtlasReader/state.json --log {home}/AtlasReader/log.txt"),
    "allowance":("Read what is left of the AI allowance",1200,"5min","{code}/install/allowance_reader.py --provider claude"),
    "nextdns":("Ask NextDNS how many names it looked up and blocked",3600,"5min","{code}/install/nextdns_reporter.py --live --key-file {home}/AtlasNextDNS/key --token-file {home}/AtlasNextDNS/token"),
}
SERVICE = """[Unit]
Description={what}
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
User={user}
{more}NoNewPrivileges=yes
PrivateTmp=yes
TimeoutStartSec={limit}
ExecStart=/usr/bin/python3 {command}
"""
# Docker for this one service, not for the account's other uses. The usual umask, so that new files of the checkout can still
# be read inside the container that is built from them.
MORE = {"updater":"SupplementaryGroups=docker\nProtectHome=yes\n"}
TIMER = """[Unit]
Description={what}

[Timer]
OnBootSec=2min
OnUnitActiveSec={every}
AccuracySec=5

[Install]
WantedBy=timers.target
"""
def unit(name): return "atlas-server-"+name
def person(name):
    """The name and home of an account."""
    import pwd      # not on Windows
    try: found = pwd.getpwnam(name)
    except KeyError: raise ValueError(f"There is no account {name}. SERVER.md makes it") from None
    return found.pw_name,found.pw_dir
def others_can_change(code,owner=None):
    """Whether anyone but the updater's account could change anything in the folder that it runs from with Docker."""
    if owner is None: owner = person_id(UPDATER)
    def open_to(path):
        s = os.lstat(path)
        return s.st_uid!=owner or not stat.S_ISLNK(s.st_mode) and s.st_mode & 0o022      # a link's own mode means nothing
    return open_to(code) or any(open_to(os.path.join(top,n)) for top,folders,files in os.walk(code) for n in (*folders,*files))
def open_settings(code):
    """Whether the settings file, which holds the owner key, is open to any account but its own."""
    path = Path(code)/"atlas/.env"
    return path.exists() and bool(path.stat().st_mode & 0o077)
def person_id(name):
    import pwd      # not on Windows
    return pwd.getpwnam(name).pw_uid
def write(folder,names,who=None,code=ROOT):
    if open_settings(code): raise ValueError(f"Other accounts can open the settings file. Run: sudo chmod 600 {Path(code)/'atlas/.env'}")
    found = {}
    for name in names:
        if name=="updater":
            user,home = person(UPDATER)
            if others_can_change(code): raise ValueError(f"The updater runs only from a folder that {UPDATER} alone can change. SERVER.md gives it to that account")
        else:
            user,home = person(who or os.environ.get("SUDO_USER") or "")
            if user in ("root",UPDATER): raise ValueError("Name the person's own account with --user")
        # These end up in a systemd command line, so no spaces, quotes or substitutions.
        if not all(re.fullmatch(r"[A-Za-z0-9_./-]+",str(x)) for x in (code,home,user)): raise ValueError("A folder or user name has a character that is not allowed")
        found[name] = user,home
    folder = Path(folder); folder.mkdir(parents=True,exist_ok=True)
    for name,(user,home) in found.items():
        what,every,limit,command = JOBS[name]
        (folder/(unit(name)+".service")).write_text(SERVICE.format(what=what,user=user,more=MORE.get(name,""),limit=limit,command=command.format(code=code,home=home)),encoding="utf-8")
        (folder/(unit(name)+".timer")).write_text(TIMER.format(what=what,every=every),encoding="utf-8")

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder",type=Path); p.add_argument("names",nargs="*",metavar="NAME"); p.add_argument("--user")
    a = p.parse_intermixed_args(args)
    if wrong := [n for n in a.names if n not in JOBS]: p.error(f"no such program: {', '.join(wrong)}. There are {', '.join(JOBS)}")
    names = a.names or list(JOBS)
    try: write(a.folder,names,a.user)
    except (OSError,ValueError,KeyError) as e: print(f"Nothing was written: {e}"); return 1
    print(f"Wrote {2*len(names)} files to {a.folder}. Nothing is scheduled yet"); return 0
if __name__=="__main__": sys.exit(main())
