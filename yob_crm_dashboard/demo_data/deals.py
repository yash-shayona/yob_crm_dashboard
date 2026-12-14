"""Manufacturing demo deal conversion."""

import calendar
import json
from datetime import timedelta

import frappe

from .safety import SeedResult, refuse_mixed_seed, require_no_assignment_email
from frappe.utils import cint, get_datetime, now_datetime
from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal

STATUS_TYPES = {
    "Qualification": "Open",
    "Demo/Making": "Ongoing",
    "Proposal/Quotation": "Ongoing",
    "Negotiation": "Ongoing",
    "Ready to Close": "Ongoing",
    "On Hold": "On Hold",
    "Won": "Won",
    "Lost": "Lost",
}

STAGE_PATHS = {
    "Qualification": [],
    "Demo/Making": ["Qualification"],
    "Proposal/Quotation": ["Qualification", "Demo/Making"],
    "Negotiation": ["Qualification", "Demo/Making", "Proposal/Quotation"],
    "Ready to Close": [
        "Qualification",
        "Demo/Making",
        "Proposal/Quotation",
        "Negotiation",
    ],
    "On Hold": ["Qualification", "Demo/Making", "Proposal/Quotation"],
    "Won": [
        "Qualification",
        "Demo/Making",
        "Proposal/Quotation",
        "Negotiation",
        "Ready to Close",
    ],
    "Lost": ["Qualification", "Demo/Making", "Proposal/Quotation", "Negotiation"],
}


def _check(condition, message):
    if not condition:
        frappe.throw(message)


def _load():
    path = frappe.get_app_path(
        "yob_crm_dashboard", "demo_data", "manufacturing", "deals.json"
    )
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    _check(
        data["profile"] == "manufacturing" and data["currency"] == "INR",
        "Invalid demo dataset.",
    )
    rows = data["deals"]
    _check(
        len(rows) == 120 and len({r["lead_email"] for r in rows}) == 120,
        "Expected 120 unique conversion candidates.",
    )
    return rows


def _check_settings():
    settings = frappe.get_single("FCRM Settings")
    _check(
        settings.currency == "INR"
        and cint(settings.enable_forecasting)
        and not cint(settings.auto_update_expected_deal_value),
        "Check INR currency and forecast settings.",
    )
    integration = frappe.get_single("ERPNext CRM Settings")
    _check(
        cint(integration.enabled)
        and not cint(integration.is_erpnext_in_different_site)
        and not cint(integration.create_customer_on_status_change),
        "Same-site integration required; disable automatic Customer creation.",
    )
    for field in ("custom_last_manual_contact_at", "custom_hold_until"):
        _check(
            frappe.get_meta("CRM Deal").has_field(field), f"Missing Deal field: {field}"
        )
    probabilities = {}
    for status, status_type in STATUS_TYPES.items():
        row = frappe.db.get_value(
            "CRM Deal Status", status, ["type", "probability"], as_dict=True
        )
        _check(row and row.type == status_type, f"Invalid Deal status: {status}")
        probability = float(row.probability or 0)
        _check(0 <= probability <= 100, f"Invalid probability: {status}")
        _check(status != "Won" or probability == 100, "Won probability must be 100.")
        _check(status != "Lost" or probability == 0, "Lost probability must be 0.")
        probabilities[status] = probability
    return probabilities


