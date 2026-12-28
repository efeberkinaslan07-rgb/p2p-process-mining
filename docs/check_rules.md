# Rules of the invoice check

[src/check_invoices.py](../src/check_invoices.py) compares what the LLM read with the order and gives one of three
decisions:

- **approve**: no rule found anything
- **review**: a person has to look
- **reject**: the invoice goes back to the vendor

The check is ordinary code. The same fields and the same earlier invoices always give the same decision, and every
decision that is not an approval comes with its reasons.

## Rules

| Rule | Finds | Decision |
|---|---|---|
| `missing_field` | A field is empty, or a date or amount cannot be read | review |
| `currency` | The currency is not EUR | review |
| `line_amount` | Quantity times unit price is not the line amount | review |
| `iban_digits` | The check digits of the bank account do not fit | review |
| `vat_or_gross` | VAT is not 21% of the net amount, or net plus VAT is not the gross amount | review |
| `wrong_total` | The lines do not add up to the net amount | reject |
| `no_order_number`, `unknown_order` | The order number is missing or does not exist | review |
| `vendor_name` | The name does not belong to the vendor of the order | review |
| `bank_account` | The account is not the one stored for the vendor | review |
| `unknown_item`, `missing_item` | An item is not in the order, or an ordered item is not on the invoice | review |
| `quantity` | More or less than ordered | review |
| `price` | A unit price differs from the order by more than 2% | review |
| `exact_duplicate` | An earlier invoice has the same number, order and gross amount | reject |
| `number_used` | The vendor has used this invoice number before, but order or amount differ | review |
| `order_invoiced` | The order was already invoiced under another number | review |

## Settings

Companies differ in what they accept, so the limits are in a file and not in the code:
[settings/default.toml](../settings/default.toml). It has the currency, the VAT rate, the price limit, how similar a vendor
name must be, and the list of rules that reject an invoice. The table above shows the default values, and all reports use
them.

To reject every invoice with a wrong quantity, for example, a company adds `"quantity"` to `rejecting_rules`. A rule that is
not in the list sends the invoice to a person. The file cannot switch a rule off or make it approve an invoice, so a
changed bank account always stops an invoice.

The LLM has no say in this. It may misread an invoice, and a vendor should get a reason for a rejection that can be checked.

What the file does not catch yet: a misspelled rule name in the list has no effect, and the reading rules `line_amount` and
`iban_digits` could be added, although their cause is often the LLM and not the vendor. The decisions do not record which
settings were used.

## Why most cases go to a person

A rejected invoice goes back to the vendor, so the default settings reject only when the invoice itself is clearly wrong and nothing else is
open. If a review rule finds something too, a person decides. An example: if the LLM skips a line, the total
looks wrong. The skipped item is then missing too, so the invoice goes to review and the vendor is not blamed for a reading
mistake.

A changed bank account is never accepted automatically. It can be a real change or an attempted fraud, and only a call to
the vendor can tell.

## Details

- **Vendor name:** the LLM misspelled 15 of 130 names, so the name does not have to match exactly. The name most similar to
  the one on the invoice must belong to the vendor of the order.
- **Missing order number:** the check looks for the vendor by bank account, then by name. If that vendor has only one order,
  it suggests the order and compares the invoice with it, so the person has less to look up. The invoice still goes to
  review.
- **Misread lines:** if a line does not add up, it is not compared with the order. Otherwise one misread quantity would be
  reported twice.
- **Duplicates:** an invoice is compared with all earlier ones that were not rejected, including those still waiting for a
  person. A corrected invoice may therefore use the number of the rejected one.

## Result on the 130 invoices

65 are approved, 50 go to a person and 15 are rejected.

| Decision | Rule | Invoices |
|---|---|---|
| reject | `wrong_total` | 10 |
| reject | `exact_duplicate` | 5 |
| review | `price` | 10 |
| review | `quantity` | 10 |
| review | `bank_account` | 10 |
| review | `no_order_number`, `unknown_order` | 10 |
| review | `order_invoiced` | 5 |
| review | `line_amount` | 4 |
| review | `iban_digits` | 2 |

One invoice breaks two rules, so the table adds up to 131. These numbers say what the check did. Whether it was
right is measured in step 5, and until then the rules stay as they are.

## Limits

- I planted the errors myself and knew them when I wrote the rules. The 2% price limit lies between the small differences
  (up to 1%) and the wrong prices (from 5%) of my own design, so it will separate them easily. A company would have to choose
  the limit from its own invoices.
- The price limit is a percentage only. On a large order, 2% can be a lot of money, so a company would probably add a
  maximum in euros.
- The check expects one invoice for the whole order. Partial invoices always go to a person.
- Lines are matched by the exact product name. Vendors who use their own names would need item numbers or a mapping.
- Real vendors sometimes round unit prices, so quantity times price can miss the line amount by a few cents. The rule
  allows no difference, because the generated invoices have none.
- The goods receipt is not checked. All goods of these orders had arrived.

## Reproduce

```bash
python3 src/check_invoices.py
python3 -m unittest discover tests
```

The first command prints every invoice that is not approved, with its reasons. The second tests the rules on small
made-up cases, including some that do not occur among the 130 invoices.
