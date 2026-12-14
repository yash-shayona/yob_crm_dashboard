"""Monthly manufacturing goals with one fixture cohort per demo site."""

import json

import frappe
from frappe.utils import get_first_day, get_last_day, nowdate

from .safety import SeedResult, refuse_mixed_seed

DOCTYPE = "CRM Sales Target"


def _fixture(filename):
    path = frappe.get_app_path(
        "yob_crm_dashboard", "demo_data", "manufacturing", filename
    )
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def _import_sales_targets(*, dry_run=True):
    if not frappe.db.table_exists(DOCTYPE):
        frappe.throw("Sync CRM Sales Target before importing monthly targets.")
    if not frappe.db.exists("Currency", "INR"):
        frappe.throw("The INR currency is missing.")
    fixture = _fixture("sales_targets.json")
    if (fixture["schema_version"], fixture["profile"], fixture["currency"]) != (
        1,
        "manufacturing",
        "INR",
    ):
        frappe.throw("Invalid manufacturing sales target fixture.")
    users = {user["email"]: user for user in _fixture("users.json")}
    targets = fixture["targets"]
    owners = {row["salesperson"] for row in targets}
    if len(owners) < 2:
        frappe.throw("The fixture requires multiple demo salespersons.")
    for owner in owners:
        user = users.get(owner)
        if (
            not user
            or not owner.endswith("@example.com")
            or not frappe.db.exists(
                "User",
                {
                    "name": owner,
                    "email": owner,
                    "first_name": user["first_name"],
                    "last_name": user["last_name"],
                    "enabled": 1,
                    "user_type": "System User",
                },
            )
        ):
            frappe.throw(f"Demo salesperson identity conflict: {owner}")

    # Recover the window from stable existing document names, including legacy
    # imports. Repeated imports in a later month must use that same window.
    cohort = set(
        frappe.get_all(
            DOCTYPE, filters={"name": ["like", "MFG-TARGET-%"]}, pluck="name"
        )
    )
    anchor = nowdate()
    if cohort:
        latest = max(cohort)
        try:
            anchor = get_first_day(latest[len("MFG-TARGET-") :][:7] + "-01")
        except TypeError, ValueError:
            frappe.throw(f"Invalid manufacturing target identity: {latest}.")

    pending = []
    existing = 0
    keys = set()
    identities = set()
    for row in targets:
        owner, offset = row["salesperson"], row["month_offset"]
        if (
            type(offset) is not int
            or offset not in range(-3, 1)
            or (owner, offset) in keys
        ):
            frappe.throw(f"Invalid or duplicate fixture month for {owner}.")
        keys.add((owner, offset))
        start = get_first_day(anchor, d_months=offset)
        end = get_last_day(start)
        identity = f"MFG-TARGET-{start:%Y-%m}-{owner}"
        identities.add(identity)
        values = dict(
            salesperson=owner,
            period_start=start,
            period_end=end,
            revenue_target=row["revenue_target"],
            deal_count_target=row["deal_count_target"],
            currency="INR",
        )
        doc = frappe.get_doc({"doctype": DOCTYPE, **values})
        doc.validate()
        matches = frappe.get_all(
            DOCTYPE,
            filters={
                "salesperson": owner,
                "period_start": ["<=", end],
                "period_end": [">=", start],
            },
            fields=["name", *values],
        )
        if matches:
            if (
                len(matches) != 1
                or matches[0].name != identity
                or any(matches[0][k] != v for k, v in values.items())
            ):
                frappe.throw(f"Existing target conflicts with {identity}.")
            existing += 1
        elif frappe.db.exists(DOCTYPE, identity):
            frappe.throw(f"Fixture target identity moved: {identity}.")
        else:
            pending.append((doc, identity))

    if len(keys) != 4 * len(owners):
        frappe.throw("Each fixture salesperson must cover all four months.")
    if unexpected := cohort - identities:
        frappe.throw(
            f"Unexpected manufacturing target identities: {', '.join(sorted(unexpected)[:5])}."
        )
    refuse_mixed_seed("sales targets", [identity for _, identity in pending], existing)
    if not dry_run:
        for doc, identity in pending:
            doc.insert(set_name=identity)
    return SeedResult(len(pending), 0 if dry_run else len(pending), existing)


def import_sales_targets(dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_sales_targets, dry_run=dry_run)
