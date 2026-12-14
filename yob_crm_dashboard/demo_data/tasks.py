"""Manufacturing demo tasks and their native assignments."""

import json
from collections import Counter
from datetime import datetime, time, timedelta

import frappe

from .safety import SeedResult, refuse_mixed_seed, require_no_assignment_email
from frappe.utils import get_datetime, now_datetime

OPEN_TASK_STATUSES = {"Backlog", "Todo", "In Progress"}
ACTIVITY_TYPES = {"Follow-up", "Call", "Meeting", "Demo", "Email", "Quotation", "Other"}


def _check(condition, message):
    if not condition:
        frappe.throw(message)


def _load():
    path = frappe.get_app_path(
        "yob_crm_dashboard", "demo_data", "manufacturing", "tasks.json"
    )
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    rows = data["tasks"]
    _check(
        data["profile"] == "manufacturing"
        and data["schema_version"] == 1
        and len(rows) == 360
        and len({row["id"] for row in rows}) == 360
        and len(
            {
                (row["reference_doctype"], row["lead_email"], row["title"])
                for row in rows
            }
        )
        == 360,
        "Invalid task dataset.",
    )
    return rows


def _reference(spec, *, for_update=False):
    email = spec["lead_email"]
    matches = frappe.db.get_values(
        "CRM Lead", {"email": email}, "name", pluck=True, for_update=for_update
    )
    _check(len(matches) == 1, f"Missing or duplicate Lead: {email}")
    lead = frappe.get_doc("CRM Lead", matches[0], for_update=for_update)
    _check(
        lead.organization == spec["organization"],
        f"Lead organization mismatch: {email}",
    )
    if spec["reference_doctype"] == "CRM Lead":
        reference, owner, status_dt = lead, lead.lead_owner, "CRM Lead Status"
    else:
        _check(
            spec["reference_doctype"] == "CRM Deal" and lead.converted,
            f"Expected converted Lead: {email}",
        )
        names = frappe.db.get_values(
            "CRM Deal", {"lead": lead.name}, "name", pluck=True, for_update=for_update
        )
        _check(len(names) == 1, f"Missing or duplicate Deal: {email}")
        reference = frappe.get_doc("CRM Deal", names[0], for_update=for_update)
        owner, status_dt = reference.deal_owner, "CRM Deal Status"
        _check(
            reference.organization == spec["organization"],
            f"Deal organization mismatch: {email}",
        )
    return reference, owner, status_dt


def _activity_values(spec, event_at):
    if spec["status"] == "Canceled":
        return {"custom_activity_outcome": "Cancelled"}
    if spec["status"] != "Done":
        return {}
    occasional = int(spec["id"].rsplit("-", 1)[1]) % 4 == 0
    if spec["activity_type"] in {"Call", "Email", "Follow-up"}:
        outcome = "No response" if occasional else "Connected"
    elif spec["activity_type"] in {"Meeting", "Demo"} and occasional:
        outcome = "Rescheduled"
    else:
        outcome = "Completed"
    return {"custom_activity_outcome": outcome, "custom_completed_on": event_at}


def _history_cap(spec, reference, status_type, now):
    cap = now
    if status_type in {"Won", "Lost"}:
        logs = [
            r
            for r in reference.status_change_log
            if r.get("from") == reference.status and not r.to_date
        ]
        _check(
            len(logs) == 1 and logs[0].from_date,
            f"Missing current status history: {reference.name}",
        )
        cap = min(cap, get_datetime(logs[0].from_date))
    last_contact = reference.get("custom_last_manual_contact_at")
    if spec["status"] == "Done" and last_contact and spec["activity_type"] != "Other":
        cap = min(cap, get_datetime(last_contact))
    return cap


