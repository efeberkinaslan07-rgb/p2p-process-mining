"""Check the fields the LLM read against the order and decide: approve, review or reject.

docs/check_rules.md explains the rules, settings/default.toml has the limits. No LLM is involved here, and the answers are never opened.

check() decides about one invoice and is what the Camunda process will call. Run as a program, this file checks all
invoices in the order in which they arrived and prints the decisions. From the project root:
python3 src/check_invoices.py
"""

import argparse
import csv
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

from read_invoices import PDFS, load_fields

COMPANY = Path("data/invoices/company")

SETTINGS = Path("settings/default.toml")

APPROVE, REVIEW, REJECT = "approve", "review", "reject"


@dataclass(frozen=True)
class Settings:
    """What a company can choose. The settings file explains each value."""

    currency: str
    vat_rate: Decimal
    vat_rounding: Decimal
    price_limit: Decimal
    name_similarity: Decimal
    rejecting_rules: frozenset  # every other rule sends the invoice to a person


@dataclass
class Company:
    """What the company knows: its vendors and the items of its orders."""

    vendors: dict  # vendor ID -> name and iban
    orders: dict  # order number -> list of items


@dataclass
class Result:
    decision: str = APPROVE
    reasons: list = field(default_factory=list)  # (rule, explanation)
    order: str | None = None  # the order the invoice was compared with
    vendor: str | None = None


def load_settings(path=SETTINGS):
    """Stops if a setting is missing or unknown, so that a typing error in a name is noticed."""
    with open(path, "rb") as file:
        values = tomllib.load(file, parse_float=Decimal)
    return Settings(**{**values, "rejecting_rules": frozenset(values["rejecting_rules"])})


def load_company():
    with open(COMPANY / "vendors.csv", newline="") as file:
        vendors = {row["vendor"]: row for row in csv.DictReader(file)}
    orders = {}
    with open(COMPANY / "order_items.csv", newline="") as file:
        for row in csv.DictReader(file):
            item = {**row, "quantity": int(row["quantity"]), "unit_price": Decimal(row["unit_price"])}
            orders.setdefault(row["purchasing_document"], []).append(item)
    for order, items in orders.items():
        if len({plain(item["description"]) for item in items}) < len(items):
            raise ValueError(f"Order {order} has two items with the same name, so invoice lines cannot be matched to them.")
    return Company(vendors, orders)


def amount(text):
    """Money as a number, or None if the text is not a plain amount such as 1234.50."""
    return Decimal(text) if re.fullmatch(r"[0-9]+(\.[0-9]{1,2})?", text or "") else None


def is_date(text):
    try:
        return bool(date.fromisoformat(text or ""))
    except ValueError:
        return False


def iban_is_valid(iban):
    """The check digits of an IBAN reveal most typing and reading errors."""
    iban = iban or ""
    if not iban.isascii() or not iban.isalnum() or len(iban) < 5:
        return False
    return int("".join(str(int(character, 36)) for character in iban[4:] + iban[:4])) % 97 == 1


def line_fits(line):
    """Quantity times unit price is the amount. An amount that is not a number does not fit."""
    price, total = amount(line["unit_price"]), amount(line["amount"])
    return price is not None and total is not None and line["quantity"] * price == total


def plain(text):
    """Text without differences in case and spacing."""
    return " ".join((text or "").casefold().split())


def closest_vendor(name, vendors, settings):
    """The vendor whose name is most similar, or None if no name is similar enough."""
    if not name:
        return None
    likeness = {vendor: SequenceMatcher(None, plain(name), plain(row["name"]), autojunk=False).ratio() for vendor, row in vendors.items()}
    best = max(likeness, key=likeness.get)
    return best if likeness[best] >= settings.name_similarity else None


def suggest_order(fields, company, settings):
    """Without a usable order number: find the vendor by bank account or name. Only a vendor with one order gives a hint."""
    vendor = next((vendor for vendor, row in company.vendors.items() if row["iban"] == fields["iban"]), None)
    vendor = vendor or closest_vendor(fields["vendor_name"], company.vendors, settings)
    orders = [order for order, items in company.orders.items() if items[0]["vendor"] == vendor]
    return vendor, orders[0] if len(orders) == 1 else None


def check_reading(fields, settings):
    """Is everything there, and do the numbers on the invoice fit together?"""
    for name in ("vendor_name", "invoice_number", "iban"):
        if not fields[name]:
            yield "missing_field", f"{name} is missing"
    if not is_date(fields["invoice_date"]):
        yield "missing_field", "invoice_date is missing or not a date"
    if not fields["lines"]:
        yield "missing_field", "the invoice has no lines"
    if fields["currency"] != settings.currency:
        yield "currency", f"the currency is {fields['currency']}, orders are in {settings.currency}"
    for number, line in enumerate(fields["lines"], start=1):
        if not line_fits(line):
            yield "line_amount", f"line {number}: {line['quantity']} x {line['unit_price']} is not {line['amount']}"
    if fields["iban"] and not iban_is_valid(fields["iban"]):
        yield "iban_digits", f"the check digits of {fields['iban']} do not fit"

    net, vat, gross = (amount(fields[name]) for name in ("net", "vat", "gross"))
    if None in (net, vat, gross):
        yield "missing_field", "net, VAT or gross amount is missing or not a number"
        return
    if net + vat != gross:
        yield "vat_or_gross", f"{net} + {vat} is not {gross}"
    if abs(vat - net * settings.vat_rate) > settings.vat_rounding:
        yield "vat_or_gross", f"{vat} is not {settings.vat_rate:.0%} of {net}"
    amounts = [amount(line["amount"]) for line in fields["lines"]]
    if amounts and None not in amounts and sum(amounts) != net:
        yield "wrong_total", f"the lines add up to {sum(amounts)}, the invoice says {net}"