def _product_rows(spec):
    rows = []
    for item in spec["products"]:
        matches = frappe.get_all(
            "CRM Product",
            filters={"erpnext_item_code": item["item_code"]},
            fields=[
                "name",
                "product_code",
                "product_name",
                "standard_rate",
                "disabled",
            ],
        )
        _check(
            len(matches) == 1, f"Missing or duplicate CRM Product: {item['item_code']}"
        )
        product = matches[0]
        _check(
            not product.disabled
            and product.product_code == item["item_code"]
            and product.standard_rate == item["rate"],
            f"Product mismatch: {item['item_code']}",
        )
        qty = item["qty"]
        rate = item["rate"]
        percentage = item["discount_percentage"]
        _check(qty > 0 and rate > 0 and 0 <= percentage < 100, "Invalid product line.")
        amount = qty * rate
        discount = amount * percentage / 100
        rows.append(
            {
                "product_code": product.name,
                "product_name": product.product_name,
                "qty": qty,
                "rate": rate,
                "amount": amount,
                "discount_percentage": percentage,
                "discount_amount": discount,
                "net_amount": amount - discount,
            }
        )
    _check(
        sum(r["amount"] for r in rows) == spec["total"]
        and sum(r["net_amount"] for r in rows) == spec["expected_deal_value"],
        f"Totals mismatch: {spec['lead_email']}",
    )
    return rows


def _preflight(spec):
    email = spec["lead_email"]
    matches = frappe.get_all("CRM Lead", filters={"email": email}, pluck="name")
    _check(len(matches) == 1, f"Missing or duplicate Lead: {email}")
    lead = frappe.get_doc("CRM Lead", matches[0])
    _check(
        lead.organization == spec["organization"]
        and lead.lead_owner == spec["deal_owner"],
        f"Lead mismatch: {email}",
    )
    existing = frappe.get_all(
        "CRM Deal",
        filters={"lead": lead.name},
        fields=["name", "organization", "deal_owner"],
    )
    if existing:
        _check(
            len(existing) == 1
            and lead.converted
            and existing[0].organization == lead.organization
            and existing[0].deal_owner == lead.lead_owner,
            f"Existing Deal conflict: {email}",
        )
        deal = frappe.get_doc("CRM Deal", existing[0].name)
        expected_products = _product_rows(spec)
        _check(
            deal.currency == "INR"
            and len(deal.products) == len(expected_products)
            and all(
                all(
                    row.get(field) == expected[field]
                    for field in ("product_code", "qty", "rate", "discount_percentage")
                )
                for row, expected in zip(deal.products, expected_products)
            ),
            f"Existing Deal product graph differs: {deal.name}",
        )
        linked_contacts = [
            row.contact
            for row in deal.contacts
            if frappe.db.get_value("Contact", row.contact, "email_id") == email
        ]
        _check(
            len(linked_contacts) == 1,
            f"Missing or ambiguous Deal prospect Contact: {deal.name}",
        )
        contact = frappe.get_doc("Contact", linked_contacts[0])
        _check(
            not contact.user
            and contact.company_name == lead.organization
            and any(
                row.link_doctype == "CRM Organization"
                and row.link_name == lead.organization
                for row in contact.links
            ),
            f"Existing Deal Contact graph differs: {deal.name}",
        )
        return lead, existing[0].name, None, None
    _check(
        not lead.converted
        and lead.status == "Qualified"
        and frappe.db.get_value("CRM Lead Status", lead.status, "type") == "Won",
        f"Lead is not an unconverted qualified candidate: {email}",
    )
    _check(
        frappe.db.get_value("User", lead.lead_owner, "enabled"),
        f"Inactive owner: {email}",
    )
    _check(
        frappe.db.exists("CRM Organization", lead.organization),
        f"Missing organization: {email}",
    )
    for user in {lead.lead_owner, *lead.get_assigned_users()}:
        require_no_assignment_email(user)
    if spec["status"] == "Lost":
        _check(
            frappe.db.exists("CRM Lost Reason", spec["lost_reason"]),
            f"Missing lost reason: {email}",
        )
    # Reuse contacts by their exact email, never by their display name.
    contacts = frappe.get_all(
        "Contact Email",
        filters={"email_id": email, "parenttype": "Contact"},
        pluck="parent",
    )
    _check(len(contacts) <= 1, f"Duplicate Contact email: {email}")
    contact_name = contacts[0] if contacts else None
    _check(
        not spec["existing_contact"] or contact_name,
        f"Missing expected Contact: {email}",
    )
    _check(
        not frappe.db.exists("User", email), f"Customer email matches a User: {email}"
    )
    if contact_name:
        _check(
            frappe.db.exists("Contact", contact_name), f"Orphan Contact Email: {email}"
        )
        contact = frappe.get_doc("Contact", contact_name)
        _check(
            not contact.user
            and contact.email_id == email
            and contact.company_name == lead.organization
            and contact.first_name == lead.first_name
            and contact.last_name == lead.last_name
            and any(
                r.link_doctype == "CRM Organization"
                and r.link_name == lead.organization
                for r in contact.links
            ),
            f"Contact mismatch: {email}",
        )
    else:
        for phone in (lead.phone, lead.mobile_no):
            _check(
                not phone or not frappe.db.exists("Contact Phone", {"phone": phone}),
                f"Native conversion would reuse a Contact by phone: {lead.name}",
            )
    return lead, None, contact_name, _product_rows(spec)


