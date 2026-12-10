"""The spreadsheet method: what a busy debtors clerk typically checks by hand.

Usage:
    python -m supbench.baseline data/seed7 baseline.csv

Rules, modelled on common manual practice:
  1. Flag a deduction whose claim reference already appeared on an earlier
     deduction (an exact duplicate reference).
  2. Flag a listing fee for a product with no listing fee in the trading terms.
  3. Dispute every short-delivery claim above R5,000 without checking the
     proof of delivery.
It does not recompute rebates, check promotion dates or rates, compare prices
or check credit notes.
"""
import csv
import json
import os
import sys

from .reader import read_deductions


def run(data_dir):
    preds = []
    for sup in sorted(os.listdir(data_dir)):
        sdir = os.path.join(data_dir, sup)
        if sup.startswith("_") or not os.path.isdir(sdir):
            continue
        terms = {}
        for fn in os.listdir(os.path.join(sdir, "terms")):
            terms[fn[:-5]] = json.load(open(os.path.join(sdir, "terms", fn)))
        seen = set()
        for d in sorted(read_deductions(sdir), key=lambda x: (x["date"], x["ded_ref"])):
            did = f"{sup}|{d['retailer']}|{d['ded_ref']}"
            reason = ""
            key = (d["retailer"], d["reference"])
            if d["reference"] and d["type"] != "REBATE" and key in seen:
                reason = "Duplicate claim reference"
            if d["reference"]:
                seen.add(key)
            if not reason and d["type"] == "LISTING":
                skus = {lf["sku"] for lf in terms[d["retailer"]]["listing_fees"]}
                if not any(s in (d["reference"] + " " + d["text"]) for s in skus):
                    reason = "Listing fee not in terms"
            if not reason and d["type"] == "SHORT" and d["amount"] > 5000:
                reason = "Large short-delivery claim disputed"
            if reason:
                preds.append({"deduction_id": did, "verdict": "invalid", "reason": reason,
                              "recoverable": f"{d['amount']:.2f}"})
    return preds


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 2:
        sys.exit("usage: python -m supbench.baseline <data_dir> <out.csv>")
    preds = run(argv[0])
    with open(argv[1], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["deduction_id", "verdict", "reason", "recoverable"])
        w.writeheader()
        w.writerows(preds)
    print(f"Spreadsheet method flagged {len(preds)} deductions -> {argv[1]}")


if __name__ == "__main__":
    main()
