"""Read-only sandbox reports. Never read bank or provider accounts."""
from contextlib import closing
from pathlib import Path
import importlib.util
from worker import JobSearch

ROOT = Path(__file__).resolve().parent.parent

def module(folder):
    spec = importlib.util.spec_from_file_location(folder, ROOT / "apps" / folder / (folder + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def samples():
    bridge = module("bridge")
    finance = module("finance")
    csv = (ROOT / "apps/bridge/sample-GigCheck-shifts.csv").read_text()
    with closing(finance.db()) as db:
        bridge.setup(db)
        count = bridge.import_csv(db, csv)["added"]
        replay = bridge.import_csv(db, csv)["added"]
        totals = bridge.summarize(db)
        bank = db.execute("SELECT count(*) FROM tx").fetchone()[0]
    job = JobSearch().run(2)
    return dict(simulated=True, shifts=count, replay_added=replay,
                bank_entries=bank, totals=totals, job=vars(job))

def usage(c):
    """Every attempt, added up by provider, with what a real program did apart from what the pretend one did. A total with one unknown part is unknown."""
    keys = ("fresh_tokens","cached_tokens","output_tokens","duration_ms")
    names = ("provider","simulated","attempts","passed",*keys)
    # SQLite refuses a sum past 64 bits, and one absurd count would then stop the whole page. Two halves always fit.
    rows = c.execute(f"""SELECT provider,simulated,count(*),sum(outcome='passed'),{','.join(f"CASE WHEN count({k})=count(*) THEN sum({k}>>32) END,sum({k}&4294967295)" for k in keys)}
        FROM attempts GROUP BY provider,simulated ORDER BY provider,simulated""")
    whole = lambda high,low: None if high is None else (high<<32)+low
    return [dict(zip(names,(r[0],bool(r[1]),*r[2:4],*(whole(*r[i:i+2]) for i in range(4,len(r),2))))) for r in rows]
