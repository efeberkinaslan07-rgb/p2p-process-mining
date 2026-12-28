# Purchase-to-pay: process mining and AI invoice check

Where does a company lose time between ordering goods and paying the invoice, and can part of that work be automated?
I use a real event log to find the delays, build an invoice check for one of the causes, and then measure that check
with the same process mining method.

## Plan

- [x] 1. Load the event log into PostgreSQL, clean it and analyse it with SQL and PM4Py
- [x] 2. Build a dashboard and write recommendations
- [x] 3. Generate sample invoices and extract their fields with an LLM
- [x] 4. Check each invoice against its order with fixed rules and send unclear cases to a person (Camunda)
- [x] 5. Count how many of the planted errors were caught, and run process mining on the system's own log

## Data

The event log is the [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) dataset:
anonymized purchase orders from a coatings and paints company in the Netherlands. [data/README.md](data/README.md)
explains how to download it.

The log contains no invoice documents. The invoices in step 3 are synthetic, generated from selected orders, and
some contain errors I added on purpose. [docs/invoice_design.md](docs/invoice_design.md) describes them.

## Results

The [interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/efe.berkin.aslan/viz/Purchase-to-paywheredoespaymentwait/Dashboard)
shows how the delays shrink in a fair comparison, and which vendors have the most late blocks and late invoice entries.

![Process map from purchase order to payment](reports/process_map.svg)

The map shows the steps that order items really take, found with PM4Py. The longest wait comes after the invoice is
recorded. [reports/04_process_map.md](reports/04_process_map.md) explains how to read it.

The analysis with SQL covers three questions, each with a short report:

- [How long do payment blocks delay payment?](reports/01_payment_block.md)
- [Where do price and quantity changes occur, and do changed orders take longer?](reports/02_order_changes.md)
- [Why does it sometimes take long to record the invoice?](reports/03_invoice_entry.md)

[The recommendations](reports/05_recommendations.md) say what I would do first: warn when a payment block is about to
become late. On past data this would have meant checking about 33 orders per week.

[An LLM read 130 synthetic invoices](reports/06_invoice_reading.md): every field was right on 109 of them, and six had a wrong
quantity or bank account.

[The rules](docs/check_rules.md) then approved 65 of them, rejected 15 and sent 50 to a person. [They stopped
all 60 planted errors](reports/07_invoice_check.md) and, because of reading mistakes, 5 of the 70 invoices that were fine. I knew
the errors when I wrote the rules, so this shows that the check works as designed, not how it would do in a real company.

[Process mining on the check itself](reports/08_check_process.md) shows that 80 invoices needed no person. Of the 50 that
did, 15 were fine to pay, and the report names two changes that might avoid those 15 reviews.

![The way of an invoice through the check](reports/check_process_map.svg)

## Run the analysis

Download the event log as described in [data/README.md](data/README.md). With PostgreSQL running (I use version 18):

```bash
python3 src/xes_to_csv.py
createdb p2p
psql -d p2p -f sql/00_load.sql -f sql/01_invoice_items.sql -f sql/02_payment_block.sql \
  -f sql/03_order_changes.sql -f sql/04_invoice_entry.sql -f sql/05_excluded_items.sql \
  -f sql/06_process_paths.sql -f sql/08_block_alert.sql
```

The dashboard reads two CSV files. `mkdir -p data/dashboard && psql -d p2p -f sql/07_dashboard.sql` writes them.

The synthetic invoices take two commands:

```bash
mkdir -p data/invoices && psql -d p2p -f sql/09_invoice_orders.sql
uv run --no-project --with reportlab==4.4.4 python src/make_invoices.py
```

`python3 src/read_invoices.py` lets an LLM read them. It needs Poppler and Codex, signed in with a ChatGPT account.
`python3 src/measure_reading.py` compares the results with the answers. `python3 src/check_invoices.py` checks what was read
against the orders. [docs/invoice_process.md](docs/invoice_process.md) explains how to run the same check as a process in
Camunda, where a person decides about the unclear invoices. After that, `python3 src/measure_check.py` compares the
decisions with the planted errors, and [reports/08_check_process.md](reports/08_check_process.md) has the commands for the
process map.

The process map is drawn with `uv run --no-project --with pm4py python src/process_map.py`.

The question reports also give a command that runs the same queries in DuckDB, without a database server. Both give the same
results.

## Who decides

The LLM only reads the invoices. Code approves or rejects them, and a person handles the unclear cases.
[docs/check_rules.md](docs/check_rules.md) lists the rules.
