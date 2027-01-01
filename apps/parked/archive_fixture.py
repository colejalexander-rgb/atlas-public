"""Synthetic CSV archive contract demo only. No flight or device guidance."""
from pathlib import Path
from io import StringIO
import csv, hashlib, json

FIELDS = ("schema_version sample_index elapsed_ms utc_time latitude_deg longitude_deg "
          "height_msl_m velocity_north_mps velocity_east_mps velocity_down_mps "
          "ground_speed_mps fix_type fix_valid satellites_used horizontal_accuracy_est_m "
          "vertical_accuracy_est_m speed_accuracy_est_mps dropped_samples_total").split()
MEASUREMENTS = FIELDS[4:11] + FIELDS[13:17]

def inspect_bytes(raw: bytes):
    reader = csv.DictReader(StringIO(raw.decode("utf-8")))
    if reader.fieldnames != FIELDS:
        raise ValueError("Unexpected archive fixture columns")
    counts = {"rows": 0, "invalid_rows": 0, "missing_measurements": 0}
    prior_idx, prior_elapsed = -1, -1
    quality = []
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("Malformed or incomplete row")
        if row["schema_version"] != "1":
            raise ValueError("Unsupported schema")
        idx, elapsed = int(row["sample_index"]), int(row["elapsed_ms"])
        if idx <= prior_idx or elapsed < prior_elapsed or elapsed < 0 or idx < 0:
            raise ValueError("Unexpected sample ordering")
        prior_idx, prior_elapsed = idx, elapsed
        if row["fix_valid"] not in ("true", "false"):
            raise ValueError("Unexpected validity flag")
        invalid = row["fix_valid"] == "false"
        if invalid and any(row[k] for k in MEASUREMENTS):
            raise ValueError("Fixture invalid row has populated measurements")
        missing = sum(not row[k] for k in MEASUREMENTS)
        counts["rows"] += 1
        counts["invalid_rows"] += invalid
        counts["missing_measurements"] += missing
        quality.append({"sample_index": idx, "missing_fields": missing})
    return {"synthetic_only": True, "sha256": hashlib.sha256(raw).hexdigest(),
            **counts, "archive_quality": quality}

if __name__ == "__main__":
    data = Path(__file__).with_name("synthetic_archive.csv").read_bytes()
    print(json.dumps(inspect_bytes(data), indent=2))
