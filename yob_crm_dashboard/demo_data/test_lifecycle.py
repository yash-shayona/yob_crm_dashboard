from collections import defaultdict
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import frappe

from . import bootstrap, cleanup, seed


class ExistingSiteInstallTest(TestCase):
    def test_existing_items_do_not_trigger_shared_setup_during_install(self):
        output = StringIO()
        with (
            patch.object(bootstrap, "_business_data", return_value="Item"),
            patch.object(bootstrap, "prepare") as prepare,
            patch.object(frappe.local, "site", "existing.localhost", create=True),
            patch.object(
                frappe.local, "conf", SimpleNamespace(insights_path=None), create=True
            ),
            redirect_stdout(output),
        ):
            bootstrap.after_sync()
        prepare.assert_not_called()
        for command in ("seed.run", "cleanup.preview", "cleanup.apply"):
            self.assertIn(
                f"bench --site existing.localhost execute yob_crm_dashboard.demo_data.{command}",
                output.getvalue(),
            )


class SeedOutputTest(TestCase):
    def test_full_apply_prints_cleanup_commands_after_success(self):
        output = StringIO()
        with (
            patch.object(seed, "_apply") as apply,
            patch.object(frappe, "only_for"),
            patch.object(frappe, "get_installed_apps", return_value=[bootstrap.APP]),
            patch.object(frappe.local, "site", "example.localhost", create=True),
            redirect_stdout(output),
        ):
            seed.run(dry_run=False)

        apply.assert_called_once()
        rendered = output.getvalue()
        self.assertIn(
            "Manufacturing demo import complete on example.localhost", rendered
        )
        for name in ("preview", "apply"):
            self.assertIn(
                f"bench --site example.localhost execute yob_crm_dashboard.demo_data.cleanup.{name}",
                rendered,
            )


class CleanupDependencyTest(TestCase):
    def test_order_before_quotation_and_quotation_before_deal(self):
        deal, quote, order = ("CRM Deal", "d"), ("Quotation", "q"), ("Sales Order", "s")
        incoming = defaultdict(set, {deal: {quote}, quote: {order}})
        self.assertEqual(
            cleanup._order([deal, quote, order], incoming), ([order, quote, deal], [])
        )

    def test_cycle_leaves_records_blocked(self):
        a, b = ("CRM Deal", "d"), ("Quotation", "q")
        self.assertEqual(cleanup._order([a, b], {a: {b}, b: {a}}), ([], [a, b]))

    def test_stale_confirmation_does_not_run_backup(self):
        def reject(message):
            raise frappe.ValidationError(message)

        with (
            patch.object(
                cleanup.seed, "write_transaction", side_effect=lambda fn: fn()
            ),
            patch.object(
                cleanup,
                "_plan",
                return_value=(
                    {"conflicts": [], "confirmation": "new"},
                    [],
                    {"doc": True},
                ),
            ),
            patch.object(frappe, "throw", side_effect=reject),
            patch.object(cleanup, "_backup") as backup,
            self.assertRaisesRegex(frappe.ValidationError, "stale"),
        ):
            cleanup.apply("old")
        backup.assert_not_called()


class ExistingCatalogueSetupTest(TestCase):
    def test_catalogue_does_not_block_initial_same_site_integration(self):
        from unittest.mock import Mock

        settings = Mock(doctype="ERPNext CRM Settings")
        settings.get.side_effect = {"enabled": 0, "sync_products": 1}.get
        values = {
            "enabled": 1,
            "erpnext_company": "Demo INR Company",
            "sync_products": 0,
        }
        with patch.object(
            frappe.local,
            "db",
            SimpleNamespace(exists=lambda dt, filters: dt == "Item"),
            create=True,
        ):
            bootstrap._save_settings(settings, values, ("CRM Deal", "CRM Product"))
        settings.update.assert_called_once_with(values)
        settings.save.assert_called_once()

    def test_existing_crm_products_block_integration_changes(self):
        from unittest.mock import Mock

        settings = Mock(doctype="ERPNext CRM Settings")
        settings.get.return_value = 0

        def reject(message):
            raise frappe.ValidationError(message)

        with (
            patch.object(bootstrap, "_first_existing", return_value="CRM Product"),
            patch.object(frappe, "throw", side_effect=reject),
            self.assertRaisesRegex(frappe.ValidationError, "Existing CRM Product"),
        ):
            bootstrap._save_settings(
                settings, {"enabled": 1}, ("CRM Deal", "CRM Product")
            )
        settings.save.assert_not_called()


class InteractionSchemaTest(TestCase):
    def test_outgoing_calls_import_when_legacy_crm_has_no_outbound_column(self):
        from unittest.mock import Mock

        from . import activities

        calls = [
            dict(
                id="call-01",
                user="demo@example.com",
                type="Outgoing",
                status="Completed",
            )
        ]
        reference = SimpleNamespace(doctype="CRM Lead", name="LEAD-1")
        db = Mock()
        db.has_column.return_value = False
        with (
            patch.object(frappe.local, "db", db, create=True),
            patch.object(frappe, "get_meta", return_value=Mock()),
            patch.object(activities, "_load", return_value=(calls, [])),
            patch.object(activities, "now_datetime"),
            patch.object(
                activities, "_reference", return_value=(reference, "owner", "Open")
            ),
            patch.object(activities, "_prepare_call", return_value=(None, ({}, None))),
            patch.object(activities, "_insert") as insert,
            patch.object(activities, "_call_fields"),
            patch.object(activities, "_check_call"),
            redirect_stdout(StringIO()),
        ):
            result = activities._import_activities(dry_run=False)

        self.assertEqual(result.created, 1)
        insert.assert_called_once()
        db.get_value.assert_not_called()
