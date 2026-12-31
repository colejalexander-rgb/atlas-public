"""Read-only sandbox reports. Never read bank or provider accounts."""
from contextlib import closing
from pathlib import Path
import importlib.util
from worker import JobSearch

ROOT = Path(__file__).resolve().parent.parent

def module(folder):
    spec = importlib.util.spec_from_file_location(folder, ROOT / folder / (folder + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def samples():
    bridge = module("bridge")
    finance = module("finance")
    csv = (ROOT / "bridge/sample-GigCheck-shifts.csv").read_text()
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
    """Every simulated attempt, added up by provider. A total with one unknown part is unknown."""
    keys = ("fresh_tokens","cached_tokens","output_tokens","duration_ms")
    names = ("provider","attempts","passed",*keys)
    return [dict(zip(names,r)) for r in c.execute(f"""SELECT provider,count(*),sum(outcome='passed'),{','.join(f"CASE WHEN count({k})=count(*) THEN sum({k}) END" for k in keys)}
        FROM attempts WHERE simulated=1 GROUP BY provider ORDER BY provider""")]
