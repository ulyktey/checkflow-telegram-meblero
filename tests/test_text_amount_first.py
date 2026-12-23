"""Regression tests for matching existing projects in compact expense messages."""

import unittest
from decimal import Decimal

from shared.text_project_match import extract_labels, match_amount_first_project, project_name_without_labels


class AmountFirstProjectTests(unittest.TestCase):
    def test_parentheses_become_distinct_labels_not_project_names(self):
        value = "Загальні ( реклама ) (інстаграм) (РЕКЛАМА)"
        self.assertEqual(project_name_without_labels(value), "Загальні")
        self.assertEqual(extract_labels(value), ["реклама", "інстаграм"])
        self.assertEqual(project_name_without_labels("Міша Декоративка) (стільниця Салдан)"), "Міша Декоративка")

    def test_matches_existing_project_with_optional_description(self):
        projects = [{"name": "Міша Декоративка", "is_archived": False}]
        for source, amount in (("270 Міша Декоративка", "270"),
                               ("10000 Міша Декоративка) (стільниця Салдан)", "10000")):
            with self.subTest(source=source):
                self.assertEqual(match_amount_first_project(source, Decimal(amount), projects),
                                 ("Міша Декоративка", "Міша Декоративка", amount))

    def test_rejects_ambiguous_archived_or_unrelated_records(self):
        project = {"name": "Міша Декоративка", "is_archived": False}
        for source, amount, projects in (
            ("270 Міша Декоративка", "271", [project]),
            ("270 Міша Декоративка доставка", "270", [project]),
            ("270 Міша Декоративка", "270", [{**project, "is_archived": True}]),
            ("270 Міша Декоративка", "270", [project, project]),
            ("270 Міша Декоративка", "270", []),
        ):
            with self.subTest(source=source, projects=projects):
                self.assertIsNone(match_amount_first_project(source, Decimal(amount), projects))
