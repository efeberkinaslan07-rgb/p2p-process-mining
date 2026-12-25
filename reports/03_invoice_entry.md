# Question 3: why does it sometimes take long to record the invoice?

One in five invoices is recorded 30 days or more after the goods arrived. In most of these cases the vendor's invoice
was already dated by then, and the same vendors come up again and again. A late entry is followed by a later payment,
but the payment slips by much less than the entry does.

## Items

135,280 items with a 3-way match, one goods receipt before October 2018, one vendor invoice date and one recorded
invoice that was not cancelled. The median time from goods to recorded invoice is 10 days. For 28,240 items (20.9%) it is
30 days or more. The report calls these late; 30 days is a threshold I chose, not a rule of the company.

## Where the time goes

In 76% of the late items the vendor's invoice date is not later than the goods receipt. On average, late items spent
2.8 days waiting for the vendor's invoice date and 52.5 days after both the goods and that date were there.

This does not show that the accounting team was slow. The log has the date on the vendor's invoice, not the day the
company received it. The 52.5 days can include late sending, the post and the queue before entry.

## Which vendors

For 75 vendors at least half of the items are late. They have 12.5% of the items and 43% of the late ones. The largest two,
vendorID_0127 (75% late) and vendorID_0236 (79% late), are both in Sales. A pattern this regular may come from an
agreement or a routine with the vendor. The log does not say.

By area, Trading & End Products (31%), Marketing (30%) and Sales (27%) have the highest late rates, and Packaging has 15%.
Items that require the goods receipt before the invoice are late in 42% of cases, other 3-way match items in 20%.

## Does payment come later too?

Inside the same vendor, late items were paid about 9 days later, counted from the goods receipt (141 vendors, 115 of them
in this direction). The comparison uses items still unpaid 30 days after the goods arrived, because an invoice entered
after day 30 cannot be paid before it. In the same comparison the invoice itself was recorded about 36 days later. The
rest is made up by a shorter wait between entry and payment.

## Limits

- Items with several goods receipts, several invoices or a cancelled invoice are left out. They are late more often
  (23% to 37%).
- 1,388 items have no vendor invoice date and are also left out. Their invoices were recorded after a median of 183 days.
- 3,595 items had no recorded invoice when the log ends.
- These are comparisons, not proof that late entry caused the later payment.

## Reproduce

```bash
uv run --no-project --with duckdb python src/run_sql.py sql/04_invoice_entry.sql
```
