"""CLI entry point for the complete manufacturing demo."""

from functools import partial
from hashlib import sha256

import frappe
from frappe.automation_engine.settings import skip_automations

from . import (
    activities,
    bootstrap,
    deals,
    loader,
    quotation_tracking,
    quotations,
    sales_activity,
    sales_hierarchy,
    sales_targets,
    tasks,
)
from .safety import check_write_environment, require_boolean, require_profile

BUSINESS_WRITES = {
    "User",
    "Contact",
    "Notification Settings",
    "DocShare",
    "ToDo",
    "CRM Notification",
    "Notification Log",
    "CRM Organization",
    "Item",
    "Item Price",
    "CRM Product",
    "CRM Lead",
    "CRM Deal",
    "CRM Task",
    "CRM Call Log",
    "FCRM Note",
    "Quotation",
    "Sales Order",
    "Customer",
    "Address",
    "Quotation Lost Reason",
    "CRM Sales Target",
    sales_hierarchy.DOCTYPE,
}


def run(dry_run=True, hsn_codes=None):
    """Preview the available preflights, or explicitly prepare and seed the site."""
    require_boolean(dry_run)
    frappe.only_for("System Manager")
    if bootstrap.APP not in frappe.get_installed_apps():
        frappe.throw("Install yob_crm_dashboard on this site before importing.")

    def seed():
        def step(label, importer, *dependencies):
            print(f"Manufacturing demo on {frappe.local.site} — {label}", flush=True)
            if dry_run and not all(dependencies):
                print(
                    "Preflight deferred until the preceding fixture data is available."
                )
                return False
            try:
                result = importer(dry_run=dry_run)
            except Exception as error:
                error.add_note(f"Manufacturing dataset: {label}.")
                raise
            print(
                f"Planned {result.planned}, created or updated {result.created}, existing {result.existing}."
            )
            return not result.planned

        masters = step("Masters", loader._import_masters)
        users = step("Users", loader._import_users)
        step("Sales hierarchy", sales_hierarchy.seed, users)
        organizations = step(
            "Organizations and contacts", loader._import_organizations, masters
        )
        products = step(
            "Products",
            partial(
                loader._import_products, bootstrap.item_group(), hsn_codes=hsn_codes
            ),
        )
        leads = step("Leads", loader._import_leads, organizations, users)
        deals_ready = step("Deals", deals._import_deals, leads, products)
        tasks_ready = step("Tasks", tasks._import_tasks, deals_ready, leads)
        step("Activities", activities._import_activities, deals_ready, leads)
        quotations_ready = step(
            "Quotations", quotations._import_quotations, deals_ready
        )
        step(
            "Quotation and order cases",
            quotation_tracking._run,
            deals_ready,
            quotations_ready,
        )
        step("Task activity fields", sales_activity._import_fields, tasks_ready)
        step("Sales targets", sales_targets._import_sales_targets, users)

    def preflight():
        loader._product_hsn_codes(loader.load_products()["products"], hsn_codes)

    if dry_run:
        with frappe.db.read_only():
            preflight()
            bootstrap.verify(bootstrap.item_group())
            seed()
        return

    _apply(
        seed,
        prepare=True,
        preflight=preflight,
    )
    print(f"Manufacturing demo import complete on {frappe.local.site}.")
    bootstrap.print_cleanup_commands()


def run_dataset(importer, *, dry_run, profile="manufacturing", limit=None, **kwargs):
    """Keep the individual Bench entry points available with their native preflights."""
    require_boolean(dry_run)
    require_profile(profile)
    if limit is not None:
        if not dry_run:
            frappe.throw(
                "Limits are supported for previews. Apply the full fixture dataset."
            )
        kwargs["limit"] = limit

    def seed():
        return importer(dry_run=dry_run, **kwargs).__dict__

    if dry_run:
        with frappe.db.read_only():
            return seed()
    return _apply(seed, prepare=False)


def _apply(importer, *, prepare, preflight=None):
    from frappe.utils.background_jobs import defer_enqueue_after_commit

    from .ownership import record

    def tracked_import():
        # Keep queued assignment notifications out of demo imports. User
        # Contacts are created synchronously by the fixture with the native helper.
        with record(), defer_enqueue_after_commit() as jobs:
            result = importer()
            jobs.cancel()
            return result

    return write_transaction(
        tracked_import,
        prepare=prepare,
        write_types=BUSINESS_WRITES,
        preflight=preflight,
    )


def write_transaction(operation, *, prepare=False, write_types=(), preflight=None):
    frappe.only_for("System Manager")
    db = frappe.db
    if (
        db.db_type != "mariadb"
        or db.auto_commit_on_many_writes
        or db.transaction_writes
        or frappe.flags.in_install
        or frappe.flags.in_migrate
    ):
        frappe.throw(
            "Run manufacturing import or cleanup from Bench in a fresh MariaDB transaction."
        )

    # MariaDB owns this lock across the setup commit and the seed transaction.
    lock = "yob_manufacturing_" + sha256(frappe.conf.db_name.encode()).hexdigest()[:32]
    if not db.sql("SELECT GET_LOCK(%s, 0)", lock)[0][0]:
        frappe.throw(
            "Another manufacturing import or cleanup is active on this site. Retry after it finishes."
        )

    ready = False

    def reject_early_commit():
        if not ready:
            frappe.throw(
                "A native hook attempted to commit the demo before the import finished."
            )

    phase = "native setup"
    try:
        db.rollback()  # Refresh any snapshot opened before the site lock.
        with skip_automations():
            if preflight:
                phase = "preflight"
                preflight()
            if write_types:
                check_write_environment(write_types)
            if prepare:
                from ..dashboard_visibility import repair_shipped_visibility

                phase = "dashboard visibility"
                repair_shipped_visibility()
                phase = "native setup"
                bootstrap.prepare()
                # Native Custom Field updates may run DDL. Finish setup before writing business fixtures.
                db.commit()
            phase = "business fixtures"
            db.before_commit.add(reject_early_commit)
            result = operation()
            ready = True
            db.commit()
            return result
    except Exception as error:
        db.rollback()
        error.add_note(
            f"Manufacturing operation stopped during {phase} on {frappe.local.site}."
        )
        raise
    finally:
        db.sql("SELECT RELEASE_LOCK(%s)", lock)
