"""Preview and remove only records with evidence from a tracked demo import."""

import gzip
from collections import Counter, defaultdict

import frappe
from frappe.model.dynamic_links import get_dynamic_links
from frappe.model.rename_doc import get_link_fields

from . import ownership, seed

# The ERPNext integration and Frappe timeline also store references in Data
# fields. Native Link validation alone does not cover those.
DATA_LINKS = {
    "Item": (("CRM Product", "erpnext_item_code", {}, True),),
    "CRM Product": (("Item", "crm_product_code", {}, False),),
    "CRM Deal": (
        ("Customer", "crm_deal", {}, False),
        ("Quotation", "crm_deal", {}, True),
    ),
    "Quotation": (("Sales Order Item", "prevdoc_docname", {}, True),),
    "Customer": (("CRM Deal", "erpnext_customer", {}, False),),
}


def _references(doctype, names, dynamic):
    fields = [(f.parent, f.fieldname, {}, True) for f in get_link_fields(doctype)]
    fields.extend((f.parent, f.fieldname, {f.options: doctype}, True) for f in dynamic)
    fields.extend(DATA_LINKS.get(doctype, ()))
    fields.extend(
        (table, field, {type_field: doctype}, ordered)
        for table, field, type_field, ordered in (
            ("File", "attached_to_name", "attached_to_doctype", False),
            ("Notification Log", "document_name", "document_type", True),
            ("Communication", "reference_name", "reference_doctype", True),
            ("Document Follow", "ref_docname", "ref_doctype", True),
            ("CRM Notification", "reference_name", "reference_doctype", True),
        )
    )
    for table, field, filters, ordered in fields:
        meta = frappe.get_meta(table)
        if meta.is_virtual:
            continue
        if meta.issingle:
            value = frappe.db.get_single_value(table, field)
            if value in names and all(
                frappe.db.get_single_value(table, key) == val
                for key, val in filters.items()
            ):
                yield value, (table, table), ordered
            continue
        columns = {field, *filters}
        if not columns <= set(meta.get_valid_columns()):
            continue
        selected = [field, "name"] + (["parent", "parenttype"] if meta.istable else [])
        for row in frappe.get_all(
            table, fields=selected, filters={**filters, field: ["in", names]}
        ):
            reference = (
                (row.parenttype, row.parent) if meta.istable else (table, row.name)
            )
            yield row[field], reference, ordered


def _order(targets, incoming):
    pending = set(targets)
    ordered = []
    while pending:
        ready = sorted(key for key in pending if not (incoming[key] & pending))
        if not ready:
            return ordered, sorted(pending)
        ordered.extend(ready)
        pending.difference_update(ready)
    return ordered, []


def _plan(*, lock_rows=False):
    evidence = frappe.get_all(
        ownership.DOCTYPE,
        fields=["name", "document_type", "document_name", "fingerprint"],
        order_by="name",
    )
    targets = {}
    retained = Counter()
    conflicts = set()
    for row in evidence:
        dt, name = row.document_type, row.document_name
        if (
            dt in ownership.RETAINED
            or (dt == "Contact" and frappe.db.get_value(dt, name, "user"))
            or (
                dt == "DocShare"
                and frappe.db.get_value(dt, name, "share_doctype") == "User"
            )
        ):
            retained[dt] += 1
            continue
        targets[dt, name] = row
        if not frappe.db.exists(dt, name):
            conflicts.add(f"Missing tracked record: {dt} {name}")
            continue
        doc = frappe.get_doc(dt, name, for_update=lock_rows)
        if not ownership.matches_fingerprint(doc, row.fingerprint):
            conflicts.add(f"Edited tracked record: {dt} {name}")

    incoming = defaultdict(set)
    by_type = defaultdict(set)
    for dt, name in targets:
        by_type[dt].add(name)
    dynamic = get_dynamic_links() if targets else ()
    for dt, names in by_type.items():
        for name, ref, ordered in _references(dt, names, dynamic):
            # Ownership stores document names as Data, while native autoname
            # columns (such as CRM Task.name) can be returned as integers.
            key = dt, str(name)
            ref = ref[0], str(ref[1])
            if ref == key:
                continue
            if ref not in targets:
                conflicts.add(f"{dt} {name} is referenced by {ref[0]} {ref[1]}")
            elif ordered:
                incoming[key].add(ref)

    ordered, remaining = _order(targets, incoming)
    if remaining:
        conflicts.add(
            "Unresolved dependency order: "
            + ", ".join(f"{dt} {name}" for dt, name in remaining[:10])
        )
    result = {
        "records": [dict(doctype=dt, name=name) for dt, name in sorted(targets)],
        "counts": dict(Counter(dt for dt, _ in targets)),
        "retained": dict(retained),
        "conflicts": sorted(conflicts),
    }
    if targets and not conflicts:
        result["confirmation"] = ownership.digest(
            [
                frappe.local.site,
                frappe.session.user,
                result,
                sorted((row.name, row.fingerprint) for row in targets.values()),
            ]
        )
    return result, ordered, targets


