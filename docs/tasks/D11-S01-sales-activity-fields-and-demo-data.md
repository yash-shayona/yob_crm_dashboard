# D11-S01 — Sales Activity custom fields and demo data

## Objective
Prepare the existing `yob_crm_dashboard` app and isolated `crm-demo.localhost` site for Dashboard 11 (Sales Activity). Add exactly two missing CRM Task custom fields, populate them on existing manufacturing demo tasks, and ensure subsequent demo task imports populate them consistently. Do not create the dashboard workbook in this task.

## Context and source of truth
- Expected app root: `~/frappe-bench/apps/yob_crm_dashboard`; verify actual Git root, branch, worktree and installed versions before editing. Expected CRM 16.7.0 / Insights 3.51.0; use the actual installed source and metadata as authority.
- Owner confirms only `custom_activity_type` exists on CRM Task. The two fields below are missing on this site. D01–D10 and the three-dashboard pilot must remain unchanged.
- Follow the existing app's exported CRM Task customization pattern (module `YOB CRM Dashboard`), native Frappe customization APIs and demo data manager conventions. Inspect the current customization file, task importer, dataset, relevant hooks and any import automation flags before choosing how to apply changes.
- Reference: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 11 and Foundation. Its contract is transcribed below; the task is executable without the original chat.
- Prior supplied `tasks.py` reads `yob_crm_dashboard/demo_data/manufacturing/tasks.json` via `frappe.get_app_path`; `import_tasks(limit=None, dry_run=True)` explicitly restricts execution to `crm-demo.localhost`. It previously assigned `custom_completed_on = event_at` to new Done tasks only if the field existed; existing matching tasks were skipped. It did not populate activity outcome. Confirm this against the current implementation rather than overwriting a newer revision.
- Prior manufacturing fixture contained 360 tasks (190 Done, 139 open, 31 Canceled). These are historical fixture counts, not current live counts. Verify actual dataset and records. Do not force these counts if the current dataset has evolved.

## 1. Field contract

Create or reconcile only the following native CRM Task Custom Fields, using existing app customization export conventions. Both fields are optional; preserve `custom_activity_type` and all existing customizations.

| Property | Activity Outcome | Completed On |
| --- | --- | --- |
| Fieldname | `custom_activity_outcome` | `custom_completed_on` |
| Fieldtype | Select | Datetime |
| Insert After | `custom_activity_type` | `custom_activity_outcome` |
| Mandatory | No | No |
| Default | Blank | Blank |
| Depends On | None | `eval:doc.status == "Done"` |

Activity Outcome options, with a real leading blank option (not a literal `\\n`):

```text

Connected
No response
Completed
Rescheduled
Cancelled
```

Outcome is the result of an activity, distinct from native Task status. A Done Call with `No response` is valid. Native status `Canceled` and outcome `Cancelled` are deliberately different spellings. Completion time is the actual/synthetic execution timestamp, not `modified`. No default to current time. Do not add status automation, Server Scripts, custom frontend changes or new fields.

Verify these fields are visible in Desk where expected. Do not change CRM frontend layouts unless the existing customization export already supports this without additional scope; report CRM UI availability separately.

## 2. Demo data contract

D11 will report tasks created in a creation period, Done tasks with valid completion dates in a completion period, outcome distribution, on-time completion and current workload. Date-only tasks completed on their due calendar date are on time; timed tasks are on time only when completion is at or before the due timestamp. Compare dates/times in Asia/Kolkata. Open statuses are Backlog, Todo and In Progress. Done and Canceled never count as open/overdue.

Update only clearly identified manufacturing demo tasks belonging to this app. Use current fixture identity and existing importer matching rules; verify exactly one matching live task and expected reference, assignee and activity type before writing. Avoid matching by title alone, broad status-based updates, or email-domain guesses. Do not reset, re-seed, delete or recreate tasks. Do not overwrite a non-empty field or a user-edited/conflicting record; report conflicts and missing/ambiguous matches. Never write to real/production task records.

