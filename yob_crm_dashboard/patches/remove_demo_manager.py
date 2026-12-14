"""Retire the old manager metadata on sites that installed it."""

import frappe
from frappe.utils.backups import BackupGenerator

MODULE = "YOB CRM Dashboard"
PAGE = "demo-data-manager"
DOCTYPES = ("Demo Data Log", "Demo Lifecycle Entry")


def execute():
    page = frappe.db.exists("Page", {"name": PAGE, "module": MODULE, "standard": "Yes"})
    doctypes = [
        name
        for name in DOCTYPES
        if frappe.db.exists("DocType", {"name": name, "module": MODULE, "custom": 0})
    ]
    if not page and not doctypes:
        return

    if doctypes:
        link_fields = ("Link", "Table", "Table MultiSelect")
        for dt, parent in (("DocField", "parent"), ("Custom Field", "dt")):
            linked = frappe.db.get_value(
                dt,
                {
                    parent: ["not in", DOCTYPES],
                    "options": ["in", doctypes],
                    "fieldtype": ["in", link_fields],
                },
                parent,
            )
            if linked:
                frappe.throw(
                    f"{linked} still references Demo Data Manager schema. Review the link before migrating."
                )

    # Back up before deleting metadata. The native DocType deletion deliberately
    # retains the physical tables and any legacy manager rows in them.
    backup = BackupGenerator(
        frappe.conf.db_name,
        frappe.conf.db_user,
        frappe.conf.db_password,
        db_socket=frappe.conf.db_socket,
        db_host=frappe.conf.db_host,
        db_port=frappe.conf.db_port,
        db_type=frappe.conf.db_type,
        ignore_conf=True,
    )
    backup.get_backup(ignore_files=True, force=True)
    print(
        f"Backed up the database before retiring Demo Data Manager: {backup.backup_path_db}"
    )

    if page:
        frappe.delete_doc("Page", PAGE, ignore_permissions=True)
    for name in doctypes:
        frappe.delete_doc("DocType", name, force=True, ignore_permissions=True)
