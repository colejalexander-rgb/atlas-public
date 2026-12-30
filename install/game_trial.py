"""Read the recordings of a gaming trial (POOL-01 D3) and say whether Atlas slowed the game down.

It only reads one folder. It starts no game, no recording and nothing of Atlas. The answer names no game, path or computer.

The folder holds one PresentMon file per run, named by condition and round: A-1.csv, B-1.csv, C-1.csv, A-2.csv and so on.
A no new Atlas services. B the core idle. C Gaming on, with heavy jobs waiting and light traffic. D work with one worker. E the same work at the same time.
measures.csv is optional, with one line per run: a column named run, and any of the columns in MEASURES. An empty field means not measured.

Exit code 0: B and C meet every target. 10: one is missed, too noisy or not measured. 1: the files cannot be used.
"""
import argparse, csv, hashlib, json, math, re, sys
from pathlib import Path
from statistics import mean, median

# The numbers are defined as in the home server's own gaming-benchmark.mjs, so both give the same result for one recording.
ROUNDS, FRAMES = 3, 1000
TIMES = ("msbetweenpresents","frametime")      # PresentMon's names, by version
# Per condition: the most each may be worse than A, in percent. Then the most each measure may be.
WORSE = dict(fps=2,low=5,p99=5)
MOST = dict(B=dict(ai_compute_pct=0,cpu_pct=5,core_mb=2048,total_mb=5120,portal_p95_ms=300),C=dict(ai_compute_pct=0,cpu_pct=2,core_mb=1024,total_mb=3072,portal_p95_ms=500,ai_vram_mb=0))
NONE = ("lost","duplicates")
MEASURES = ("cpu_pct","core_mb","total_mb","portal_p95_ms","ai_compute_pct","ai_vram_mb","gpu_pct","vram_mb","disk_mb_s","lost","duplicates","jobs_per_hour","queue_s","retries")
NAMES = dict(fps="average FPS",low="1% low FPS",p99="99th percentile frame time")
SAME = ("application","processid","swapchainaddress")
class Unusable(Exception): pass
class Parser(argparse.ArgumentParser):
    def error(self,message): raise Unusable("Give one folder. Put a path with spaces in quotes")      # argparse would repeat what was typed

def number(text,where):
    try: value = float(text)
    except ValueError: raise Unusable(f"{where} is not a number") from None
    if not math.isfinite(value) or value<0: raise Unusable(f"{where} is not a usable number")
    return value
def table(path):
    try:
        with path.open(encoding="utf-8-sig",newline="") as f: return [{(k or "").strip().lower():(v or "").strip() if isinstance(v,(str,type(None))) else "" for k,v in r.items()} for r in csv.DictReader(f)]
    except (OSError,UnicodeDecodeError,csv.Error): raise Unusable(f"{path.name} cannot be read") from None
def frames(path):
    """Average FPS, 1% low and 99th percentile of one run. The 1% low is the average FPS over the slowest 1% of the frames."""
    rows = table(path); column = next((t for t in TIMES if rows and t in rows[0]),None)
    if not column: raise Unusable(f"{path.name} has no column with frame times")
    if not rows[0].get("application"): raise Unusable(f"{path.name} does not say which program it recorded")
    if len({tuple(r.get(k) for k in SAME) for r in rows})>1: raise Unusable(f"{path.name} holds more than one program or window. Record only the game")
    times = [number(r[column],f"A frame time in {path.name}") for r in rows if r[column].upper()!="NA"]
    times = sorted(t for t in times if t>0)
    if len(times)<len(rows)*.99: raise Unusable(f"{path.name} lacks more than 1% of its frame times")
    if len(times)<FRAMES: raise Unusable(f"{path.name} has {len(times)} frames. At least {FRAMES} are needed")
    typical = median(times); slowest = times[-math.ceil(len(times)/100):]
    return dict(program=rows[0]["application"].lower(),fps=1000/mean(times),low=1000/mean(slowest),p99=times[math.ceil(len(times)*.99)-1],stutters=sum(t>typical*3 for t in times),seconds=sum(times)/1000)
