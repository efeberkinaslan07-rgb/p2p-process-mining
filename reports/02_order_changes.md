# Question 2: where do price and quantity changes occur, and do changed orders take longer?

Changes are concentrated in a few vendors and in subcontracting orders. Changed items do take longer, but most of that
gap comes from which vendors they belong to. For changes made in the first week after ordering, almost no
difference remains.

## Where changes occur

Of 193,642 order items created from January to September 2018, 21,134 (10.9%) had a price or quantity change. The
quantity changed on 14,134 items and the price on 8,984; 1,984 had both.

Packaging has the most changed items (42% of them), but its rate of 10% is close to the average. Trading & End Products
stands out: 25% of its items were changed, and it has 21% of all changed items with 9% of the items.

Half of the subcontracting items were changed (51%), compared with 10.5% of standard items. Three vendors
(vendorID_0197, vendorID_0316 and vendorID_0176) account for 13% of all changed items with under 2% of the items.

## Duration

Durations use the 129,369 items with goods received, then one invoice, then one payment. The invoice was recorded before
October 2018.

| Comparison, order to payment | Extra days for changed items |
|---|---|
| All items (median 94 against 77 days) | 17 |
| Inside the same vendor (104 vendors) | 5 |
| Inside the same vendor, changed in the first 7 days (45 vendors) | 0.4 |

The last row exists because a slow order has more time to be changed. It compares only items that were still
undelivered after 7 days and counts only changes made in those 7 days. The 5 days are also uneven: 61 of the 104 vendors
were slower when items were changed, and the median vendor differs by less than a day.

## Changes after the invoice

1,321 items were first changed after the invoice was recorded, and 85% of them had a payment block. For items that were
never changed the rate is 18%. In 1,044 of the 1,122 blocked cases the change came before the block was removed. That
fits an order being corrected so that a blocked invoice can be paid, but the log does not state the reason.

These cases matter for the invoice check in step 4, because order and invoice may have disagreed.

## Limits

- The log does not show the old and new price or quantity, so the size of a change is unknown.
- The within-vendor rows only cover vendors with at least 20 changed and 20 unchanged items.
- These are comparisons, not proof that a change caused a delay. Changes later than the first week may still matter.

## Reproduce

```bash
uv run --no-project --with duckdb python src/run_sql.py sql/03_order_changes.sql
```
