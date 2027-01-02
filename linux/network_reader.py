"""Tell Atlas what this computer's network cards have received and sent, once a second. Reads only. MON-01 v4.

Atlas's container sees only its own network, so this runs on the computer itself, all the time and without the
administrator. It uses the reporter's sign-in, which can only report. It sends byte counts and the names the system gives
the cards, never an address or what was sent. Atlas holds them in memory and stores nothing.
"""
import argparse, os, re, sys, time
from pathlib import Path
import reporter

EVERY = 1          # seconds between two readings
AWAY,REFUSED = 5,30      # seconds to wait when Atlas cannot be reached, as during an update, or says no
SERVICE = """[Unit]
Description=Atlas network reader (reads only)
After=network-online.target
StartLimitIntervalSec=0

[Service]
DynamicUser=yes
LoadCredential=token:/etc/atlas-reporter/token
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
IPAddressDeny=any
IPAddressAllow=localhost
MemoryMax=96M
ExecStart=/usr/bin/python3 {tool} --token-file %d/token
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
"""

def cards(root):
    """Bytes received and sent by each card that stands for a device. A bridge, a container's link or Tailscale's own
    carries the same bytes again, and the loopback never leaves the computer."""
    found = {}
    for line in (root/"proc/net/dev").read_text().splitlines()[2:]:
        name,_,figures = line.partition(":")
        name = name.strip()
        if (root/"sys/class/net"/name/"device").exists():
            n = figures.split(); found[name] = [int(n[0]),int(n[8])]
    return found

def reading(root):
    return dict(uptime_s=float((root/"proc/uptime").read_text().split()[0]),cards=cards(root))

def once(root,base,token):
    """Send one reading. Gives what went wrong, if anything, and how long to wait before the next."""
    try: reporter.send(base,token,reading(root),"/v1/live/network")
    except reporter.Refused as e:
        code = str(e).rsplit(" ",1)[-1]
        # The sign-in was handed over when the service started. Only a new start picks up a replaced one.
        if code in ("401","403"): sys.exit(str(e))
        # Atlas was busy for a moment, as during much disk work, which is when the figures are wanted.
        return str(e),EVERY if code=="503" else REFUSED
    except SystemExit as e: return str(e),AWAY
    except (OSError,ValueError,IndexError): return "The network cards cannot be read",AWAY
    return None,EVERY

def run(root,base,token,rounds=None):
    said = None
    while rounds is None or rounds>0:
        began = time.monotonic()
        trouble,wait = once(root,base,token)
        # Once, and not every second, or a stop of Atlas would fill the log.
        if trouble!=said: print(trouble or "Sending again",flush=True); said = trouble
        time.sleep(max(0,wait-(time.monotonic()-began)))
        if rounds is not None: rounds -= 1

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address on this computer")
    p.add_argument("--token-file",default="/etc/atlas-reporter/token")
    p.add_argument("--print",action="store_true",help="show the reading without sending it")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd service file, without installing it")
    p.add_argument("--root",default="/",help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.units:
        tool = str(Path(__file__).resolve())
        # It ends up in a systemd command line, so no spaces, quotes or substitutions.
        if not re.fullmatch(r"[A-Za-z0-9_./-]+",tool.replace("\\","/").replace(":","")): p.error("this program lies in a folder with a character that is not allowed")
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-network-reader.service").write_text(SERVICE.format(tool=tool))
        print(f"Wrote 1 file to {folder}. Nothing is started yet"); return
    root = Path(a.root)
    if a.print: print(reading(root)); return
    try:
        if os.stat(a.token_file).st_mode & 0o077 and "CREDENTIALS_DIRECTORY" not in os.environ:
            sys.exit(f"Other users can read the token. Run: chmod 600 {a.token_file}")
        token = Path(a.token_file).read_text().strip()
    except OSError: sys.exit(f"Cannot read the token file {a.token_file}")
    run(root,a.base,token)

if __name__=="__main__": main()
