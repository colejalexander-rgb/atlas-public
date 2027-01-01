"""Read what this server's system drive says of itself, for Atlas's Status. Reads only. MON-01.

Reading a drive needs the administrator, so this is a program of its own and the reporter keeps no rights. It writes
numbers to a file the reporter reads: no name, serial number or path of a drive. It needs smartmontools.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

OUT = "/run/atlas-drive/drive.json"
# SMART's own numbers for the counts Atlas watches.
COUNTERS = {"reallocated":5,"uncorrectable":187,"timeouts":188,"transfer_errors":199}
# Kernel lines that mean the drive or its USB link got into trouble.
TROUBLE = re.compile(r"uas_eh|reset .* USB device|I/O error|EXT4-fs error")
SERVICE = """[Unit]
Description=Atlas drive reader (reads only)

[Service]
Type=oneshot
RuntimeDirectory=atlas-drive
RuntimeDirectoryMode=0755
RuntimeDirectoryPreserve=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateNetwork=yes
NoNewPrivileges=yes
CapabilityBoundingSet=CAP_SYS_RAWIO CAP_SYS_ADMIN
DevicePolicy=closed
DeviceAllow=block-sd r
DeviceAllow=block-blkext r
DeviceAllow=block-nvme r
DeviceAllow=char-nvme r
TimeoutStartSec=60
ExecStart=/usr/bin/python3 {tool}
"""
TIMER = """[Unit]
Description=Read the server's drive every five minutes

[Timer]
OnBootSec=90
OnUnitActiveSec=300
AccuracySec=15

[Install]
WantedBy=timers.target
"""

def run(*command):
    """What a program printed, or None when it could not be run. smartctl's exit code is a set of flags, so it is not looked at."""
    try: return subprocess.run(command,capture_output=True,text=True,timeout=20).stdout
    except (OSError,subprocess.SubprocessError): return None

def system_drive():
    """The whole disk that holds /."""
    part = (run("findmnt","-no","SOURCE","/") or "").strip()
    if not part.startswith("/dev/"): return None
    parent = (run("lsblk","-no","PKNAME",part) or "").strip().splitlines()
    return "/dev/"+parent[0] if parent else part

def smart(text):
    """The figures out of smartctl's JSON. One it does not give is left out, never zero."""
    try: data = json.loads(text)
    except (TypeError,ValueError): return {}
    out = {}
    passed = data.get("smart_status",{}).get("passed")
    if isinstance(passed,bool): out["healthy"] = passed
    heat = data.get("temperature",{}).get("current")
    if isinstance(heat,(int,float)) and -50<=heat<=150: out["temp_c"] = heat
    rows = {r.get("id"):r.get("raw",{}).get("value") for r in data.get("ata_smart_attributes",{}).get("table",[])}
    for name,number in COUNTERS.items():
        value = rows.get(number)
        if isinstance(value,int) and 0<=value<=10**15: out[name] = value
    return out

def dropouts(text):
    return None if text is None else sum(bool(TROUBLE.search(line)) for line in text.splitlines())

def read(drive):
    out = {}
    if drive:
        # Behind a USB adapter the drive answers only when asked the SATA way.
        for way in (("-d","sat"),()):
            out = smart(run("smartctl","-a","-j",*way,drive))
            if out: break
    lines = run("journalctl","-k","-b","-o","cat","--no-pager")
    if lines: out["dropouts"] = dropouts(lines)
    return out

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out",default=OUT)
    p.add_argument("--print",action="store_true",help="show the reading without writing it")
    p.add_argument("--units",metavar="FOLDER",help="write the systemd schedule files, without installing them")
    a = p.parse_args()
    if a.units:
        folder = Path(a.units); folder.mkdir(parents=True,exist_ok=True)
        (folder/"atlas-drive-reader.service").write_text(SERVICE.format(tool=Path(__file__).resolve()))
        (folder/"atlas-drive-reader.timer").write_text(TIMER)
        print(f"Wrote 2 files to {folder}. Nothing is scheduled yet"); return
    found = read(system_drive())
    if a.print: print(json.dumps(found,indent=1)); return
    if not found: sys.exit("Nothing could be read from the drive")
    out = Path(a.out)
    new = out.with_name(out.name+".new")
    new.write_text(json.dumps(dict(found,at=int(time.time()))))
    os.chmod(new,0o644)
    os.replace(new,out)

if __name__=="__main__": main()
