from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe
from insights import standard

from .. import dashboard_visibility, hooks


class DashboardVisibilityTest(TestCase):
    def test_install_hook_provisions_the_role(self):
        self.assertEqual(
            hooks.after_install,
            "yob_crm_dashboard.dashboard_visibility.ensure_owner_role",
        )
        db = Mock()
        db.exists.return_value = False
        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe, "get_doc") as get_doc,
        ):
            dashboard_visibility.ensure_owner_role()
            get_doc.assert_called_once_with(
                {"doctype": "Role", "role_name": "CRM Business Owner"}
            )
            get_doc.return_value.insert.assert_called_once_with()

    def test_existing_dashboard_updates_roles_without_reimporting_workbook(self):
        workbook = {"name": "owner-workbook", "module": "YOB CRM Dashboard"}
        dashboard = Mock(visibility="Roles", visible_to_roles=[])
        db = Mock()
        db.get_value.side_effect = [
            SimpleNamespace(is_standard=1, module=workbook["module"]),
            workbook["name"],
        ]

        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe.local, "flags", frappe._dict(), create=True),
            patch.object(frappe.local, "conf", frappe._dict(), create=True),
            patch.object(frappe, "get_doc", return_value=dashboard),
            patch.object(standard, "import_file") as reimport,
        ):
            issues = dashboard_visibility._repair_workbook(
                "workbook.json", workbook, {"owner-dashboard": ["CRM Business Owner"]}
            )
        self.assertEqual(issues, [])
        reimport.assert_not_called()
        dashboard.update.assert_called_once_with(
            {
                "visibility": "Roles",
                "visible_to_roles": [{"role": "CRM Business Owner"}],
            }
        )
        dashboard.save.assert_called_once_with()

    def test_dashboard_from_another_workbook_remains_untouched(self):
        workbook = {"name": "owner-workbook", "module": "YOB CRM Dashboard"}
        db = Mock()
        db.get_value.side_effect = [
            SimpleNamespace(is_standard=1, module=workbook["module"]),
            "another-workbook",
        ]
        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe.local, "flags", frappe._dict(), create=True),
            patch.object(frappe.local, "conf", frappe._dict(), create=True),
            patch.object(frappe, "get_doc") as get_doc,
        ):
            issues = dashboard_visibility._repair_workbook(
                "workbook.json", workbook, {"owner-dashboard": ["CRM Business Owner"]}
            )
        self.assertIn("another-workbook", issues[0])
        get_doc.assert_not_called()
