# Question 1: how long do payment blocks delay payment?

Most blocks are removed long before the invoice would be paid anyway: after a median of 5 days, while payment takes
weeks. Compared inside the same vendor, blocked items are paid about 3 to 5 days later. About one in eight blocks is
removed later than the vendor is normally paid, and those are the ones worth looking at.

## Items compared

141,490 order items with one invoice, one payment, no cancelled invoice and at most one block removal. The invoice was
recorded before October 2018, because many later invoices were still unpaid when the log ends. 37,099 of these items
(26%) had a payment block.

## Findings

Blocked items were paid a median of 57 days after the invoice was recorded, other items after 42 days. Much of this
15-day gap comes from comparing different vendors. Inside the same vendor the gap is about 3 days (182 vendors with at
least 20 blocked and 20 unblocked items, weighted by blocked items).

Of 34,440 blocked items whose vendor has enough unblocked items to compare, 4,339 (12.6%) were still blocked when that
vendor is usually paid. These late items were paid a median of 28 days after the vendor's usual time. They come from
189 vendors, and the first three (vendorID_0118, vendorID_0104 and vendorID_0110) account for 21% of them.

When the invoice was recorded before the goods arrived, 11,960 of 11,961 items were blocked. When the goods came first,
19% were blocked. Blocks of the first kind are shorter: a median of 2.4 days against 8.3.

Packaging has 54% of all blocks. It is also the largest area, and 31% of its items are blocked, compared with 26%
overall.

## Items left out

The comparison above leaves out 10,454 items, mostly with a cancelled invoice or several invoices. They are only 7% of the
items but 34% of the order value, and 48% of them were blocked. The ten largest account for a third of that value.

With every paid item included, the gap inside the same vendor grows from 2.9 to 4.7 days by median. By mean it grows from
5.1 to 7.5 days, because a minority of long delays pulls the mean up. The conclusion holds, but the first number alone
was too low.

## Limits

- The late share depends on the definition. If "late" means more than 7 days after the vendor's usual time, it falls
  from 12.6% to 9.2%.
- The log has no payment terms, so "usually paid" means the vendor's median for unblocked items, not a due date.
- The log shows when a block was removed, not why it was set. A block that was never removed is invisible here.
- These are comparisons, not proof that the block caused the delay.
- Items on one invoice are often released together. The 4,339 late items come from 918 purchasing documents.

## Reproduce

```bash
uv run --no-project --with duckdb python src/run_sql.py sql/01_invoice_items.sql sql/02_payment_block.sql \
  sql/05_excluded_items.sql
```
