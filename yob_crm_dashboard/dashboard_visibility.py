"""Install the role required by Insights and repair earlier standard imports."""

import json
from pathlib import Path

import frappe

OWNER_ROLE = "CRM Business Owner"
DASHBOARD = "Insights Dashboard v3"


def ensure_owner_role():
    if not frappe.db.exists("Role", OWNER_ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": OWNER_ROLE}).insert()


def _matches(workbook, roles):
    from insights.insights.doctype.insights_workbook.insights_workbook import (
        ROLES,
        standard_dashboard_visibility,
    )

    for name, expected_roles in roles.items():
        if not frappe.db.exists(DASHBOARD, name):
            return False
        dashboard = frappe.get_doc(DASHBOARD, name)
        expected = standard_dashboard_visibility(expected_roles)["visible_to_roles"]
        if (
            dashboard.workbook != workbook
            or dashboard.visibility != ROLES
            or {row.role for row in (dashboard.visible_to_roles or ())}
            != {row["role"] for row in expected}
        ):
            return False
    return True


def repair_shipped_visibility():
    from insights.standard import import_file

    ensure_owner_role()
    folder = Path(
        frappe.get_app_path(
            "yob_crm_dashboard", "yob_crm_dashboard", "insights_workbook"
        )
    )
    for path in sorted(folder.glob("*/*.json")):
        workbook = json.loads(path.read_text(encoding="utf-8"))
        roles = {}
        for name, dashboard in workbook["dashboards"].items():
            configured = [
                row["role"] for row in dashboard.get("visible_to_roles") or ()
            ]
            if OWNER_ROLE in configured:
                roles[name] = configured
        if not roles or _matches(workbook["name"], roles):
            continue
        import_file(str(path))
        if not _matches(workbook["name"], roles):
            frappe.throw(
                f"Could not restore shipped dashboard visibility for {workbook['name']}. Check Error Log."
            )
