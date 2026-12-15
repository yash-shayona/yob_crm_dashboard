import json

import frappe

from .safety import SeedResult, refuse_mixed_seed, require_no_assignment_email


def load_products(profile="manufacturing"):
    if profile != "manufacturing":
        frappe.throw("Unsupported demo profile.")
    path = frappe.get_app_path(
        "yob_crm_dashboard",
        "demo_data",
        profile,
        "products.json",
    )

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def preview_products(profile="manufacturing"):
    data = load_products(profile)

    price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")

    item_groups = frappe.get_all(
        "Item Group",
        filters={"is_group": 0},
        pluck="name",
    )

    print("Profile:", profile)
    print("Currency:", data["currency"])
    print("Total Products:", len(data["products"]))
    print("Selling Price List:", price_list)
    print("Available Item Groups:", item_groups)
    print("Nos UOM Exists:", bool(frappe.db.exists("UOM", "Nos")))

    print("-" * 60)

    for product in data["products"]:
        exists = frappe.db.exists("Item", product["code"])

        print(
            product["code"],
            product["name"],
            product["selling_rate"],
            "EXISTS" if exists else "NEW",
            sep=" | ",
        )


def verify_product(product, price_list, item_group):
    code = product["code"]
    rate = product["selling_rate"]

    item = frappe.get_doc("Item", code)

    if (
        item.item_name != product["name"]
        or item.stock_uom != product["uom"]
        or item.item_group != item_group
        or item.standard_rate != rate
        or item.disabled
        or not item.is_sales_item
        or item.is_stock_item
    ):
        frappe.throw(f"Item conflict: {code}")

    prices = frappe.get_all(
        "Item Price",
        filters={
            "item_code": code,
            "price_list": price_list,
        },
        fields=["name", "price_list_rate", "currency", "uom"],
    )

    if (
        len(prices) != 1
        or prices[0].price_list_rate != rate
        or prices[0].currency != "INR"
        or prices[0].uom != product["uom"]
    ):
        frappe.throw(f"Item Price mismatch: {code}")

    products = frappe.get_all(
        "CRM Product",
        filters={"erpnext_item_code": code},
        fields=[
            "name",
            "product_code",
            "product_name",
            "standard_rate",
            "disabled",
        ],
    )

    if (
        len(products) != 1
        or products[0].product_code != code
        or products[0].product_name != product["name"]
        or products[0].standard_rate != rate
        or products[0].disabled
        or item.crm_product_code != products[0].name
    ):
        frappe.throw(f"CRM Product mismatch: {code}")

    print(f"Verified: {code}")
    print(f"  Item Price: {prices[0].name}")
    print(f"  CRM Product: {products[0].name}")


def _product_hsn_codes(products, supplied=None):
    """Validate approved codes against the site's native India Compliance settings."""
    if "india_compliance" not in frappe.get_installed_apps():
        if supplied:
            frappe.throw("HSN/SAC mapping requires India Compliance on this site.")
        return {}

    from india_compliance.gst_india.doctype.gst_hsn_code.gst_hsn_code import (
        validate_hsn_code,
    )
    from india_compliance.gst_india.utils import get_hsn_settings

    if supplied is not None and not isinstance(supplied, dict):
        frappe.throw("hsn_codes must map manufacturing Item codes to HSN/SAC strings.")
    supplied = supplied or {}
    fixture_codes = {product["code"] for product in load_products()["products"]}
    if supplied.keys() - fixture_codes:
        frappe.throw("hsn_codes contains an unknown manufacturing Item code.")

    mandatory, _ = get_hsn_settings()
    has_fixture_codes = any(product.get("gst_hsn_code") for product in products)
    if (mandatory or supplied or has_fixture_codes) and not frappe.get_meta(
        "Item"
    ).has_field("gst_hsn_code"):
        frappe.throw(
            "Item.gst_hsn_code is missing. Sync India Compliance before importing."
        )

    missing = []
    resolved = {}
    for product in products:
        item_code = product["code"]
        existing = frappe.db.exists("Item", item_code)
        override = supplied.get(item_code)
        if existing:
            if not mandatory and override is None:
                continue
            code = frappe.db.get_value("Item", item_code, "gst_hsn_code")
            if override is not None and override != code:
                frappe.throw(
                    f"{item_code}: approved HSN/SAC differs from the existing Item."
                )
        else:
            code = supplied.get(item_code, product.get("gst_hsn_code"))

        if code is None or code == "":
            if mandatory:
                missing.append(f"{item_code} ({product['name']})")
            continue
        if not isinstance(code, str) or not code.isascii() or not code.isdigit():
            frappe.throw(f"{item_code}: HSN/SAC must be a string of digits.")
        try:
            validate_hsn_code(code)
        except frappe.ValidationError as error:
            error.add_note(f"Manufacturing Item: {item_code}.")
            raise
        if not frappe.db.exists("GST HSN Code", code):
            frappe.throw(
                f"{item_code}: HSN/SAC {code} is missing from this site's GST HSN Code master."
            )
        if not existing:
            resolved[item_code] = code

    if missing:
        frappe.throw(
            "India Compliance requires approved HSN/SAC codes. Set gst_hsn_code in the fixture "
            "or pass hsn_codes for new Items. Review existing Items with missing codes. Missing: "
            + ", ".join(missing),
            frappe.MandatoryError,
        )
    return resolved


