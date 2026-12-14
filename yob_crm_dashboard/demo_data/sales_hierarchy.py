"""Populate only the manufacturing fixture's reporting lines in native CRM."""

import frappe
from frappe.utils import cint

from .loader import _load_users
from .safety import SeedResult

DOCTYPE = "CRM Sales Hierarchy"


def seed(*, dry_run):
    if not frappe.db.exists("DocType", DOCTYPE):
        print(
            "Sales hierarchy skipped: this CRM release does not provide CRM Sales Hierarchy."
        )
        return SeedResult(0, 0, 0)
    if not frappe.db.table_exists(DOCTYPE):
        frappe.throw(
            "CRM Sales Hierarchy is installed but its table is missing. Migrate this site."
        )

    fixture = _load_users()
    managers = {row["reports_to"] for row in fixture if row["reports_to"]}
    existing = {
        node.user: node
        for node in frappe.get_all(
            DOCTYPE,
            fields=["name", "user", "reports_to", "is_group"],
            filters={"user": ["in", [row["email"] for row in fixture]]},
        )
    }
    missing = []
    visited = set()
    for row in fixture:
        user, parent = row["email"], row["reports_to"]
        if not frappe.db.exists("User", {"name": user, "enabled": 1}):
            frappe.throw(
                f"Import the enabled demo user {user} before seeding Sales Hierarchy."
            )
        if parent and parent not in visited:
            frappe.throw(
                f"Sales hierarchy fixture must list the manager before {user}."
            )
        visited.add(user)
        if user not in existing:
            missing.append(row)
            continue
        node = existing[user]
        expected_parent = existing.get(parent)
        if (
            (parent and not expected_parent)
            or (node.reports_to or None)
            != (expected_parent.name if expected_parent else None)
            or (user in managers and not cint(node.is_group))
        ):
            frappe.throw(
                f"Existing sales hierarchy conflicts with the demo reporting line for {user}."
            )

    if not dry_run:
        for row in missing:
            user, parent = row["email"], row["reports_to"]
            existing[user] = frappe.get_doc(
                {
                    "doctype": DOCTYPE,
                    "user": user,
                    "reports_to": existing[parent].name if parent else None,
                    "is_group": int(user in managers),
                }
            ).insert()

    return SeedResult(
        len(missing), 0 if dry_run else len(missing), len(fixture) - len(missing)
    )
