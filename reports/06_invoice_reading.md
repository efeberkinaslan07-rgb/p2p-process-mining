# How well does the LLM read the invoices?

GPT-6 Luna, a small model, read every field correctly on 109 of 130 invoices (84%). On another 15 only the vendor name was
misspelled. Six invoices (5%) have a serious mistake: a wrong quantity or a wrong bank account. In this sample, simple
arithmetic finds all six without knowing the answers.

This measures only the reading. How many planted errors the check catches is step 5.

## Fields

| Field | Read correctly |
|---|---|
| Vendor name | 115 of 130 (88.5%) |
| Bank account (IBAN) | 128 of 130 (98.5%) |
| Quantity | 319 of 323 (98.8%) |
| Invoice number, date, order number, currency | all 130 each |
| Net amount, VAT, gross amount | all 130 each |
| Description, unit price and amount of each line | all 323 each |

Counted by field, 2,441 of 2,462 are right (99.1%). That number flatters the result: one wrong field is enough
to spoil an invoice, and some fields are easy, such as the currency, which is always EUR.

A field counts as right only if it matches exactly. No mistake in 130 invoices does not mean that there will never be
one: an error rate of up to about 2% would still fit this result. German and English invoices were read equally well
(99.2% and 99.1%), and the three layouts lie between 98.7% and 99.4%.

Five invoices have no order number. The model left the field empty each time and did not invent one.

## The mistakes

- **Vendor names (15):** single letters are missing, added or swapped, such as "Holtarlhorst" for "Holtarhorst". The names
  are invented, so the model cannot know them. Well-known company names may be easier.
- **Quantities (4):** the model stopped at the thousands separator and read 5,279 as 5. The other 45 quantities of 1,000 or
  more were right. The answer form asks for a whole number there, which may have caused this.
- **Bank accounts (2):** one digit is missing in one, and digits are swapped in the other.

## What this means for the check in step 4

- Quantity times unit price must give the line amount. This rule finds the four wrong quantities.
- The check digits of an IBAN must fit. This rule finds the two wrong bank accounts. Without it, a misread account would
  look like a changed one.
- Neither rule raised a false alarm on the other 124 invoices. That was to be expected, because every invoice I generated
  has correct line amounts and valid check digits. Real invoices can break these rules without being misread.
- The vendor should be identified by the order number, not by the exact name. If the number is missing, the most similar
  name in the vendor list was the right one for all 15 misspelled names.

An invoice that breaks one of the two rules can be read again or sent to a person.

## Limits

- The invoices are clean, computer-made pages in three layouts. Scans, stamps and unknown layouts would be harder.
- I chose the two rules after seeing the mistakes. That they find all six here does not show that they find every
  serious mistake on new invoices.
- Every invoice was read once, with one model. Another run gives slightly different mistakes: when I read invoice 001 again
  in a test, its vendor name was misspelled, although it had been right the first time.
- With so few mistakes, the differences between layouts can be chance.
- I noticed the quantity problem while testing and left the first results as they were. Changing the settings after looking
  at the answers would have made the numbers look better than they are.

## Reproduce

```bash
python3 src/measure_reading.py
```

The program compares the saved results with the answers. [docs/invoice_design.md](../docs/invoice_design.md) describes how
the invoices were made and read.
