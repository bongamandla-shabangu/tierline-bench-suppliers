"""Reference reader for the five synthetic remittance layouts.

The baseline uses this to list deductions the way a clerk would capture them
in a spreadsheet. Methods being benchmarked may use it or their own parsers.
"""
import csv
import glob
import os
import re
from datetime import datetime

from .common import RETAILER_BY_CODE

KAYA = {"11": "REBATE", "21": "PROMO", "31": "SHORT", "41": "PRICE", "51": "LISTING", "61": "RETURN"}
BLC = {"RBT": "REBATE", "PRM": "PROMO", "SHT": "SHORT", "PRC": "PRICE", "LST": "LISTING", "RTN": "RETURN"}
SUM = {"R01": "REBATE", "P10": "PROMO", "S20": "SHORT", "C30": "PRICE", "L40": "LISTING", "T50": "RETURN"}
NG = {"REBATE": "REBATE", "PROMO": "PROMO", "SHORT DELIVERY": "SHORT", "PRICE ADJ": "PRICE",
      "LISTING FEE": "LISTING", "RETURNS": "RETURN"}


def _hbw_type(text):
    t = text.lower()
    for key, typ in (("rebate", "REBATE"), ("promo", "PROMO"), ("deal", "PROMO"), ("short", "SHORT"),
                     ("under-delivery", "SHORT"), ("pric", "PRICE"), ("listing", "LISTING"), ("return", "RETURN")):
        if key in t:
            return typ
    return "OTHER"


def read_deductions(supplier_dir):
    """Return a list of dicts: retailer, ded_ref, date, type, reference, amount, text."""
    out = []
    for path in sorted(glob.glob(os.path.join(supplier_dir, "remittances", "*"))):
        code = os.path.basename(path).split("_")[0]
        layout = RETAILER_BY_CODE[code]["layout"]
        if layout == "northgate":
            for r in csv.DictReader(open(path, newline="")):
                if r["Doc Type"] == "DED":
                    out.append(dict(retailer=code, ded_ref=r["Doc Ref"], date=r["Pay Date"], type=NG[r["Description"]],
                                    reference=r["Claim Ref"].strip().upper(), amount=-float(r["Amount"]), text=r["Description"]))
        elif layout == "kaya":
            for r in csv.DictReader(open(path, newline=""), delimiter=";"):
                if r["line_type"] == "DED":
                    d = datetime.strptime(r["date"], "%d/%m/%Y").date().isoformat()
                    out.append(dict(retailer=code, ded_ref=r["deduction_no"], date=d, type=KAYA[r["reason_code"]],
                                    reference=r["reference"], amount=float(r["value"].replace(",", ".")), text=r["reason_code"]))
        elif layout == "bluecrest":
            lines = open(path).read().splitlines()
            d = re.search(r"Date: (\d{8})", lines[1]).group(1)
            d = datetime.strptime(d, "%Y%m%d").date().isoformat()
            for ln in lines[4:]:
                if ln.startswith("-") or ln[:3] == "INV":
                    continue
                typ, ref, ded, amt = ln[:4].strip(), ln[4:30].strip(), ln[30:44].strip(), ln[44:].strip()
                out.append(dict(retailer=code, ded_ref=ded, date=d, type=BLC[typ], reference=ref,
                                amount=-float(amt), text=typ))
        elif layout == "summit":
            for r in csv.DictReader(open(path, newline="")):
                if r["TXN"] != "PMT":
                    d = datetime.strptime(r["PAYDATE"], "%Y%m%d").date().isoformat()
                    out.append(dict(retailer=code, ded_ref=r["DOCNO"], date=d, type=SUM[r["TXN"]],
                                    reference=r["CLAIMREF"], amount=-float(r["AMT"]), text=r["TXN"]))
        else:
            for r in csv.DictReader(open(path, newline="")):
                if r["Item"] == "Deduction":
                    d = datetime.strptime(r["Payment Date"], "%d %b %Y").date().isoformat()
                    out.append(dict(retailer=code, ded_ref=r["Our Reference"], date=d, type=_hbw_type(r["Details"]),
                                    reference=r["Your Reference"], amount=-float(r["Amount (R)"].replace(",", "")),
                                    text=r["Details"]))
    return out