def _expected_date(spec, start, stage_at, now):
    today = now.date()
    bucket = spec["forecast_bucket"]
    if bucket == "closed":
        return stage_at.date()
    if bucket == "overdue":
        return max(start.date(), today - timedelta(days=spec["forecast_day"]))
    if bucket == "this_month":
        last_day = calendar.monthrange(today.year, today.month)[1]
        return today.replace(day=min(last_day, today.day + spec["forecast_day"]))
    _check(bucket == "next_month", f"Unknown forecast bucket: {bucket}")
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    return next_month.replace(
        day=min(
            spec["forecast_day"],
            calendar.monthrange(next_month.year, next_month.month)[1],
        )
    )


def _history(lead, spec, now):
    # Conversion cannot predate the actual historical qualification of its Lead.
    qualified = [
        r
        for r in lead.status_change_log
        if r.get("from") == lead.status and not r.to_date
    ]
    _check(
        len(qualified) == 1 and qualified[0].from_date,
        f"Missing current Lead status log: {lead.name}",
    )
    start = max(get_datetime(lead.creation), get_datetime(qualified[0].from_date))
    _check(start <= now, f"Future qualification date: {lead.name}")
    status = spec["status"]
    stages = STAGE_PATHS[status]
    stage_at = (
        max(start, now - timedelta(days=spec["stage_days_ago"])) if stages else start
    )
    logs = []
    # Native CRM inserts the final/current interval; seed only the preceding intervals.
    for index, previous in enumerate(stages):
        start_at = start + (stage_at - start) * (index / len(stages))
        end_at = start + (stage_at - start) * ((index + 1) / len(stages))
        next_status = (stages + [status])[index + 1]
        logs.append(
            {
                "from": previous,
                "from_type": STATUS_TYPES[previous],
                "to": next_status,
                "to_type": STATUS_TYPES[next_status],
                "from_date": start_at,
                "to_date": end_at,
                "duration": (end_at - start_at).total_seconds(),
                "log_owner": lead.lead_owner,
            }
        )
    return start, stage_at, logs


