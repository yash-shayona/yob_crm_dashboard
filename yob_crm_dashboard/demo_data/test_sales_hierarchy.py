from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from . import sales_hierarchy


class SalesHierarchyTest(TestCase):
    def test_preview_is_read_only_and_apply_reuses_existing_node(self):
        fixture = [
            {"email": "manager@example.com", "reports_to": None},
            {"email": "rep@example.com", "reports_to": "manager@example.com"},
        ]
        manager = SimpleNamespace(
            name="manager-node", user="manager@example.com", reports_to=None, is_group=1
        )
        doc = Mock()
        with (
            patch.object(sales_hierarchy, "_load_users", return_value=fixture),
            patch.object(frappe.local, "db", Mock(), create=True),
            patch.object(frappe, "get_all", return_value=[manager]),
            patch.object(frappe, "get_doc", return_value=doc) as get_doc,
        ):
            self.assertEqual(sales_hierarchy.seed(dry_run=True).planned, 1)
            get_doc.assert_not_called()
            self.assertEqual(sales_hierarchy.seed(dry_run=False).created, 1)
            self.assertEqual(get_doc.call_args.args[0]["reports_to"], "manager-node")
            doc.insert.assert_called_once_with()

    def test_older_crm_skips_hierarchy(self):
        db = Mock()
        db.exists.return_value = False
        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe, "get_doc") as get_doc,
            patch("builtins.print"),
        ):
            self.assertEqual(sales_hierarchy.seed(dry_run=False).created, 0)
        get_doc.assert_not_called()
