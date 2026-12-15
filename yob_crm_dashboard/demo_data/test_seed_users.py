from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from . import loader


class DemoUserReuseTest(TestCase):
    def setUp(self):
        self.fixture = {
            "email": "yob.mfg.rajesh@example.com",
            "first_name": "Rajesh",
            "last_name": "Mehta",
            "roles": ["Sales Manager", "Sales User"],
        }
        self.user = Mock(
            first_name="Rajesh", last_name="Mehta", enabled=1, user_type="System User"
        )
        self.enterContext(
            patch.object(loader, "_load_users", return_value=[self.fixture])
        )
        self.enterContext(
            patch.object(frappe.local, "db", Mock(exists=lambda *_: True), create=True)
        )
        self.get_doc = self.enterContext(
            patch.object(frappe, "get_doc", return_value=self.user)
        )

    def test_repeat_seed_preserves_added_dashboard_role(self):
        roles = ["Sales Manager", "Sales User", "CRM Business Owner"]
        self.user.roles = [SimpleNamespace(role=role) for role in roles]
        result = loader._import_users(dry_run=False)
        self.assertEqual((result.created, result.existing), (0, 1))
        self.get_doc.assert_called_once_with("User", self.fixture["email"])
        self.user.save.assert_not_called()
        self.assertEqual([row.role for row in self.user.roles], roles)

    def test_repeat_seed_reports_required_role_missing(self):
        self.user.roles = [SimpleNamespace(role="CRM Business Owner")]

        def reject(message):
            raise frappe.ValidationError(message)

        with (
            patch.object(frappe, "throw", side_effect=reject),
            self.assertRaisesRegex(
                frappe.ValidationError,
                "missing fixture roles: Sales Manager, Sales User",
            ),
        ):
            loader._import_users(dry_run=False)
