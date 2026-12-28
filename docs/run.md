# Run the project

All commands run from the project root. They need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/), which
fetches the Python packages.

## Analysis

Download the event log as described in [data/README.md](../data/README.md). With PostgreSQL running (I use version 18):

```bash
python3 src/xes_to_csv.py
createdb p2p
psql -d p2p -f sql/00_load.sql -f sql/01_invoice_items.sql -f sql/02_payment_block.sql \
  -f sql/03_order_changes.sql -f sql/04_invoice_entry.sql -f sql/05_excluded_items.sql \
  -f sql/06_process_paths.sql -f sql/08_block_alert.sql
```

The dashboard reads two CSV files. `mkdir -p data/dashboard && psql -d p2p -f sql/07_dashboard.sql` writes them.

## Synthetic invoices

They take two commands:

```bash
mkdir -p data/invoices && psql -d p2p -f sql/09_invoice_orders.sql
uv run --no-project --with reportlab==4.4.4 python src/make_invoices.py
```

## Invoice check

`python3 src/read_invoices.py` lets an LLM read them. It needs Poppler and Codex, signed in with a ChatGPT account.
`python3 src/measure_reading.py` compares the results with the answers. `python3 src/check_invoices.py` checks what was read
against the orders. [docs/invoice_process.md](invoice_process.md) explains how to run the same check as a process in
Camunda, where a person decides about the unclear invoices. After that, `python3 src/measure_check.py` compares the
decisions with the planted errors, and [reports/08_check_process.md](../reports/08_check_process.md) has the commands for the
second process map.

## Process map and DuckDB

The process map of the event log is drawn with `uv run --no-project --with pm4py python src/process_map.py`.

The question reports also give a command that runs the same queries in DuckDB, without a database server. Both give the same
results.

## Tests

```bash
python3 -m unittest discover tests
```