def _import_deals(*, dry_run, limit=None):
    """Preview by default. Use dry_run=False only on the isolated demo site."""
    probabilities = _check_settings()
    rows = _load()
    if limit is not None:
        _check(type(limit) is int and 1 <= limit <= len(rows), "Invalid limit.")
        rows = rows[:limit]
    now = now_datetime()
    prepared = []
    for spec in rows:
        lead, existing, contact, products = _preflight(spec)
        history = None if existing else _history(lead, spec, now)
        prepared.append((spec, lead, existing, contact, products, history))
    if limit is None:
        missing = [
            spec["lead_email"] for spec, _, existing, *_ in prepared if not existing
        ]
        refuse_mixed_seed("deals", missing, len(prepared) - len(missing))
    skipped = created = planned = 0
    for spec, lead, existing, contact, products, history in prepared:
        if existing:
            skipped += 1
            print(f"Skipped: {existing} | {lead.name}")
            continue
        status = spec["status"]
        start, stage_at, logs = history
        close_date = _expected_date(spec, start, stage_at, now)
        last_contact = max(start, now - timedelta(days=spec["last_contact_days_ago"]))
        if status in ("Won", "Lost"):
            last_contact = min(last_contact, stage_at)
        hold_until = None
        if status == "On Hold":
            hold_until = max(
                start.date(), now.date() + timedelta(days=spec["hold_days_offset"])
            )
        planned += 1
        print(
            f"{'Preview' if dry_run else 'Converting'}: {lead.name} | {lead.organization} | {status} | INR {spec['expected_deal_value']}"
        )
        if dry_run:
            continue
        from .ownership import require_owned

        require_owned("CRM Lead", lead.name)
        # Native API preserves Lead conversion, assignment, contact and organization links.
        name = convert_to_deal(
            lead=lead.name,
            existing_contact=contact,
            existing_organization=lead.organization,
            if_converted="Fail",
            deal={
                "status": status,
                "deal_owner": lead.lead_owner,
                "organization_name": lead.organization,
                "currency": "INR",
                "exchange_rate": 1,
                "probability": probabilities[status],
                "products": products,
                "total": spec["total"],
                "net_total": spec["expected_deal_value"],
                "expected_deal_value": spec["expected_deal_value"],
                "expected_closure_date": close_date,
                "deal_value": spec["deal_value"],
                "next_step": spec["next_step"],
                "lost_reason": spec["lost_reason"],
                "custom_last_manual_contact_at": last_contact,
                "custom_hold_until": hold_until,
                "status_change_log": logs,
            },
        )
        deal = frappe.get_doc("CRM Deal", name)
        _check(
            deal.lead == lead.name
            and deal.organization == lead.organization
            and deal.status == status
            and deal.deal_owner == lead.lead_owner
            and deal.expected_deal_value == spec["expected_deal_value"]
            and deal.deal_value == spec["deal_value"]
            and deal.net_total == spec["expected_deal_value"]
            and frappe.db.get_value("CRM Lead", lead.name, "converted"),
            f"Native conversion mismatch: {name}",
        )
        _check(len(deal.contacts) == 1, f"Unexpected Deal contacts: {name}")
        linked_contact = frappe.get_doc("Contact", deal.contacts[0].contact)
        _check(
            linked_contact.email_id == lead.email and not linked_contact.user,
            f"Unexpected converted Contact: {name}",
        )
        if contact is None:
            # Native conversion creates the new prospect Contact, but does not
            # append a CRM Organization Dynamic Link. Link only this new record.
            if not any(
                r.link_doctype == "CRM Organization"
                and r.link_name == lead.organization
                for r in linked_contact.links
            ):
                linked_contact.append(
                    "links",
                    {
                        "link_doctype": "CRM Organization",
                        "link_name": lead.organization,
                    },
                )
                linked_contact.save()
        else:
            _check(linked_contact.name == contact, f"Wrong Contact reused: {name}")
        current = deal.status_change_log[-1]
        _check(
            current.get("from") == status
            and not current.to_date
            and len(deal.status_change_log) == len(logs) + 1,
            f"Unexpected native status history: {name}",
        )
        # Backdate only the records just created by this synthetic demo import.
        # The native Won validation sets today's date, so correct it after insert.
        frappe.db.set_value(
            "CRM Deal",
            name,
            {
                "creation": start,
                "closed_date": stage_at.date() if status == "Won" else None,
            },
            update_modified=False,
        )
        frappe.db.set_value(
            "CRM Status Change Log",
            current.name,
            {"from_date": stage_at, "log_owner": lead.lead_owner},
            update_modified=False,
        )
        created += 1
        print(f"Created: {name}")
    print("-" * 50)
    print(f"Planned: {planned}")
    print(f"Created: {created}")
    print(f"Skipped: {skipped}")
    print(f"Dry Run: {dry_run}")

    return SeedResult(planned, created, skipped)


def import_deals(limit=None, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_deals, dry_run=dry_run, limit=limit)
