"""Explicit, fixture-scoped CRM Task maintenance for the manufacturing demo site."""

from collections import Counter
from datetime import datetime, time, timedelta

import frappe
from frappe.utils import now_datetime

from . import ownership
from .safety import SeedResult
from .tasks import (
    OPEN_TASK_STATUSES,
    _activity_values,
    _check,
    _history_cap,
    _has_native_all_day,
    _load,
    _reference,
    _task_key,
)


def _planned_values(spec, doc, reference, status_type, now):
    _check(
        all(
            doc.get(field) == spec[field]
            for field in ("assigned_to", "status", "priority", "description")
        )
        and doc.custom_activity_type == spec["activity_type"],
        "Task differs from fixture.",
    )
    event_at = None
    if doc.status not in OPEN_TASK_STATUSES:
        due = doc.due_date
        _check(
            due
            and doc.creation == max(reference.creation, due - timedelta(days=1))
            and doc.start_date == doc.creation.date(),
            "Historical task dates differ from seed.",
        )
        cap = _history_cap(spec, reference, status_type, now)
        # Use the stored deadline. Legacy all-day fixtures use a midnight
        # deadline even when CRM stores no matching display flag.
        if spec["all_day"] and due.time() == time.min:
            # Midnight stores the calendar day only. Recover a bounded synthetic
            # time on that day, preserving any previously seeded valid event.
            event_at = doc.custom_completed_on or min(
                cap, max(doc.creation, datetime.combine(due.date(), time(spec["hour"])))
            )
            _check(
                event_at.date() == due.date(), "Completion outside historical due day."
            )
        else:
            event_at = due
        _check(doc.creation <= event_at <= cap, "Event outside reference history.")
    expected = _activity_values(spec, event_at)
    for field in ("custom_activity_outcome", "custom_completed_on"):
        _check(
            not doc.get(field) or doc.get(field) == expected.get(field),
            "Existing activity value conflicts with seed.",
        )
    return {field: value for field, value in expected.items() if not doc.get(field)}


def backfill(dry_run=True):
    """Preview by default. Apply only a fully verified batch in one transaction."""
    from .seed import run_dataset

    return run_dataset(_import_fields, dry_run=dry_run)


def _import_fields(*, dry_run):
    result = _run(dry_run)
    _check_fixture_result(result["missing"], result["conflicts"])
    return SeedResult(result["would_update"], result["updated"], result["skipped"])


def _check_fixture_result(missing, conflicts):
    if not missing and not conflicts:
        return
    examples = [f"{key}: {reason}" for key, reason in list(conflicts.items())[:8]]
    if missing:
        examples.append("Missing task IDs: " + ", ".join(missing[:8]))
    frappe.throw(
        f"Task activity preflight found {len(missing)} missing tasks and "
        f"{len(conflicts)} fixture conflicts. " + " | ".join(examples)
    )


def _run(dry_run):
    meta = frappe.get_meta("CRM Task")
    for field in (
        "custom_activity_type",
        "custom_completed_on",
        "custom_activity_outcome",
    ):
        _check(
            meta.has_field(field) and frappe.db.has_column("CRM Task", field),
            "Sync CRM Task activity fields first.",
        )
    has_all_day = _has_native_all_day(meta)
    now = now_datetime()
    updates = []
    missing = []
    conflicts = {}
    outcomes = Counter()
    matched = skipped = completed = 0
    for spec in _load():
        try:
            ref, owner, status_dt = _reference(spec, for_update=not dry_run)
        except frappe.ValidationError:
            conflicts[spec["id"]] = "Missing, ambiguous or changed reference."
            continue
        names = frappe.db.get_values(
            "CRM Task", _task_key(spec, ref), "name", pluck=True, for_update=not dry_run
        )
        if not names:
            missing.append(spec["id"])
            continue
        try:
            _check(len(names) == 1, "Ambiguous task identity.")
            matched += 1
            doc = frappe.get_doc("CRM Task", names[0], for_update=not dry_run)
            _check(
                ref.status == spec["reference_status"] and owner == spec["assigned_to"],
                "Reference status or owner changed.",
            )
            status_type = frappe.db.get_value(status_dt, ref.status, "type")
            assignments = frappe.db.get_values(
                "ToDo",
                {"reference_type": "CRM Task", "reference_name": str(doc.name)},
                ["allocated_to", "status"],
                as_dict=True,
                for_update=not dry_run,
            )
            expected_status = {"Done": "Closed", "Canceled": "Cancelled"}.get(
                spec["status"], "Open"
            )
            _check(
                len(assignments) == 1
                and assignments[0].allocated_to == spec["assigned_to"]
                and assignments[0].status == expected_status,
                "Assignment changed.",
            )
            changes = _planned_values(spec, doc, ref, status_type, now)
            if (
                has_all_day
                and spec["all_day"]
                and not doc.all_day
                and doc.due_date
                and doc.due_date.time() == time.min
                and ownership.upgrade_candidate(doc, track=not dry_run)
            ):
                changes["all_day"] = 1
        except frappe.ValidationError as exc:
            conflicts[spec["id"]] = (
                str(exc) if ref.name not in str(exc) else "Invalid reference history."
            )
            continue
        outcomes[
            changes.get("custom_activity_outcome")
            or doc.custom_activity_outcome
            or "(blank)"
        ] += 1
        completed += bool(changes.get("custom_completed_on") or doc.custom_completed_on)
        if changes:
            if not dry_run:
                doc.check_permission("write")
            updates.append((doc.name, changes))
        else:
            skipped += 1

    if not dry_run:
        _check_fixture_result(missing, conflicts)
        for name, changes in updates:
            if changes.keys() - {"all_day"}:
                ownership.require_owned("CRM Task", name)
            # Document.save() / db_set() run controller or on_change hooks.
            frappe.db.set_value("CRM Task", name, changes, update_modified=False)
    all_day_count = sum("all_day" in fields for _, fields in updates)
    if all_day_count:
        print(
            f"All-day flags {'planned' if dry_run else 'backfilled'}: {all_day_count}"
        )
    return dict(
        matched=matched,
        would_update=len(updates),
        updated=0 if dry_run else len(updates),
        skipped=skipped,
        missing=missing,
        conflicts=conflicts,
        projected_outcomes=dict(outcomes),
        projected_completed=completed,
    )
