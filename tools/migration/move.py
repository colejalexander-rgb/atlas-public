"""Prove an app's data survived a move. Reads the app's data and never changes it.

  move.py check RECORD...           is each app's record complete enough to move it?
  move.py snapshot FOLDER OUT.json  count and checksum everything in a data folder
  move.py compare BEFORE AFTER      list every difference between two snapshots
"""
import argparse, csv, hashlib, io, json, os, sqlite3, sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

NEED = {"app":str,"source":{"repository":str,"commit":str},"port":int,"data":list,"writer":{"before":str,"after":str},
        "backup":{"location":str,"at":str},"restore_check":{"result":str,"at":str},"rollback":list}
SIDE = ("-wal","-shm","-journal")

def sha(data): return hashlib.sha256(data).hexdigest()

def database(path):
    """Each table's row count and contents. Row order does not matter; types, blanks and repeats do."""
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.text_factory = lambda b: ('text',b)  # keeps text apart from the same bytes stored as a blob, in any encoding
        c.execute("BEGIN")
        if c.execute("PRAGMA integrity_check").fetchone()[0][1]!=b"ok": raise ValueError(f"{path} is damaged")
        items = [tuple(x[1].decode() if x else "" for x in row) for row in c.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")]
        tables = {}
        for kind,name,_ in items:
            if kind!="table": continue
            rows = sorted(hashlib.sha256(repr(r).encode()).digest() for r in c.execute('SELECT * FROM "'+name.replace('"','""')+'"'))
            tables[name] = dict(rows=len(rows),sha256=sha(b"".join(rows)))
        return dict(kind="database",tables=tables,structure=sha(repr(sorted((k,n," ".join(s.split())) for k,n,s in items)).encode()))

def snapshot(folder):
    folder = Path(folder)
    if not folder.is_dir(): raise ValueError(f"{folder} is not a folder")
    found = {}
    for p in sorted(folder.rglob("*")):
        name = p.relative_to(folder).as_posix()
        if p.is_symlink(): found[name] = dict(kind="link",sha256=sha(os.readlink(p).encode()))
        elif p.is_file():
            with open(p,"rb") as f: head = f.read(16)
            if head==b"SQLite format 3\0": found[name] = database(p)
            elif any(name.endswith(s) and Path(str(p)[:-len(s)]).is_file() for s in SIDE): continue  # read as part of its database
            else:
                data = p.read_bytes()
                found[name] = dict(kind="file",bytes=len(data),sha256=sha(data))
                if p.suffix.lower()==".csv":
                    found[name]["rows"] = max(0,sum(1 for _ in csv.reader(io.StringIO(data.decode("utf-8-sig",errors="replace"),newline="")))-1)
    if not found: raise ValueError(f"{folder} is empty. That cannot prove anything")
    return found

def compare(before,after):
    out = []
    for name in sorted(before.keys()|after.keys()):
        a,b = before.get(name),after.get(name)
        if a is None or b is None: out.append(f"{name}: "+("only after" if a is None else "missing after")); continue
        if a["kind"]!="database" or b["kind"]!="database":
            if a!=b: out.append(f"{name}: different contents"+(f" ({a['rows']} rows before, {b['rows']} after)" if "rows" in a and "rows" in b else ""))
            continue
        for t in sorted(a["tables"].keys()|b["tables"].keys()):
            x,y = a["tables"].get(t),b["tables"].get(t)
            if x is None or y is None: out.append(f"{name} {t}: "+("only after" if x is None else "missing after"))
            elif x["rows"]!=y["rows"]: out.append(f"{name} {t}: {x['rows']} rows before, {y['rows']} after")
            elif x!=y: out.append(f"{name} {t}: same number of rows, different contents")
        if a["structure"]!=b["structure"]: out.append(f"{name}: the database structure differs")
    return out

def gaps(record):
    """Everything still missing from one app's record. Unknown is a gap, not an answer."""
    out = []
    def look(need,have,path):
        if isinstance(need,dict):
            if not isinstance(have,dict): out.append(f"{path} is missing"); return
            for k in need: look(need[k],have.get(k),f"{path}.{k}" if path else k)
            out.extend(f"{path+'.' if path else ''}{k} is not a known field" for k in have if k not in need and k!="notes")
        elif not isinstance(have,need) or isinstance(have,bool) or have in ("","unknown",[],0): out.append(f"{path} is not filled in")
        elif need is list and any(not isinstance(x,str) or x in ("","unknown") for x in have): out.append(f"{path} has an empty entry")
    look(NEED,record,"")
    if not out:
        if record["restore_check"]["result"]!="passed": out.append("restore_check has not passed")
        try:
            times = [datetime.fromisoformat(record[k]["at"].replace("Z","+00:00")) for k in ("backup","restore_check")]
            if times[1]<times[0]: out.append("restore_check was done before the backup it should prove")
        except (ValueError,TypeError): out.append("backup.at and restore_check.at must be ISO times with a zone")
        if not 1024<=record["port"]<=65535: out.append("port must be from 1024 to 65535")
    return out

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action",choices=["check","snapshot","compare"])
    p.add_argument("paths",nargs="+")
    a = p.parse_args(argv)
    if a.action!="check" and len(a.paths)!=2: p.error(a.action+" takes two paths")
    try:
        if a.action=="snapshot":
            text = json.dumps(snapshot(a.paths[0]),indent=1)
            with open(os.open(a.paths[1],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f: f.write(text)
            print("Snapshot saved. It holds counts and checksums, not contents"); return 0
        if a.action=="compare":
            out = compare(*(json.loads(Path(x).read_text()) for x in a.paths))
            print("\n".join(out+[f"{len(out)} differences. Do not switch over"]) if out else "Everything matches"); return int(bool(out))
        ready,ports = True,{}
        for path in a.paths:
            record = json.loads(Path(path).read_text()); out = gaps(record); port = record.get("port")
            if isinstance(port,int) and ports.setdefault(port,path)!=path: out.append(f"port {port} is also used by {ports[port]}")
            print(f"{record.get('app',path)}: "+("ready to move" if not out else "not ready")); print("".join(f"  - {x}\n" for x in out),end="")
            ready = ready and not out
        return int(not ready)
    except (OSError,ValueError,sqlite3.Error) as e: print(f"{a.action} failed: {e}",file=sys.stderr); return 2

if __name__=="__main__": sys.exit(main())
