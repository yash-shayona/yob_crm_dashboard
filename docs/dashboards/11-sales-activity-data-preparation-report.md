# Dashboard 11 sales activity data preparation

The two CRM Task fields are installed on `crm-demo.localhost`. The manufacturing task data is ready for manual update from Desk. As requested, the owner runs the update. Workbook readiness and the local commit await post-apply verification.

## Run from Desk

Open **Demo Data Manager**, select **Sales activity fields (existing tasks)**, and click **Preview**. The verified server response showed Ready, 221 planned, 0 created and 360 existing. Select **Import demo data** with that same selection and confirm. The Details column reports the updated count. Preview that selection again. With the same fixture state, expect 0 planned, 360 existing and zero exceptions. Ordinary Tasks and All datasets retain their existing seed and completion-log behavior.

Equivalent explicit Bench commands, run from the bench root:

```bash
bench --site crm-demo.localhost execute yob_crm_dashboard.demo_data.sales_activity.backfill
bench --site crm-demo.localhost execute yob_crm_dashboard.demo_data.sales_activity.backfill --kwargs '{"dry_run":false}'
```

The first command and the Desk worker preview handler were exercised. Apply was reserved for the owner. The apply path checks write permission, locks candidate rows, checks the full fixture before updating, and verifies that a second pass finds zero eligible updates before the worker commits. Missing or conflicting fixture identities block the batch.

## Site and schema

The initial checkout was main at e024480 with extensive staged additions. Installed versions from `bench --site crm-demo.localhost list-apps` were Frappe 16.65.0, ERPNext 16.63.0, CRM 16.8.0, Insights 3.52.1 and YOB CRM Dashboard 0.0.1. The site uses Asia/Kolkata and the manufacturing profile. Automatic import is enabled. The manager's after-sync and after-migrate hooks invoke the automatic runner. Targeted native customization sync installed only the two absent fields without invoking either hook.

`bench --site crm-demo.localhost backup` completed before schema changes. The private backup identifier is `20261212_135230`. The 4.8 MiB compressed database passed `gzip -t` and the private configuration backup was nonempty. A restore was outside this task.

Both new database columns passed the backfill's schema check. Live Desk form metadata showed Activity Outcome immediately after Activity Type and Completed On immediately after Activity Outcome. Both are optional, with blank defaults. Outcome has a leading blank and five named options. Completed On has the Done visibility condition. The CRM frontend's Quick Entry response included only Activity Type among these three fields. Verification covered the form metadata and Desk handlers. Browser rendering and a queued Desk apply remain unverified.

## Inventory and preview

| Measure | Live before and after preview | Projected fixture after apply |
| --- | ---: | ---: |
| Tasks | 361 | 360 matched |
| Done | 190 | 190 |
| Canceled | 31 | 31 |
| Todo | 55 | 54 |
| In Progress | 47 | 47 |
| Backlog | 38 | 38 |
| Done with / without completion | 0 / 190 | 190 / 0 |
| Completed with due date | 0 | 190 |
| On time / late | 0 / 0 | 190 / 0 |

All 360 fixture rows matched exactly once, with 221 planned updates, 139 skipped, 0 missing and 0 conflicts. One additional Todo task fell outside the fixture. There were 345 dated tasks and 16 undated across the site. Site activity types were Follow-up 86, Demo 79, Email 63, Meeting 60, Call 58 and Other 15. All 361 outcomes are currently blank. Projected fixture outcomes are Connected 96, No response 18, Completed 63, Rescheduled 13, Cancelled 31 and blank 139.

For Done calls, emails and follow-ups, a fixture ID suffix divisible by four maps to No response and the rest to Connected. The same rule maps meetings and demos to Rescheduled or Completed. Other Done activities map to Completed. Canceled rows receive Cancelled only. Open rows receive neither value. Future imports reuse this policy and the original seed event timestamp.

Timed historical completions use the persisted due timestamp. A date-only completion uses the fixture hour on the persisted due day, bounded by creation, recorded contact, closure and current time. An already populated valid date-only completion is preserved. Historical start and creation must agree with the original seed. The seed placed deadlines on the event itself. Calendar-day comparison for all-day tasks and timestamp comparison for timed tasks therefore project zero late completions.

All 361 tasks and 361 task-related ToDos had identical protected-state checksums before schema sync and after previews. The task digest excludes only the two target columns and includes assignment and modification metadata.

| SHA-256 input | Before and after preview |
| --- | --- |
| Protected task fields | `7eaeb4d35b02eb03a6a784d4db5f7ca438bc1735695eecf21737aaabf46bcb6e` |
| All task-related ToDo fields | `af3889c3c62177332d07eea6024ebfc8d0abf3dae74310287c7bed356359f760` |

## Code and checks

Changed files are the existing `yob_crm_dashboard/yob_crm_dashboard/custom/crm_task.json`, `yob_crm_dashboard/demo_data/tasks.py` and `desk.py` in the same demo_data folder, new `demo_data/sales_activity.py` and `demo_data/test_sales_activity.py` under the app package, and this report.

Inspected the manufacturing tasks fixture, manager and safety helpers, hooks, Desk page JavaScript, upstream CRM Task JSON/controller and CRM Quick Entry layout, and Frappe customization sync, query, document and Desk metadata implementations.

- The task importer's independent read-only preflight returned 0 planned, 0 created and 360 existing.
- `python -m unittest yob_crm_dashboard.demo_data.test_sales_activity yob_crm_dashboard.demo_data.test_manager` passed 19 tests using the bench environment.
- `black --check` passed on all four changed Python files. No build or service restart was run. Verification used short-lived commands and no background service was started.

After the owner's Desk apply, verify the second preview, persisted distribution and protected-state checksums before committing and starting the workbook after review.
