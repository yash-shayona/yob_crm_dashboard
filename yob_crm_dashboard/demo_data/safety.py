"""Safety checks shared by the manufacturing importers and their runner."""

from dataclasses import dataclass

import frappe


@dataclass(frozen=True)
class SeedResult:
    planned: int
    created: int
    existing: int


def check_write_environment(doctypes):
    # Configured document triggers can run arbitrary side effects, including
    # from native post-commit assignment/contact jobs.
    for doctype, filters in (
        ("Webhook", {"enabled": 1, "webhook_doctype": ("in", doctypes)}),
        ("Automation Flow", {"enabled": 1, "document_type": ("in", doctypes)}),
        (
            "Server Script",
            {
                "disabled": 0,
                "script_type": "DocType Event",
                "reference_doctype": ("in", doctypes),
            },
        ),
    ):
        if frappe.db.exists(doctype, filters):
            frappe.throw(
                f"Enabled {doctype} rules target demo write types. Review them before applying."
            )
    # ERPNext ships this alert for scheduler-created fiscal years. The native
    # demo company setup inserts a regular fiscal year (auto_created = 0).
    for alert in frappe.get_all(
        "Notification",
        filters={"enabled": 1, "document_type": ("in", doctypes)},
        fields=["name", "is_standard", "document_type", "event", "condition"],
    ):
        if (
            alert.is_standard
            and alert.name == "Notification for new fiscal year"
            and alert.document_type == "Fiscal Year"
            and alert.event == "New"
            and alert.condition == "doc.auto_created == 1"
        ):
            continue
        frappe.throw(
            f"Enabled Notification {alert.name!r} targets demo write types. Review it before applying."
        )
    if {"CRM Lead", "CRM Deal", "CRM Organization"}.intersection(doctypes):
        from crm.domain_enrichment.config import auto_enrich_enabled_for

        if any(auto_enrich_enabled_for(doctype) for doctype in doctypes):
            frappe.throw(
                "Automatic CRM domain enrichment is enabled for demo write types."
            )


def require_profile(profile):
    if profile != "manufacturing":
        frappe.throw("Unsupported demo profile.")


def require_boolean(value):
    if type(value) is not bool:
        frappe.throw("dry_run must be True or False.")


def require_no_assignment_email(user):
    from frappe.desk.doctype.notification_settings.notification_settings import (
        is_email_notifications_enabled_for_type,
    )

    if not user or not user.endswith("@example.com"):
        frappe.throw("Seed assignments require reserved example.com demo accounts.")
    if is_email_notifications_enabled_for_type(user, "Assignment"):
        frappe.throw(
            "A seed assignment recipient has Assignment email enabled. Review demo user settings."
        )


def refuse_mixed_seed(dataset, missing, existing):
    if missing and existing:
        sample = ", ".join(str(identity) for identity in missing[:5])
        frappe.throw(
            f"Partial or edited {dataset} seed: {len(missing)} expected identities are missing "
            f"(examples: {sample}). Review the existing reference graph before applying."
        )
