# tierline-bench-suppliers

An open benchmark for one question: **how accurately can retailer deductions be checked against a supplier's trading terms and records?**

Suppliers lose money when deductions don't match what was agreed. This benchmark measures how well each method finds the mismatches, and how often it wrongly disputes a deduction that was correct.

All data is synthetic. Every supplier, retailer, product and amount is fictional.

## Results (seeds 100–119, unseen: 400 synthetic suppliers, 99,545 deductions)

| Method | Planted errors found | Value found | False claims |
| --- | --- | --- | --- |
| Spreadsheet method (`supbench.baseline`) | 2,768 of 19,790 (14.0%) | R15.9m of R59.2m (26.8%) | 460 (R2.8m of correct deductions disputed) |
| Tierline engine v0.3, automatic queries | 18,179 of 19,790 (91.9%) | R57.4m of R59.2m (97.0%) | 0 |

The engine was developed on other seeds; these were run once, afterwards.

The engine only queries a deduction when the amount is over R100 and its confidence is at least 0.85. What it misses are mostly deductions whose claim note or proof of delivery is missing from the files, small amounts, and genuinely ambiguous cases. It lists all of these as "needs your check" rather than guessing.

## What's in the data

For each synthetic supplier, the files a supplier would actually send:

| Folder or file | Contents |
| --- | --- |
| `remittances/` | Payment advices from five fictional retailers, each in its own layout: three CSV variants (one with semicolons and decimal commas), one fixed-width text report, one with free-text descriptions |
| `claims/` | Each retailer's claims statement, with its own column names |
| `sage/` | Accounting exports: customers, sales invoices, credit notes |
| `deliveries.csv` | Proof-of-delivery records |
| `terms/` | Trading terms per retailer: prices, rebate rate, promotions, listing fees, query window |

The files are realistically imperfect. Some claim notes and delivery records are missing, some references were typed by hand, one retailer rounds to whole rand, and some descriptions are vague.

`_truth/truth.csv` is the answer key. It labels every deduction valid or invalid and gives the recoverable amount. Methods must not read it.

## Planted errors

| Error | What it looks like |
| --- | --- |
| `rebate_wrong_rate` | Rebate deducted at a higher rate than agreed |
| `promo_outside_dates` | Promotion claimed on an invoice outside the promotion dates |
| `promo_wrong_rate` | Promotion claimed at a higher rate than agreed |
| `short_but_delivered` | Short delivery claimed on a line delivered in full with a signed POD |
| `price_claim_no_basis` | Price claim on a line invoiced at the agreed price |
| `listing_fee_not_agreed` | Listing fee that is not in the trading terms |
| `listing_fee_duplicate` | Agreed listing fee charged a second time |
| `duplicate_deduction` | The same claim deducted twice, sometimes under a new claim number |
| `return_already_credited` | Return deducted although a credit note was already issued |

## Run it

Python 3.9 or later, standard library only.

```
python -m supbench.generate --seed 7 --out data/seed7
python -m supbench.baseline data/seed7 baseline.csv
python -m supbench.score data/seed7 baseline.csv
```

To score your own method, write a CSV with columns `deduction_id` and `verdict` (`invalid` for each deduction you would dispute) and run the scorer on it. Deduction ids are `supplier|retailer|deduction reference`.

## How to read the scores

- **Errors found** is how many planted errors a method flags, by count and by rand value.
- **False claims** is how many correct deductions it disputes. Each one is a query the retailer would rightly reject, which costs time and goodwill. A good method finds errors without inventing disputes.

## Limits

The benchmark was written by the same team as the Tierline engine, so the engine has seen these layouts. Real remittances are messier and vary more. Treat these results as a test of method, not a promise of results on any particular supplier's data.

## Licence

MIT. See `LICENSE`.
