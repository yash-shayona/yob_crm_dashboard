"""Prepare the native prerequisites for the manufacturing demo."""

import frappe
from frappe.utils import cint, getdate

from . import deals, loader, quotation_tracking, quotations
from .safety import check_write_environment

DEFAULT_ITEM_GROUP = "Products"
APP = "yob_crm_dashboard"
BUSINESS_TYPES = (
    "CRM Lead",
    "CRM Deal",
    "CRM Organization",
    "CRM Task",
    "CRM Call Log",
    "FCRM Note",
    "CRM Sales Target",
    "Item",
    "CRM Product",
    "Customer",
    "Supplier",
    "Lead",
    "Opportunity",
    "Quotation",
    "Sales Order",
    "Sales Invoice",
    "Purchase Invoice",
    "Purchase Order",
    "Stock Entry",
    "GL Entry",
    "Contact",
)


def _first_existing(doctypes):
    return next(
        (doctype for doctype in doctypes if frappe.db.exists(doctype, {})), None
    )


def _business_data():
    return _first_existing(BUSINESS_TYPES) or (
        "User"
        if frappe.db.exists("User", {"name": ["not in", ["Administrator", "Guest"]]})
        else None
    )


def _company():
    companies = frappe.get_all("Company", fields=["name", "default_currency"], limit=2)
    if companies:
        if len(companies) != 1 or companies[0].default_currency != "INR":
            frappe.throw("Manufacturing setup requires a single INR company.")
        return companies[0].name
    return None


def _make_company():
    from erpnext.setup.setup_wizard.setup_wizard import setup_complete

    today = getdate()
    year = today.year - (today.month < 4)
    name = "YOB Demo Manufacturing"
    setup_complete(
        frappe._dict(
            company_name=name,
            company_abbr="YDM",
            country="India",
            currency="INR",
            chart_of_accounts="Standard",
            fy_start_date=f"{year}-04-01",
            fy_end_date=f"{year + 1}-03-31",
        )
    )
    return name


def item_group():
    codes = [row["code"] for row in loader.load_products()["products"]]
    groups = set(
        frappe.get_all("Item", filters={"name": ["in", codes]}, pluck="item_group")
    )
    if len(groups) > 1:
        frappe.throw(
            "Existing manufacturing products use multiple Item Groups. Review their fixture links."
        )
    return next(iter(groups), DEFAULT_ITEM_GROUP)


def _price_list():
    name = (
        frappe.db.get_single_value("Selling Settings", "selling_price_list")
        or "Standard Selling"
    )
    if not frappe.db.exists(
        "Price List", {"name": name, "enabled": 1, "selling": 1, "currency": "INR"}
    ):
        frappe.throw(f"Selling Price List {name!r} must be enabled for INR sales.")
    return name


def _save_settings(doc, values, protected_doctypes):
    changed = [
        field
        for field, value in values.items()
        if (cint(doc.get(field)) if type(value) is int else doc.get(field)) != value
    ]
    if not changed:
        return
    if populated := _first_existing(protected_doctypes):
        frappe.throw(
            f"Existing {populated} records prevent changing {doc.doctype} fields: {', '.join(changed)}."
        )
    doc.update(values)
    doc.save()


def _statuses(populated):
    from crm.install import add_default_deal_statuses, add_default_lead_statuses

    lead_types = {
        "New": "Open",
        "Contacted": "Ongoing",
        "Nurture": "Ongoing",
        "Qualified": "Won",
        "Converted": "Won",
        "Unqualified": "Lost",
        "Junk": "Lost",
    }
    for doctype, types in (
        ("CRM Lead Status", lead_types),
        ("CRM Deal Status", deals.STATUS_TYPES),
    ):
        for status, expected in types.items():
            current = frappe.db.get_value(doctype, status, "type")
            if current is not None and current != expected:
                frappe.throw(
                    f"{doctype} {status!r} has type {current!r}. Expected {expected!r}."
                )
    add_default_lead_statuses()
    add_default_deal_statuses()
    if not frappe.db.exists("CRM Deal Status", "On Hold"):
        position_on_hold = 6
        if populated:
            position_on_hold = 1 + max(
                frappe.get_all("CRM Deal Status", pluck="position"), default=0
            )
        for stage, position in (() if populated else (("Lost", 8), ("Won", 7))):
            doc = frappe.get_doc("CRM Deal Status", stage)
            if doc.position != position:
                if doc.position != position - 1:
                    frappe.throw(
                        f"Cannot place On Hold without changing the existing {stage} stage position."
                    )
                doc.position = position
                doc.save()
        frappe.get_doc(
            dict(
                doctype="CRM Deal Status",
                deal_status="On Hold",
                type="On Hold",
                probability=25,
                position=position_on_hold,
                color="gray",
            )
        ).insert()


