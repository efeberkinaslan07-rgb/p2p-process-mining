"""The list of invoices that have arrived, kept in data/invoices/register.sqlite.

The check needs it to notice duplicates: Camunda handles every invoice on its own and does not compare them. An invoice
keeps its place in the list if it is checked again.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

REGISTER = Path("data/invoices/register.sqlite")

TABLE = """
create table if not exists invoices (
    position integer primary key,       -- order of arrival
    file text not null unique,
    process_instance text not null,
    vendor text,
    order_number text,                  -- the order the invoice was compared with
    invoice_number text,
    gross text,
    rules text not null,                -- the rules that found something, as a JSON list
    check_decision text not null,       -- approve, review or reject
    decision text,                      -- approve or reject, empty while a person has to decide
    decided_by text,                    -- rules or person
    comment text
)"""


def connect(path):
    connection = sqlite3.connect(path, timeout=30, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute(TABLE)
    return closing(connection)


def check_and_store(file, process_instance, fields, check, path=REGISTER):
    """Compare an invoice with the earlier ones that were not rejected, and store it.

    check takes these earlier invoices and returns the result. Nothing else can be stored in between, so two copies
    checked at the same moment cannot both pass.
    """
    with connect(path) as connection:
        connection.execute("begin immediate")
        known = connection.execute("select position from invoices where file = ?", (file,)).fetchone()
        position = known["position"] if known else connection.execute("select coalesce(max(position), 0) + 1 from invoices").fetchone()[0]
        earlier = [
            {"file": row["file"], "vendor": row["vendor"], "order": row["order_number"],
             "invoice_number": row["invoice_number"], "gross": row["gross"]}
            for row in connection.execute(
                "select * from invoices where position < ? and coalesce(decision, check_decision) <> 'reject' order by position",
                (position,))
        ]
        result = check(earlier)
        connection.execute(
            "insert or replace into invoices (position, file, process_instance, vendor, order_number, invoice_number, gross, "
            "rules, check_decision) values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (position, file, process_instance, result.vendor, result.order, fields["invoice_number"], fields["gross"],
             json.dumps([rule for rule, _ in result.reasons]), result.decision))
        connection.execute("commit")
    return result


def store_decision(file, process_instance, decision, decided_by, comment, path=REGISTER):
    """Fails if the invoice was started again since: only the newest check of an invoice counts."""
    with connect(path) as connection:
        changed = connection.execute("update invoices set decision = ?, decided_by = ?, comment = ? where file = ? and process_instance = ?",
                                     (decision, decided_by, comment, file, process_instance)).rowcount
    if changed != 1:
        raise LookupError(f"{file} is not in the register, or was started again since")


def is_checked(process_instance, path=REGISTER):
    with connect(path) as connection:
        return connection.execute("select 1 from invoices where process_instance = ?", (process_instance,)).fetchone() is not None


def known_files(path=REGISTER):
    with connect(path) as connection:
        return {row["file"] for row in connection.execute("select file from invoices")}
