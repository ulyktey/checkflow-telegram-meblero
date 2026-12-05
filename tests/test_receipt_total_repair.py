import copy
import unittest
from decimal import Decimal

from shared.repair_receipt_totals import repair_candidate, review_can_follow


def cached_row(amount="3498.00", evidence="ДО СПЛАТИ 3498.00 грн", old="349"):
    item = {"receipt_date": "2026-12-04", "amount_candidate": amount,
            "amount_role": "payable_total", "amount_confidence": "high",
            "currency": "UAH", "evidence_text": evidence}
    raw = {**item, "document_type": "receipt", "printed_project_label": None,
           "payment_mark": "paid", "uncertainty_reason": None, "receipts": [item]}
    return {"raw_output": raw, "payable_total": Decimal(old), "currency": "UAH"}


class CachedRepairTests(unittest.TestCase):
    def test_repairs_reported_amount_without_mutating_provider_output(self):
        row = cached_row()
        original = copy.deepcopy(row)
        result = repair_candidate(row)
        self.assertEqual(result["payable_total"], Decimal("3498.00"))
        self.assertEqual(row, original)

    def test_repair_is_idempotent(self):
        row = cached_row()
        row["payable_total"] = repair_candidate(row)["payable_total"]
        self.assertIsNone(repair_candidate(row))

    def test_supplier_invoice_with_total_in_words(self):
        evidence = ("Видаткова накладна № 86589 від 20 листопада 2026 р.; "
                    "Всього з ПДВ: 2405,92; Всього на суму: "
                    "Дві тисячі чотириста п'ять гривень 92 копійки")
        row = cached_row(amount="2405.92", evidence=evidence, old="240")
        self.assertEqual(repair_candidate(row)["payable_total"], Decimal("2405.92"))

    def test_only_exact_legacy_damage_is_repaired(self):
        self.assertIsNone(repair_candidate(cached_row(old="348")))
        self.assertIsNone(repair_candidate(cached_row(evidence="ГОТІВКА 3498.00 грн")))
        self.assertIsNone(repair_candidate(cached_row(evidence="До сплати 3498.00; Всього 3499.00")))

    def test_multi_receipt_repair_requires_complete_total(self):
        row = cached_row(old="548")
        second = copy.deepcopy(row["raw_output"]["receipts"][0])
        second.update(amount_candidate="1999.00", evidence_text="До сплати 1999.00 грн")
        row["raw_output"]["receipts"].append(second)
        self.assertEqual(repair_candidate(row)["payable_total"], Decimal("5497.00"))
        second.update(amount_candidate=None, evidence_text="Нерозбірливо")
        self.assertIsNone(repair_candidate(row))

    def test_human_reviews_and_unrelated_decisions_are_preserved(self):
        row = cached_row()
        review = {"status": "confirmed", "confirmation_source": "automatic_extraction",
                  "updated_by_subject": "system:extraction", "payable_total": Decimal("349"),
                  "currency": "UAH"}
        self.assertTrue(review_can_follow(review, row, False))
        self.assertFalse(review_can_follow(review, row, True))
        self.assertFalse(review_can_follow(None, row, False))
        for field, value in (("status", "rejected"), ("confirmation_source", "reviewer"),
                             ("updated_by_subject", "user:123"), ("payable_total", Decimal("350")),
                             ("currency", "USD")):
            with self.subTest(field=field):
                self.assertFalse(review_can_follow({**review, field: value}, row, False))


if __name__ == "__main__":
    unittest.main()