def prepare():
    populated = _business_data()
    check_write_environment(
        {
            "Company",
            "Account",
            "Fiscal Year",
            "Global Defaults",
            "Selling Settings",
            "FCRM Settings",
            "ERPNext CRM Settings",
            "CRM Settings",
            "Role",
            "Item Group",
            "UOM",
            "CRM Deal Status",
            "CRM Lead Status",
            "CRM Lead Source",
            "CRM Industry",
            "CRM Lost Reason",
            "CRM Territory",
            "Quotation Lost Reason",
        }
    )
    fcrm = frappe.get_single("FCRM Settings")
    integration = frappe.get_single("ERPNext CRM Settings")
    if cint(integration.is_erpnext_in_different_site):
        frappe.throw(
            "Existing remote ERPNext integration is incompatible with this same-site demo."
        )
    for doctype, currency in (
        ("FCRM Settings", fcrm.currency),
        (
            "Global Defaults",
            frappe.db.get_single_value("Global Defaults", "default_currency"),
        ),
    ):
        if currency not in (None, "", "INR"):
            frappe.throw(f"Existing {doctype} currency conflicts with INR.")
    company = _company()
    if integration.erpnext_company and integration.erpnext_company != company:
        frappe.throw(
            "Existing ERPNext CRM Settings company conflicts with the demo company."
        )
    if integration.enabled and (
        integration.create_customer_on_status_change or integration.sync_products
    ):
        frappe.throw(
            "Existing ERPNext CRM integration has automatic Customer creation or bidirectional product sync enabled."
        )
    if fcrm.enable_forecasting and fcrm.auto_update_expected_deal_value:
        frappe.throw(
            "Existing FCRM forecasting automatically updates Expected Deal Value."
        )
    if cint(frappe.db.get_single_value("Stock Settings", "auto_reserve_stock")):
        frappe.throw("Existing Stock Settings enable automatic stock reservation.")
    if company:
        _price_list()
        if not frappe.db.exists(
            "Account", {"company": company, "is_group": 0, "disabled": 0}
        ):
            frappe.throw("The existing INR company is missing its chart of accounts.")
    elif populated:
        frappe.throw(f"Existing {populated} records prevent creating a demo company.")
    else:
        company = _make_company()

    group = item_group()
    if not frappe.db.exists("Item Group", group):
        root = frappe.db.get_value(
            "Item Group", {"parent_item_group": ["is", "not set"], "is_group": 1}
        )
        if not root or group != DEFAULT_ITEM_GROUP:
            frappe.throw(
                f"Cannot create demo Item Group {group!r}. Review the ERPNext Item Group tree."
            )
        frappe.get_doc(
            dict(doctype="Item Group", item_group_name=group, parent_item_group=root)
        ).insert()
    for row in loader.load_products()["products"]:
        if not frappe.db.exists("UOM", row["uom"]):
            frappe.throw(f"Native ERPNext UOM is missing: {row['uom']}.")

    _save_settings(
        frappe.get_single("Selling Settings"),
        {"selling_price_list": _price_list()},
        ("Quotation", "Sales Order", "Sales Invoice"),
    )
    _save_settings(
        fcrm,
        dict(currency="INR", enable_forecasting=1, auto_update_expected_deal_value=0),
        ("CRM Lead", "CRM Deal"),
    )
    _save_settings(
        integration,
        dict(
            enabled=1,
            erpnext_company=company,
            create_customer_on_status_change=0,
            sync_products=0,
        ),
        # Native first-time integration can create its fields and grant Sales
        # roles Item access. With product sync off, it doesn't reconcile the
        # existing catalogue. Protect an established CRM product/deal workflow.
        ("CRM Deal", "CRM Product"),
    )
    _save_settings(
        frappe.get_single("CRM Settings"),
        {"enable_frappe_crm_data_synchronization": 1},
        ("CRM Deal",),
    )

    _statuses(populated)
    owner_role = "CRM Business Owner"
    if not frappe.db.exists("Role", owner_role):
        frappe.get_doc(dict(doctype="Role", role_name=owner_role)).insert()

    loader._import_masters(dry_run=False)
    reason, _ = quotation_tracking._fixture()
    if not quotation_tracking._lost_reason_exists(reason):
        frappe.get_doc(
            dict(doctype="Quotation Lost Reason", order_lost_reason=reason)
        ).insert()
    verify(group)


def verify(group):
    deals._check_settings()
    quotations._settings()
    quotation_tracking._check_schema()
    loader._import_products(group, dry_run=True, limit=1)
    loader._import_users(dry_run=True)
    for doctype, fields in {
        "CRM Lead": ("custom_last_manual_contact_at",),
        "CRM Task": (
            "custom_activity_type",
            "custom_activity_outcome",
            "custom_completed_on",
        ),
        "CRM Sales Target": ("salesperson", "period_start", "period_end"),
    }.items():
        for field in fields:
            if not frappe.get_meta(doctype).has_field(field):
                frappe.throw(f"Missing {doctype}.{field}. Migrate the dashboard app.")


def after_sync():
    from shlex import quote

    from frappe.automation_engine.settings import skip_automations

    # An existing site can install the dashboards independently of demo readiness.
    # Shared settings on such sites are only checked by the explicit import.
    site = frappe.local.site
    if _business_data() or frappe.db.exists("Company", {}):
        print(
            f"{APP} on {site}: dashboards installed. Preview demo import to check compatibility."
        )
    else:
        with skip_automations():
            prepare()
        print(
            f"{APP} on {site}: native manufacturing setup ready. Demo import pending."
        )

    command = f"bench --site {quote(site)} execute {APP}.demo_data"
    print("Preview demo import:")
    print(f"  {command}.seed.run")
    print("Import manufacturing demo data:")
    print(f"""  {command}.seed.run --kwargs '{{"dry_run": False}}'""")
    print_cleanup_commands()
    insights = (frappe.conf.insights_path or "insights").strip("/")
    print(f"Open /{insights} on {site} and select a YOB CRM dashboard.")


def print_cleanup_commands():
    from shlex import quote

    command = f"bench --site {quote(frappe.local.site)} execute {APP}.demo_data"
    print("Preview demo cleanup:")
    print(f"  {command}.cleanup.preview")
    print("Apply demo cleanup using the confirmation value from the preview:")
    print(
        f"""  {command}.cleanup.apply --kwargs '{{"confirmation": "<value from preview>"}}'"""
    )
