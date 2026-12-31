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

def usage(attempts):
    groups = {}
    for row in attempts:
        group = groups.setdefault((row["provider"], bool(row["simulated"])), [])
        group.append(row)
    def total(rows, key):
        values = [r[key] for r in rows]
        return None if None in values else sum(values)
    return [dict(provider=name, simulated=simulated, attempts=len(rows),
                 passed=sum(r["outcome"] == "passed" for r in rows),
                 **{key: total(rows, key) for key in
                    ("fresh_tokens","cached_tokens","output_tokens","duration_ms")})
            for (name, simulated), rows in sorted(groups.items())]
