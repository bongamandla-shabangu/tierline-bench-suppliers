"""Score a method's predictions against the answer key.

Usage:
    python -m supbench.score data/seed7 predictions.csv

predictions.csv needs columns: deduction_id, verdict ("invalid" to flag).
Other columns are ignored. Unlisted deductions count as "not flagged".

Measures:
  errors found      planted errors flagged, by count and by recoverable value
  false claims      valid deductions flagged as wrong (each one would be a
                    query the retailer rightly rejects)
"""
import csv
import os
import sys
from collections import defaultdict

from .common import ERRORS


def score(data_dir, pred_path):
    truth = {r["deduction_id"]: r for r in csv.DictReader(open(os.path.join(data_dir, "_truth", "truth.csv")))}
    flagged = {r["deduction_id"] for r in csv.DictReader(open(pred_path)) if r.get("verdict", "").strip().lower() == "invalid"}
    unknown = flagged - set(truth)
    inv = [t for t in truth.values() if t["label"] == "invalid"]
    val = [t for t in truth.values() if t["label"] == "valid"]
    found = [t for t in inv if t["deduction_id"] in flagged]
    false = [t for t in val if t["deduction_id"] in flagged]
    total_value = sum(float(t["recoverable"]) for t in inv)
    found_value = sum(float(t["recoverable"]) for t in found)
    by_err = defaultdict(lambda: [0, 0])
    for t in inv:
        by_err[t["error"]][1] += 1
        if t["deduction_id"] in flagged:
            by_err[t["error"]][0] += 1
    return {
        "deductions": len(truth), "planted": len(inv), "found": len(found),
        "found_pct": 100 * len(found) / max(1, len(inv)),
        "value_total": total_value, "value_found": found_value,
        "value_pct": 100 * found_value / max(1, total_value),
        "false_claims": len(false), "false_value": sum(float(t["amount"]) for t in false),
        "unknown_ids": len(unknown), "by_error": dict(by_err),
    }


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 2:
        sys.exit("usage: python -m supbench.score <data_dir> <predictions.csv>")
    s = score(*argv)
    print(f"Deductions checked:   {s['deductions']}")
    print(f"Planted errors found: {s['found']} of {s['planted']} ({s['found_pct']:.0f}%)")
    print(f"Value found:          R{s['value_found']:,.2f} of R{s['value_total']:,.2f} ({s['value_pct']:.0f}%)")
    print(f"False claims:         {s['false_claims']} (R{s['false_value']:,.2f} of valid deductions flagged)")
    if s["unknown_ids"]:
        print(f"Unknown deduction ids in predictions: {s['unknown_ids']}")
    print("\nBy error type:")
    for err, (f, n) in sorted(s["by_error"].items()):
        print(f"  {err:<26} {f:>4} of {n:<4}  {ERRORS[err]}")


if __name__ == "__main__":
    main()