def _check_product_setup(item_group):
    settings = frappe.get_single("ERPNext CRM Settings")

    if not settings.enabled or settings.is_erpnext_in_different_site:
        frappe.throw("Same-site ERPNext integration is required.")

    for doctype, field in (
        ("Item", "crm_product_code"),
        ("CRM Product", "erpnext_item_code"),
    ):
        if not frappe.get_meta(doctype).has_field(field):
            frappe.throw(f"Missing native integration field: {doctype}.{field}")

    if settings.sync_products:
        frappe.throw("Disable Bidirectional Product Sync first.")

    price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")

    if not frappe.db.exists(
        "Price List",
        {
            "name": price_list,
            "enabled": 1,
            "selling": 1,
            "currency": "INR",
        },
    ):
        frappe.throw("Valid INR selling price list is required.")

    if not frappe.db.exists(
        "Item Group",
        {"name": item_group, "is_group": 0},
    ):
        frappe.throw(f"Invalid Item Group: {item_group}")

    return price_list


def _import_products(item_group, *, dry_run, limit=None, hsn_codes=None):
    products = load_products()["products"]
    if limit is not None:
        if type(limit) is not int or limit < 1:
            frappe.throw("Limit must be greater than zero.")
        products = products[:limit]
    price_list = _check_product_setup(item_group)
    codes = _product_hsn_codes(products, hsn_codes)

    missing = []
    # Preflight checks before insertion
    for product in products:
        code = product["code"]

        if not frappe.db.exists("UOM", product["uom"]):
            frappe.throw(f"Invalid UOM: {product['uom']}")

        if frappe.db.exists("Item", code):
            verify_product(product, price_list, item_group)

        elif (
            frappe.db.exists("Item Price", {"item_code": code})
            or frappe.db.exists("CRM Product", {"product_code": code})
            or frappe.db.exists("CRM Product", {"erpnext_item_code": code})
        ):
            frappe.throw(f"Orphaned product linkage for missing Item: {code}")
        elif frappe.db.exists("Item", {"item_name": product["name"]}):
            frappe.throw(f"An Item with the demo name has a different code: {code}")
        else:
            missing.append(code)

    if limit is None:
        refuse_mixed_seed("products", missing, len(products) - len(missing))

    created = skipped = planned = 0

    for product in products:
        code = product["code"]

        if frappe.db.exists("Item", code):
            skipped += 1
            print(f"Skipped: {code}")
            continue

        planned += 1
        if dry_run:
            continue

        item = frappe.get_doc(
            {
                "doctype": "Item",
                "item_code": code,
                "item_name": product["name"],
                "item_group": item_group,
                "stock_uom": product["uom"],
                "description": product["description"],
                "standard_rate": product["selling_rate"],
                "is_stock_item": 0,
                "is_sales_item": 1,
                **({"gst_hsn_code": codes[code]} if code in codes else {}),
            }
        ).insert()

        # ERPNext may already create the Item Price
        price_exists = frappe.db.exists(
            "Item Price",
            {
                "item_code": code,
                "price_list": price_list,
                "uom": product["uom"],
            },
        )

        if not price_exists:
            frappe.get_doc(
                {
                    "doctype": "Item Price",
                    "item_code": code,
                    "price_list": price_list,
                    "uom": product["uom"],
                    "price_list_rate": product["selling_rate"],
                }
            ).insert()

            # Trigger native CRM price synchronization
            item.reload()
            item.save()

        verify_product(product, price_list, item_group)

        created += 1
        print(f"Created: {code}")

    print("-" * 50)
    print(f"Created: {created}")
    print(f"Skipped: {skipped}")
    return SeedResult(planned, created, skipped)


