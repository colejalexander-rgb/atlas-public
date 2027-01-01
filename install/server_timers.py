"""Write the systemd files that run, on a Linux server, what Windows tasks run on the desktop. SAFE-05. Standard library only.

  sudo python3 install/server_timers.py /etc/systemd/system                 all four
  sudo python3 install/server_timers.py /etc/systemd/system updater         only the named ones

  checkin      tell the outside service every five minutes that this computer is on
  updater      keep the installed Atlas on the newest main
  changes      ask GitHub about the open pull requests, for Development
  allowance    ask Claude Code what is left of the week, once agents are set up

Each runs as the user who owns this checkout, never as root, and keeps its sign-in in that user's home as the same program
does on Windows. Only the updater is given Docker. It writes files and switches nothing on. SERVER.md has the sign-ins and
the lines that switch each one on.
"""
import argparse, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# name: (what it is, seconds between runs, how long one may take, extra lines, the command after Python)
JOBS = {
    "checkin":("Tell an outside service that this computer is on",300,"4min","","{code}/install/desktop_checkin.py --day 0 24"),
    # Docker for this one service. Its user is given no more than it had. The usual umask, so that new files of the checkout
    # can still be read inside the container that is built from them.
    "updater":("Keep Atlas on the newest main",60,"2h","SupplementaryGroups=docker\n","{code}/install/updater.py --backup {home}/AtlasUpdater/backups"),
    "changes":("Ask GitHub about the open pull requests",600,"9min","","{code}/linux/changes_reader.py --live --token-file {home}/AtlasReader/token --state {home}/AtlasReader/state.json --log {home}/AtlasReader/log.txt"),
    "allowance":("Read what is left of the AI allowance",1200,"5min","","{code}/install/allowance_reader.py --provider claude"),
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
def owner(code):
    """The name and home of whoever owns the checkout."""
    import pwd      # not on Windows
    found = pwd.getpwuid(code.stat().st_uid)
    return found.pw_name,found.pw_dir
def write(folder,names,code=ROOT):
    user,home = owner(code)
    # These end up in a systemd command line, so no spaces, quotes or substitutions.
    if not all(re.fullmatch(r"[A-Za-z0-9_./-]+",str(x)) for x in (code,home,user)): raise ValueError("A folder or user name has a character that is not allowed")
    folder = Path(folder); folder.mkdir(parents=True,exist_ok=True)
    for name in names:
        what,every,limit,more,command = JOBS[name]
        (folder/(unit(name)+".service")).write_text(SERVICE.format(what=what,user=user,more=more,limit=limit,command=command.format(code=code,home=home)),encoding="utf-8")
        (folder/(unit(name)+".timer")).write_text(TIMER.format(what=what,every=every),encoding="utf-8")
    return user

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder",type=Path); p.add_argument("names",nargs="*",metavar="NAME")
    a = p.parse_args(args)
    if wrong := [n for n in a.names if n not in JOBS]: p.error(f"no such program: {', '.join(wrong)}. There are {', '.join(JOBS)}")
    names = a.names or list(JOBS)
    try: user = write(a.folder,names)
    except (OSError,ValueError,KeyError) as e: print(f"Nothing was written: {e}"); return 1
    print(f"Wrote {2*len(names)} files to {a.folder}, to run as {user}. Nothing is scheduled yet"); return 0
if __name__=="__main__": sys.exit(main())
