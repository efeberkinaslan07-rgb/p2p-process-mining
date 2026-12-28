# How many errors does the invoice check catch?

The rules stopped all 60 invoices with a serious error, each for the right reason. They also stopped 5 of the 70 invoices
that were fine (7%), because the LLM had misread them. No fine invoice was rejected without a person looking at it.

I planted the errors myself and knew them when I wrote the rules. The result shows that the check works as designed. It does
not show that it would find every error in a real company.

## What the rules decided

| Kind of invoice | Approved | Sent to a person | Rejected |
|---|---|---|---|
| Correct (60) | 56 | 4 | 0 |
| Small price difference, up to 1% (10) | 9 | 1 | 0 |
| Wrong price (10) | 0 | 10 | 0 |
| Wrong quantity (10) | 0 | 10 | 0 |
| Wrong total (10) | 0 | 0 | 10 |
| Missing or unknown order number (10) | 0 | 10 | 0 |
| Changed bank account (10) | 0 | 10 | 0 |
| Duplicate (10) | 0 | 5 | 5 |

80 of the 130 invoices (62%) needed no person.

## The money

| Kind of error | Added to the net amounts |
|---|---|
| Duplicates | EUR 28,649.00 |
| Wrong prices | EUR 7,544.60 |
| Wrong quantities | EUR 5,271.06 |
| Wrong totals | EUR 4,222.69 |

All of this, EUR 45,687.35, was stopped. The small price differences passed on purpose and cost EUR 147.89 on nine invoices.
The amounts follow from the errors I chose, so they are no estimate of what a company would save.

## What happened to the reading mistakes

The LLM misread a quantity or a bank account on six invoices. All six went to a person. On five of them nothing else was
wrong, and these are the five fine invoices that were stopped. The sixth also had a changed bank account.

On 15 invoices only the vendor name was misspelled. None was stopped because of it.

## Does the 2% price limit matter?

I ran the rules again with other limits:

| Limit | Wrong prices stopped | Small differences stopped |
|---|---|---|
| 0.5% | 10 of 10 | 8 of 10 |
| 1% | 10 of 10 | 1 of 10 |
| 2% (used) | 10 of 10 | 1 of 10 |
| 3% | 10 of 10 | 1 of 10 |
| 5% | 8 of 10 | 1 of 10 |
| 10% | 5 of 10 | 1 of 10 |

Any limit from 1% to 3% gives the same result, because I planted no difference between 1% and 5%. Real price differences
would also fall into this gap. The one small difference that is always stopped has a misread bank account.

## Limits

- With 60 errors and none missed, a miss rate of up to about 5% would still fit the result. For a single kind of error,
  with 10 invoices each, it says much less.
- Almost half of the invoices contain an error. If 50 of 1,000 invoices were wrong and the check worked equally well, it
  would stop those 50 and about 70 fine ones. More than half of the reviews would then be unnecessary.
- The check compares an invoice with the order only. It cannot notice a wrong order or goods that never arrived.
- Each invoice has one planted error at most, and the vendors use the product names of the order.
- What the person decided is not measured here. [docs/invoice_process.md](../docs/invoice_process.md) explains why.

## Reproduce

```bash
python3 src/measure_check.py
```

It needs the decisions that the Camunda process stored. [docs/invoice_process.md](../docs/invoice_process.md) describes how
to run the process.
