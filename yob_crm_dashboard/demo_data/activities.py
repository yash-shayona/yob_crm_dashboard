"""Explicit import of fictional manual Call Logs and FCRM Notes (demo site only)."""

import json
import re
from collections import Counter
from datetime import timedelta
from html import unescape

import frappe

from . import ownership
from .safety import SeedResult, refuse_mixed_seed
from frappe.utils import get_datetime, now_datetime

CALL_DOCTYPE = "CRM Call Log"
NOTE_DOCTYPE = "FCRM Note"


def _check(condition, message):
    if not condition:
        frappe.throw(message)


def _load():
    path = frappe.get_app_path(
        "yob_crm_dashboard", "demo_data", "manufacturing", "activities.json"
    )
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    _check(
        data["profile"] == "manufacturing" and data["schema_version"] == 1,
        "Invalid activity dataset.",
    )
    calls, notes = data["calls"], data["notes"]
    _check(
        len(calls) == len({row["id"] for row in calls}) == 240
        and len(notes) == len({row["id"] for row in notes}) == 180,
        "Expected 240 unique calls and 180 unique notes.",
    )
    _check(
        len({(r["reference_doctype"], r["lead_email"], r["title"]) for r in notes})
        == len(notes),
        "Duplicate note reference/title in dataset.",
    )
    return calls, notes


def _reference(spec, cache):
    key = (spec["reference_doctype"], spec["lead_email"])
    if key not in cache:
        matches = frappe.get_all("CRM Lead", filters={"email": key[1]}, pluck="name")
        _check(len(matches) == 1, f"Missing or duplicate Lead: {key[1]}")
        lead = frappe.get_doc("CRM Lead", matches[0])
        if key[0] == "CRM Lead":
            reference = lead
            owner = lead.lead_owner
            status_dt = "CRM Lead Status"
        else:
            _check(key[0] == "CRM Deal" and lead.converted, f"Invalid reference: {key}")
            names = frappe.get_all(
                "CRM Deal", filters={"lead": lead.name}, pluck="name"
            )
            _check(len(names) == 1, f"Missing or duplicate Deal: {lead.name}")
            reference = frappe.get_doc("CRM Deal", names[0])
            owner = reference.deal_owner
            status_dt = "CRM Deal Status"
        _check(
            reference.organization == lead.organization,
            f"Organization mismatch: {lead.name}",
        )
        cache[key] = (reference, owner, status_dt)
    reference, owner, status_dt = cache[key]
    _check(
        reference.organization == spec["organization"],
        f"Reference mismatch: {spec['id']}",
    )
    return reference, owner, status_dt


def _creation_context(spec, reference, owner, status_dt):
    _check(
        (reference.doctype != "CRM Lead" or not reference.converted)
        and reference.status == spec["reference_status"]
        and owner == spec["user"]
        and frappe.db.get_value("User", owner, "enabled"),
        f"Reference mismatch: {spec['id']}",
    )
    status_type = frappe.db.get_value(status_dt, reference.status, "type")
    _check(
        status_type in {"Open", "Ongoing", "On Hold", "Won", "Lost"},
        f"Invalid status type: {reference.name}",
    )
    current = [
        row
        for row in reference.status_change_log
        if row.get("from") == reference.status and not row.to_date
    ]
    _check(
        len(current) == 1 and current[0].from_date,
        f"Missing current status log: {reference.name}",
    )
    return status_type, get_datetime(current[0].from_date)


def _text(value):
    # Compare the same plain note content even if Frappe normalizes HTML.
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def _call_fields(spec, reference):
    _check(spec["type"] in {"Incoming", "Outgoing"}, f"Invalid type: {spec['id']}")
    _check(
        spec["status"] in {"Completed", "Busy", "No Answer"},
        f"Invalid call status: {spec['id']}",
    )
    seconds = spec["duration_seconds"]
    _check(
        type(seconds) is int
        and (seconds > 0 if spec["status"] == "Completed" else seconds == 0),
        f"Invalid call duration: {spec['id']}",
    )
    for number in (spec["from_number"], spec["to_number"]):
        _check(
            re.fullmatch(r"\+1\d{3}55501\d{2}", number),
            f"Expected reserved fictional telephone number: {spec['id']}",
        )
    return {
        "id": spec["id"],
        "reference_doctype": reference.doctype,
        "reference_docname": reference.name,
        "type": spec["type"],
        "status": spec["status"],
        "from": spec["from_number"],
        "to": spec["to_number"],
        "duration": seconds,
        "telephony_medium": "Manual",
        "caller": spec["user"] if spec["type"] == "Outgoing" else None,
        "receiver": spec["user"] if spec["type"] == "Incoming" else None,
    }


