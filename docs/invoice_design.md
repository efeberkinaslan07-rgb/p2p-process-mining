# Design of the synthetic invoices

The event log has no invoice documents, so I generate them with [src/make_invoices.py](../src/make_invoices.py). This page
describes what goes into them. I decided on the errors before the first invoice existed.

## Orders

[sql/09_invoice_orders.sql](../sql/09_invoice_orders.sql) picks 120 real orders with 289 items, each from a different
vendor: 60 orders with one item, 40 with 2 to 4 items and 20 with 5 to 10. One invoice could have covered each of them
completely: all goods arrived on one day, all items were invoiced on one day, and no price or quantity was changed.
The choice looks random but is the same on every run.

These are the simple orders. Partial deliveries, services and orders above EUR 50,000 are left out.

## What is real and what is invented

| From the event log | Invented |
|---|---|
| Order and item number, vendor ID, product category | Vendor and buyer names, addresses, bank accounts |
| Value of each item | Quantity and unit price (they multiply to the real value), product names |
| Dates of order, goods receipt and invoice entry | Invoice number, VAT at 21% for every vendor |

The invoice date lies between goods receipt and invoice entry. Only a duplicate with a new number is dated later.
The bank code in every IBAN is TEST, which belongs to no bank, and a line at the bottom of each invoice says that it is
synthetic.

## Fields on each invoice

The LLM has to read these fields in step 3:

- Header: vendor name, invoice number, invoice date, order number, bank account (IBAN), currency
- Each line: description, quantity, unit price, line amount
- Totals: net amount, VAT, gross amount

There are three layouts, and half of the invoices are in German, half in English. Both are spread evenly over the kinds of
error, so neither gives an error away.

## Planted errors

There are 130 invoices, and each has one error at most.

| Kind | Invoices | What is different | Should the check stop it? |
|---|---|---|---|
| Correct | 60 | Nothing | No |
| Small price difference | 10 | One unit price is up to 1% higher | No |
| Wrong price | 10 | One unit price is 5 to 20% higher | Yes |
| Wrong quantity | 10 | One line bills 10 to 30% more than was ordered, at least one unit | Yes |
| Wrong total | 10 | The net amount is 5 to 15% higher than the sum of the lines | Yes |
| Order number | 10 | Missing on 5 invoices, unknown on 5 | Yes |
| Bank account | 10 | Not the account stored for this vendor | Yes |
| Duplicate | 10 | A correct order is invoiced again: 5 times with the same invoice number, 5 times with a new one | Yes |

"Stop" means that the invoice is rejected or sent to a person. [The rules](check_rules.md) say
which of the two applies.

## Files

`src/make_invoices.py` writes the invoices, company data and answers to `data/invoices`. It gives the same files on every
run.

| Path | Content | Who may read it |
|---|---|---|
| `pdf/invoice_001.pdf` to `invoice_130.pdf` | The invoices, numbered in the order in which they arrive | LLM |
| `company/order_items.csv` | Ordered quantity and unit price of each item | Check in step 4 |
| `company/vendors.csv` | Vendor names and stored bank accounts | Check in step 4 |
| `read/<model>/invoice_001.json` and so on | The fields the LLM found, written by `src/read_invoices.py` | Check in step 4 |
| `answers/answers.json` | The fields printed on each invoice, and the planted error | Only the final comparison |

## Reading the invoices

[src/read_invoices.py](../src/read_invoices.py) sends a picture of each invoice to GPT-6 Luna, a small model, and gets the
fields back in a fixed form ([src/invoice_schema.json](../src/invoice_schema.json)). The model is told to copy what is
printed, even if it looks wrong, and to leave missing fields empty. It is not told that errors were planted.

The model runs through Codex with a ChatGPT account, so there is no API bill. Codex could normally open files on the
computer, including the answers. Its tools are therefore switched off as far as possible, and the program rejects a result
if any tool was used. Unlike the generated invoices, the results can differ a little from run to run.

## Limits

- Almost half of the invoices contain an error, far more than in a real company. The results can show how many errors
  of each kind are caught and how many correct invoices are stopped, but not how often an alarm would be right in
  daily work.
- The PDFs are clean and contain real text. Scanned or handwritten invoices would be harder to read.
- Product names on the invoice are the same as in the order. Real vendors often use their own names.
- Item values in the event log are whole euros, so the line amounts of an unchanged item end in 00 cents. On 24 of the 30
  invoices with a changed price or quantity, a line amount has other cents. The check must not use this hint.
- With 10 invoices per kind, one missed error changes the result by 10 percentage points.
- I choose the errors and also build the check, so it will do better here than on errors nobody planned for.
