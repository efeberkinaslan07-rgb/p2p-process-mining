"""Compare the decisions of the invoice check with the planted errors.

Reads the decisions from data/invoices/register.sqlite, where the Camunda process stored them, and opens the answers. It
prints the tables for reports/07_invoice_check.md. Run from the project root: python3 src/measure_check.py
"""

import json
from collections import Counter, defaultdict
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import check_invoices
from invoice_register import REGISTER, connect
from measure_reading import compare

FOLDER = Path("data/invoices")
MODEL = "gpt-6-luna"

# The rules that name the planted error. A stop for another reason would be luck.
FITTING = {
    "wrong_price": {"price"},
    "wrong_quantity": {"quantity"},
    "wrong_total": {"wrong_total"},
    "order_number": {"no_order_number", "unknown_order"},
    "bank_account": {"bank_account"},
    "duplicate": {"exact_duplicate", "order_invoiced"},
}


def load():
    """One entry per invoice: the answer, the decisions and the fields that were misread."""
    with connect(REGISTER) as connection:
        register = {row["file"]: dict(row) for row in connection.execute("select * from invoices")}
    invoices = []
    for answer in json.loads((FOLDER / "answers" / "answers.json").read_text()):
        entry = register.pop(answer["file"])
        fields = json.loads((FOLDER / "read" / MODEL / answer["file"].replace(".pdf", ".json")).read_text())["fields"]
        invoices.append({
            **answer,
            "rules": set(json.loads(entry["rules"])),
            "check": entry["check_decision"],
            "final": entry["decision"],
            "decided_by": entry["decided_by"],
            "matched_order": entry["order_number"],
            "misread": sorted({name for name, read, correct in compare(fields, answer["fields"]) if read != correct}),
        })
    if register:
        raise SystemExit(f"The register has invoices without an answer: {', '.join(register)}")
    return invoices


def overcharge(invoice):
    """What the planted error adds to the net amount, in euros."""
    change = invoice["change"]
    if invoice["kind"] == "duplicate":
        return Decimal(invoice["fields"]["net"])
    if invoice["kind"] == "wrong_total":
        return Decimal(change["invoiced"]) - Decimal(change["sum_of_lines"])
    if invoice["kind"] in ("wrong_price", "small_price_difference", "wrong_quantity"):
        line = invoice["fields"]["lines"][change["line"] - 1]
        other = line["quantity"] if change["field"] == "unit_price" else Decimal(line["unit_price"])
        return (Decimal(change["invoiced"]) - Decimal(change["ordered"])) * other
    return None


def decisions_with_limit(limit):
    """Run the rules again with another price limit."""
    company = check_invoices.load_company()
    settings = replace(check_invoices.load_settings(), price_limit=limit)
    earlier, decisions = [], {}
    for pdf in sorted(check_invoices.PDFS.glob("invoice_*.pdf")):
        fields = check_invoices.load_fields(pdf, MODEL)
        result = check_invoices.check(fields, company, earlier, settings)
        if result.decision != check_invoices.REJECT:
            earlier.append(check_invoices.register(pdf.name, fields, result))
        decisions[pdf.name] = result.decision
    return decisions


def main():
    invoices = load()

    print("What the rules decided, by kind of invoice")
    by_kind = defaultdict(Counter)
    for invoice in invoices:
        by_kind[invoice["kind"]][invoice["check"]] += 1
    print(f"  {'':<24}{'approve':>8}{'review':>8}{'reject':>8}")
    for kind, counts in by_kind.items():
        print(f"  {kind:<24}{counts['approve']:>8}{counts['review']:>8}{counts['reject']:>8}")

    faulty = [invoice for invoice in invoices if invoice["should_stop"]]
    fine = [invoice for invoice in invoices if not invoice["should_stop"]]
    caught = [invoice for invoice in faulty if invoice["check"] != "approve"]
    stopped = [invoice for invoice in fine if invoice["check"] != "approve"]
    print(f"\nErrors stopped: {len(caught)} of {len(faulty)}")
    print(f"  for the right reason: {sum(bool(i['rules'] & FITTING[i['kind']]) for i in caught)}")
    print(f"  missed: {[i['file'] for i in faulty if i['check'] == 'approve']}")
    print(f"Invoices stopped although they are fine: {len(stopped)} of {len(fine)}")
    for invoice in stopped:
        print(f"  {invoice['file']} {invoice['kind']}: {invoice['check']}, {sorted(invoice['rules'])}, misread {invoice['misread']}")
    print(f"Fine invoices rejected without a person: {sum(i['check'] == 'reject' for i in fine)}")
    print(f"Compared with the wrong order: {[i['file'] for i in invoices if i['matched_order'] != i['order']]}")

    print("\nMisread fields other than the vendor name")
    for invoice in invoices:
        serious = [name for name in invoice["misread"] if name != "vendor_name"]
        if serious:
            print(f"  {invoice['file']} {invoice['kind']}: {serious}, {invoice['check']}, {sorted(invoice['rules'])}")
    names = [invoice for invoice in invoices if invoice["misread"] == ["vendor_name"]]
    print(f"Only the vendor name misread: {len(names)}, stopped because of it: {sum('vendor_name' in i['rules'] for i in names)}")

    print("\nFinal decision, by kind of invoice (kind, decided by, decision)")
    final = Counter((invoice["kind"], invoice["decided_by"], invoice["final"]) for invoice in invoices)
    for (kind, decided_by, decision), count in final.items():
        print(f"  {kind:<24}{decided_by:<8}{decision or 'open':<8}{count:>4}")

    print("\nEuros added to the net amount (kind, invoices, stopped, not stopped)")
    for kind in by_kind:
        amounts = [(overcharge(i), i["check"] != "approve") for i in invoices if i["kind"] == kind and i["change"]]
        if amounts and amounts[0][0] is not None:
            print(f"  {kind:<24}{len(amounts):>4}{sum(a for a, s in amounts if s):>12}{sum(a for a, s in amounts if not s):>12}")

    print("\nOther price limits (limit, wrong prices stopped, small differences stopped)")
    kinds = {invoice["file"]: invoice["kind"] for invoice in invoices}
    for limit in ("0", "0.005", "0.01", "0.02", "0.03", "0.05", "0.07", "0.10", "0.15"):
        stopped = Counter(kinds[file] for file, decision in decisions_with_limit(Decimal(limit)).items() if decision != "approve")
        print(f"  {float(limit):>6.1%}{stopped['wrong_price']:>4} of 10{stopped['small_price_difference']:>4} of 10")


if __name__ == "__main__":
    main()
