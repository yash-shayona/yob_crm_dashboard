import json
from pathlib import Path
from tempfile import TemporaryDirectory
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

    def test_seed_reimports_only_workbooks_missing_expected_visibility(self):
        with TemporaryDirectory() as folder:
            paths = {}
            for name in ("already-matching", "missing-owner-role"):
                path = Path(folder, name, f"{name}.json")
                path.parent.mkdir()
                path.write_text(
                    json.dumps(
                        {
                            "name": name,
                            "dashboards": {
                                f"{name}-dashboard": {
                                    "visible_to_roles": [{"role": "CRM Business Owner"}]
                                }
                            },
                        }
                    ),
                    encoding="utf-8",
                )
                paths[name] = path

            with (
                patch.object(frappe, "get_app_path", return_value=folder),
                patch.object(dashboard_visibility, "ensure_owner_role") as ensure,
                patch.object(
                    dashboard_visibility, "_matches", side_effect=[True, False, True]
                ),
                patch.object(standard, "import_file") as reimport,
            ):
                dashboard_visibility.repair_shipped_visibility()
                ensure.assert_called_once_with()
                reimport.assert_called_once_with(str(paths["missing-owner-role"]))
