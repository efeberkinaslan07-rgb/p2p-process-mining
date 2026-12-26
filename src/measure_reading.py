"""Compare the fields the LLM read with the correct answers.

This is the only program that opens the answers. It prints the tables for reports/06_invoice_reading.md.
Run from the project root: python3 src/measure_reading.py
"""

import argparse
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from read_invoices import fingerprint

FOLDER = Path("data/invoices")
HEADER = ["vendor_name", "invoice_number", "invoice_date", "order_number", "iban", "currency", "net", "vat", "gross"]
LINE = ["description", "quantity", "unit_price", "amount"]


def compare(read, correct):
    """Every field of one invoice as (name, value read, correct value). Lines are matched by position."""
    pairs = [(name, read[name], correct[name]) for name in HEADER]
    for number in range(max(len(read["lines"]), len(correct["lines"]))):
        read_line = read["lines"][number] if number < len(read["lines"]) else {}
        correct_line = correct["lines"][number] if number < len(correct["lines"]) else {}
        pairs += [(name, read_line.get(name), correct_line.get(name)) for name in LINE]
    return pairs


def iban_is_valid(iban):
    """The check digits of an IBAN reveal most typing and reading errors."""
    iban = iban or ""
    if not iban.isascii() or not iban.isalnum() or len(iban) < 5:
        return False
    return int("".join(str(int(character, 36)) for character in iban[4:] + iban[:4])) % 97 == 1


def line_fits(line):
    """Quantity times unit price is the amount. An amount that is not a number does not fit."""
    try:
        return line["quantity"] * Decimal(line["unit_price"]) == Decimal(line["amount"])
    except InvalidOperation:
        return False


def looks_wrong(fields):
    """Can the reading error be noticed without knowing the answer?"""
    reasons = []
    if not all(line_fits(line) for line in fields["lines"]):
        reasons.append("quantity x unit price is not the amount")
    if not iban_is_valid(fields["iban"]):
        reasons.append("IBAN check digits do not fit")
    return reasons


def print_table(title, counts):
    print(f"\n{title}")
    for name, (right, total) in counts.items():
        print(f"  {name:<24} {right:>5} of {total:<5} {100 * right / total:6.1f}%")


def main():
    parser = argparse.ArgumentParser(description="Compare the fields the LLM read with the correct answers.")
    parser.add_argument("--model", default="gpt-6-luna")
    model = parser.parse_args().model

    by_field, by_language, by_layout, by_kind = (defaultdict(lambda: [0, 0]) for _ in range(4))
    invoices = defaultdict(lambda: [0, 0])
    errors, flagged = [], []
    for answer in json.loads((FOLDER / "answers" / "answers.json").read_text()):
        path = FOLDER / "read" / model / answer["file"].replace(".pdf", ".json")
        result = json.loads(path.read_text())
        if result.get("fingerprint") != fingerprint(FOLDER / "pdf" / answer["file"], result["model"], result["effort"]):
            raise SystemExit(f"{path} comes from another invoice or other settings. Read the invoices again.")
        fields = result["fields"]
        pairs = compare(fields, answer["fields"])
        wrong = [(name, read, correct) for name, read, correct in pairs if read != correct]
        for name, read, correct in pairs:
            for counts, key in ((by_field, name), (by_language, answer["language"]), (by_layout, f"layout {answer['layout']}")):
                counts[key][0] += read == correct
                counts[key][1] += 1
        by_kind[answer["kind"]][0] += not wrong
        by_kind[answer["kind"]][1] += 1
        invoices["all fields right"][0] += not wrong
        invoices["all fields right"][1] += 1
        important = [name for name, _, _ in wrong if name != "vendor_name"]
        invoices["right except vendor name"][0] += not important
        invoices["right except vendor name"][1] += 1
        errors += [(answer["file"], *error) for error in wrong]
        reasons = looks_wrong(fields)
        if reasons:
            flagged.append((answer["file"], reasons, bool(important)))

    print_table("Fields", by_field)
    print_table("All fields by language", by_language)
    print_table("All fields by layout", by_layout)
    print_table("Invoices", invoices)
    print_table("Invoices without any reading error, by kind", by_kind)
    print(f"\n{len(errors)} wrong fields (invoice, field, read, correct)")
    for error in errors:
        print("  " + " | ".join(map(str, error)))
    print("\nNoticed without the answers (invoice, reason, really misread)")
    for entry in flagged:
        print("  " + " | ".join(map(str, entry)))


if __name__ == "__main__":
    main()
