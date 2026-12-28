"""Tests for the rules, with a small made-up company. Run from the project root: python3 -m unittest discover tests"""

import copy
import sys
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from check_invoices import APPROVE, REJECT, REVIEW, Company, Settings, check, load_settings, register

# The values behind the numbers in the reports. test_default_file notices if the file no longer has them.
SETTINGS = Settings("EUR", Decimal("0.21"), Decimal("0.01"), Decimal("0.02"), Decimal("0.8"), frozenset({"wrong_total", "exact_duplicate"}))

DEFAULT = Path(__file__).parent.parent / "settings" / "default.toml"

IBAN, OTHER_IBAN = "NL53TEST7825761051", "NL07TEST4399300511"


def item(vendor, description, quantity, price):
    return {"vendor": vendor, "description": description, "quantity": quantity, "unit_price": Decimal(price)}


COMPANY = Company(
    vendors={
        "V1": {"name": "Holtarstein Supplies B.V.", "iban": IBAN},
        "V2": {"name": "Kelmarland Verpackungen B.V.", "iban": OTHER_IBAN},
    },
    orders={
        "1001": [item("V1", "Paint brush, 100 mm", 10, "2.00"), item("V1", "Sample tin, small", 4, "20.00")],
        "2001": [item("V2", "Metal tin, 1 l", 5279, "1.00")],
        "2002": [item("V2", "Metal tin, 5 l", 10, "3.00")],
    },
)

CORRECT = {
    "vendor_name": "Holtarstein Supplies B.V.",
    "invoice_number": "R18/0042",
    "invoice_date": "2018-03-01",
    "order_number": "1001",
    "iban": IBAN,
    "currency": "EUR",
    "lines": [
        {"description": "Paint brush, 100 mm", "quantity": 10, "unit_price": "2.00", "amount": "20.00"},
        {"description": "Sample tin, small", "quantity": 4, "unit_price": "20.00", "amount": "80.00"},
    ],
    "net": "100.00",
    "vat": "21.00",
    "gross": "121.00",
}


def invoice(**changes):
    return {**copy.deepcopy(CORRECT), **changes}


def with_line(number, quantity, price):
    """The correct invoice with one changed line. All amounts and totals are recalculated."""
    fields = invoice()
    fields["lines"][number].update(quantity=quantity, unit_price=price, amount=str(quantity * Decimal(price)))
    net = sum(Decimal(line["amount"]) for line in fields["lines"])
    vat = (net * Decimal("0.21")).quantize(Decimal("0.01"))
    return {**fields, "net": str(net), "vat": str(vat), "gross": str(net + vat)}


