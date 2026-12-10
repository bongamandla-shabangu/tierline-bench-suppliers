# Checking retailer deductions: why spreadsheets catch about one in seven errors

*All data in this write-up is synthetic. No real supplier, retailer or product is described.*

## The problem

A supplier selling into large grocery retailers rarely gets paid the invoice amount. Each remittance arrives with deductions: rebates, promotion claims, short deliveries, price corrections, listing fees and returns. Most are correct. Some aren't, and each retailer only allows a limited time to query them.

In most mid-sized suppliers, the debtors team checks these by hand. To check one deduction properly, someone has to find the claim note, the invoice line, the proof of delivery, the promotion agreement and any credit note, and compare them. Across several retailers, each with its own file layout, that adds up to thousands of lookups a year. So the checks get shortened, and errors get through.

## What we measured

We generated a year of trading for 400 fictional suppliers (20 sets of 20) and five fictional retailers: 99,545 deductions, with 19,790 planted errors worth R59.2 million in total. The engine had not seen these sets before. The files are deliberately imperfect, as real ones are: missing claim notes, missing delivery records, references typed by hand, rounding and vague descriptions.

We compared two methods:

- **The spreadsheet method.** A clerk spots duplicate claim references, checks listing fees against the products they know have one, and disputes large short-delivery claims without checking the delivery note.
- **The Tierline engine.** It reads each retailer's layout, matches every deduction to its claim note, invoice line, proof of delivery, promotion and credit notes, and recomputes what was due under the trading terms.

## Results

| Method | Errors found | Value found | Correct deductions disputed |
| --- | --- | --- | --- |
| Spreadsheet method | 14% | 27% | 460 |
| Tierline engine | 92% | 97% | 0 |

The spreadsheet method finds duplicates with the same reference and listing fees for unknown products. It finds nothing in rebate rates, promotion dates, promotion rates, price claims or double-credited returns, because none of these can be seen without recomputing from the terms.

It also disputes 460 correct deductions, worth about R2.8 million. Each of those queries would be rejected, and they make every later query less credible.

The engine misses 8% of the errors, but only 3% of their value. The misses are deductions where the claim note or proof of delivery was missing from the files, amounts under R100, and cases the records can't settle. It lists all of these as "needs your check" instead of guessing, so it never disputes a correct deduction.

## What this means for suppliers

1. **Most errors are invisible without recomputing.** Rebate rates, promotion windows and price claims only look wrong when you rebuild what was due.
2. **Disputing blindly backfires.** A method that disputes large claims without evidence creates false claims and damages the relationship.
3. **Missing documents are the main limit.** The quality of the claim notes and delivery records decides how much can be checked.

## Reproduce it

Everything is in the repository: the generator, the spreadsheet baseline and the scorer. Run them with Python, standard library only, and score your own method against the same answer key.

## Limits

We wrote both the benchmark and the engine, so the engine has seen these file layouts. Real files vary more. This shows the method works, not what any particular supplier will find.
