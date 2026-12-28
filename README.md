# Purchase-to-pay: process mining and AI invoice check

Where does a company lose time between ordering goods and paying the invoice, and can part of that work be automated? I
analysed a real event log with SQL and process mining, then built and measured an invoice check.

- Most payment blocks are harmless. In a log with 251,734 order items, about one in eight blocks is still there when the
  vendor is usually paid. Those items are paid a median of 28 days later than usual.
- A warning could find them early. Seven days ahead, it would have meant about 33 orders to check per week. Three out of
  four warnings would have been justified.
- The invoice check stopped all 60 errors I had planted in 130 synthetic invoices, and 5 of the 70 invoices that were
  fine. 80 invoices needed no person.

## Tools and languages

| Area | Used for this project |
|---|---|
| SQL | PostgreSQL 18, also run in DuckDB: joins, CTEs, window functions, medians |
| Python | pandas, standard library, unit tests |
| Process mining | PM4Py: process maps, paths, comparison with the process model |
| Business intelligence | Tableau Public |
| Process automation | Camunda 8 with a BPMN process, a form and Python workers |
| AI | GPT-6 Luna reads invoice PDFs into structured JSON |
| Other | Git and GitHub, SQLite, SVG |

## The analysis

[![Tableau dashboard: where does payment wait?](reports/dashboard.png)](https://public.tableau.com/app/profile/efe.berkin.aslan/viz/Purchase-to-paywheredoespaymentwait/Dashboard)

The [interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/efe.berkin.aslan/viz/Purchase-to-paywheredoespaymentwait/Dashboard)
shows why a fair comparison matters. Blocked items are paid 15 days later than others, but inside the same vendor the gap is
only about 3 days.

Each question has a short report:

- [How long do payment blocks delay payment?](reports/01_payment_block.md)
- [Where do price and quantity changes occur, and do changed orders take longer?](reports/02_order_changes.md)
- [Why does it sometimes take long to record the invoice?](reports/03_invoice_entry.md)
- [Which steps do the orders really take?](reports/04_process_map.md)

![Process map from purchase order to payment](reports/process_map.svg)

The longest wait comes after the invoice is recorded. [The recommendations](reports/05_recommendations.md) say what I would do
first: warn when a payment block is about to become late.

## The invoice check

An LLM reads the invoice, fixed rules compare it with the order, and a person decides the unclear cases. The LLM never
approves or rejects anything.

![The way of an invoice through the check](reports/check_process_map.svg)

- [The LLM](reports/06_invoice_reading.md) read every field correctly on 109 of 130 invoices. Six had a wrong quantity or bank
  account, and the rules noticed all six.
- [The rules](docs/check_rules.md) approved 65 invoices, rejected 15 and sent 50 to a person. A company can change the limits
  in a [settings file](settings/default.toml).
- [All 60 planted errors were stopped](reports/07_invoice_check.md). I knew the errors when I wrote the rules, so this shows
  that the check works as designed, not how it would do in a real company.
- [Process mining on the check itself](reports/08_check_process.md) shows where a person is needed, and names two changes that
  might avoid 15 of the 50 reviews.

Why this and not the warning, which is my first recommendation? I wanted to join two ideas in one project, process mining
and an AI-assisted invoice check. The check can also be built and tested with synthetic invoices, without access to a
company. A warning would have to prove its use in daily work.

## Data

The event log is the [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) by Boudewijn van
Dongen (CC BY 4.0): anonymized purchase orders from a coatings and paints company in the Netherlands. It has no invoice
documents, so [the invoices are synthetic](docs/invoice_design.md), made from selected orders, some with errors I added on
purpose.

## Run it

[docs/run.md](docs/run.md) has all commands. The data is not in this repository; [data/README.md](data/README.md) explains the
download.

| Folder | Content |
|---|---|
| `sql` | Loading, analysis and the data behind the dashboard |
| `src` | Python programs |
| `reports` | Results |
| `docs` | Design, rules and instructions |
| `camunda` | BPMN process and form |
| `settings` | Limits of the invoice check |
| `tests` | Tests of the rules and the invoice register |

## License

The code is under the [MIT License](LICENSE).
