import unittest

from shared.receipt_extraction import validate_model_output, validated_document_identity


class DocumentIdentityTests(unittest.TestCase):
    def test_order_and_receipt_numbers_require_matching_label_and_number(self):
        self.assertEqual(validated_document_identity("order", "81-3013835", "ЗАЯВКА № 81-3013835 від 18 грудня"),
                         {"kind": "order", "number": "81-3013835"})
        self.assertEqual(validated_document_identity("receipt", "12345", "Чек №12345"),
                         {"kind": "receipt", "number": "12345"})
        for kind, number, evidence in (("order", "81-3013835", "ЗАЯВКА № 81-3013057"),
                                        ("receipt", "12345", "код товару 12345"),
                                        ("order", "123", "Заявка №1234"),
                                        ("receipt", None, "Чек №12345")):
            with self.subTest(kind=kind, number=number):
                self.assertIsNone(validated_document_identity(kind, number, evidence))

    def test_old_extractions_remain_valid_and_multiple_receipts_have_no_identity(self):
        item = {"receipt_date": None, "amount_candidate": "100", "amount_role": "payable_total",
                "amount_confidence": "high", "currency": "UAH", "evidence_text": "До сплати 100"}
        raw = {**item, "document_type": "receipt", "printed_project_label": None,
               "payment_mark": "unknown", "uncertainty_reason": None, "receipts": [item]}
        self.assertNotIn("document_identity", validate_model_output(raw)["receipt_breakdown"][0])
        raw.update(document_number="81-3013835", document_number_kind="order",
                   document_number_evidence="Заявка №81-3013835")
        self.assertEqual(validate_model_output(raw)["receipt_breakdown"][0]["document_identity"]["number"], "81-3013835")
        raw["receipts"] = [item, item]
        self.assertTrue(all("document_identity" not in x for x in validate_model_output(raw)["receipt_breakdown"]))


if __name__ == "__main__":
    unittest.main()