def _dates(spec, reference, status_type, now):
    """Construct dates within the actual seeded reference's lifetime."""
    ref_created = get_datetime(reference.creation)
    _check(ref_created <= now, f"Future reference creation: {reference.name}")
    bucket = spec["date_bucket"]
    all_day = bool(spec["all_day"])
    is_open = spec["status"] in OPEN_TASK_STATUSES
    _check(
        bucket in {"history", "overdue", "future", "undated", "hold_review"},
        f"Invalid date bucket: {spec['id']}",
    )
    _check(is_open == (bucket != "history"), f"Status/date mismatch: {spec['id']}")
    _check(
        not is_open or status_type in {"Open", "Ongoing", "On Hold"},
        f"Open task on closed reference: {spec['id']}",
    )

    if bucket == "undated":
        return None, None, max(ref_created, now - timedelta(days=2)), None

    event_at = None
    if bucket == "history":
        # Completed contact activities cannot be later than recorded last contact.
        cap = _history_cap(spec, reference, status_type, now)
        event_at = max(ref_created, cap)
        due = event_at
    elif bucket == "hold_review":
        hold_until = reference.get("custom_hold_until")
        _check(
            status_type == "On Hold" and hold_until,
            f"Missing hold date: {reference.name}",
        )
        day = get_datetime(hold_until).date()
        _check(day > now.date(), f"Hold date is no longer future: {reference.name}")
        due = datetime.combine(day, time(spec["hour"], 0))
    else:
        day = now.date() + timedelta(days=spec["days_offset"])
        day = max(day, ref_created.date())
        due = datetime.combine(day, time(spec["hour"], 0))
        if not all_day:
            due = max(ref_created, due)

    if all_day:
        due = datetime.combine(due.date(), time.min)
    if bucket == "overdue":
        _check(
            due.date() < now.date() if all_day else due < now,
            f"Reference too recent for overdue task: {reference.name}",
        )
    elif bucket in {"future", "hold_review"}:
        _check(due.date() > now.date(), f"Expected future due date: {spec['id']}")
    else:
        _check(
            due.date() <= now.date() if all_day else due <= now,
            f"Future historical task: {spec['id']}",
        )

    created = max(ref_created, min(now, due - timedelta(days=1)))
    return due, created.date(), created, event_at


def _task_key(spec, reference):
    return {
        "reference_doctype": reference.doctype,
        "reference_docname": reference.name,
        "title": spec["title"],
    }


def _prepare(spec, now):
    reference, owner, status_dt = _reference(spec)
    _check(spec["activity_type"] in ACTIVITY_TYPES, f"Invalid activity: {spec['id']}")
    _check(
        spec["status"] in OPEN_TASK_STATUSES | {"Done", "Canceled"},
        f"Invalid task status: {spec['id']}",
    )
    key = _task_key(spec, reference)
    names = frappe.get_all("CRM Task", filters=key, pluck="name")
    if names:
        _check(len(names) == 1, f"Duplicate task: {spec['id']}")
        doc = frappe.get_doc("CRM Task", names[0])
        # Preserve existing dates and user data; never overwrite a matching task.
        _check(
            doc.assigned_to == spec["assigned_to"]
            and doc.custom_activity_type == spec["activity_type"]
            and doc.description == spec["description"],
            f"Existing task conflict: {spec['id']}",
        )
        _check(
            frappe.db.exists(
                "ToDo",
                {
                    "reference_type": "CRM Task",
                    "reference_name": str(doc.name),
                    "allocated_to": doc.assigned_to,
                },
            ),
            f"Missing native task assignment: {doc.name}",
        )
        return reference, names[0], None
    _check(
        reference.doctype != "CRM Lead" or not reference.converted,
        f"Expected unconverted Lead: {reference.name}",
    )
    _check(
        reference.status == spec["reference_status"] and owner == spec["assigned_to"],
        f"Reference status or owner changed: {reference.name}",
    )
    _check(
        frappe.db.get_value("User", owner, "enabled"),
        f"Inactive owner: {reference.name}",
    )
    require_no_assignment_email(owner)
    status_type = frappe.db.get_value(status_dt, reference.status, "type")
    _check(
        status_type in {"Open", "Ongoing", "On Hold", "Won", "Lost"},
        f"Invalid reference status: {reference.name}",
    )
    return reference, None, _dates(spec, reference, status_type, now)


