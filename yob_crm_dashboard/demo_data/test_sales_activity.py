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
            ),
            changes,
        )
        legacy_doc["all_day"] = 0
        self.assertEqual(
            sales_activity._planned_values(
                spec, legacy_doc, ref, "Open", due + timedelta(days=10)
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
        self.assertEqual(
            sales_activity._planned_values(spec, doc, None, "Open", due), {}
        )
        self.assertEqual(doc.all_day, 0)
        doc.description = "Edited"
        self.assertFalse(ownership.matches_fingerprint(doc, old_hash))
        with (
            patch.object(frappe, "throw", side_effect=frappe.ValidationError),
            self.assertRaises(frappe.ValidationError),
        ):
            sales_activity._planned_values(spec, doc, None, "Open", due)

    def test_upgrade_backfills_blank_outbound_without_replacing_existing_contact_history(
        self,
    ):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from . import activities, ownership

        outbound = datetime(2026, 10, 1, 12)
        inbound = outbound + timedelta(hours=1)
        blank = frappe._dict(
            last_inbound_at=inbound, last_outbound_at=None, check_permission=Mock()
        )
        existing = frappe._dict(last_outbound_at=inbound)
        db = SimpleNamespace(set_value=Mock())
        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe, "get_doc", side_effect=[blank, existing]),
            patch.object(ownership, "upgrade_candidate", return_value=True),
            patch("builtins.print"),
        ):
            activities._backfill_outbound(
                {("CRM Lead", "Lead 1"): outbound, ("CRM Lead", "Lead 2"): outbound},
                dry_run=False,
            )
        db.set_value.assert_called_once_with(
            "CRM Lead",
            "Lead 1",
            {"last_outbound_at": outbound, "awaiting_reply_since": inbound},
            update_modified=False,
        )
