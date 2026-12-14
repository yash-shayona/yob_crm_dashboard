"""Isolated controller and importer checks using the shipping fixtures."""

from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from . import sales_targets
from ..yob_crm_dashboard.doctype.crm_sales_target.crm_sales_target import CRMSalesTarget


def reject(message):
    raise frappe.ValidationError(message)


class TargetValidationTest(TestCase):
    def validate(self, **changes):
        values = {
            "period_start": date(2024, 2, 1),
            "period_end": date(2024, 2, 29),
            "currency": "INR",
            "revenue_target": 25,
            "precision": lambda field: 2,
            "deal_count_target": None,
        }
        with patch.object(frappe, "throw", reject):
            CRMSalesTarget.validate(SimpleNamespace(**(values | changes)))

    def test_leap_month_and_optional_counts(self):
        for count in (0, None, "", 2):
            self.validate(deal_count_target=count)

    def test_invalid_period_currency_and_goals(self):
        for field, value in (
            ("period_start", date(2024, 2, 2)),
            ("period_end", date(2024, 2, 28)),
            ("period_end", date(2024, 3, 1)),
            ("currency", "USD"),
            ("revenue_target", -1),
            ("revenue_target", 0.0000000001),
            ("revenue_target", 0),
            ("deal_count_target", -1),
            ("deal_count_target", 1.5),
        ):
            with (
                self.subTest(field=field, value=value),
                self.assertRaises(frappe.ValidationError),
            ):
                self.validate(**{field: value})


class TargetImporterTest(TestCase):
    def setUp(self):
        api = self.enterContext(patch.object(sales_targets, "frappe"))
        api.throw.side_effect = reject
        self.enterContext(patch.object(frappe, "throw", reject))
        self.today = self.enterContext(
            patch.object(sales_targets, "nowdate", return_value="2026-12-11")
        )
        api.db.exists.side_effect = lambda dt, filters: dt != sales_targets.DOCTYPE
        api.get_app_path.side_effect = (
            lambda _, *parts: Path(__file__).resolve().parents[1].joinpath(*parts)
        )
        self.records = {}
        self.documents = []

        def document(values):
            doc = Mock()
            doc.insert.side_effect = lambda set_name: self.records.update(
                {set_name: frappe._dict(values, name=set_name)}
            )
            self.documents.append(doc)
            return doc

        api.get_doc.side_effect = document
        api.get_all.side_effect = lambda dt, filters, fields=None, pluck=None: (
            list(self.records)
            if pluck
            else [
                r
                for r in self.records.values()
                if r.salesperson == filters["salesperson"]
                and r.period_end >= filters["period_end"][1]
                and r.period_start <= filters["period_start"][1]
            ]
        )
        self.api = api

    def test_preview_apply_and_repeat(self):
        self.assertEqual(sales_targets._import_sales_targets().planned, 20)
        self.assertFalse(self.records)
        self.assertEqual(sales_targets._import_sales_targets(dry_run=False).created, 20)
        self.today.return_value = "2027-01-11"
        self.assertEqual(
            sales_targets._import_sales_targets(dry_run=False).existing, 20
        )
        for doc in self.documents[-20:]:
            doc.insert.assert_not_called()

    def test_late_conflict_preserves_existing_and_pending(self):
        sales_targets._import_sales_targets(dry_run=False)
        last = self.records.popitem()[1]
        last.revenue_target += 1
        self.records = {last.name: last}
        with self.assertRaisesRegex(frappe.ValidationError, "conflicts"):
            sales_targets._import_sales_targets(dry_run=False)
        self.assertEqual(list(self.records), [last.name])

    def test_missing_user_blocks_preflight(self):
        self.api.db.exists.side_effect = lambda dt, filters: dt != "User"
        with self.assertRaisesRegex(frappe.ValidationError, "identity conflict"):
            sales_targets._import_sales_targets(dry_run=False)
        self.assertFalse(self.records)

    def test_partial_cohort_is_not_recreated(self):
        sales_targets._import_sales_targets(dry_run=False)
        self.records.popitem()
        with self.assertRaisesRegex(
            frappe.ValidationError, "Partial or edited sales targets"
        ):
            sales_targets._import_sales_targets(dry_run=False)
        self.assertEqual(len(self.records), 19)
