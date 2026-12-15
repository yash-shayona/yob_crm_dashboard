"""Install the role required by Insights and repair earlier standard imports."""

import json
from pathlib import Path

import frappe

OWNER_ROLE = "CRM Business Owner"
WORKBOOK = "Insights Workbook"
DASHBOARD = "Insights Dashboard v3"


def ensure_owner_role():
    if not frappe.db.exists("Role", OWNER_ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": OWNER_ROLE}).insert()


def _repair_workbook(path, workbook, roles):
    from insights.insights.doctype.insights_workbook.insights_workbook import (
        standard_dashboard_visibility,
    )
    from insights.standard import import_file

    name = workbook["name"]
    if not frappe.db.exists(WORKBOOK, name):
        import_file(str(path))

    installed = frappe.db.get_value(
        WORKBOOK, name, ["is_standard", "module"], as_dict=True
    )
    if not installed:
        return [
            f"{name}: shipped workbook is missing. Review the Insights import error in Error Log."
        ]
    if not installed.is_standard or installed.module != workbook["module"]:
        return [
            f"{name}: an existing workbook owns this name. Review its module and standard status."
        ]

    issues = []
    was_importing = frappe.flags.in_import
    try:
        # Insights permits standard member saves during native imports. The
        # checked-in standard workbook supplies the roles and owns these rows.
        frappe.flags.in_import = True
        for dashboard_name, configured in roles.items():
            holder = frappe.db.get_value(DASHBOARD, dashboard_name, "workbook")
            if not holder:
                issues.append(f"{dashboard_name}: shipped dashboard is missing.")
                continue
            if holder != name:
                issues.append(
                    f"{dashboard_name}: existing dashboard belongs to {holder}."
                )
                continue
            dashboard = frappe.get_doc(DASHBOARD, dashboard_name, for_update=True)
            expected = standard_dashboard_visibility(configured)
            if dashboard.visibility == expected["visibility"] and {
                row.role for row in (dashboard.visible_to_roles or ())
            } == {row["role"] for row in expected["visible_to_roles"]}:
                continue
            dashboard.update(expected)
            dashboard.save()
    finally:
        frappe.flags.in_import = was_importing
    return issues


def repair_shipped_visibility():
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
        if not roles:
            continue
        frappe.db.savepoint("yob_dashboard_visibility")
        try:
            issues = _repair_workbook(path, workbook, roles)
        except (frappe.ValidationError, frappe.PermissionError) as error:
            frappe.db.rollback(save_point="yob_dashboard_visibility")
            issues = [f"{workbook['name']}: {error}"]
        for issue in issues:
            print(f"Dashboard visibility needs review: {issue}", flush=True)