def check_vendor(fields, vendor, company, settings):
    stored = company.vendors[vendor]
    if fields["vendor_name"] and closest_vendor(fields["vendor_name"], company.vendors, settings) != vendor:
        yield "vendor_name", f"the order belongs to {stored['name']}, the invoice comes from {fields['vendor_name']}"
    if iban_is_valid(fields["iban"]) and fields["iban"] != stored["iban"]:
        yield "bank_account", f"{fields['iban']} is not the stored account {stored['iban']}"


def check_items(fields, items, settings):
    """Compare quantities and prices with the order. Lines are matched by product name."""
    ordered = {plain(item["description"]): item for item in items}
    billed = Counter()
    unclear = set()
    for number, line in enumerate(fields["lines"], start=1):
        name = plain(line["description"])
        item = ordered.get(name)
        if not item:
            yield "unknown_item", f"line {number}: {line['description']} is not in the order"
            continue
        billed[name] += line["quantity"]
        # If the line does not add up, a number was misread or misprinted. Comparing it would only mislead.
        if not line_fits(line):
            unclear.add(name)
            continue
        price = amount(line["unit_price"])
        if abs(price - item["unit_price"]) > item["unit_price"] * settings.price_limit:
            change = 100 * (price / item["unit_price"] - 1)
            yield "price", f"line {number}: unit price {price}, ordered at {item['unit_price']} ({change:+.1f}%)"
    for name, item in ordered.items():
        if name not in billed:
            yield "missing_item", f"{item['description']} was ordered but is not on the invoice"
        elif name not in unclear and billed[name] != item["quantity"]:
            yield "quantity", f"{item['description']}: {billed[name]} invoiced, {item['quantity']} ordered"


def invoice_key(text):
    """The invoice number without spaces and signs, so that R18/0042 and R18-0042 are the same."""
    return "".join(character for character in plain(text) if character.isalnum())


def check_duplicate(fields, vendor, order, earlier):
    """Compare with the invoices that arrived before and were not rejected."""
    if not order:
        return
    number = invoice_key(fields["invoice_number"])
    for other in earlier:
        same_number = bool(number) and other["vendor"] == vendor and invoice_key(other["invoice_number"]) == number
        same_order = other["order"] == order
        if same_number and same_order and other["gross"] == fields["gross"]:
            yield "exact_duplicate", f"same number, order and amount as {other['file']}"
        elif same_number:
            yield "number_used", f"{other['file']} already has the number {fields['invoice_number']}"
        elif same_order:
            yield "order_invoiced", f"order {order} was already invoiced with {other['file']}"


def check(fields, company, earlier, settings):
    """Decide about one invoice. earlier: the entries register() made for previous invoices that were not rejected."""
    result = Result()
    result.reasons += check_reading(fields, settings)
    if fields["order_number"] in company.orders:
        result.order = fields["order_number"]
        result.vendor = company.orders[result.order][0]["vendor"]
    else:
        result.vendor, result.order = suggest_order(fields, company, settings)
        hint = f"probably {result.order}" if result.order else "no suggestion"
        if fields["order_number"]:
            result.reasons.append(("unknown_order", f"order {fields['order_number']} does not exist, {hint}"))
        else:
            result.reasons.append(("no_order_number", f"the order number is missing, {hint}"))
    if result.vendor:
        result.reasons += check_vendor(fields, result.vendor, company, settings)
    if result.order:
        result.reasons += check_items(fields, company.orders[result.order], settings)
    result.reasons += check_duplicate(fields, result.vendor, result.order, earlier)

    if result.reasons:
        # Reject only if nothing else is open. Otherwise the invoice may just have been misread.
        certain = all(rule in settings.rejecting_rules for rule, _ in result.reasons)
        result.decision = REJECT if certain else REVIEW
    return result


def register(file, fields, result):
    """What later invoices are compared with."""
    return {"file": file, "vendor": result.vendor, "order": result.order,
            "invoice_number": fields["invoice_number"], "gross": fields["gross"]}


def main():
    parser = argparse.ArgumentParser(description="Check the invoices the LLM has read.")
    parser.add_argument("--model", default="gpt-6-luna")
    model = parser.parse_args().model

    company, settings = load_company(), load_settings()
    earlier, decisions, rules = [], Counter(), Counter()
    for pdf in sorted(PDFS.glob("invoice_*.pdf")):
        fields = load_fields(pdf, model)
        result = check(fields, company, earlier, settings)
        # Invoices waiting for a person stay in the comparison, so a copy that arrives meanwhile is noticed.
        if result.decision != REJECT:
            earlier.append(register(pdf.name, fields, result))
        decisions[result.decision] += 1
        rules.update({(result.decision, rule) for rule, _ in result.reasons})
        for rule, explanation in result.reasons:
            print(f"{pdf.stem}  {result.decision:<8} {rule:<16} {explanation}")

    print("\nDecisions")
    for decision in (APPROVE, REVIEW, REJECT):
        print(f"  {decision:<8} {decisions[decision]:>4}")
    print("\nInvoices per rule")
    for (decision, rule), count in sorted(rules.items()):
        print(f"  {decision:<8} {rule:<16} {count:>4}")


if __name__ == "__main__":
    main()
