# Process map: from purchase order to payment

![Process map](process_map.svg)

The map covers 170,448 order items created from January to September 2018, all of the type "3-way match, invoice before
GR". 88% of the order items in the log have this type. Other types, such as consignment, follow a different process and would blur the
map.

## How to read it

Each arrow shows the share of items that take the step at least once and the median days until the next activity. A thicker
arrow means more items. Orange marks a median wait of 10 days or more.

## What it shows

The longest wait is at the end. After the invoice is recorded, items without a further step take a median of 41 days to be
paid. After a payment block is removed, it takes 30 days.

The vendor's invoice and the goods come in either order: 48% of items go from the invoice to the goods receipt, 36% the other
way. The second number is uncertain (see Limits).

There is no single standard path. The most common one covers 27% of items, and the five most common cover 61%. In total
there are 6,428 different paths.

| Most common paths | Items |
|---|---|
| Order, vendor invoice, goods, invoice recorded, paid | 27.3% |
| Order, goods, vendor invoice, invoice recorded, paid | 16.3% |
| Order, vendor invoice, goods, invoice recorded, block removed, paid | 6.1% |
| Order, order confirmation, goods, vendor invoice, invoice recorded, paid | 5.7% |
| Order, vendor invoice, invoice recorded, goods, block removed, paid | 5.1% |

## Limits

- The map leaves out activities found in under 5% of items, such as price changes (4.7%), deleted orders (3.8%) and cancelled
  invoices (3.1%), and steps taken by under 2.5% of items. The path table and the count of paths use all activities.
- The log puts the vendor's invoice at the end of its day. On 32,342 items the first goods receipt and the first vendor
  invoice share a day, and there the goods almost always appear first. The real order on those days is unknown, so the
  36% from goods to invoice is probably too high.
- The waits are medians of single steps. Adding them up does not give the median of the whole process.
- A long wait before payment is not automatically a delay, because the log has no payment terms.

## Reproduce

```bash
uv run --no-project --with pm4py python src/process_map.py
```

[sql/06_process_paths.sql](../sql/06_process_paths.sql) counts the same steps and paths in PostgreSQL.