def preview():
    """Summarize the tracked cleanup plan and show its confirmation value."""
    frappe.only_for("System Manager")
    with frappe.db.read_only():
        plan, _, _ = _plan()
    conflicts = plan["conflicts"]
    result = {
        "record_count": len(plan["records"]),
        "counts": plan["counts"],
        "retained": plan["retained"],
        "conflict_count": len(conflicts),
    }
    if conflicts:
        result["conflicts"] = conflicts[:10]
        if len(conflicts) > 10:
            result["more_conflicts"] = len(conflicts) - 10
    if "confirmation" in plan:
        result["confirmation"] = plan["confirmation"]
    if not plan["records"]:
        result["message"] = (
            "No tracked demo business records. Earlier untracked imports require reviewed cleanup."
        )
    return result


def diagnose_task(name):
    """Explain a flagged CRM Task without writing or returning its contents."""
    frappe.only_for("System Manager")
    name = str(name)
    with frappe.db.read_only():
        evidence = frappe.db.get_value(
            ownership.DOCTYPE,
            {"document_type": "CRM Task", "document_name": name},
            ["creation", "modified", "fingerprint"],
            as_dict=True,
        )
        if not evidence:
            frappe.throw(f"No demo ownership evidence exists for CRM Task {name}.")
        doc = frappe.get_doc("CRM Task", name)
        has_all_day = doc.meta.has_field("all_day") and frappe.db.has_column(
            "CRM Task", "all_day"
        )
        return {
            "task": name,
            "snapshot_at": evidence.modified,
            "task_modified_at": doc.modified,
            "fingerprint_matches": ownership.fingerprint(doc) == evidence.fingerprint,
            "has_native_all_day": has_all_day,
            "matches_without_all_day": (
                ownership.fingerprint(doc, omit_fields=("all_day",))
                == evidence.fingerprint
                if has_all_day
                else None
            ),
            "versions_since_snapshot": frappe.db.count(
                "Version",
                {
                    "ref_doctype": "CRM Task",
                    "docname": name,
                    "creation": [">=", evidence.modified],
                },
            ),
        }


def _backup():
    from frappe.utils.backups import BackupGenerator

    backup = BackupGenerator(
        frappe.conf.db_name,
        frappe.conf.db_user,
        frappe.conf.db_password,
        db_socket=frappe.conf.db_socket,
        db_host=frappe.conf.db_host,
        db_port=frappe.conf.db_port,
        db_type=frappe.conf.db_type,
        ignore_conf=True,
    )
    backup.get_backup(ignore_files=True, force=True)
    with gzip.open(backup.backup_path_db, "rb") as dump:
        if not dump.read(1):
            frappe.throw("The pre-cleanup database backup is empty.")
        while dump.read(1024 * 1024):
            pass
    return backup.backup_path_db


def apply(confirmation=None):
    """Revalidate the exact preview, back up the database and delete atomically."""
    print("Manufacturing demo cleanup: validating tracked records...", flush=True)

    def remove():
        plan, ordered, targets = _plan(lock_rows=True)
        if not targets:
            return {"deleted": 0}
        if (
            plan["conflicts"]
            or not confirmation
            or confirmation != plan.get("confirmation")
        ):
            frappe.throw(
                "Cleanup is blocked or the confirmation is stale. Run cleanup.preview again."
            )
        from .safety import check_write_environment

        check_write_environment(
            sorted({*seed.BUSINESS_WRITES, *(dt for dt, _ in ordered)})
        )
        print("Manufacturing demo cleanup: creating database backup...", flush=True)
        backup_path = _backup()
        print(f"Manufacturing demo cleanup: deleting {len(ordered)} records...", flush=True)
        for index, (dt, name) in enumerate(ordered, start=1):
            if frappe.db.exists(dt, name):
                doc = frappe.get_doc(dt, name)
                if doc.docstatus == 1:
                    doc.cancel()
                doc.delete()
            frappe.delete_doc(
                ownership.DOCTYPE,
                targets[dt, name].name,
                flags={"yob_demo_internal": ownership.INTERNAL},
                ignore_permissions=True,
                delete_permanently=True,
            )
            if index % 500 == 0:
                print(f"Manufacturing demo cleanup: processed {index}/{len(ordered)}...", flush=True)
        return {"deleted": len(ordered), "database_backup": backup_path}

    result = seed.write_transaction(remove)
    print(f"Manufacturing demo cleanup complete: {result['deleted']} records deleted.", flush=True)
    return result
