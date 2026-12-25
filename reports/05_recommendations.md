# Recommendations

Start with a warning for payment blocks that are about to become late. It is cheap, it can be tested in a few weeks, and
past data shows how much work it would create. The other two recommendations follow in the order I would try them.

## First: add the due dates

The event log has no payment terms. Without them nobody can say which payments are really late, or whether a late payment
costs the company anything. Paying later keeps cash in the company; paying after the due date can mean interest, a lost
discount or a dispute with the vendor. Until the due dates are added, "late" in these reports means later than the vendor
is usually paid.

## 1. Warn when a payment block is about to become late

Most blocks are harmless, so reducing all of them would be wasted effort. About one in eight is still there when the vendor
is usually paid, and those items are paid a median of 28 days after that point.

The rule: if an invoice is still blocked 7 days before the vendor is usually paid, tell the person responsible. I tested
three versions on the invoices recorded from January to September 2018:

| Warning | Orders to check per week | Items that would become late without action |
|---|---|---|
| 3 days before | about 27 | 90% |
| 7 days before | about 33 | 76% |
| 14 days before | about 50 | 54% |

Seven days leaves time to act, and three out of four warnings are justified. Ten vendors have half of the late blocks, so a
trial can begin with them.

What the test does not show: whether a warning gets a block removed sooner. Some blocks may be there for a good reason,
such as damaged goods. The usual payment time also comes from the same data, so real warnings would probably be somewhat
less accurate.

## 2. Ask why some invoices are recorded late

For 75 vendors at least half of the invoices are recorded 30 days or more after the goods arrive. Two of them,
vendorID_0127 and vendorID_0236, have 14% of all late entries, so I would ask about those first. The invoice may reach the
company late, wait inside the company, or follow an agreement with the vendor.

Recording the day on which each invoice arrives would answer this for all vendors. The gain may be small: late entries were
paid only about 9 days later.

## 3. Compare the invoice with the order when it is recorded

1,321 items were first changed after the invoice was recorded, and 85% of them were blocked. That suggests that invoice and
order did not match. A check at entry could find such cases at once.

This is the most expensive of the three and concerns a small group of items, so it comes last. The log does not contain the
old and new prices, so the mismatch itself cannot be confirmed here. Steps 3 to 5 of this project build such a check and
measure how many errors it finds.

## Not recommended

I would not try to speed up payment by reducing price and quantity changes. Changes made in the first week after ordering
made almost no difference to the duration.

## Sources

The figures come from the reports on [payment blocks](01_payment_block.md), [order changes](02_order_changes.md) and
[invoice entry](03_invoice_entry.md). The warning test is in [sql/08_block_alert.sql](../sql/08_block_alert.sql).