def load(folder):
    runs,seen = {},{}
    try: files = sorted(Path(folder).iterdir())
    except OSError: raise Unusable("The folder cannot be read") from None
    for p in files:
        if m := re.fullmatch(r"([A-E])-([1-9]\d?)\.csv",p.name):
            runs[m[1],int(m[2])] = frames(p); mark = hashlib.sha256(p.read_bytes()).digest()
            if mark in seen: raise Unusable(f"{p.name} is the same recording as {seen[mark]}")
            seen[mark] = p.name
        elif p.suffix.lower()==".csv" and p.name!="measures.csv": raise Unusable("A file has a name this cannot place. Use names like A-1.csv")
    if len({r["program"] for r in runs.values()})>1: raise Unusable("The recordings are not all of the same program")
    extra = Path(folder)/"measures.csv"
    for r in table(extra) if extra.exists() else []:
        if {k for k,v in r.items() if k or v}-{"run",*MEASURES}: raise Unusable("measures.csv has a column this does not know. The known ones are "+", ".join(MEASURES))
        m = re.fullmatch(r"([A-E])-([1-9]\d?)",r.get("run","")); key = m and (m[1],int(m[2]))
        if key not in runs: raise Unusable("measures.csv names a run without a recording")
        if "measured" in runs[key]: raise Unusable(f"measures.csv names {r['run']} twice")
        runs[key].update(measured=True,**{k:number(r[k],f"{k} of {r['run']}") for k in MEASURES if r.get(k)})
    return runs
def rounds(runs,which): return sorted(n for c,n in runs if c==which)
def spread(values): return (max(values)-min(values))/median(values)*100
def change(runs,which,name):
    """Percent worse than A in the same round, so that a slow drift of the computer cancels out."""
    a,b = ([runs[c,n][name] for n in rounds(runs,which)] for c in ("A",which))
    return [((y/x if name=="p99" else x and 2-y/x)-1)*100 for x,y in zip(a,b)]
def judge(runs,which):
    out = []
    def say(what,state,**more): out.append(dict(check=what,result=state,**more))
    for name,limit in WORSE.items():
        each = change(runs,which,name); worse,noise = median(each),max(spread([runs["A",n][name] for n in rounds(runs,"A")]),max(each)-min(each))
        # When A alone, or the difference between rounds, varies by more than the limit, the median says nothing about Atlas. A loss in every round does.
        say(NAMES[name],"missed" if min(each)>=limit else "too noisy, repeat" if noise>limit else "met" if worse<limit else "missed",worse_pct=round(worse,1),limit_pct=limit,varies_pct=round(noise,1))
    pairs = [(runs["A",n]["stutters"],runs[which,n]["stutters"]) for n in rounds(runs,"A")]; usual = [a for a,_ in pairs]; more = sum(b>a for a,b in pairs)
    # One bad round without Atlas must not excuse the others, so most rounds count. A few more by chance are no finding:
    # counts of rare events differ by about their square root, so a rise has to be twice that.
    rise,total = sum(b-a for a,b in pairs),sum(a+b for a,b in pairs)
    say("no new repeated stutter","missed" if more>len(pairs)/2 and rise>2*math.sqrt(total) else "too noisy, repeat" if any(max(v)-min(v)>max(3,5*math.sqrt(mean(v))) for v in (usual,[b for _,b in pairs])) else "met",without_atlas=usual,with_atlas=[b for _,b in pairs])
    for name,limit in {**MOST[which],**dict.fromkeys(NONE,0)}.items():
        values = [runs[which,n].get(name) for n in rounds(runs,which)]
        if None in values: say(name,"not measured"); continue
        # One lost job is one too many, so there the worst run counts.
        value = max(values) if limit==0 else median(values); say(name,"met" if (value<limit or value==limit==0) else "missed",value=round(value,1),worst=round(max(values),1),limit=limit)
    return out
def report(runs):
    for which in "ABC":
        if len(rounds(runs,which))<ROUNDS: raise Unusable(f"{which} has {len(rounds(runs,which))} runs. At least {ROUNDS} are needed")
    for which in "BCDE":
        if (have := rounds(runs,which)) and have!=rounds(runs,"A"): raise Unusable(f"{which} and A need the same rounds")
    lengths = [r["seconds"] for r in runs.values()]
    if max(lengths)>min(lengths)*1.1: raise Unusable("The runs differ in length by more than 10%. Use one capture duration")
    checks = {w:judge(runs,w) for w in "BC"}
    out = dict(rounds=len(rounds(runs,"A")),met=all(c["result"]=="met" for w in checks.values() for c in w),checks=checks)
    # D and E have no targets. They show what working at the same time gains and costs.
    if rounds(runs,"D") and rounds(runs,"E"):
        def middle(w,k): v = [runs[w,n].get(k) for n in rounds(runs,w)]; return None if None in v else round(median(v),1)
        out["one_worker_and_several"] = {w:{**{k+"_worse_pct":round(median(change(runs,w,k)),1) for k in WORSE},**{k:middle(w,k) for k in MEASURES}} for w in "DE"}
    return out

def main():
    p = Parser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("folder")
    try: found = report(load(p.parse_args().folder))
    except Unusable as e: print(json.dumps(dict(met=False,problem=str(e)))); return 1
    print(json.dumps(found,indent=1)); return 0 if found["met"] else 10
if __name__=="__main__": sys.exit(main())
