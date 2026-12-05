"""Regression coverage for amounts recovered from receipt evidence.

Run with PYTHONPATH=application python3 -m unittest discover -s tests.
"""

import unittest
from decimal import Decimal

from shared.receipt_extraction import _labeled_total_from_evidence, validate_model_output


class EvidenceAmountTests(unittest.TestCase):
    def test_complete_amount_is_preserved(self):
        for printed, expected in (
            ("3498.00", "3498.00"),
            ("3498,02", "3498.02"),
            ("1000", "1000"),
            ("12345.67", "12345.67"),
            ("1234567.89", "1234567.89"),
            ("349.00", "349.00"),
            ("0.02", "0.02"),
            ("1 234,56", "1234.56"),
            ("1\u00a0234,56", "1234.56"),
            ("1\u202f234,56", "1234.56"),
            ("1.234,56", "1234.56"),
            ("1 234 567.89", "1234567.89"),
            ("99999999999999.9999", "99999999999999.9999"),
        ):
            with self.subTest(printed=printed):
                self.assertEqual(
                    _labeled_total_from_evidence(f"ДО СПЛАТИ {printed} грн"), expected
                )

    def test_invalid_amount_is_not_truncated_to_valid_prefix(self):
        for printed in ("3498.00123", "100000000000000", "12 3456.00"):
            with self.subTest(printed=printed):
                self.assertIsNone(_labeled_total_from_evidence(f"ДО СПЛАТИ {printed} грн"))

    def test_conflicting_totals_are_not_recovered(self):
        self.assertIsNone(
            _labeled_total_from_evidence("До сплати 3498.00 грн; Всього 3499.00 грн")
        )

    def test_reported_receipt_remains_3498_through_validation(self):
        evidence = "ДО СПЛАТИ 3498.00 грн; ГОТІВКА 3498.00 грн; 4.12.2026 12:18:47"
        item = {
            "receipt_date": "2026-12-04",
            "amount_candidate": "3498.00",
            "amount_role": "payable_total",
            "amount_confidence": "high",
            "currency": "UAH",
            "evidence_text": evidence,
        }
        raw = {
            **item,
            "document_type": "receipt",
            "printed_project_label": None,
            "payment_mark": "paid",
            "uncertainty_reason": None,
            "receipts": [item],
        }
        for item_evidence in (evidence, ""):
            with self.subTest(item_evidence=item_evidence):
                item["evidence_text"] = item_evidence
                result = validate_model_output(raw)
                self.assertEqual(result["payable_total"], Decimal("3498.00"))
                self.assertEqual(result["amount_candidate"], "3498.00")
                self.assertEqual(result["receipt_breakdown"][0]["payable_total"], Decimal("3498.00"))


if __name__ == "__main__":
    unittest.main()
