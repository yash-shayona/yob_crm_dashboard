"""Explicit same-site manufacturing quotation seed for Business Owner Dashboard."""

import json
from datetime import timedelta
from decimal import Decimal

import frappe

from .safety import SeedResult, refuse_mixed_seed
from frappe.utils import cint, getdate, nowdate
from crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings import (
    get_local_customer,
    get_primary_contact,
    prefill_quotation_items,
)

KINDS = {"pending": 1, "expired": 1, "draft": 0, "cancelled": 2}


def _check(condition, message):
    if not condition:
        frappe.throw(message)


def _money(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _load():
    path = frappe.get_app_path(
        "yob_crm_dashboard", "demo_data", "manufacturing", "quotations.json"
    )
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    rows = data["quotations"]
    _check(
        data["schema_version"] == 1
        and data["profile"] == "manufacturing"
        and data["currency"] == "INR"
        and len(rows) == 30
        and len({row["lead_email"] for row in rows}) == 30,
        "Invalid quotation dataset.",
    )
    return rows


def _settings():
    _check("erpnext" in frappe.get_installed_apps(), "ERPNext is required.")
    integration = frappe.get_single("ERPNext CRM Settings")
    _check(
        cint(integration.enabled)
        and not cint(integration.is_erpnext_in_different_site),
        "Enable same-site ERPNext CRM integration first.",
    )
    _check(
        frappe.get_meta("Quotation").has_field("crm_deal"),
        "Native Quotation.crm_deal field is missing.",
    )
    company = integration.erpnext_company
    _check(
        company
        and frappe.db.get_value("Company", company, "default_currency") == "INR",
        "Select an INR company in ERPNext CRM Settings.",
    )
    _check(
        frappe.db.exists("Account", {"company": company, "is_group": 0, "disabled": 0}),
        "Complete the selected ERPNext company's chart of accounts before seeding quotations.",
    )
    price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")
    price = (
        frappe.db.get_value(
            "Price List", price_list, ["enabled", "selling", "currency"], as_dict=True
        )
        if price_list
        else None
    )
    _check(
        price and price.enabled and price.selling and price.currency == "INR",
        "Configure an enabled INR selling price list.",
    )
    return company, price_list


def _prepare(spec, company, price_list, today):
    kind = spec["kind"]
    _check(kind in KINDS, f"Unknown quotation kind: {kind}")
    leads = frappe.get_all(
        "CRM Lead", filters={"email": spec["lead_email"]}, pluck="name"
    )
    _check(len(leads) == 1, f"Missing/duplicate Lead: {spec['lead_email']}")
    lead = frappe.get_doc("CRM Lead", leads[0])
    deals = frappe.get_all("CRM Deal", filters={"lead": lead.name}, pluck="name")
    _check(
        lead.converted and len(deals) == 1,
        f"Missing/duplicate converted Deal: {lead.name}",
    )
    deal = frappe.get_doc("CRM Deal", deals[0])
    _check(
        deal.organization == spec["organization"]
        and deal.currency == "INR"
        and _money(deal.net_total) == _money(spec["expected_net_total"]),
        f"Deal organization/currency/value mismatch: {deal.name}",
    )
    primary_contact = get_primary_contact(deal.name)
    _check(
        primary_contact and frappe.db.exists("Contact", primary_contact),
        f"Missing primary contact: {deal.name}",
    )
    items = prefill_quotation_items(deal.name)
    _check(
        items and len(items) == len(deal.products),
        f"Unmapped Deal products: {deal.name}",
    )
    prepared_items = []
    for item in items:
        item_code = item["item_code"]
        master = frappe.db.get_value(
            "Item",
            item_code,
            ["item_name", "stock_uom", "disabled", "is_sales_item"],
            as_dict=True,
        )
        _check(
            master
            and not master.disabled
            and master.is_sales_item
            and master.stock_uom,
            f"Invalid sales Item: {item_code}",
        )
        qty = Decimal(str(item["qty"]))
        list_rate = Decimal(str(item["price_list_rate"]))
        discount = Decimal(str(item["discount_percentage"]))
        _check(
            qty > 0 and list_rate > 0 and 0 <= discount < 100,
            f"Invalid prices: {item_code}",
        )
        rate = _money(list_rate * (1 - discount / 100))
        prepared_items.append(
            {
                "item_code": item_code,
                "item_name": master.item_name,
                "qty": float(qty),
                "uom": master.stock_uom,
                "stock_uom": master.stock_uom,
                "conversion_factor": 1,
                "price_list_rate": float(list_rate),
                "discount_percentage": float(discount),
                "discount_amount": float(_money(list_rate - rate)),
                "rate": float(rate),
            }
        )
    _check(
        sum((_money(row["qty"] * row["rate"]) for row in prepared_items), Decimal(0))
        == _money(spec["expected_net_total"]),
        f"Quotation product total mismatch: {deal.name}",
    )
    existing = frappe.get_all(
        "Quotation", filters={"crm_deal": deal.name}, pluck="name"
    )
    _check(len(existing) <= 1, f"Unexpected multiple quotations: {deal.name}")
    if existing:
        quote = frappe.get_doc("Quotation", existing[0])
        _check(
            quote.quotation_to == "CRM Deal"
            and quote.party_name == deal.name
            and quote.company == company
            and quote.currency == "INR"
            and quote.contact_person == primary_contact
            and not quote.amended_from
            and quote.selling_price_list == price_list
            and quote.order_type == "Sales"
            and quote.ignore_pricing_rule
            and _money(quote.net_total) == _money(spec["expected_net_total"])
            and len(quote.items) == len(prepared_items)
            and all(
                actual.item_code == expected["item_code"]
                and _money(actual.qty) == _money(expected["qty"])
                and _money(actual.rate) == _money(expected["rate"])
                for actual, expected in zip(quote.items, prepared_items)
            ),
            f"Existing quotation differs; refusing to overwrite: {quote.name}",
        )
        return spec, deal, quote.name, None
    _check(
        not get_local_customer(deal.name),
        f"Unexpected existing ERPNext Customer: {deal.name}",
    )
    _check(
        deal.status in ("Proposal/Quotation", "Negotiation", "Ready to Close"),
        f"Deal is no longer at quotation stage: {deal.name}",
    )
    proposal_dates = [
        getdate(row.from_date)
        for row in deal.status_change_log
        if row.get("from") == "Proposal/Quotation" and row.from_date
    ]
    _check(proposal_dates, f"Missing proposal stage date: {deal.name}")
    earliest = max(getdate(deal.creation), min(proposal_dates))
    _check(earliest <= today, f"Future proposal date: {deal.name}")
    if kind == "expired":
        valid_till = today - timedelta(days=1)
        transaction_date = max(earliest, today - timedelta(days=14))
        _check(
            transaction_date <= valid_till,
            f"Cannot create historical expired quote: {deal.name}",
        )
    else:
        transaction_date = max(earliest, today - timedelta(days=7))
        valid_till = today + timedelta(days=14)
    payload = {
        "doctype": "Quotation",
        "quotation_to": "CRM Deal",
        "party_name": deal.name,
        "crm_deal": deal.name,
        "company": company,
        "contact_person": primary_contact,
        "transaction_date": transaction_date,
        "valid_till": valid_till,
        "order_type": "Sales",
        "currency": "INR",
        "conversion_rate": 1,
        "selling_price_list": price_list,
        "price_list_currency": "INR",
        "plc_conversion_rate": 1,
        "ignore_pricing_rule": 1,
        "items": prepared_items,
    }
    return spec, deal, None, payload


def _import_quotations(*, dry_run, limit=None):
    """Check or create the original baseline quotation cohort."""
    company, price_list = _settings()
    rows = _load()
    if limit is not None:
        _check(type(limit) is int and 1 <= limit <= len(rows), "Invalid limit.")
        rows = rows[:limit]
    today = getdate(nowdate())
    prepared = [_prepare(row, company, price_list, today) for row in rows]
    if limit is None:
        missing = [deal.name for _, deal, existing, _ in prepared if not existing]
        refuse_mixed_seed("quotations", missing, len(prepared) - len(missing))
    planned = created = skipped = 0
    for spec, deal, existing, payload in prepared:
        if existing:
            skipped += 1
            print(f"Skipped: {existing} | {deal.name}")
            continue
        planned += 1
        print(
            f"{'Preview' if dry_run else 'Creating'}: {deal.name} | {spec['kind']} | INR {spec['expected_net_total']}"
        )
        if dry_run:
            continue
        quote = frappe.get_doc(payload)
        quote.insert()
        _check(
            _money(quote.net_total) == _money(spec["expected_net_total"]),
            f"Native calculated net total differs: {quote.name}; check pricing/tax configuration.",
        )
        if spec["kind"] != "draft":
            quote.submit()
            if spec["kind"] == "cancelled":
                quote.cancel()
        quote.reload()
        _check(
            quote.docstatus == KINDS[spec["kind"]]
            and quote.crm_deal == deal.name
            and quote.party_name == deal.name
            and _money(quote.net_total) == _money(spec["expected_net_total"]),
            f"Native quotation verification failed: {quote.name}",
        )
        created += 1
        print(f"Created: {quote.name} | {quote.status} | {quote.net_total}")
    print(
        f"Planned: {planned}\nCreated: {created}\nSkipped: {skipped}\nDry Run: {dry_run}"
    )

    return SeedResult(planned, created, skipped)


def import_quotations(limit=None, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_quotations, dry_run=dry_run, limit=limit)
