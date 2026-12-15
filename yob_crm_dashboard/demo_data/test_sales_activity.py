from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

import frappe

from . import sales_activity, tasks


class SalesActivityTests(TestCase):
    def test_new_task_fields(self):
        event = datetime(2026, 10, 1, 14)
        spec = {"id": "MFG-T-004", "status": "Done", "activity_type": "Call"}
        values = tasks._activity_values(spec, event)
        self.assertEqual(
            values,
            {"custom_completed_on": event, "custom_activity_outcome": "No response"},
        )
        self.assertEqual(
            tasks._activity_values({**spec, "id": "MFG-T-005"}, event)[
                "custom_activity_outcome"
            ],
            "Connected",
        )
        self.assertEqual(
            tasks._activity_values({**spec, "activity_type": "Meeting"}, event)[
                "custom_activity_outcome"
            ],
            "Rescheduled",
        )
        self.assertEqual(
            tasks._activity_values({**spec, "status": "Canceled"}, event),
            {"custom_activity_outcome": "Cancelled"},
        )
        for status in tasks.OPEN_TASK_STATUSES:
            self.assertEqual(
                tasks._activity_values({**spec, "status": status}, None), {}
            )

    def test_preserved_all_day_date_and_contact_cap(self):
        due = datetime(2026, 10, 1)
        created = due - timedelta(days=1)
        ref = frappe._dict(
            creation=created, custom_last_manual_contact_at=due + timedelta(hours=10)
        )
        spec = dict(
            id="MFG-T-004",
            status="Done",
            activity_type="Call",
            all_day=1,
            hour=14,
            assigned_to="demo",
            priority="High",
            description="demo",
        )
        doc = frappe._dict(
            **spec,
            creation=created,
            start_date=created.date(),
            due_date=due,
            custom_activity_type="Call",
        )
        changes = sales_activity._planned_values(
            spec, doc, ref, "Open", due + timedelta(days=10)
        )
        self.assertEqual(
            changes["custom_completed_on"], ref.custom_last_manual_contact_at
        )
        legacy_doc = frappe._dict(doc)
        del legacy_doc["all_day"]
        self.assertEqual(
            sales_activity._planned_values(
                spec,
                legacy_doc,
                ref,
                "Open",
                due + timedelta(days=10),
                has_all_day=False,
            ),
            changes,
        )
        doc.update(changes)
        self.assertEqual(
            sales_activity._planned_values(
                spec, doc, ref, "Open", due + timedelta(days=20)
            ),
            {},
        )
        doc.custom_activity_outcome = "Completed"
        with patch.object(frappe, "throw", side_effect=frappe.ValidationError):
            with self.assertRaises(frappe.ValidationError):
                sales_activity._planned_values(
                    spec, doc, ref, "Open", due + timedelta(days=20)
                )

    def test_new_default_all_day_field_preserves_legacy_ownership(self):
        from types import SimpleNamespace

        from . import ownership

        due = datetime(2026, 10, 1)
        spec = dict(
            id="MFG-T-001",
            status="Todo",
            all_day=1,
            assigned_to="demo",
            priority="High",
            description="demo",
            activity_type="Follow-up",
        )
        meta = SimpleNamespace(
            get_valid_columns=lambda: ["name", "description", "all_day"],
            get_table_fields=list,
            has_field=lambda field: field == "all_day",
        )
        doc = frappe._dict(
            {
                **spec,
                "name": "1",
                "doctype": "CRM Task",
                "all_day": 0,
                "due_date": due,
                "custom_activity_type": "Follow-up",
                "meta": meta,
            },
        )
        old_hash = ownership.fingerprint(doc, omit_fields=("all_day",))
        self.assertTrue(ownership.matches_fingerprint(doc, old_hash))
        with patch.object(ownership, "stored_fingerprint", return_value=old_hash):
            self.assertEqual(
                sales_activity._planned_values(spec, doc, None, "Open", due),
                {"all_day": 1},
            )
        doc.description = "Edited"
        self.assertFalse(ownership.matches_fingerprint(doc, old_hash))
        doc.description = "demo"
        with (
            patch.object(
                ownership, "stored_fingerprint", return_value=ownership.fingerprint(doc)
            ),
            patch.object(frappe, "throw", side_effect=frappe.ValidationError),
            self.assertRaises(frappe.ValidationError),
        ):
            sales_activity._planned_values(spec, doc, None, "Open", due)
