"""Generate the 130 synthetic invoices described in docs/invoice_design.md.

data/invoices/pdf/invoice_001.pdf ...   the invoices, numbered in the order in which they arrive
data/invoices/company/order_items.csv   what the company ordered: quantity and unit price per item
data/invoices/company/vendors.csv       the vendors with the bank account the company has stored
data/invoices/answers/answers.json      the fields printed on each invoice and the planted error

Only the answers say which invoices contain an error. Nothing that reads or checks invoices may open that file.

Needs data/invoices/orders.csv from sql/09_invoice_orders.sql. Run from the project root:
uv run --no-project --with reportlab==4.4.4 python src/make_invoices.py
"""

import csv
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

from invoice_catalogue import BUYER, CITIES, NAME_ENDS, NAME_STARTS, PRODUCTS, STREETS, TRADES
from invoice_layouts import draw

FOLDER = Path("data/invoices")
EVENT_LOG_CASES = Path("data/interim/cases.csv")
SEED = "p2p-invoices-1"

# How many of the 120 orders get which kind of invoice. The 10 duplicates are added afterwards.
KINDS = {
    "correct": 60,
    "small_price_difference": 10,
    "wrong_price": 10,
    "wrong_quantity": 10,
    "wrong_total": 10,
    "order_number": 10,
    "bank_account": 10,
}
DUPLICATES = 10
SHOULD_STOP = {"wrong_price", "wrong_quantity", "wrong_total", "order_number", "bank_account", "duplicate"}

# All money is counted in whole cents, so nothing is lost to rounding.


def generator(*parts):
    """A random generator that depends only on the seed and the given names."""
    return random.Random("|".join([SEED, *map(str, parts)]))


def read_orders():
    orders = {}
    with open(FOLDER / "orders.csv", newline="") as file:
        for row in csv.DictReader(file):
            orders.setdefault(row["purchasing_document"], []).append(row)
    return orders


def make_iban(rng):
    """A Dutch IBAN with valid check digits. The bank code TEST does not belong to a bank."""
    account = f"{rng.randrange(10**10):010d}"
    digits = "".join(str(int(character, 36)) for character in f"TEST{account}NL00")
    return f"NL{98 - int(digits) % 97:02d}TEST{account}"


def make_vendors(orders, language):
    names = [start + end for start in NAME_STARTS for end in NAME_ENDS]
    generator("vendor names").shuffle(names)
    vendors = {}
    for name, (order, rows) in zip(names, sorted(orders.items()), strict=True):
        vendor_id = rows[0]["vendor"]
        rng = generator("vendor", vendor_id)
        vendors[vendor_id] = {
            "vendor": vendor_id,
            "name": f"{name} {TRADES[rows[0]['spend_area']][language[order]]} B.V.",
            "street": f"{rng.choice(STREETS)} {rng.randint(1, 180)}",
            "city": f"{rng.randint(1000, 9999)} {rng.choice('BCDEGHJK')}{rng.choice('LMNPRSTV')} {rng.choice(CITIES)}",
            "iban": make_iban(rng),
        }
    return vendors