def load_masters(profile="manufacturing"):
    if profile != "manufacturing":
        frappe.throw("Unsupported demo profile.")
    path = frappe.get_app_path(
        "yob_crm_dashboard",
        "demo_data",
        profile,
        "masters.json",
    )

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def _import_masters(*, dry_run):
    data = load_masters()
    root = data["territory_root"]
    rows = [
        (doctype, value, {fieldname: value})
        for doctype, fieldname, values in (
            ("CRM Lead Source", "source_name", data["sources"]),
            ("CRM Industry", "industry", data["industries"]),
            ("CRM Lost Reason", "lost_reason", data["lost_reasons"]),
        )
        for value in values
    ]
    rows.append(("CRM Territory", root, {"territory_name": root, "is_group": 1}))
    rows.extend(
        (
            "CRM Territory",
            territory,
            {"territory_name": territory, "parent_crm_territory": root, "is_group": 0},
        )
        for territory in data["territories"]
    )

    missing = []
    for doctype, name, fields in rows:
        if not frappe.db.exists(doctype, name):
            missing.append((doctype, fields))
            continue
        doc = frappe.get_doc(doctype, name)
        if any(doc.get(field) != value for field, value in fields.items()):
            frappe.throw(f"{doctype} conflict: {name}")

    if not dry_run:
        for doctype, fields in missing:
            frappe.get_doc({"doctype": doctype, **fields}).insert()

    return SeedResult(
        len(missing), 0 if dry_run else len(missing), len(rows) - len(missing)
    )


def _load_users():
    path = frappe.get_app_path(
        "yob_crm_dashboard",
        "demo_data",
        "manufacturing",
        "users.json",
    )

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def _import_users(*, dry_run):
    from frappe.core.doctype.user.user import create_contact

    users = _load_users()
    # Frappe creates a linked Contact for a new User; it may reuse and
    # update an existing Contact found by email, so refuse that collision.
    for user in users:
        if not user["email"].endswith("@example.com"):
            frappe.throw(
                "The demo user fixture must use reserved example.com addresses."
            )
        for role in user["roles"]:
            if not frappe.db.exists("Role", role):
                frappe.throw(f"Role not found: {role}")

        if frappe.db.exists("User", user["email"]):
            existing = frappe.get_doc("User", user["email"])

            conflicts = []
            if (
                existing.first_name != user["first_name"]
                or existing.last_name != user["last_name"]
            ):
                conflicts.append("name differs from the fixture")
            if not existing.enabled:
                conflicts.append("account is disabled")
            if existing.user_type != "System User":
                conflicts.append("account is not a System User")
            missing_roles = set(user["roles"]) - {row.role for row in existing.roles}
            if missing_roles:
                conflicts.append(
                    "missing fixture roles: " + ", ".join(sorted(missing_roles))
                )
            if conflicts:
                frappe.throw(
                    f"Existing user conflict: {user['email']}. " + " | ".join(conflicts)
                )

        elif frappe.db.exists(
            "Contact Email", {"email_id": user["email"], "parenttype": "Contact"}
        ):
            frappe.throw("Existing Contact conflicts with a new demo user.")

    missing = [
        user["email"] for user in users if not frappe.db.exists("User", user["email"])
    ]
    refuse_mixed_seed("users", missing, len(users) - len(missing))
    created = skipped = planned = 0

    for user in users:
        email = user["email"]

        if frappe.db.exists("User", email):
            skipped += 1
            print(f"Skipped: {email}")
            continue

        planned += 1
        if dry_run:
            continue
        doc = frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": user["first_name"],
                "last_name": user["last_name"],
                "enabled": 1,
                "user_type": "System User",
                "send_welcome_email": 0,
                "thread_notify": 0,
                "send_me_a_copy": 0,
                "roles": [{"role": role} for role in user["roles"]],
            }
        ).insert()

        frappe.db.set_value(
            "Notification Settings",
            doc.name,
            "enable_email_notifications",
            0,
        )

        create_contact(doc, ignore_mandatory=True)
        created += 1
        print(f"Created: {email}")

    print("-" * 50)
    print(f"Created: {created}")
    print(f"Skipped: {skipped}")
    return SeedResult(planned, created, skipped)


