"""Shared constants for the supplier deduction benchmark.

All companies, retailers and products are fictional. Amounts are in rand and
exclude VAT to keep the arithmetic easy to follow.
"""
from datetime import date

PERIOD_START = date(2025, 12, 1)
PERIOD_END = date(2026, 11, 30)
AS_OF = date(2026, 12, 15)          # the date the diagnostic is run
PAYMENT_TERMS_DAYS = 30

# Fictional retailers. Each sends remittances in its own layout and gives
# suppliers a different number of days to query a deduction.
RETAILERS = [
    {"code": "NGF", "name": "Northgate Fresh",   "layout": "northgate", "window": 60},
    {"code": "KAY", "name": "Kaya Markets",      "layout": "kaya",      "window": 90},
    {"code": "BLC", "name": "Bluecrest Foods",   "layout": "bluecrest", "window": 45},
    {"code": "SUM", "name": "Summit Value",      "layout": "summit",    "window": 30},
    {"code": "HBW", "name": "Harbour Wholesale", "layout": "harbour",   "window": 120},
]
RETAILER_BY_CODE = {r["code"]: r for r in RETAILERS}

# Canonical deduction types used in the answer key and by the scorer.
TYPES = ["REBATE", "PROMO", "SHORT", "PRICE", "LISTING", "RETURN"]

# Planted error types (the answer key's "error" column).
ERRORS = {
    "rebate_wrong_rate":       "Rebate deducted at a higher rate than agreed",
    "promo_outside_dates":     "Promotion claimed on an invoice outside the promotion dates",
    "promo_wrong_rate":        "Promotion claimed at a higher rate than agreed",
    "short_but_delivered":     "Short delivery claimed on a line delivered in full with a signed POD",
    "price_claim_no_basis":    "Price claim on a line invoiced at the agreed price",
    "listing_fee_not_agreed":  "Listing fee that is not in the trading terms",
    "listing_fee_duplicate":   "Agreed listing fee charged a second time",
    "duplicate_deduction":     "The same claim deducted twice",
    "return_already_credited": "Return deducted although the supplier already issued a credit note",
}
