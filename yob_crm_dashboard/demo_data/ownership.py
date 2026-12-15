"""Transaction-local capture and durable ownership evidence for demo fixtures."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256

import frappe
from frappe.utils import get_datetime

DOCTYPE = "YOB Demo Ownership"
INTERNAL = object()
insertions = ContextVar("yob_demo_insertions", default=None)
updates = ContextVar("yob_demo_updates", default=None)
# Native User deletion also sweeps private events, permissions and other user
# data. Leave fixture accounts and their account infrastructure reusable.
RETAINED = {
    "User",
    "Notification Settings",
    "Role",
    "CRM Lead Source",
    "CRM Industry",
    "CRM Lost Reason",
    "CRM Territory",
    "Quotation Lost Reason",
}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def fingerprint(doc, *, omit_fields=()):
    # Persisted values and child rows only. Access logs and document views are
    # independently checked as references by cleanup.
    columns = doc.meta.get_valid_columns()
    values = {key: doc.get(key) for key in columns if key not in omit_fields}
    if doc.doctype == "CRM Sales Hierarchy":
        # Native nested-set positions change when unrelated nodes are added.
        values.pop("lft", None)
        values.pop("rgt", None)
    for field in doc.meta.get_table_fields():
        values[field.fieldname] = [
            fingerprint(row) for row in doc.get(field.fieldname) or ()
        ]
    return digest(values)


def legacy_task_fingerprint_matches(doc, expected):
    """Accept the exact old snapshot when CRM adds all_day at its default."""
    return (
        bool(expected)
        and doc.doctype == "CRM Task"
        and doc.meta.has_field("all_day")
        and doc.get("all_day") in (None, 0)
        and fingerprint(doc, omit_fields=("all_day",)) == expected
    )


INTERACTION_FIELDS = ("last_inbound_at", "last_outbound_at", "awaiting_reply_since")


def matches_fingerprint(doc, expected):
    if fingerprint(doc) == expected or legacy_task_fingerprint_matches(doc, expected):
        return True
    return (
        doc.doctype in ("CRM Lead", "CRM Deal")
        and not any(doc.get(field) for field in INTERACTION_FIELDS)
        and fingerprint(doc, omit_fields=INTERACTION_FIELDS) == expected
    )


def stored_fingerprint(doctype, name):
    return frappe.db.get_value(DOCTYPE, digest((doctype, str(name))), "fingerprint")


def upgrade_candidate(doc, *, track=False):
    """Permit fixture-verified backfill on records tracked before an upgrade."""
    identity = digest((doc.doctype, str(doc.name)))
    snapshot = frappe.db.get_value(
        DOCTYPE, identity, ["fingerprint", "modified"], as_dict=True
    )
    if not snapshot:
        return False
    if matches_fingerprint(doc, snapshot.fingerprint):
        if track and (changed := updates.get()) is not None:
            changed[doc.doctype, str(doc.name)] = identity
        return True

    # A schema change can alter the hash of an otherwise untouched row. A
    # narrow backfill may still fill new fields, but don't re-baseline cleanup.
    return get_datetime(doc.modified) <= get_datetime(snapshot.modified)


def on_insert(doc, method=None):
    captured = insertions.get()
    if captured is not None and doc.doctype != DOCTYPE and not doc.meta.istable:
        captured.add((doc.doctype, str(doc.name)))


def require_owned(doctype, name):
    key = doctype, str(name)
    changed = updates.get()
    if key in (insertions.get() or ()) or (changed is not None and key in changed):
        return
    identity = digest(key)
    evidence = stored_fingerprint(doctype, name)
    if not evidence or not matches_fingerprint(
        frappe.get_doc(doctype, name, for_update=True), evidence
    ):
        frappe.throw(
            f"{doctype} {name} has no unchanged demo ownership evidence. Review it before applying this fixture."
        )
    if changed is not None:
        changed[key] = identity


@contextmanager
def record():
    captured = set()
    changed = {}
    update_token = updates.set(changed)
    token = insertions.set(captured)
    try:
        yield
        for doctype, name in sorted(captured):
            if not frappe.db.exists(doctype, name):
                continue
            evidence = frappe.get_doc(
                {
                    "doctype": DOCTYPE,
                    "identity": digest([doctype, name]),
                    "document_type": doctype,
                    "document_name": name,
                    "fingerprint": fingerprint(frappe.get_doc(doctype, name)),
                }
            )
            evidence.flags.yob_demo_internal = INTERNAL
            evidence.insert(ignore_permissions=True)
        for (doctype, name), identity in changed.items():
            frappe.db.set_value(
                DOCTYPE,
                identity,
                "fingerprint",
                fingerprint(frappe.get_doc(doctype, name)),
            )
    finally:
        insertions.reset(token)
        updates.reset(update_token)