def _import_organizations(*, dry_run, limit=None):
    path = frappe.get_app_path(
        "yob_crm_dashboard",
        "demo_data",
        "manufacturing",
        "organizations.json",
    )

    with open(path, encoding="utf-8") as file:
        data = json.load(file)

    organizations = data["organizations"]

    if limit is not None:
        if type(limit) is not int or limit < 1:
            frappe.throw("Limit must be greater than zero.")

        organizations = organizations[:limit]

    organization_skipped = 0
    contact_skipped = 0
    missing = []

    # Validate required masters
    for org in organizations:
        if not frappe.db.exists("CRM Industry", org["industry"]):
            frappe.throw(f"Industry not found: {org['industry']}")

        if not frappe.db.exists("CRM Territory", org["territory"]):
            frappe.throw(f"Territory not found: {org['territory']}")

    for org in organizations:
        name = org["organization_name"]

        fields = {
            "organization_name": name,
            "industry": org["industry"],
            "territory": org["territory"],
            "no_of_employees": org["no_of_employees"],
            "annual_revenue": org["annual_revenue"],
            "currency": org["currency"],
            "company_description": org["company_description"],
        }

        if frappe.db.exists("CRM Organization", name):
            existing = frappe.get_doc("CRM Organization", name)

            for fieldname, value in fields.items():
                if existing.get(fieldname) != value:
                    frappe.throw(f"Organization conflict: {name}")

            organization_skipped += 1

        else:
            missing.append({"doctype": "CRM Organization", **fields})

        # Create customer contacts
        for contact in org["contacts"]:
            email = contact["email"]

            existing = frappe.get_all(
                "Contact Email",
                filters={"email_id": email, "parenttype": "Contact"},
                pluck="parent",
            )

            if existing:
                if len(existing) != 1:
                    frappe.throw(f"Duplicate contact email: {email}")

                doc = frappe.get_doc("Contact", existing[0])

                linked = any(
                    link.link_doctype == "CRM Organization" and link.link_name == name
                    for link in doc.links
                )

                if (
                    not linked
                    or doc.first_name != contact["first_name"]
                    or doc.last_name != contact["last_name"]
                    or doc.email_id != email
                    or doc.company_name != name
                    or doc.user
                ):
                    frappe.throw(f"Contact conflict: {email}")

                contact_skipped += 1
                continue

            if frappe.db.exists("User", email):
                frappe.throw(f"User email conflict: {email}")

            missing.append(
                {
                    "doctype": "Contact",
                    "first_name": contact["first_name"],
                    "last_name": contact["last_name"],
                    "company_name": name,
                    "designation": contact["designation"],
                    "department": contact["department"],
                    "email_ids": [
                        {
                            "email_id": email,
                            "is_primary": 1,
                        }
                    ],
                    "links": [
                        {
                            "link_doctype": "CRM Organization",
                            "link_name": name,
                        }
                    ],
                }
            )

    if limit is None:
        refuse_mixed_seed(
            "organizations and contacts",
            [
                fields.get("organization_name") or fields["email_ids"][0]["email_id"]
                for fields in missing
            ],
            organization_skipped + contact_skipped,
        )
    if not dry_run:
        for fields in missing:
            frappe.get_doc(fields).insert()

    return SeedResult(
        len(missing),
        0 if dry_run else len(missing),
        organization_skipped + contact_skipped,
    )


