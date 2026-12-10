"""Generate synthetic supplier data with planted deduction errors.

Usage:
    python -m supbench.generate --seed 7 --out data/seed7 [--suppliers 20]

Writes one folder per supplier (the files a supplier would send) and an
answer key in _truth/truth.csv. The answer key is only for scoring.
"""
import argparse
import csv
import json
import os
import random
from datetime import date, timedelta

from .common import AS_OF, PAYMENT_TERMS_DAYS, PERIOD_END, PERIOD_START, RETAILERS


def r2(x):
    return round(x + 1e-9, 2)


def daterange_weeks(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=7)


def next_friday(d):
    return d + timedelta(days=(4 - d.weekday()) % 7)


class Supplier:
    def __init__(self, idx, rng):
        self.id = f"S{idx:02d}"
        self.rng = rng
        self.retailers = rng.sample(RETAILERS, rng.randint(2, 4))
        n = rng.randint(12, 30)
        self.skus = {f"SKU-{idx:02d}{k:03d}": r2(rng.uniform(15, 250)) for k in range(n)}
        self.inv_seq = 0
        self.cn_seq = 0
        self.invoices = []       # line dicts
        self.deliveries = []
        self.credit_notes = []
        self.terms = {}
        self.deductions = []     # dicts incl. truth
        self.claims = {}         # retailer -> list of claim dicts
        self.ded_seq = {}
        self.claim_seq = {}

    # -- helpers -------------------------------------------------------
    def new_ded_ref(self, ret):
        self.ded_seq[ret] = self.ded_seq.get(ret, 0) + 1
        return f"{ret}{int(self.id[1:]):02d}{self.ded_seq[ret]:05d}"

    def new_claim(self, ret, **kw):
        self.claim_seq[ret] = self.claim_seq.get(ret, 0) + 1
        no = f"CL-{ret}-{int(self.id[1:]):02d}{self.claim_seq[ret]:05d}"
        rec = {"claim_no": no, **kw}
        self.claims.setdefault(ret, []).append(rec)
        return no

    def add_ded(self, ret, pay_date, typ, amount, label="valid", error="", recoverable=0.0, **kw):
        d = {"supplier": self.id, "retailer": ret, "ded_ref": self.new_ded_ref(ret), "date": pay_date,
             "type": typ, "amount": r2(amount), "label": label, "error": error,
             "recoverable": r2(recoverable), **kw}
        self.deductions.append(d)
        return d

    # -- build ---------------------------------------------------------
    def build(self):
        rng = self.rng
        for ret in self.retailers:
            code = ret["code"]
            prices = {s: r2(p * rng.uniform(0.95, 1.05)) for s, p in self.skus.items()}
            promos = []
            for k in range(rng.randint(6, 12)):
                sku = rng.choice(list(prices))
                start = PERIOD_START + timedelta(days=rng.randint(0, 300))
                end = start + timedelta(days=rng.randint(14, 28))
                promos.append({"promo_id": f"PRM-{code}-{self.id}-{k+1:02d}", "sku": sku,
                               "start": start.isoformat(), "end": end.isoformat(),
                               "rate_per_unit": r2(prices[sku] * rng.uniform(0.05, 0.15))})
            listing = []
            for sku in rng.sample(list(prices), rng.randint(1, 4)):
                m = PERIOD_START + timedelta(days=rng.randint(0, 330))
                listing.append({"month": m.strftime("%Y-%m"), "sku": sku,
                                "amount": float(rng.randrange(5000, 40001, 500))})
            self.terms[code] = {
                "retailer": ret["name"], "account": code,
                "rebate_pct": rng.choice([2.0, 2.5, 3.0, 4.0, 5.0, 6.0]),
                "prices": prices, "promotions": promos, "listing_fees": listing,
                "query_window_days": ret["window"], "payment_terms_days": PAYMENT_TERMS_DAYS,
            }
            self.build_trading(ret, prices)

    def build_trading(self, ret, prices):
        rng, code = self.rng, ret["code"]
        t = self.terms[code]
        promos = t["promotions"]
        lines_all = []
        for week in daterange_weeks(PERIOD_START + timedelta(days=rng.randint(0, 6)), PERIOD_END):
            if rng.random() > 0.85:
                continue
            self.inv_seq += 1
            inv = f"INV{int(self.id[1:]):02d}{self.inv_seq:05d}"
            po = f"PO-{code}-{rng.randint(100000, 999999)}"
            pay = next_friday(week + timedelta(days=PAYMENT_TERMS_DAYS))
            if pay > AS_OF:
                pay = None   # not yet paid
            lines = []
            for sku in rng.sample(list(prices), min(len(prices), rng.randint(2, 6))):
                qty = rng.randint(20, 400)
                price = prices[sku]
                over = rng.random() < 0.03
                if over:
                    price = r2(price * 1.08)
                ln = {"doc_no": inv, "date": week, "account": code, "order_no": po, "sku": sku,
                      "qty": qty, "unit_price": price, "amount_excl": r2(qty * price), "pay": pay,
                      "overpriced": over}
                lines.append(ln)
                # delivery record
                delivered = qty
                if rng.random() < 0.06:
                    delivered = qty - rng.randint(1, max(1, qty // 10))
                ln["delivered"] = delivered
                self.deliveries.append({"invoice_no": inv, "sku": sku, "qty_invoiced": qty,
                                        "qty_delivered": delivered, "pod_signed": "Y",
                                        "pod_ref": f"POD-{inv}-{sku[-3:]}"})
            self.invoices.extend(lines)
            lines_all.extend(lines)
            if pay is None:
                continue
            total = r2(sum(l["amount_excl"] for l in lines))
            # rebate on every paid invoice
            rate = t["rebate_pct"]
            if rng.random() < 0.04:
                bad = rate + rng.choice([1.0, 1.5, 2.0])
                amt = r2(total * bad / 100)
                self.add_ded(code, pay, "REBATE", amt, "invalid", "rebate_wrong_rate",
                             amt - r2(total * rate / 100), invoice_no=inv, rate_used=bad)
            else:
                self.add_ded(code, pay, "REBATE", total * rate / 100, invoice_no=inv, rate_used=rate)
            for ln in lines:
                d = ln["date"]
                for p in promos:
                    if p["sku"] == ln["sku"] and p["start"] <= d.isoformat() <= p["end"]:
                        unit = p["rate_per_unit"]
                        if rng.random() < 0.06:
                            bad = r2(unit * 1.25)
                            cl = self.new_claim(code, type="PROMO", invoice_no=inv, sku=ln["sku"], qty=ln["qty"],
                                                unit_amount=bad, amount=r2(ln["qty"] * bad), promo_id=p["promo_id"])
                            self.add_ded(code, pay, "PROMO", ln["qty"] * bad, "invalid", "promo_wrong_rate",
                                         ln["qty"] * (bad - unit), claim_no=cl, invoice_no=inv, sku=ln["sku"])
                        else:
                            cl = self.new_claim(code, type="PROMO", invoice_no=inv, sku=ln["sku"], qty=ln["qty"],
                                                unit_amount=unit, amount=r2(ln["qty"] * unit), promo_id=p["promo_id"])
                            self.add_ded(code, pay, "PROMO", ln["qty"] * unit, claim_no=cl, invoice_no=inv, sku=ln["sku"])
                if ln["delivered"] < ln["qty"]:
                    short = ln["qty"] - ln["delivered"]
                    cl = self.new_claim(code, type="SHORT", invoice_no=inv, sku=ln["sku"], qty=short,
                                        unit_amount=ln["unit_price"], amount=r2(short * ln["unit_price"]), promo_id="")
                    self.add_ded(code, pay, "SHORT", short * ln["unit_price"], claim_no=cl, invoice_no=inv, sku=ln["sku"])
                if ln["overpriced"]:
                    diff = r2(ln["unit_price"] - prices[ln["sku"]])
                    cl = self.new_claim(code, type="PRICE", invoice_no=inv, sku=ln["sku"], qty=ln["qty"],
                                        unit_amount=diff, amount=r2(ln["qty"] * diff), promo_id="")
                    self.add_ded(code, pay, "PRICE", ln["qty"] * diff, claim_no=cl, invoice_no=inv, sku=ln["sku"])
                if rng.random() < 0.02:
                    rq = rng.randint(1, max(1, ln["qty"] // 20))
                    cl = self.new_claim(code, type="RETURN", invoice_no=inv, sku=ln["sku"], qty=rq,
                                        unit_amount=ln["unit_price"], amount=r2(rq * ln["unit_price"]), promo_id="")
                    self.add_ded(code, pay, "RETURN", rq * ln["unit_price"], claim_no=cl, invoice_no=inv, sku=ln["sku"])
        self.plant_line_errors(ret, prices, lines_all)
        self.add_listing(ret)

    def plant_line_errors(self, ret, prices, lines):
        rng, code = self.rng, ret["code"]
        t = self.terms[code]
        paid = [l for l in lines if l["pay"]]
        if not paid:
            return
        # promo claimed outside its dates
        for _ in range(rng.randint(2, 5)):
            p = rng.choice(t["promotions"])
            cand = [l for l in paid if l["sku"] != p["sku"] or not (p["start"] <= l["date"].isoformat() <= p["end"])]
            ln = rng.choice(cand)
            unit = p["rate_per_unit"]
            cl = self.new_claim(code, type="PROMO", invoice_no=ln["doc_no"], sku=ln["sku"], qty=ln["qty"],
                                unit_amount=unit, amount=r2(ln["qty"] * unit), promo_id=p["promo_id"])
            self.add_ded(code, ln["pay"], "PROMO", ln["qty"] * unit, "invalid", "promo_outside_dates",
                         ln["qty"] * unit, claim_no=cl, invoice_no=ln["doc_no"], sku=ln["sku"])
        # short claimed on a fully delivered line
        full = [l for l in paid if l["delivered"] == l["qty"]]
        for _ in range(rng.randint(2, 5)):
            ln = rng.choice(full)
            short = rng.randint(1, max(1, ln["qty"] // 8))
            cl = self.new_claim(code, type="SHORT", invoice_no=ln["doc_no"], sku=ln["sku"], qty=short,
                                unit_amount=ln["unit_price"], amount=r2(short * ln["unit_price"]), promo_id="")
            self.add_ded(code, ln["pay"], "SHORT", short * ln["unit_price"], "invalid", "short_but_delivered",
                         short * ln["unit_price"], claim_no=cl, invoice_no=ln["doc_no"], sku=ln["sku"])
        # price claim on a correctly priced line
        ok = [l for l in paid if not l["overpriced"]]
        for _ in range(rng.randint(1, 3)):
            ln = rng.choice(ok)
            diff = r2(ln["unit_price"] * 0.05)
            cl = self.new_claim(code, type="PRICE", invoice_no=ln["doc_no"], sku=ln["sku"], qty=ln["qty"],
                                unit_amount=diff, amount=r2(ln["qty"] * diff), promo_id="")
            self.add_ded(code, ln["pay"], "PRICE", ln["qty"] * diff, "invalid", "price_claim_no_basis",
                         ln["qty"] * diff, claim_no=cl, invoice_no=ln["doc_no"], sku=ln["sku"])
        # return deducted although a credit note was already issued
        for _ in range(rng.randint(1, 2)):
            ln = rng.choice(paid)
            rq = rng.randint(1, max(1, ln["qty"] // 20))
            amt = r2(rq * ln["unit_price"])
            self.cn_seq += 1
            self.credit_notes.append({"doc_no": f"CN{int(self.id[1:]):02d}{self.cn_seq:05d}", "date": ln["date"] + timedelta(days=10),
                                      "account": code, "invoice_no": ln["doc_no"], "sku": ln["sku"], "qty": rq,
                                      "amount": amt, "reason": "Returned stock"})
            cl = self.new_claim(code, type="RETURN", invoice_no=ln["doc_no"], sku=ln["sku"], qty=rq,
                                unit_amount=ln["unit_price"], amount=amt, promo_id="")
            self.add_ded(code, ln["pay"], "RETURN", amt, "invalid", "return_already_credited", amt,
                         claim_no=cl, invoice_no=ln["doc_no"], sku=ln["sku"])
        # duplicates of valid claim-based deductions
        valid = [d for d in self.deductions if d["retailer"] == code and d["label"] == "valid" and d.get("claim_no")]
        for _ in range(rng.randint(2, 4)):
            if not valid:
                break
            src = rng.choice(valid)
            later = src["date"] + timedelta(days=7 * rng.randint(1, 6))
            if later > AS_OF:
                later = src["date"]
            cl = src["claim_no"]
            if rng.random() < 0.5:   # re-issued under a new claim number
                orig = next(c for c in self.claims[code] if c["claim_no"] == cl)
                cl = self.new_claim(code, **{k: v for k, v in orig.items() if k != "claim_no"})
            self.add_ded(code, later, src["type"], src["amount"], "invalid", "duplicate_deduction", src["amount"],
                         claim_no=cl, invoice_no=src.get("invoice_no", ""), sku=src.get("sku", ""))

    def add_listing(self, ret):
        rng, code = self.rng, ret["code"]
        t = self.terms[code]
        for lf in t["listing_fees"]:
            y, m = map(int, lf["month"].split("-"))
            pay = next_friday(date(y, m, 15))
            if pay <= AS_OF:
                self.add_ded(code, pay, "LISTING", lf["amount"], listing_month=lf["month"], sku=lf["sku"])
        if rng.random() < 0.6 and t["listing_fees"]:
            lf = rng.choice(t["listing_fees"])
            y, m = map(int, lf["month"].split("-"))
            m2 = date(y, m, 1) + timedelta(days=rng.randint(32, 120))
            m2s = m2.strftime("%Y-%m")
            pay = next_friday(date(m2.year, m2.month, 15))
            if pay <= AS_OF:
                self.add_ded(code, pay, "LISTING", lf["amount"], "invalid", "listing_fee_duplicate", lf["amount"],
                             listing_month=m2s, sku=lf["sku"])
        if rng.random() < 0.5:
            m = PERIOD_START + timedelta(days=rng.randint(0, 330))
            amt = float(rng.randrange(5000, 30001, 500))
            pay = next_friday(date(m.year, m.month, 15))
            if pay <= AS_OF:
                self.add_ded(code, pay, "LISTING", amt, "invalid", "listing_fee_not_agreed", amt,
                             listing_month=m.strftime("%Y-%m"),
                             sku=rng.choice([s for s in self.skus if s not in {lf["sku"] for lf in t["listing_fees"]}]))


# ---------------------------------------------------------------------------
# Writers: each fictional retailer sends remittances in its own layout.
# ---------------------------------------------------------------------------
NG_DESC = {"REBATE": "REBATE", "PROMO": "PROMO", "SHORT": "SHORT DELIVERY", "PRICE": "PRICE ADJ",
           "LISTING": "LISTING FEE", "RETURN": "RETURNS"}
KAYA_CODE = {"REBATE": "11", "PROMO": "21", "SHORT": "31", "PRICE": "41", "LISTING": "51", "RETURN": "61"}
BLC_CODE = {"REBATE": "RBT", "PROMO": "PRM", "SHORT": "SHT", "PRICE": "PRC", "LISTING": "LST", "RETURN": "RTN"}
SUM_CODE = {"REBATE": "R01", "PROMO": "P10", "SHORT": "S20", "PRICE": "C30", "LISTING": "L40", "RETURN": "T50"}


HBW_VARIANTS = {
    "PROMO": ["Promotional allowance", "Promo support", "Deal allowance"],
    "SHORT": ["Short delivery - stock not received", "Under-delivery claim"],
    "PRICE": ["Pricing correction", "Price variance"],
    "RETURN": ["Returns - damaged or expired stock", "Stock returned"],
}


def hbw_text(d):
    t = d["type"]
    h = sum(map(ord, d["ded_ref"]))
    if t == "REBATE":
        return f"Volume rebate on {d['invoice_no']}" if h % 3 else f"Rebate (volume) {d['invoice_no']}"
    if t != "LISTING" and h % 50 == 0:
        return "Trade adjustment"          # ambiguous: type only knowable from the claim note
    if t in HBW_VARIANTS:
        v = HBW_VARIANTS[t]
        return v[h % len(v)]
    if t == "LISTING":
        y, m = d["listing_month"].split("-")
        mon = date(int(y), int(m), 1).strftime("%b %Y")
        return f"New line listing fee {mon} {d['sku']}" if h % 2 else f"Listing/ranging fee {mon} {d['sku']}"


def ded_reference(d):
    if d["type"] == "REBATE":
        return d["invoice_no"]
    if d["type"] == "LISTING":
        return f"LF-{d['listing_month']}-{d['sku']}"
    return d.get("claim_no", "")


def money_comma(x):
    return f"{x:.2f}".replace(".", ",")


def write_remittances(sup, root):
    os.makedirs(os.path.join(root, "remittances"), exist_ok=True)
    for ret in sup.retailers:
        code, layout = ret["code"], ret["layout"]
        paid = {}
        for ln in sup.invoices:
            if ln["account"] == code and ln["pay"]:
                paid.setdefault(ln["pay"], {}).setdefault(ln["doc_no"], 0.0)
                paid[ln["pay"]][ln["doc_no"]] += ln["amount_excl"]
        deds = {}
        for d in sup.deductions:
            if d["retailer"] == code:
                deds.setdefault(d["date"], []).append(d)
        for k, day in enumerate(sorted(set(paid) | set(deds))):
            pid = f"{code}-PAY-{sup.id}-{k+1:04d}"
            invs = sorted(paid.get(day, {}).items())
            dl = deds.get(day, [])
            fn = os.path.join(root, "remittances", f"{code}_{day.isoformat()}")
            if layout == "northgate":
                with open(fn + ".csv", "w", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Remit No", "Pay Date", "Doc Type", "Doc Ref", "Claim Ref", "Description", "Amount"])
                    for inv, amt in invs:
                        w.writerow([pid, day.isoformat(), "INV", inv, "", "Invoice payment", f"{amt:.2f}"])
                    for d in dl:
                        ref = ded_reference(d)
                        if sum(map(ord, d["ded_ref"])) % 12 == 0:
                            ref = " " + ref.lower() + " "      # keyed in by hand
                        w.writerow([pid, day.isoformat(), "DED", d["ded_ref"], ref, NG_DESC[d["type"]], f"{-d['amount']:.2f}"])
            elif layout == "kaya":
                with open(fn + ".csv", "w", newline="") as f:
                    w = csv.writer(f, delimiter=";")
                    w.writerow(["payment_id", "date", "line_type", "reference", "deduction_no", "reason_code", "value"])
                    ds = day.strftime("%d/%m/%Y")
                    for inv, amt in invs:
                        w.writerow([pid, ds, "PAY", inv, "", "", money_comma(amt)])
                    for d in dl:
                        w.writerow([pid, ds, "DED", ded_reference(d), d["ded_ref"], KAYA_CODE[d["type"]], money_comma(round(d["amount"]))])
            elif layout == "bluecrest":
                with open(fn + ".txt", "w") as f:
                    f.write("BLUECREST FOODS - SUPPLIER REMITTANCE ADVICE\n")
                    f.write(f"Supplier: {sup.id}    Payment: {pid}    Date: {day.strftime('%Y%m%d')}\n")
                    f.write("-" * 78 + "\n")
                    f.write(f"{'TYP':<4}{'REFERENCE':<26}{'DEDUCTION':<14}{'AMOUNT':>16}\n")
                    for inv, amt in invs:
                        f.write(f"{'INV':<4}{inv:<26}{'':<14}{amt:>16.2f}\n")
                    for d in dl:
                        f.write(f"{BLC_CODE[d['type']]:<4}{ded_reference(d):<26}{d['ded_ref']:<14}{-d['amount']:>16.2f}\n")
                    f.write("-" * 78 + "\n")
            elif layout == "summit":
                with open(fn + ".csv", "w", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["PAYMENT", "PAYDATE", "TXN", "DOCNO", "CLAIMREF", "AMT"])
                    for inv, amt in invs:
                        w.writerow([pid, day.strftime("%Y%m%d"), "PMT", inv, "", f"{amt:.2f}"])
                    for d in dl:
                        w.writerow([pid, day.strftime("%Y%m%d"), SUM_CODE[d["type"]], d["ded_ref"], ded_reference(d), f"{-d['amount']:.2f}"])
            else:  # harbour
                with open(fn + ".csv", "w", newline="") as f:
                    w = csv.writer(f, quoting=csv.QUOTE_ALL)
                    w.writerow(["Payment Reference", "Payment Date", "Item", "Your Reference", "Our Reference", "Details", "Amount (R)"])
                    ds = day.strftime("%d %b %Y")
                    for inv, amt in invs:
                        w.writerow([pid, ds, "Invoice", inv, "", "Payment", f"{amt:,.2f}"])
                    for d in dl:
                        ref = d.get("claim_no", "") if d["type"] not in ("REBATE", "LISTING") else ""
                        w.writerow([pid, ds, "Deduction", ref, d["ded_ref"], hbw_text(d), f"-{d['amount']:,.2f}"])


def write_claims(sup, root):
    os.makedirs(os.path.join(root, "claims"), exist_ok=True)
    heads = {
        "northgate": ["Claim Ref", "Claim Type", "Invoice", "Article", "Qty", "Unit Value", "Claim Value", "Promotion"],
        "kaya":      ["deduction_reference", "category", "invoice_number", "product_code", "quantity", "unit", "total", "deal_id"],
        "bluecrest": ["CLAIM", "TYPE", "INVOICE", "SKU", "QTY", "RATE", "VALUE", "DEAL"],
        "summit":    ["CLAIMREF", "CLAIMTYPE", "DOCNO", "ITEM", "UNITS", "UNITVAL", "CLAIMVAL", "PROMO"],
        "harbour":   ["Claim Number", "Reason", "Invoice No", "Product", "Quantity", "Rate", "Claim Amount", "Deal Ref"],
    }
    for ret in sup.retailers:
        code = ret["code"]
        with open(os.path.join(root, "claims", f"{code}_claims.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(heads[ret["layout"]])
            for c in sup.claims.get(code, []):
                if sum(map(ord, c["claim_no"])) % 33 == 0:
                    continue    # claim note missing from the statement
                w.writerow([c["claim_no"], c["type"], c["invoice_no"], c["sku"], c["qty"],
                            f"{c['unit_amount']:.2f}", f"{c['amount']:.2f}", c.get("promo_id", "")])


def write_sage(sup, root):
    s = os.path.join(root, "sage")
    os.makedirs(s, exist_ok=True)
    with open(os.path.join(s, "customers.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Account", "Name", "Terms (days)"])
        for r in sup.retailers:
            w.writerow([r["code"], r["name"], PAYMENT_TERMS_DAYS])
    with open(os.path.join(s, "sales_invoices.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Document No", "Date", "Account", "Order No", "Item Code", "Qty", "Unit Price", "Line Total Excl"])
        for l in sup.invoices:
            w.writerow([l["doc_no"], l["date"].isoformat(), l["account"], l["order_no"], l["sku"], l["qty"],
                        f"{l['unit_price']:.2f}", f"{l['amount_excl']:.2f}"])
    with open(os.path.join(s, "credit_notes.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Document No", "Date", "Account", "Invoice No", "Item Code", "Qty", "Line Total Excl", "Reason"])
        for c in sup.credit_notes:
            w.writerow([c["doc_no"], c["date"].isoformat(), c["account"], c["invoice_no"], c["sku"], c["qty"],
                        f"{c['amount']:.2f}", c["reason"]])
    with open(os.path.join(root, "deliveries.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Invoice No", "Item Code", "Qty Invoiced", "Qty Delivered", "POD Signed", "POD Ref"])
        for d in sup.deliveries:
            if sum(map(ord, d["pod_ref"])) % 30 == 0:
                continue        # POD not captured
            w.writerow([d["invoice_no"], d["sku"], d["qty_invoiced"], d["qty_delivered"], d["pod_signed"], d["pod_ref"]])
    t = os.path.join(root, "terms")
    os.makedirs(t, exist_ok=True)
    for code, terms in sup.terms.items():
        with open(os.path.join(t, f"{code}.json"), "w") as f:
            json.dump(terms, f, indent=2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    ap.add_argument("--suppliers", type=int, default=20)
    a = ap.parse_args(argv)
    os.makedirs(os.path.join(a.out, "_truth"), exist_ok=True)
    truth = []
    for i in range(1, a.suppliers + 1):
        sup = Supplier(i, random.Random(a.seed * 1000 + i))
        sup.build()
        root = os.path.join(a.out, sup.id)
        os.makedirs(root, exist_ok=True)
        write_remittances(sup, root)
        write_claims(sup, root)
        write_sage(sup, root)
        truth.extend(sup.deductions)
    with open(os.path.join(a.out, "_truth", "truth.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["deduction_id", "supplier", "retailer", "ded_ref", "date", "type", "amount", "label", "error", "recoverable"])
        for d in truth:
            w.writerow([f"{d['supplier']}|{d['retailer']}|{d['ded_ref']}", d["supplier"], d["retailer"], d["ded_ref"],
                        d["date"].isoformat(), d["type"], f"{d['amount']:.2f}", d["label"], d["error"], f"{d['recoverable']:.2f}"])
    inv = [d for d in truth if d["label"] == "invalid"]
    print(f"Wrote {a.suppliers} suppliers to {a.out}: {len(truth)} deductions, {len(inv)} planted errors "
          f"worth R{sum(d['recoverable'] for d in inv):,.2f}")


if __name__ == "__main__":
    main()