def split_value(cents, low, high, rng):
    """Find a quantity of at least 4 and a unit price that multiply to the value of the item."""
    choices = [(quantity, cents // quantity) for quantity in range(4, cents // 20 + 1) if cents % quantity == 0]
    usual = [choice for choice in choices if low * 100 <= choice[1] <= high * 100]
    if usual:
        return rng.choice(usual)
    return min(choices, key=lambda choice: min(abs(choice[1] - low * 100), abs(choice[1] - high * 100)))


def make_prices(order, rows):
    """Quantity and unit price of every item in the order."""
    rng = generator("prices", order)
    return [split_value(int(row["value_eur"]) * 100, *PRODUCTS[row["sub_spend_area"]][:2], rng) for row in rows]


def make_order_items(order, rows, prices, language):
    rng = generator("items", order)
    unused = {}
    items = []
    for row, (quantity, unit_price) in zip(rows, prices, strict=True):
        _, _, unit, products, variants = PRODUCTS[row["sub_spend_area"]]
        if row["sub_spend_area"] not in unused:
            names = [f"{product[language]}, {variant[language]}" for product in products for variant in variants]
            rng.shuffle(names)
            unused[row["sub_spend_area"]] = names
        items.append({
            "purchasing_document": order,
            "item": row["item"],
            "vendor": row["vendor"],
            "description": unused[row["sub_spend_area"]].pop(),
            "unit": unit[language],
            "quantity": quantity,
            "unit_price": unit_price,
        })
    return items


def make_invoice_number(day, rng):
    number = rng.randint(100, 9999)
    return rng.choice([f"{day.year}-{number:05d}", f"INV{number + 100000}", f"R{day:%y}/{number:04d}", f"{day:%y%m}{number:04d}"])


def add_totals(invoice, extra=0):
    invoice["net"] = sum(line["amount"] for line in invoice["lines"]) + extra
    invoice["vat"] = (invoice["net"] * 21 + 50) // 100
    invoice["gross"] = invoice["net"] + invoice["vat"]


def make_invoice(order, rows, items, vendor, kind, position, known_orders):
    """Write a correct invoice first, then plant the error."""
    rng = generator("invoice", order)
    received = date.fromisoformat(rows[0]["goods_received"])
    arrived = date.fromisoformat(rows[0]["invoice_recorded"])
    day = received + timedelta(days=rng.randint(0, (arrived - received).days))
    invoice = {
        "vendor_name": vendor["name"],
        "invoice_number": make_invoice_number(day, rng),
        "invoice_date": day,
        "order_number": order,
        "iban": vendor["iban"],
        "currency": "EUR",
        "lines": [
            {
                "description": item["description"],
                "unit": item["unit"],
                "quantity": item["quantity"],
                "unit_price": item["unit_price"],
                "amount": item["quantity"] * item["unit_price"],
            }
            for item in items
        ],
    }
    extra = 0
    change = None
    if kind in ("small_price_difference", "wrong_price", "wrong_quantity"):
        numbers = [n for n, line in enumerate(invoice["lines"]) if kind != "small_price_difference" or line["unit_price"] >= 100]
        number = rng.choice(numbers)
        line = invoice["lines"][number]
        field = "quantity" if kind == "wrong_quantity" else "unit_price"
        old = line[field]
        lowest, highest = {
            "small_price_difference": (old + 1, old * 101 // 100),
            "wrong_price": (-(-old * 105 // 100), old * 120 // 100),
            "wrong_quantity": (-(-old * 110 // 100), old * 130 // 100),
        }[kind]
        line[field] = rng.randint(lowest, highest)
        line["amount"] = line["quantity"] * line["unit_price"]
        show = str if field == "quantity" else money
        change = {"field": field, "line": number + 1, "ordered": show(old), "invoiced": show(line[field])}
    elif kind == "wrong_total":
        total = sum(line["amount"] for line in invoice["lines"])
        extra = rng.randint(-(-total * 5 // 100), total * 15 // 100)
        change = {"field": "net", "sum_of_lines": money(total), "invoiced": money(total + extra)}
    elif kind == "order_number":
        if position % 2 == 0:
            invoice["order_number"] = None
        else:
            while invoice["order_number"] in known_orders:
                invoice["order_number"] = order[:4] + f"{rng.randrange(10**6):06d}"
        change = {"field": "order_number", "ordered": order, "invoiced": invoice["order_number"]}
    elif kind == "bank_account":
        invoice["iban"] = make_iban(rng)
        change = {"field": "iban", "stored": vendor["iban"], "invoiced": invoice["iban"]}
    add_totals(invoice, extra)
    return {"order": order, "kind": kind, "change": change, "arrived": arrived, "vendor": vendor, "invoice": invoice}


def make_duplicate(original, new_number):
    """The same order invoiced again, either as a copy or with a new number and date."""
    rng = generator("duplicate", original["order"])
    invoice = dict(original["invoice"])
    arrived = original["arrived"] + timedelta(days=rng.randint(3, 30))
    if new_number:
        invoice["invoice_date"] = original["arrived"] + timedelta(days=rng.randint(1, (arrived - original["arrived"]).days))
        while invoice["invoice_number"] == original["invoice"]["invoice_number"]:
            invoice["invoice_number"] = make_invoice_number(invoice["invoice_date"], rng)
    change = {"field": "invoice_number" if new_number else None, "first_invoice": original}
    return {**original, "kind": "duplicate", "change": change, "arrived": arrived, "invoice": invoice}


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def answer(document):
    """The answer in the form in which it is stored: money as text with a decimal point, dates as YYYY-MM-DD."""
    invoice = document["invoice"]
    change = document["change"]
    if change and "first_invoice" in change:
        change = {**change, "first_invoice": change["first_invoice"]["file"]}
    return {
        "file": document["file"],
        "language": ("en", "de")[document["language"]],
        "layout": document["layout"] + 1,
        "kind": document["kind"],
        "should_stop": document["kind"] in SHOULD_STOP,
        "change": change,
        "order": document["order"],
        "fields": {
            "vendor_name": invoice["vendor_name"],
            "invoice_number": invoice["invoice_number"],
            "invoice_date": invoice["invoice_date"].isoformat(),
            "order_number": invoice["order_number"],
            "iban": invoice["iban"],
            "currency": invoice["currency"],
            "lines": [
                {
                    "description": line["description"],
                    "quantity": line["quantity"],
                    "unit_price": money(line["unit_price"]),
                    "amount": money(line["amount"]),
                }
                for line in invoice["lines"]
            ],
            "net": money(invoice["net"]),
            "vat": money(invoice["vat"]),
            "gross": money(invoice["gross"]),
        },
    }


def write_csv(path, columns, rows):
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    orders = read_orders()
    with open(EVENT_LOG_CASES, newline="") as file:
        known_orders = {row["purchasing_document"] for row in csv.DictReader(file)}

    # Languages and layouts are spread evenly over every kind, so neither gives an error away.
    prices = {order: make_prices(order, rows) for order, rows in orders.items()}
    shuffled = sorted(orders)
    generator("kinds").shuffle(shuffled)
    plan = []
    for kind, count in KINDS.items():
        # A unit price below one euro cannot rise by up to 1% and still be printed in whole cents.
        suitable = [o for o in shuffled if kind != "small_price_difference" or max(price for _, price in prices[o]) >= 100]
        plan += [(order, kind, position) for position, order in enumerate(suitable[:count])]
        shuffled = [order for order in shuffled if order not in suitable[:count]]
    language = {order: position // 5 % 2 for order, _, position in plan}
    layout = {order: position % 3 for order, _, position in plan}

    vendors = make_vendors(orders, language)
    order_items = {order: make_order_items(order, rows, prices[order], language[order]) for order, rows in sorted(orders.items())}

    documents = []
    for order, kind, position in plan:
        vendor = vendors[orders[order][0]["vendor"]]
        document = make_invoice(order, orders[order], order_items[order], vendor, kind, position, known_orders)
        documents.append({**document, "language": language[order], "layout": layout[order]})
    # The first 10 correct orders are 5 English and 5 German ones.
    documents += [make_duplicate(documents[position], position % 2 == 1) for position in range(DUPLICATES)]

    documents.sort(key=lambda document: (document["arrived"], generator("arrival", document["order"], document["kind"]).random()))
    for number, document in enumerate(documents, start=1):
        document["file"] = f"invoice_{number:03d}.pdf"
    # A duplicate refers to its first invoice, which only now has a file name.
    first = {document["order"]: document for document in documents if document["kind"] == "correct"}
    for document in documents:
        if document["kind"] == "duplicate":
            document["change"]["first_invoice"] = first[document["order"]]

    for name in ("pdf", "company", "answers"):
        shutil.rmtree(FOLDER / name, ignore_errors=True)
        (FOLDER / name).mkdir()
    for document in documents:
        draw(FOLDER / "pdf" / document["file"], document["invoice"], document["vendor"], BUYER, document["language"], document["layout"])
    write_csv(
        FOLDER / "company" / "order_items.csv",
        ["purchasing_document", "item", "vendor", "description", "unit", "quantity", "unit_price"],
        [{**item, "unit_price": money(item["unit_price"])} for items in order_items.values() for item in items],
    )
    write_csv(FOLDER / "company" / "vendors.csv", ["vendor", "name", "iban"], sorted(vendors.values(), key=lambda vendor: vendor["vendor"]))
    answers = [answer(document) for document in documents]
    (FOLDER / "answers" / "answers.json").write_text(json.dumps(answers, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(documents)} invoices written to {FOLDER / 'pdf'}")


if __name__ == "__main__":
    main()