def _sync_assignment(doc):
    # CRM Task.after_insert creates an Open ToDo even for Done/Canceled tasks.
    # Close only the assignment just created for this task, keeping assigned_to.
    names = frappe.get_all(
        "ToDo",
        filters={
            "reference_type": "CRM Task",
            "reference_name": str(doc.name),
            "allocated_to": doc.assigned_to,
            "status": "Open",
        },
        pluck="name",
    )
    _check(len(names) == 1, f"Expected one native task assignment: {doc.name}")
    todo = frappe.get_doc("ToDo", names[0])
    if doc.due_date:
        todo.date = get_datetime(doc.due_date).date()
    if doc.status == "Done":
        todo.status = "Closed"
    elif doc.status == "Canceled":
        todo.status = "Cancelled"
    todo.save()


def _has_native_all_day(meta):
    return meta.has_field("all_day") and frappe.db.has_column("CRM Task", "all_day")


def _import_tasks(*, dry_run, limit=None):
    """Preview by default. Apply explicitly on the isolated demo site only."""
    meta = frappe.get_meta("CRM Task")
    _check(
        all(
            meta.has_field(field)
            for field in (
                "custom_activity_type",
                "custom_completed_on",
                "custom_activity_outcome",
            )
        ),
        "Sync CRM Task activity fields before importing.",
    )
    has_all_day = _has_native_all_day(meta)
    rows = _load()
    if limit is not None:
        _check(type(limit) is int and 1 <= limit <= len(rows), "Invalid limit.")
        rows = rows[:limit]
    now = now_datetime()
    # Complete read-only preflight before any inserts.
    prepared = [(spec, *_prepare(spec, now)) for spec in rows]
    if limit is None:
        missing = [spec["id"] for spec, _, existing, _ in prepared if not existing]
        refuse_mixed_seed("tasks", missing, len(prepared) - len(missing))
    created = planned = skipped = 0
    buckets = Counter()
    for spec, reference, existing, dates in prepared:
        if existing:
            skipped += 1
            print(f"Skipped: {existing} | {spec['title']}")
            continue
        due, start, creation, event_at = dates
        buckets[spec["date_bucket"]] += 1
        planned += 1
        print(
            f"{'Preview' if dry_run else 'Creating'}: {reference.name} | "
            f"{spec['status']} | {spec['title']} | {due or 'No due date'}"
        )
        if dry_run:
            continue
        doc = frappe.get_doc(
            {
                "doctype": "CRM Task",
                "title": spec["title"],
                "description": spec["description"],
                "reference_doctype": reference.doctype,
                "reference_docname": reference.name,
                "assigned_to": spec["assigned_to"],
                "status": spec["status"],
                "priority": spec["priority"],
                "custom_activity_type": spec["activity_type"],
                "start_date": start,
                "due_date": due,
            }
        )
        if has_all_day:
            doc.all_day = spec["all_day"]
        doc.update(_activity_values(spec, event_at))
        doc.insert()
        doc.reload()
        _check(
            doc.assigned_to == spec["assigned_to"]
            and doc.status == spec["status"]
            and doc.reference_doctype == reference.doctype
            and doc.reference_docname == reference.name,
            f"Native Task mismatch: {doc.name}",
        )
        _sync_assignment(doc)
        # Only newly created demo Task records are backdated; no Lead/Deal changes.
        frappe.db.set_value(
            "CRM Task", doc.name, "creation", creation, update_modified=False
        )
        _check(
            frappe.db.get_value("CRM Task", doc.name, "assigned_to")
            == spec["assigned_to"],
            f"Task assignee changed: {doc.name}",
        )
        created += 1
    print("-" * 50)
    print(f"Planned: {planned}")
    print(f"Created: {created}")
    print(f"Skipped: {skipped}")
    print(f"Dry Run: {dry_run}")
    print(f"New task date buckets: {dict(buckets)}")

    return SeedResult(planned, created, skipped)


def import_tasks(limit=None, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_tasks, dry_run=dry_run, limit=limit)
