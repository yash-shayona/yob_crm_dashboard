"""Explicit, same-site fixture for Quotation Tracking.

Dates are offsets from the first apply's site date. A completed batch is
verified against its original anchor. The caller owns the success commit.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import frappe
from frappe.utils import cint, getdate, nowdate

from crm.fcrm.doctype.erpnext_crm_settings.erpnext_crm_settings import (
    check_customer_for_deal,
    get_contacts,
    get_organization_address,
    get_primary_contact,
    prefill_quotation_items,
)
from erpnext.crm.frappe_crm_api import contact_exists
from erpnext.selling.doctype.quotation.quotation import make_sales_order

from .quotations import _check, _money, _settings
from .safety import SeedResult

PROFILE = "manufacturing"
CASE_STATUS = {
    "full_order": "Ordered",
    "partial_order": "Partially Ordered",
    "lost": "Lost",
    "pending_approval": "Open",
    "pending_price": "Open",
    "pending_blank": "Open",
    "expired": "Expired",
    "amended": "Open",
}
REASONS = (
    "",
    "Awaiting approval",
    "Price",
    "Technical clarification",
    "Budget",
    "Competitor",
    "No response",
    "Other",
)
CASE_REASONS = {
    "pending_approval": "Awaiting approval",
    "pending_price": "Price",
    "expired": "No response",
    "amended": "Budget",
}
ORDER_CASES = {"full_order", "partial_order"}
LOST_REASON_DOCTYPE = "Quotation Lost Reason"
DELIVERY_DAYS = 14


@dataclass
class CasePlan:
    spec: dict
    deal: str
    company: str
    price_list: str
    contact: str
    first_allowed_date: date
    items: list
    order_items: list
    customer: str | None
    quotes: list

    @property
    def kind(self):
        return self.spec["case"]

    @property
    def reason(self):
        return self.spec.get("pending_reason", "")

    def day(self, anchor, key):
        requested = anchor + timedelta(days=self.spec[key])
        if key not in ("quotation_day", "original_quotation_day"):
            return requested
        earliest = self.first_allowed_date
        if self.kind == "amended" and key == "quotation_day":
            earliest = self.day(anchor, "original_quotation_day") + timedelta(days=1)
        return max(requested, earliest)


def _dataset(name):
    root = Path(frappe.get_app_path("yob_crm_dashboard", "demo_data", PROFILE))
    with (root / f"{name}.json").open(encoding="utf-8") as source:
        return json.load(source)


def _fixture():
    data = _dataset("quotation_tracking")
    cases = data.get("cases")
    _check(
        data.get("schema_version") == 1
        and data.get("profile") == PROFILE
        and data.get("currency") == "INR"
        and data.get("quotation_lost_reason") == "Price"
        and isinstance(cases, list)
        and len(cases) == len(CASE_STATUS)
        and all(isinstance(case, dict) for case in cases),
        "Invalid D06 quotation tracking fixture.",
    )
    for key, expected in (
        ("case", set(CASE_STATUS)),
        ("lead", None),
        ("deal", None),
    ):
        values = [case.get(key) for case in cases]
        _check(
            all(isinstance(value, str) and value for value in values)
            and len(set(values)) == len(cases)
            and (expected is None or set(values) == expected),
            f"Invalid or duplicate D06 fixture {key}.",
        )

    for case in cases:
        kind = case["case"]
        day = case.get("quotation_day")
        expiry = case.get("valid_until_day")
        _check(
            type(day) is int
            and type(expiry) is int
            and -365 <= day <= 0
            and day <= expiry <= 365
            and (expiry < 0 if kind == "expired" else expiry >= 0),
            f"{kind}: invalid document or validity date offset.",
        )
        _check(
            case.get("pending_reason", "") == CASE_REASONS.get(kind, ""),
            f"{kind}: unexpected Pending Reason.",
        )
        order_items = case.get("order_items")
        if kind == "partial_order":
            _check(
                isinstance(order_items, list)
                and order_items
                and all(isinstance(code, str) and code for code in order_items)
                and len(set(order_items)) == len(order_items),
                "Partial order needs unique item codes for a proper subset.",
            )
        else:
            _check(order_items is None, f"{kind}: unexpected order item selection.")
        if kind == "amended":
            original_day = case.get("original_quotation_day")
            original_reason = case.get("original_pending_reason")
            _check(
                type(original_day) is int
                and -365 <= original_day < day
                and original_reason in REASONS[1:]
                and original_reason != case["pending_reason"],
                "Invalid original quotation date or Pending Reason.",
            )
        else:
            _check(
                "original_quotation_day" not in case
                and "original_pending_reason" not in case,
                f"{kind}: unexpected amendment fields.",
            )
    return data["quotation_lost_reason"], cases


def _check_schema():
    reason = frappe.get_meta("Quotation", cached=False).get_field(
        "custom_pending_reason"
    )
    _check(
        reason
        and reason.fieldtype == "Select"
        and cint(reason.allow_on_submit)
        and not cint(reason.reqd)
        and (reason.options or "").split("\n") == list(REASONS)
        and "custom_pending_reason" in frappe.db.get_table_columns("Quotation"),
        "D06-S02 Pending Reason migration and matching Select options are required.",
    )
    for doctype, required in (
        ("Quotation", {"crm_deal", "amended_from", "valid_till"}),
        ("Sales Order", {"transaction_date", "delivery_date", "reserve_stock"}),
        (
            "Sales Order Item",
            {"prevdoc_docname", "quotation_item", "parenttype", "parentfield"},
        ),
        (LOST_REASON_DOCTYPE, {"order_lost_reason"}),
        ("Customer", {"crm_deal"}),
    ):
        _check(
            required <= set(frappe.db.get_table_columns(doctype)),
            f"{doctype}: required physical fields are missing.",
        )
    meta = frappe.get_meta(LOST_REASON_DOCTYPE, cached=False)
    field = meta.get_field("order_lost_reason")
    _check(
        meta.autoname == "field:order_lost_reason"
        and field
        and field.fieldtype == "Data"
        and cint(field.reqd)
        and cint(field.unique),
        "Unexpected native Quotation Lost Reason schema.",
    )


def _lost_reason_exists(reason):
    existing = frappe.db.get_value(
        LOST_REASON_DOCTYPE, reason, ["name", "order_lost_reason"]
    )
    matching = frappe.db.get_value(
        LOST_REASON_DOCTYPE, {"order_lost_reason": reason}, "name"
    )
    _check(
        (tuple(existing or ()) == (reason, reason) and matching == reason)
        or (not existing and not matching),
        f"Conflicting {LOST_REASON_DOCTYPE}: {reason}.",
    )
    return bool(existing)


def _check_permission(doctype, *operations):
    for operation in operations:
        frappe.has_permission(doctype, ptype=operation, throw=True)


def _items(deal, expected):
    mapped = prefill_quotation_items(deal.name)
    products = expected["products"]
    _check(
        len(mapped) == len(products) == len(deal.products) and mapped,
        f"{deal.name}: missing or unmapped products.",
    )
    rows = []
    for actual, product, deal_item in zip(mapped, products, deal.products, strict=True):
        code = product["item_code"]
        master = frappe.db.get_value(
            "Item",
            code,
            ["item_name", "stock_uom", "disabled", "is_sales_item"],
            as_dict=True,
        )
        qty = _money(product["qty"])
        list_rate = _money(product["rate"])
        discount = _money(product["discount_percentage"])
        _check(
            master
            and not master.disabled
            and master.is_sales_item
            and master.stock_uom
            and code == actual["item_code"]
            and qty == _money(actual["qty"]) == _money(deal_item.qty) > 0
            and list_rate == _money(actual["price_list_rate"]) > 0
            and 0 <= discount == _money(actual["discount_percentage"]) < 100,
            f"{deal.name}: unexpected product, quantity or price for {code}.",
        )
        rate = _money(list_rate * (1 - discount / 100))
        rows.append(
            {
                "item_code": code,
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
        len({row["item_code"] for row in rows}) == len(rows)
        and _total(rows)
        == _money(deal.net_total)
        == _money(expected["expected_deal_value"])
        > 0,
        f"{deal.name}: duplicate items or changed INR total.",
    )
    return rows


def _total(items):
    return sum(
        (_money(_money(row["qty"]) * _money(row["rate"])) for row in items), _money(0)
    )


def _linked_customer(deal):
    linked = frappe.get_all("Customer", filters={"crm_deal": deal.name}, pluck="name")
    _check(
        len(linked) <= 1
        and not (
            linked and deal.erpnext_customer and deal.erpnext_customer != linked[0]
        ),
        f"{deal.name}: conflicting Customer links.",
    )
    name = linked[0] if linked else deal.erpnext_customer
    if not name:
        return None
    customer = frappe.get_doc("Customer", name)
    customer.check_permission("read")
    _check(
        not customer.disabled
        and customer.crm_deal in (None, "", deal.name)
        and customer.default_currency in (None, "", "INR")
        and not frappe.db.exists(
            "CRM Deal", {"erpnext_customer": name, "name": ("!=", deal.name)}
        ),
        f"{deal.name}: unrelated, disabled or non-INR Customer.",
    )
    return name


def _check_customer_creation(deal):
    deal.check_permission("write")
    _check_permission("Customer", "create")
    _check(
        cint(
            frappe.db.get_single_value(
                "CRM Settings", "enable_frappe_crm_data_synchronization"
            )
        ),
        "ERPNext CRM data synchronization must already be enabled for native Customer creation.",
    )
    _check(
        not frappe.db.exists("Customer", {"customer_name": deal.organization})
        and not frappe.db.exists("Customer", deal.organization),
        f"{deal.name}: native Customer creation could reuse an unrelated Customer.",
    )
    for row in get_contacts(deal):
        _check(
            row["contact"]
            and contact_exists(row["email"], row["mobile_no"]) == row["contact"],
            f"{deal.name}: native Customer linking would affect an unexpected Contact.",
        )
        frappe.has_permission("Contact", ptype="write", doc=row["contact"], throw=True)
    address = get_organization_address(deal.organization)
    if address:
        frappe.has_permission("Address", ptype="write", doc=address["name"], throw=True)


def _quote_names(deal, *, for_update=False):
    return {
        name
        for filters in (
            {"crm_deal": deal},
            {"quotation_to": "CRM Deal", "party_name": deal},
        )
        for name in frappe.db.get_values(
            "Quotation", filters, "name", pluck=True, for_update=for_update
        )
    }


def _quotes_for(deal):
    return [frappe.get_doc("Quotation", name) for name in sorted(_quote_names(deal))]


def _prepare_case(spec, company, price_list, original_seeds, deal_seeds):
    deal = frappe.get_doc("CRM Deal", spec["deal"])
    deal.check_permission("read")
    lead = frappe.get_doc("CRM Lead", spec["lead"])
    lead.check_permission("read")
    expected = deal_seeds.get(lead.email)
    _check(
        expected
        and deal.lead == lead.name
        and lead.converted
        and lead.email not in original_seeds
        and not frappe.db.exists(
            "CRM Deal", {"lead": lead.name, "name": ("!=", deal.name)}
        )
        and deal.organization
        and deal.organization == lead.organization == expected["organization"]
        and deal.deal_owner
        and deal.deal_owner == expected["deal_owner"]
        and frappe.db.get_value("User", deal.deal_owner, "enabled")
        and deal.currency == "INR"
        and deal.status == expected["status"],
        f"{deal.name}: fixture identity, owner, organization or baseline stage changed.",
    )
    proposal_dates = [
        getdate(row.from_date)
        for row in deal.status_change_log
        if row.get("from") == "Proposal/Quotation" and row.from_date
    ]
    _check(proposal_dates, f"{deal.name}: no dated Proposal/Quotation history.")
    first_allowed = max(getdate(deal.creation), min(proposal_dates))
    contact = get_primary_contact(deal.name)
    _check(
        contact and frappe.db.exists("Contact", contact),
        f"{deal.name}: no primary Contact.",
    )
    items = _items(deal, expected)
    order_items = []
    if spec["case"] in ORDER_CASES:
        order_codes = set(
            spec.get("order_items") or [row["item_code"] for row in items]
        )
        order_items = [row for row in items if row["item_code"] in order_codes]
        _check(
            len(order_items) == len(order_codes)
            and (
                len(order_items) < len(items)
                if spec["case"] == "partial_order"
                else len(items) > 1
            ),
            f"{deal.name}: invalid full or partial order item selection.",
        )
        for code in order_codes:
            _check(
                not frappe.db.get_value("Item", code, "is_stock_item")
                and not frappe.db.exists(
                    "Product Bundle", {"new_item_code": code, "disabled": 0}
                ),
                f"{deal.name}: {code} could reserve stock; use the fixture's non-stock items.",
            )
    return CasePlan(
        spec,
        deal.name,
        company,
        price_list,
        contact,
        first_allowed,
        items,
        order_items,
        _linked_customer(deal),
        _quotes_for(deal.name),
    )


def _validate_dates(plan, anchor):
    quote_date = plan.day(anchor, "quotation_day")
    valid_until = plan.day(anchor, "valid_until_day")
    earliest = (
        plan.day(anchor, "original_quotation_day")
        if plan.kind == "amended"
        else quote_date
    )
    _check(
        plan.first_allowed_date <= earliest <= quote_date <= anchor
        and quote_date <= valid_until
        and (valid_until < anchor if plan.kind == "expired" else valid_until >= anchor),
        f"{plan.deal}: fixture dates do not match the deal history or intended validity.",
    )


def _order_names(plan, quotes, customer):
    # Catch draft/cancelled orders and inconsistent child links as conflicts too.
    order_names = set()
    if quotes:
        quote_names = [quote.name for quote in quotes]
        quote_items = [row.name for quote in quotes for row in quote.items]
        order_names.update(
            frappe.get_all(
                "Sales Order Item",
                or_filters={
                    "prevdoc_docname": ("in", quote_names),
                    "quotation_item": ("in", quote_items),
                },
                pluck="parent",
            )
        )
    if customer:
        order_names.update(
            frappe.get_all("Sales Order", filters={"customer": customer}, pluck="name")
        )
    return order_names


def _check_quote(
    plan, quote, anchor, today, *, ancestor=False, customer=None, lost_reason=None
):
    prefix = f"{plan.deal}: quotation {quote.name}"
    date_key = "original_quotation_day" if ancestor else "quotation_day"
    reason = plan.spec["original_pending_reason"] if ancestor else plan.reason
    expected_validity = plan.day(anchor, "valid_until_day")
    if ancestor:
        statuses = {"Cancelled"}
    elif plan.kind == "expired" or (
        CASE_STATUS[plan.kind] == "Open" and expected_validity < today
    ):
        statuses = {"Open", "Expired"}
    else:
        statuses = {CASE_STATUS[plan.kind]}
    _check(
        quote.crm_deal == plan.deal
        and quote.quotation_to == ("Customer" if customer else "CRM Deal")
        and quote.party_name == (customer or plan.deal)
        and quote.company == plan.company
        and quote.currency == "INR"
        and quote.order_type == "Sales"
        and quote.contact_person == plan.contact
        and not quote.opportunity
        and quote.docstatus == (2 if ancestor else 1)
        and quote.status in statuses
        and quote.transaction_date
        and getdate(quote.transaction_date) == plan.day(anchor, date_key)
        and quote.valid_till
        and getdate(quote.valid_till) == expected_validity
        and (quote.custom_pending_reason or "") == reason
        and _money(quote.net_total) == _total(plan.items)
        and len(quote.items) == len(plan.items),
        f"{prefix} differs from the expected fixture.",
    )
    _check(
        [row.lost_reason for row in quote.lost_reasons]
        == ([lost_reason] if lost_reason else []),
        f"{prefix} has unexpected Lost Reasons.",
    )
    for actual, expected in zip(quote.items, plan.items, strict=True):
        _check(
            actual.item_code == expected["item_code"]
            and actual.uom == expected["uom"]
            and actual.stock_uom == expected["stock_uom"]
            and _money(actual.conversion_factor) == 1
            and _money(actual.qty) == _money(expected["qty"])
            and _money(actual.price_list_rate) == _money(expected["price_list_rate"])
            and _money(actual.discount_percentage)
            == _money(expected["discount_percentage"])
            and _money(actual.rate) == _money(expected["rate"])
            and _money(actual.net_rate) == _money(expected["rate"])
            and not actual.prevdoc_docname
            and not actual.is_alternative,
            f"{prefix} has unexpected items or amounts.",
        )


def _check_order(plan, quote, order, anchor, customer):
    order.check_permission("read")
    expected_total = _total(plan.order_items)
    _check(
        customer
        and order.customer == customer
        and order.company == plan.company
        and order.currency == "INR"
        and order.order_type == "Sales"
        and order.docstatus == 1
        and order.transaction_date
        and getdate(order.transaction_date) == anchor
        and order.delivery_date
        and getdate(order.delivery_date) == anchor + timedelta(days=DELIVERY_DAYS)
        and not order.reserve_stock
        and not order.packed_items
        and not frappe.db.exists(
            "Stock Reservation Entry",
            {"voucher_type": "Sales Order", "voucher_no": order.name},
        )
        and _money(order.net_total) == expected_total
        and len(order.items) == len(plan.order_items),
        f"{plan.deal}: Sales Order {order.name} differs from the expected fixture.",
    )
    quote_lines = {row.item_code: row for row in quote.items}
    expected_by_item = {row["item_code"]: row for row in plan.order_items}
    _check(
        {row.item_code for row in order.items} == expected_by_item.keys(),
        f"{order.name}: unexpected or duplicate order items.",
    )
    for item in order.items:
        expected = expected_by_item[item.item_code]
        source = quote_lines[item.item_code]
        _check(
            item.parent == order.name
            and item.parenttype == "Sales Order"
            and item.parentfield == "items"
            and item.docstatus == 1
            and item.prevdoc_docname == quote.name
            and item.quotation_item == source.name
            and not item.reserve_stock
            and item.uom == source.uom
            and item.stock_uom == source.stock_uom
            and _money(item.qty) == _money(expected["qty"])
            and _money(item.stock_qty) == _money(source.stock_qty)
            and _money(item.rate) == _money(expected["rate"])
            and _money(item.net_rate) == _money(expected["rate"])
            and _money(source.ordered_qty) == _money(item.stock_qty)
            and item.delivery_date
            and getdate(item.delivery_date) == getdate(order.delivery_date),
            f"{order.name}: invalid quotation link, quantity or rate for {item.item_code}.",
        )
    _check(
        all(
            _money(line.ordered_qty) == 0
            for code, line in quote_lines.items()
            if code not in expected_by_item
        ),
        f"{order.name}: unexpected additional ordered quantities.",
    )


def _verify_case(plan, anchor, today, reason, customer):
    quotes = _quotes_for(plan.deal)
    for quote in quotes:
        quote.check_permission("read")
    expected_count = 2 if plan.kind == "amended" else 1
    roots = [quote for quote in quotes if not quote.amended_from]
    _check(
        len(quotes) == expected_count and len(roots) == 1,
        f"{plan.deal}: expected one complete fixture graph, found {[quote.name for quote in quotes]}.",
    )
    root = roots[0]
    children = set(
        frappe.get_all(
            "Quotation",
            filters={"amended_from": ("in", [quote.name for quote in quotes])},
            pluck="name",
        )
    )
    current = root
    if plan.kind == "amended":
        current = next(quote for quote in quotes if quote.name != root.name)
        _check(
            children == {current.name} and current.amended_from == root.name,
            f"{plan.deal}: unexpected amendment linkage.",
        )
        _check_quote(plan, root, anchor, today, ancestor=True)
    else:
        _check(not children, f"{plan.deal}: unexpected amendment linkage.")
    _check_quote(
        plan,
        current,
        anchor,
        today,
        customer=customer if plan.order_items else None,
        lost_reason=reason if plan.kind == "lost" else None,
    )
    orders = _order_names(plan, quotes, customer)
    _check(
        len(orders) == bool(plan.order_items),
        f"{plan.deal}: unexpected Sales Order graph {sorted(orders)}.",
    )
    order = frappe.get_doc("Sales Order", orders.pop()) if orders else None
    if order:
        _check_order(plan, current, order, anchor, customer)
    return current, order


def _make_quote(plan, anchor, *, customer=None, ancestor=False):
    transaction_key = "original_quotation_day" if ancestor else "quotation_day"
    reason = plan.spec["original_pending_reason"] if ancestor else plan.reason
    quote = frappe.get_doc(
        {
            "doctype": "Quotation",
            "quotation_to": "Customer" if customer else "CRM Deal",
            "party_name": customer or plan.deal,
            "crm_deal": plan.deal,
            "company": plan.company,
            "contact_person": plan.contact,
            "transaction_date": plan.day(anchor, transaction_key),
            "valid_till": plan.day(anchor, "valid_until_day"),
            "custom_pending_reason": reason,
            "order_type": "Sales",
            "currency": "INR",
            "conversion_rate": 1,
            "selling_price_list": plan.price_list,
            "price_list_currency": "INR",
            "plc_conversion_rate": 1,
            "ignore_pricing_rule": 1,
            "items": plan.items,
        }
    )
    quote.insert()
    _check(
        _money(quote.net_total) == _total(plan.items),
        f"{quote.name}: native quotation pricing changed.",
    )
    return quote.submit()


def _make_order(plan, quote, anchor, customer):
    delivery_date = anchor + timedelta(days=DELIVERY_DAYS)
    codes = {row["item_code"] for row in plan.order_items}
    target = frappe.new_doc("Sales Order")
    target.update(
        {
            "customer": customer,
            "transaction_date": anchor,
            "delivery_date": delivery_date,
            "ignore_pricing_rule": 1,
            "reserve_stock": 0,
        }
    )
    order = make_sales_order(
        quote.name,
        target_doc=target,
        args={
            "filtered_children": [
                row.name for row in quote.items if row.item_code in codes
            ]
        },
    )
    order.transaction_date = anchor
    order.delivery_date = delivery_date
    order.reserve_stock = 0
    _check(
        {item.item_code for item in order.items} == codes
        and len(order.items) == len(codes)
        and not order.packed_items,
        f"{quote.name}: native mapper selected unexpected items.",
    )
    for item in order.items:
        item.delivery_date = delivery_date
        item.reserve_stock = 0
    order.insert()
    _check(
        not order.reserve_stock
        and not any(row.reserve_stock for row in order.items)
        and not order.packed_items
        and _money(order.net_total) == _total(plan.order_items),
        f"{order.name}: native order pricing or stock flags changed.",
    )
    order.submit()


def _apply_case(plan, anchor, reason):
    customer = plan.customer
    if plan.order_items and not customer:
        from .ownership import require_owned

        deal = frappe.get_doc("CRM Deal", plan.deal, for_update=True)
        require_owned("CRM Deal", deal.name)
        for row in deal.contacts:
            require_owned("Contact", row.contact)
        address = get_organization_address(deal.organization)
        if address:
            require_owned("Address", address["name"])
        customer = check_customer_for_deal(plan.deal)
        deal = frappe.get_doc("CRM Deal", plan.deal)
        _check(
            customer
            and deal.erpnext_customer == customer
            and frappe.db.get_value("Customer", customer, "crm_deal") == plan.deal,
            f"{plan.deal}: native Customer creation did not establish the expected demo links.",
        )
        links = [("Contact", row.contact) for row in deal.contacts]
        address = get_organization_address(deal.organization)
        if address:
            links.append(("Address", address["name"]))
        for doctype, name in links:
            _check(
                frappe.db.exists(
                    "Dynamic Link",
                    {
                        "parenttype": doctype,
                        "parent": name,
                        "parentfield": "links",
                        "link_doctype": "Customer",
                        "link_name": customer,
                    },
                ),
                f"{plan.deal}: native Customer link missing from {doctype} {name}.",
            )

    quote = _make_quote(
        plan,
        anchor,
        customer=customer if plan.order_items else None,
        ancestor=plan.kind == "amended",
    )
    if plan.kind == "amended":
        quote.cancel()
        successor = frappe.copy_doc(quote, ignore_no_copy=False)
        successor.amended_from = quote.name
        successor.transaction_date = plan.day(anchor, "quotation_day")
        successor.custom_pending_reason = plan.reason
        successor.insert()
        successor.submit()
    elif plan.kind == "lost":
        quote.declare_enquiry_lost([{"lost_reason": reason}], [])
    elif plan.order_items:
        _make_order(plan, quote, anchor, customer)
    return _verify_case(plan, anchor, anchor, reason, customer)


def _print_plan(plans, anchor, reason, reason_exists):
    print(
        f"Quotation Lost Reason {reason}: {'reuse' if reason_exists else 'create during apply'}"
    )
    print(f"First-apply date anchor: {anchor} (site date)")
    for plan in plans:
        kind = plan.kind
        date_range = f"{plan.day(anchor, 'quotation_day')} to {plan.day(anchor, 'valid_until_day')}"
        label = (
            "Open/Expired (past validity)" if kind == "expired" else CASE_STATUS[kind]
        )
        detail = (
            f"{kind}: {plan.deal} / {plan.spec['lead']}, {label}, {date_range}, "
            f"INR {_total(plan.items):,.2f}, reason {plan.reason or 'Not recorded'}"
        )
        if kind == "amended":
            detail += (
                f"; cancel original dated {plan.day(anchor, 'original_quotation_day')} "
                "and submit successor linked by amended_from"
            )
        if plan.order_items:
            detail += (
                f"; one submitted order, {len(plan.order_items)} line(s), "
                f"INR {_total(plan.order_items):,.2f}, delivery {anchor + timedelta(days=DELIVERY_DAYS)}; "
                f"{'reuse existing Customer' if plan.customer else 'native Customer creation and demo Deal/Contact/Address linking'}"
            )
        print(detail)
    print(
        "Planned: 8 cases, 9 quotations (8 submitted and 1 cancelled), 2 submitted orders, "
        f"{sum(bool(plan.order_items and not plan.customer) for plan in plans)} new Customers, "
        f"{int(not reason_exists)} new Lost Reason. Orders use non-stock items."
    )


def _reconcile(results, today):
    pending_count = expired_count = converted = 0
    pending_value = expired_value = _money(0)
    for kind, (quote, order) in results:
        validity = getdate(quote.valid_till)
        amount = _money(quote.net_total)
        detail = f"{kind}: {quote.crm_deal} -> {quote.name}, {quote.status}, INR {amount:,.2f}"
        detail += f", reason {quote.custom_pending_reason or 'Not recorded'}, valid through {validity}"
        if quote.amended_from:
            detail += f"; cancelled ancestor {quote.amended_from}"
        if order:
            converted += 1
            detail += f"; submitted {order.name}, {len(order.items)} line(s), INR {_money(order.net_total):,.2f}"
        if quote.status == "Expired" or (
            quote.status in ("Open", "Replied") and validity < today
        ):
            expired_count += 1
            expired_value += amount
            detail += "; expired unresolved"
        elif quote.status in ("Open", "Replied"):
            pending_count += 1
            pending_value += amount
            detail += "; valid pending"
        print(detail)
    print(
        f"Fixture conversion: {converted}/{len(results)} ({converted / len(results):.1%}); "
        f"pending {pending_count}, INR {pending_value:,.2f}; "
        f"expired unresolved {expired_count}, INR {expired_value:,.2f}."
    )


def _run(dry_run):
    reason, specs = _fixture()
    leads = {row["id"]: row["email"] for row in _dataset("leads")["leads"]}
    for case in specs:
        fixture_id = "MFG-L-" + case["lead"].rsplit("-", 1)[1][-3:]
        names = frappe.get_all(
            "CRM Lead", {"email": leads[fixture_id]}, pluck="name", limit=2
        )
        _check(len(names) == 1, f"{fixture_id}: missing or ambiguous lead.")
        case["lead"] = names[0]
        names = frappe.get_all("CRM Deal", {"lead": names[0]}, pluck="name", limit=2)
        _check(len(names) == 1, f"{fixture_id}: missing or ambiguous deal.")
        case["deal"] = names[0]
    if not dry_run:
        # Lock existing candidate rows before reading the graph. The caller's
        # transaction holds the locks through verification and commit/rollback.
        for deal in sorted(spec["deal"] for spec in specs):
            _check(
                frappe.db.get_value("CRM Deal", deal, "name", for_update=True),
                f"Missing fixture deal: {deal}.",
            )
    company, price_list = _settings()
    _check_schema()
    reason_exists = _lost_reason_exists(reason)
    original_seeds = {row["lead_email"] for row in _dataset("quotations")["quotations"]}
    deal_seeds = {row["lead_email"]: row for row in _dataset("deals")["deals"]}
    plans = [
        _prepare_case(spec, company, price_list, original_seeds, deal_seeds)
        for spec in specs
    ]
    if not dry_run:
        for plan in plans:
            _check(
                _quote_names(plan.deal, for_update=True)
                == {quote.name for quote in plan.quotes},
                f"{plan.deal}: quote graph changed during preflight. Retry in a fresh transaction.",
            )
    today = getdate(nowdate())
    complete_candidates = [plan for plan in plans if plan.quotes]
    if complete_candidates:
        _check(
            len(complete_candidates) == len(plans) and reason_exists,
            "Existing fixture is incomplete or conflicting. Deals with quotations: "
            + ", ".join(plan.deal for plan in complete_candidates),
        )
        first = next(plan for plan in plans if plan.kind == "full_order")
        _check(
            len(first.quotes) == 1 and first.quotes[0].transaction_date,
            f"{first.deal}: invalid date anchor.",
        )
        anchor = getdate(first.quotes[0].valid_till) - timedelta(
            days=first.spec["valid_until_day"]
        )
        _check(anchor <= today, "Existing fixture has a future date anchor.")
        results = []
        for plan in plans:
            _validate_dates(plan, anchor)
            results.append(
                (plan.kind, _verify_case(plan, anchor, today, reason, plan.customer))
            )
        _reconcile(results, today)
        print(
            "Planned: 0 missing cases, quotations, orders, Customers or Lost Reasons."
        )
        return SeedResult(0, 0, len(plans))

    _check_permission("Quotation", "create", "submit", "cancel", "amend", "write")
    _check_permission("Sales Order", "create", "submit")
    _check_permission(LOST_REASON_DOCTYPE, "read")
    if not reason_exists:
        _check_permission(LOST_REASON_DOCTYPE, "create")
    _check(
        not cint(frappe.db.get_single_value("Stock Settings", "auto_reserve_stock")),
        "Native auto-reservation is enabled. This fixture cannot change site stock settings.",
    )
    customer_titles = set()
    for plan in plans:
        _validate_dates(plan, today)
        orders = _order_names(plan, [], plan.customer)
        _check(not orders, f"{plan.deal}: existing Sales Orders {sorted(orders)}.")
        if plan.order_items and not plan.customer:
            deal = frappe.get_doc("CRM Deal", plan.deal)
            _check(
                deal.organization not in customer_titles,
                "Order cases must create distinct Customers.",
            )
            customer_titles.add(deal.organization)
            _check_customer_creation(deal)
    _print_plan(plans, today, reason, reason_exists)
    if dry_run:
        return SeedResult(len(plans), 0, 0)

    completed = []
    try:
        if not reason_exists:
            frappe.get_doc(
                {"doctype": LOST_REASON_DOCTYPE, "order_lost_reason": reason}
            ).insert()
            _check(
                _lost_reason_exists(reason),
                "Native Lost Reason creation did not produce Price.",
            )
        for plan in plans:
            completed.append((plan.kind, _apply_case(plan, today, reason)))
    except Exception:
        verified = ", ".join(quote.name for _, (quote, _) in completed)
        print(
            f"Apply failed before commit. Verified within the transaction: {verified or 'no completed cases'}."
        )
        raise
    print("Verified in the current transaction:")
    _reconcile(completed, today)
    return SeedResult(len(plans), len(completed), 0)


def import_quotation_tracking(dry_run=True):
    from .seed import run_dataset

    return run_dataset(_run, dry_run=dry_run)