def _import_leads(*, dry_run, limit=None):
    from datetime import timedelta
    from frappe.utils import now_datetime

    path = frappe.get_app_path(
        "yob_crm_dashboard",
        "demo_data",
        "manufacturing",
        "leads.json",
    )

    with open(path, encoding="utf-8") as file:
        leads = json.load(file)["leads"]

    fixture_emails = {lead["email"] for lead in leads}
    if limit is not None:
        if type(limit) is not int or limit < 1:
            frappe.throw("Invalid limit.")

        leads = leads[:limit]

    status_types = {
        "New": "Open",
        "Contacted": "Ongoing",
        "Nurture": "Ongoing",
        "Qualified": "Won",
        "Unqualified": "Lost",
        "Junk": "Lost",
    }

    # Validate native statuses
    for status, status_type in status_types.items():
        if frappe.db.get_value("CRM Lead Status", status, "type") != status_type:
            frappe.throw(f"Invalid lead status: {status}")

    if not frappe.get_meta("CRM Lead").has_field("custom_last_manual_contact_at"):
        frappe.throw("Last Manual Contact field is missing.")

    # Validate required master records
    for lead in leads:
        required = {
            "CRM Organization": lead["organization"],
            "CRM Industry": lead["industry"],
            "CRM Territory": lead["territory"],
            "CRM Lead Source": lead["source"],
            "User": lead["lead_owner"],
            "CRM Lost Reason": lead["lost_reason"],
        }

        for doctype, name in required.items():
            if name and not frappe.db.exists(doctype, name):
                frappe.throw(f"Missing {doctype}: {name}")

    now = now_datetime()
    prepared = []
    skipped = 0

    for lead in leads:
        matches = frappe.get_all(
            "CRM Lead",
            filters={"email": lead["email"]},
            pluck="name",
        )

        if matches:
            if len(matches) != 1:
                frappe.throw(f"Duplicate lead: {lead['email']}")

            existing = frappe.get_doc("CRM Lead", matches[0])

            if (
                existing.organization != lead["organization"]
                or existing.first_name != lead["first_name"]
                or existing.last_name != lead["last_name"]
            ):
                frappe.throw(f"Lead conflict: {lead['email']}")

            skipped += 1
            continue

        others = frappe.get_all(
            "CRM Lead",
            filters={
                "first_name": lead["first_name"],
                "last_name": lead["last_name"],
                "organization": lead["organization"],
            },
            fields=["name", "email"],
        )
        if conflict := next(
            (row.name for row in others if row.email not in fixture_emails), None
        ):
            frappe.throw(
                f"Possible renamed demo Lead: {conflict}. Review the email identity before applying."
            )
        require_no_assignment_email(lead["lead_owner"])
        prepared.append(lead)

    if limit is None:
        refuse_mixed_seed("leads", [lead["email"] for lead in prepared], skipped)
    if dry_run:
        return SeedResult(len(prepared), 0, skipped)

    for lead in prepared:
        creation = now - timedelta(days=lead["creation_days_ago"])

        stage_date = now - timedelta(days=lead["stage_days_ago"])

        last_contact = None

        if lead["last_contact_days_ago"] is not None:
            last_contact = now - timedelta(days=lead["last_contact_days_ago"])

        doc = frappe.get_doc(
            {
                "doctype": "CRM Lead",
                "first_name": lead["first_name"],
                "last_name": lead["last_name"],
                "email": lead["email"],
                "organization": lead["organization"],
                "industry": lead["industry"],
                "territory": lead["territory"],
                "source": lead["source"],
                "lead_owner": lead["lead_owner"],
                "status": lead["status"],
                "job_title": lead["job_title"],
                "no_of_employees": lead["no_of_employees"],
                "annual_revenue": lead["annual_revenue"],
                "lost_reason": lead["lost_reason"],
                "lost_notes": lead["lost_notes"],
                "custom_last_manual_contact_at": last_contact,
                "converted": 0,
            }
        )

        # Historical initial stage for demo records
        if lead["status"] != "New":
            doc.append(
                "status_change_log",
                {
                    "from": "New",
                    "from_type": "Open",
                    "to": lead["status"],
                    "to_type": status_types[lead["status"]],
                    "from_date": creation,
                    "to_date": stage_date,
                    "duration": (stage_date - creation).total_seconds(),
                    "log_owner": lead["lead_owner"],
                },
            )

        doc.insert()

        # Backdate only synthetic demo history
        frappe.db.set_value(
            "CRM Lead",
            doc.name,
            "creation",
            creation,
            update_modified=False,
        )

        current_stage = doc.status_change_log[-1]

        if current_stage.get("from") != lead["status"]:
            frappe.throw(f"Unexpected status log: {doc.name}")

        frappe.db.set_value(
            "CRM Status Change Log",
            current_stage.name,
            {
                "from_date": stage_date,
                "log_owner": lead["lead_owner"],
            },
            update_modified=False,
        )

    return SeedResult(len(prepared), len(prepared), skipped)


def import_products(
    item_group, profile="manufacturing", limit=None, *, dry_run=True, hsn_codes=None
):
    from .seed import run_dataset

    return run_dataset(
        _import_products,
        profile=profile,
        dry_run=dry_run,
        item_group=item_group,
        limit=limit,
        hsn_codes=hsn_codes,
    )


def import_masters(profile="manufacturing", *, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_masters, profile=profile, dry_run=dry_run)


def import_users(profile="manufacturing", *, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_users, profile=profile, dry_run=dry_run)


def import_organizations(profile="manufacturing", limit=None, *, dry_run=True):
    from .seed import run_dataset

    return run_dataset(
        _import_organizations, profile=profile, dry_run=dry_run, limit=limit
    )


def import_leads(profile="manufacturing", limit=None, *, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_leads, profile=profile, dry_run=dry_run, limit=limit)