def _check_call(doc, fields):
    for field, value in fields.items():
        actual = doc.get(field)
        if field == "duration":
            equal = float(actual or 0) == value
        else:
            equal = (actual or None) == (value or None)
        _check(equal, f"Call conflict: {doc.name} ({field})")
    _check(
        doc.start_time and doc.end_time and not doc.recording_url,
        f"Invalid call: {doc.name}",
    )
    _check(
        abs(
            (get_datetime(doc.end_time) - get_datetime(doc.start_time)).total_seconds()
            - fields["duration"]
        )
        < 1,
        f"Call timestamp mismatch: {doc.name}",
    )


def _prepare_call(spec, reference, owner, status_dt, now):
    fields = _call_fields(spec, reference)
    matches = frappe.get_all(CALL_DOCTYPE, filters={"id": spec["id"]}, pluck="name")
    if matches:
        _check(len(matches) == 1, f"Duplicate Call Log ID: {spec['id']}")
        doc = frappe.get_doc(CALL_DOCTYPE, matches[0])
        _check_call(doc, fields)
        _check(doc.owner == spec["user"], f"Call owner conflict: {doc.name}")
        return matches[0], None
    _check(
        not frappe.db.exists(CALL_DOCTYPE, spec["id"]),
        f"Call name conflict: {spec['id']}",
    )
    status_type, stage_at = _creation_context(spec, reference, owner, status_dt)

    # Do not generate calls for uncontacted Leads, or extend the seeded contact
    # timeline. Native Completed/Outgoing call hooks update last_outbound_at.
    last_contact = reference.get("custom_last_manual_contact_at")
    _check(last_contact, f"No historical contact for call: {reference.name}")
    start = get_datetime(reference.creation)
    cap = min(now, get_datetime(last_contact))
    if status_type in {"Won", "Lost"}:
        cap = min(cap, stage_at)
    duration = timedelta(seconds=fields["duration"])
    _check(cap >= start + duration, f"Not enough call history: {spec['id']}")
    fraction = spec["fraction"]
    _check(0 < fraction < 1, f"Invalid call date fraction: {spec['id']}")
    start_at = start + (cap - start - duration) * fraction
    end_at = start_at + duration
    fields.update(start_time=start_at, end_time=end_at)
    return None, (fields, start_at)


def _prepare_note(spec, reference, owner, status_dt, now):
    key = {
        "reference_doctype": reference.doctype,
        "reference_docname": reference.name,
        "title": spec["title"],
    }
    _check(spec["title"] and spec["content"], f"Empty note: {spec['id']}")
    matches = frappe.get_all(NOTE_DOCTYPE, filters=key, pluck="name")
    if matches:
        _check(len(matches) == 1, f"Duplicate note: {spec['id']}")
        doc = frappe.get_doc(NOTE_DOCTYPE, matches[0])
        _check(
            _text(doc.content) == _text(spec["content"]) and doc.owner == spec["user"],
            f"Existing note conflict: {spec['id']}",
        )
        return matches[0], None
    status_type, stage_at = _creation_context(spec, reference, owner, status_dt)
    # Notes describe the current stage. A closed record's note is dated at
    # closure; other internal notes are dated between stage entry and now.
    start = max(get_datetime(reference.creation), stage_at)
    cap = stage_at if status_type in {"Won", "Lost"} else now
    _check(start <= cap <= now, f"Invalid note history: {spec['id']}")
    fraction = spec["fraction"]
    _check(0 <= fraction <= 1, f"Invalid note date fraction: {spec['id']}")
    created_at = start + (cap - start) * fraction
    return None, ({**key, "content": spec["content"], "pinned": 0}, created_at)


def _insert(doctype, fields, owner, created_at):
    # Native insert, not db_insert: preserve document validation and hooks.
    doc = frappe.get_doc(
        {
            "doctype": doctype,
            **fields,
            "owner": owner,
            "modified_by": owner,
            "creation": created_at,
            "modified": created_at,
        }
    )
    doc.flags.keep_user_and_timestamp = True
    doc.insert()
    doc.reload()
    _check(doc.owner == owner, f"Unexpected author: {doctype} {doc.name}")
    _check(
        abs((get_datetime(doc.creation) - created_at).total_seconds()) < 1,
        f"Unexpected creation date: {doctype} {doc.name}",
    )
    return doc


