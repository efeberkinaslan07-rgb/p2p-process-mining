"""Tests for the list of arrived invoices. Run from the project root: python3 -m unittest discover tests"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from check_invoices import APPROVE, REJECT, REVIEW, Result
from invoice_register import check_and_store, is_checked, known_files, store_decision


class Register(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "register.sqlite"

    def add(self, file, instance, decision=APPROVE):
        """Store an invoice and return the earlier invoices it was compared with."""
        seen = []

        def check(earlier):
            seen.extend(row["file"] for row in earlier)
            return Result(decision, [], "1001", "V1")

        check_and_store(file, instance, {"invoice_number": "7", "gross": "1.00"}, check, self.path)
        return seen

    def test_earlier_invoices(self):
        self.assertEqual(self.add("a", "1"), [])
        self.assertEqual(self.add("b", "2", REVIEW), ["a"])
        self.assertEqual(self.add("c", "3", REJECT), ["a", "b"])
        self.assertEqual(self.add("d", "4"), ["a", "b"])
        self.assertEqual(known_files(self.path), {"a", "b", "c", "d"})

    def test_invoice_rejected_by_a_person_is_left_out(self):
        self.add("a", "1", REVIEW)
        store_decision("a", "1", REJECT, "person", None, self.path)
        self.assertEqual(self.add("b", "2"), [])

    def test_checking_again_keeps_the_place(self):
        self.add("a", "1")
        self.add("b", "2")
        self.assertEqual(self.add("a", "3"), [])
        self.assertEqual(self.add("b", "4"), ["a"])

    def test_decision_of_an_outdated_run_is_refused(self):
        self.add("a", "1", REVIEW)
        self.add("a", "2", REVIEW)
        with self.assertRaises(LookupError):
            store_decision("a", "1", APPROVE, "person", None, self.path)

    def test_is_checked(self):
        self.assertFalse(is_checked("1", self.path))
        self.add("a", "1")
        self.assertTrue(is_checked("1", self.path))


if __name__ == "__main__":
    unittest.main()