class Rules(unittest.TestCase):
    def expect(self, fields, decision, *rules, earlier=(), settings=SETTINGS):
        result = check(fields, COMPANY, earlier, settings)
        self.assertEqual((result.decision, sorted(rule for rule, _ in result.reasons)), (decision, sorted(rules)))
        return result

    def earlier(self, fields):
        return [register("first.pdf", fields, check(fields, COMPANY, [], SETTINGS))]

    def test_correct_invoice(self):
        self.expect(invoice(), APPROVE)

    def test_misspelled_vendor_name_is_accepted(self):
        self.expect(invoice(vendor_name="Holtarlstein Suplies B.V."), APPROVE)

    def test_other_vendor(self):
        self.expect(invoice(vendor_name="Kelmarland Verpackungen B.V."), REVIEW, "vendor_name")

    def test_price_limit(self):
        self.expect(with_line(1, 4, "20.40"), APPROVE)
        self.expect(with_line(1, 4, "20.41"), REVIEW, "price")
        self.expect(with_line(1, 4, "19.60"), APPROVE)
        self.expect(with_line(1, 4, "19.59"), REVIEW, "price")

    def test_quantity(self):
        self.expect(with_line(0, 11, "2.00"), REVIEW, "quantity")
        self.expect(with_line(0, 9, "2.00"), REVIEW, "quantity")

    def test_item_billed_twice(self):
        fields = invoice(net="120.00", vat="25.20", gross="145.20")
        fields["lines"].append(dict(fields["lines"][0]))
        self.expect(fields, REVIEW, "quantity")

    def test_unknown_item(self):
        fields = invoice()
        fields["lines"][0]["description"] = "Paint brush, 25 mm"
        self.expect(fields, REVIEW, "unknown_item", "missing_item")

    def test_wrong_total_is_rejected(self):
        self.expect(invoice(net="110.00", vat="23.10", gross="133.10"), REJECT, "wrong_total")

    def test_skipped_line_is_not_rejected(self):
        """If the LLM skips a line, the total seems wrong. A person has to look."""
        fields = invoice()
        fields["lines"].pop()
        self.expect(fields, REVIEW, "wrong_total", "missing_item")

    def test_misread_net_amount_is_not_rejected(self):
        self.expect(invoice(net="700.00"), REVIEW, "wrong_total", "vat_or_gross", "vat_or_gross")

    def test_misread_quantity_is_reported_once(self):
        fields = invoice(vendor_name="Kelmarland Verpackungen B.V.", order_number="2001", iban=OTHER_IBAN, net="5279.00",
                         vat="1108.59", gross="6387.59",
                         lines=[{"description": "Metal tin, 1 l", "quantity": 5, "unit_price": "1.00", "amount": "5279.00"}])
        self.expect(fields, REVIEW, "line_amount")

    def test_bank_account(self):
        self.expect(invoice(iban=OTHER_IBAN), REVIEW, "bank_account")
        self.expect(invoice(iban="NL53TEST7825761015"), REVIEW, "iban_digits")
        self.expect(invoice(iban=None), REVIEW, "missing_field")

    def test_vat(self):
        self.expect(invoice(vat="21.01", gross="121.01"), APPROVE)
        self.expect(invoice(vat="9.00", gross="109.00"), REVIEW, "vat_or_gross")
        self.expect(invoice(gross="122.00"), REVIEW, "vat_or_gross")

    def test_order_number_gives_a_suggestion(self):
        self.assertEqual(self.expect(invoice(order_number=None), REVIEW, "no_order_number").order, "1001")
        self.assertEqual(self.expect(invoice(order_number="9999"), REVIEW, "unknown_order").order, "1001")

    def test_no_suggestion_for_vendor_with_two_orders(self):
        fields = invoice(order_number=None, vendor_name="Kelmarland Verpackungen B.V.", iban=OTHER_IBAN)
        self.assertIsNone(self.expect(fields, REVIEW, "no_order_number").order)

    def test_order_of_another_vendor(self):
        self.expect(invoice(order_number="2002"), REVIEW, "vendor_name", "bank_account", "unknown_item", "unknown_item", "missing_item")

    def test_duplicates(self):
        earlier = self.earlier(invoice())
        self.expect(invoice(), REJECT, "exact_duplicate", earlier=earlier)
        self.expect(invoice(invoice_number="R18-0042"), REJECT, "exact_duplicate", earlier=earlier)
        self.expect(invoice(invoice_number="R18/0099"), REVIEW, "order_invoiced", earlier=earlier)
        self.expect(with_line(1, 4, "20.10"), REVIEW, "number_used", earlier=earlier)

    def test_copy_without_order_number_is_not_rejected(self):
        self.expect(invoice(order_number=None), REVIEW, "no_order_number", "exact_duplicate", earlier=self.earlier(invoice()))

    def test_empty_invoice(self):
        nothing = {name: None for name in CORRECT} | {"lines": []}
        self.assertEqual(check(nothing, COMPANY, [], SETTINGS).decision, REVIEW)

    def test_unreadable_amount(self):
        fields = invoice(net="NaN")
        fields["lines"][0]["amount"] = "1.234,50"
        self.expect(fields, REVIEW, "line_amount", "missing_field")

    def test_other_price_limit(self):
        strict, loose = (replace(SETTINGS, price_limit=Decimal(limit)) for limit in ("0.01", "0.05"))
        self.expect(with_line(1, 4, "20.40"), REVIEW, "price", settings=strict)
        self.expect(with_line(1, 4, "20.41"), APPROVE, settings=loose)

    def test_other_rejecting_rules(self):
        settings = replace(SETTINGS, rejecting_rules=frozenset({"quantity"}))
        self.expect(with_line(0, 11, "2.00"), REJECT, "quantity", settings=settings)
        self.expect(invoice(net="110.00", vat="23.10", gross="133.10"), REVIEW, "wrong_total", settings=settings)

    def test_default_file(self):
        self.assertEqual(load_settings(DEFAULT), SETTINGS)

    def test_misspelled_setting_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.toml"
            path.write_text(DEFAULT.read_text().replace("price_limit", "price_limt"))
            with self.assertRaises(TypeError):
                load_settings(path)


if __name__ == "__main__":
    unittest.main()