def _backfill_outbound(candidates, *, dry_run):
    from crm.api.interactions import get_awaiting_reply_since

    updated = 0
    for (doctype, name), at in sorted(candidates.items()):
        reference = frappe.get_doc(doctype, name, for_update=not dry_run)
        if reference.last_outbound_at or not ownership.upgrade_candidate(
            reference, track=not dry_run
        ):
            continue
        if not dry_run:
            reference.check_permission("write")
            frappe.db.set_value(
                doctype,
                name,
                {
                    "last_outbound_at": at,
                    "awaiting_reply_since": get_awaiting_reply_since(
                        reference.last_inbound_at, at
                    ),
                },
                update_modified=False,
            )
        updated += 1
    print(f"Outbound timestamps {'planned' if dry_run else 'backfilled'}: {updated}")


def _import_activities(*, dry_run, limit=None):
    """Preview by default; limit applies separately to calls and notes."""
    calls, notes = _load()
    if limit is not None:
        _check(type(limit) is int and 1 <= limit <= 240, "Invalid limit.")
        calls, notes = calls[:limit], notes[:limit]
    for dt in ("CRM Lead", "CRM Deal"):
        _check(
            frappe.get_meta(dt).has_field("custom_last_manual_contact_at"),
            f"Missing contact field: {dt}",
        )
    outbound_columns = {
        dt
        for dt in ("CRM Lead", "CRM Deal")
        if all(
            frappe.db.has_column(dt, field) for field in ownership.INTERACTION_FIELDS
        )
    }
    now = now_datetime()
    cache = {}
    prepared = []
    for doctype, rows, prepare in (
        (CALL_DOCTYPE, calls, _prepare_call),
        (NOTE_DOCTYPE, notes, _prepare_note),
    ):
        for spec in rows:
            reference, owner, status_dt = _reference(spec, cache)
            existing, payload = prepare(spec, reference, owner, status_dt, now)
            prepared.append((doctype, spec, reference, existing, payload))
    if limit is None:
        missing = [spec["id"] for _, spec, _, existing, _ in prepared if not existing]
        refuse_mixed_seed("activities", missing, len(prepared) - len(missing))

    counts = Counter()
    outbound = {}
    for doctype, spec, reference, existing, payload in prepared:
        verify_outbound = (
            doctype == CALL_DOCTYPE
            and reference.doctype in outbound_columns
            and spec["type"] == "Outgoing"
            and spec["status"] == "Completed"
        )
        if existing:
            if verify_outbound and not reference.get("last_outbound_at"):
                call = frappe.get_doc(CALL_DOCTYPE, existing)
                if ownership.upgrade_candidate(call):
                    key = reference.doctype, str(reference.name)
                    at = get_datetime(call.end_time)
                    outbound[key] = max(at, outbound.get(key, at))
            counts[(doctype, "Skipped")] += 1
            print(f"Skipped: {doctype} {existing}")
            continue
        counts[(doctype, "Planned")] += 1
        fields, created_at = payload
        print(
            f"{'Preview' if dry_run else 'Creating'}: {doctype} | {reference.name} | {spec['id']} | {created_at}"
        )
        if dry_run:
            continue
        if verify_outbound:
            ownership.require_owned(reference.doctype, reference.name)
        doc = _insert(doctype, fields, spec["user"], created_at)
        if doctype == CALL_DOCTYPE:
            _check_call(doc, _call_fields(spec, reference))
            if verify_outbound:
                latest = frappe.db.get_value(
                    reference.doctype, reference.name, "last_outbound_at"
                )
                _check(
                    latest and get_datetime(latest) >= get_datetime(doc.end_time),
                    f"Native outbound interaction not recorded: {doc.name}",
                )
        else:
            _check(
                doc.reference_doctype == reference.doctype
                and doc.reference_docname == reference.name
                and doc.title == spec["title"]
                and _text(doc.content) == _text(spec["content"]),
                f"Note verification failed: {doc.name}",
            )
        counts[(doctype, "Created")] += 1
    if outbound:
        _backfill_outbound(outbound, dry_run=dry_run)
    print("-" * 50)
    for doctype in (CALL_DOCTYPE, NOTE_DOCTYPE):
        print(doctype)
        for label in ("Planned", "Created", "Skipped"):
            print(f"  {label}: {counts[(doctype, label)]}")
    print(f"Dry Run: {dry_run}")

    return SeedResult(
        sum(counts[(doctype, "Planned")] for doctype in (CALL_DOCTYPE, NOTE_DOCTYPE)),
        sum(counts[(doctype, "Created")] for doctype in (CALL_DOCTYPE, NOTE_DOCTYPE)),
        sum(counts[(doctype, "Skipped")] for doctype in (CALL_DOCTYPE, NOTE_DOCTYPE)),
    )


def import_activities(limit=None, dry_run=True):
    from .seed import run_dataset

    return run_dataset(_import_activities, dry_run=dry_run, limit=limit)