- **Done:** populate missing `custom_completed_on` with a deterministic demo timestamp consistent with the existing seed's historical dates; populate missing `custom_activity_outcome` using a reproducible, activity-appropriate synthetic outcome. Include a meaningful distribution (e.g. Connected/No response for contact attempts and Completed/Rescheduled for appropriate activities); do not equate all Done calls with Connected. Record the synthetic mapping in the dataset or existing deterministic fixture logic.
- **Canceled:** no completion timestamp. `Cancelled` outcome is appropriate for confirmed fixture rows; do not silently clear any pre-existing conflicting timestamp.
- **Open:** leave both fields blank unless the current dataset contains an explicit, valid recorded outcome; never invent completion timestamps for open tasks.
- Preserve the existing historical due date, creation date, start date, `all_day`, native status, reference, owner, priority, description and assignment/ToDo state. For existing historical tasks, derive timestamps from persisted dates and original seed semantics, not by rerunning relative date offsets against today's date. Respect the original importer's reference lifetime and recorded-contact/closure caps when applicable. Require `creation <= completed_on <= now` and valid chronology. Never substitute `modified` or manufacture a completion date for an unmatched task.
- Demonstrate on-time and late examples where the existing fixture chronology allows them. The old importer set historical due dates from the completion event, so genuine late synthetic examples may be impossible without changing protected dates. Do not shift existing deadlines or parent history to manufacture a non-100% rate. Report the limitation if necessary; any wider historical fixture redesign is out of scope.
- For future new tasks from the same manufacturing importer, supply the new fields at creation, using the existing event time calculation and the same deterministic outcome policy. Keep dry-run defaults, validation, task identity, duplicate protection, site safety and other current importer behavior. No automatic backfill on app install/migrate.

## 3. Implementation steps

1. Inspect current Git state, live site identity, installed app list, native CRM Task metadata/controller, current customizations, demo manager, task importer and source dataset. Check that the two target fields do not conflict with existing definitions. Inventory actual tasks by status, type, due-date availability and existing completion/outcome values; distinguish fixture totals from live matches.
2. Add the two fields to the existing app-owned CRM Task customization definition. Do not replace the full export with an old copy or touch unrelated definitions. Apply via the established native mechanism to `crm-demo.localhost` only, after a backup and inspection of migrate/install automation. If a necessary migration would run unrelated demo reseeds or fails because of an unrelated invalid workbook, stop and report; do not fix unrelated workbooks. Verify live metadata and database columns.
3. Extend the current task dataset/importer as narrowly as necessary. Introduce an explicit, idempotent, preview-first backfill entry point (or extend an existing supported demo maintenance entry point) with `dry_run=True` by default and a hard check for `crm-demo.localhost`. Perform complete read-only preflight before writes. Use native document APIs and inspect controller effects; choose the narrowest safe field update that does not trigger reassignment, status changes or unrelated automation. Do not use raw SQL writes. Document the exact preview/apply commands. Reject unsafe site, invalid values and conflicting identities; skip/report ambiguous or changed records.
4. Run the preview and show matched, would-update, skipped, missing and conflict totals, with outcome and timestamp coverage. On this authorized demo site only, take/verify a backup before applying; apply explicitly if preflight is safe. Use rollback on errors and preserve existing user-provided values. Re-run preview to prove idempotence (zero further eligible updates), and verify existing importer compatibility without creating duplicates. Do not apply automatically on migration or install.
5. Inspect final metadata and demo data with read-only checks; compare before/after task counts and all protected fields and ToDo/assignment state. Confirm only the two intended data values changed on authorized rows. Run relevant focused tests and `black --check` on changed Python (format only changed Python if required). No builds or unrelated tests are required. Report any resource/session processes started or left running; do not stop unrelated processes.
6. After successful verification, make a local Git commit containing only task-related files, including the implementation report. Preserve unrelated worktree changes; never commit secrets/backups and do not push. If blocked or tests fail, report rather than claim successful completion.

## Acceptance criteria

- Exactly the two new optional CRM Task business fields exist with the specified type, options and placement, persisted in the app; existing Activity Type and customization behavior preserved.
- Existing eligible manufacturing Done tasks have meaningful, valid completion timestamps and outcomes; missing/conflicting rows explicitly reported. Open/Canceled rows have no newly populated completion timestamp. No real or unidentified record touched.
- Report counts by status and outcome, Done with/without completion date, eligible completed with due date, on-time and late, and exceptions. A valid zero late count is acceptable if the preserved chronology prevents late examples.
- Second backfill preview is idempotent; repeated imports do not create duplicate tasks. Existing task counts, due/creation dates, references, statuses and assignments remain unchanged.
- Subsequent new manufacturing task import supports both fields with the same contract; test the mapping and preview path without reseeding live data.
- No workbook edits, no pilot/shared-query consolidation, no upstream app changes, no new DocTypes or unrelated custom fields. No automatic real-task completion workflow.

## Report and next handoff

Save `docs/dashboards/11-sales-activity-data-preparation-report.md` (use the existing app report convention if the directory differs, and state the path). Include branch/versions, inspected source paths, exact files changed, backup verification, commands and test outputs, before/after counts, mapping/chronology policy, idempotence evidence, missing/conflicting records, limitations, local commit hash (can return hash separately), and whether D11 is ready for workbook creation. Do not include credentials, private record contents or backup bytes.

Return the report for review. The next task is to build the independent `yob_sales_activity.json` workbook only after the field/data preparation is accepted. D01-D10 and pilot remain untouched.
