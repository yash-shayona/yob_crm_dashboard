# Dashboard 03 — Follow-up | KPI & Query Reference

Developer and functional reference · `yob_crm_dashboard` · Frappe CRM v16.7.0 / Insights v3.51.0

**Purpose:** Monitor active customer follow-ups, identify overdue work, distinguish work due today from future work, and find prospects or deals without a recorded contact attempt or dated next action. This is a live operational work queue, not a sales forecast or a historical activity-performance report.

## Workbook identification

| Property | Value |
| --- | --- |
| Module | YOB CRM Dashboard |
| Workbook ID | `yob-follow-up` |
| Dashboard ID | `yob-follow-up-follow-up` |
| Standard workbook | 1 |
| Queries | 7 native Query Builder queries; no native SQL or script queries |
| Widgets | 18 (10 Number cards, 2 horizontal bar charts, 6 tables) |
| Filters | 7; no Territory or Industry filters |
| Shipped JSON path relative to app root | `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json` |
| Reference file | `yob_follow_up.json` |
| JSON modified timestamp | 2026-12-09 17:05:17.733881 |
| JSON SHA-256 | `41106167e0879982c460a106a4280904987d7756106d30aeee5f36282eda8ba4` |

## 1. Data model and prerequisites

| DocType | Fields used and role |
| --- | --- |
| CRM Lead | `name`, `lead_name`, `organization`, `status`, `lead_owner`, `creation`, `converted`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`. |
| CRM Deal | `name`, `lead`, `organization`, `organization_name`, `status`, `deal_owner`, `creation`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `currency`, `next_step`. |
| CRM Lead Status / CRM Deal Status | `name`, `type`; join current status to master. Use Open/Ongoing, not stage-label hardcoding. |
| CRM Task | `name`, `title`, `status`, `custom_activity_type`, `reference_doctype`, `reference_docname`, `assigned_to`, `priority`, `due_date`, `all_day`. |
| User | `name`, `full_name`; owner and assignee display names. Blank owner/assignee falls back to Unassigned; unresolved User name falls back to ID. |

Existing custom fields (already required by Business Owner):

| DocType | Field | Purpose |
| --- | --- | --- |
| CRM Task | `custom_activity_type` (Select) | Classify follow-up work. Existing values Follow-up, Call, Meeting, Demo, Email, Quotation, Other (blank allowed). |
| CRM Lead | `custom_last_manual_contact_at` (Datetime) | Verified externally recorded contact attempt; included in uncontacted and last interaction rules. |
| CRM Deal | `custom_last_manual_contact_at` (Datetime) | Verified externally recorded contact; shown in last interaction. |

No new custom fields, custom DocTypes, server scripts, roles, fixtures, or automatic CRM data changes are introduced. No Call Log, Quotation, Sales Order, product, stage-history or territory/industry data is required for this dashboard. Existing custom fields must already be installed on the target site.

## 2. Common calculation rules

**Active parent:** A CRM Deal with status master type `Open` or `Ongoing`. A CRM Lead must have one of those types, `converted` false (null treated as false), and no visible deal linking to that lead. On Hold, Won, Lost, unknown statuses, converted leads and tasks without a matching visible active lead/deal are excluded from the operational work queue. A lead and a deal may share a record name: the key is `reference_doctype + ":" + reference_docname`, not just the name.

**Follow-up:** A CRM Task linked to an active parent, with status Backlog, Todo or In Progress and Activity Type Follow-up, Call, Meeting, Demo or Email. Quotation and Other are valid types but intentionally not treated as contact follow-ups, matching Dashboard 01. Done and Canceled do not count even if their old due date is past. Blank or unknown types are flagged separately; they cannot silently satisfy follow-up coverage.

**Time:** `now()` is evaluated at query execution using the Frappe site timezone (Asia/Kolkata on the demo). Today is `now().cast('date')`. Dates move with the calendar. No default creation, closure or due-date restriction is applied.

| Classification | Rule |
| --- | --- |
| Dated open follow-up | Open typed follow-up and due_date is set. |
| Overdue | Dated open follow-up: if all_day = 1, due calendar date before today; otherwise due timestamp strictly before now. |
| Due today | Dated open follow-up with due calendar date equal today. Includes timed tasks whose deadline already passed today. |
| Overdue today | Intersection of overdue and due today. Never add to those totals. |
| Upcoming | Dated open follow-up with due date after today, no fixed horizon. |
| Undated | Open typed follow-up with no due_date; cannot be overdue or upcoming. |
| No planned next action | Active parent with zero visible dated open follow-ups. An overdue dated task counts as planned, not as completed. An undated, Done, Canceled, Quotation or Other task cannot satisfy it. |
| Uncontacted lead | Active unconverted lead with no first_responded_on and neither outbound nor manual contact timestamp. Not evidence that no real-world contact happened. |
| Last recorded interaction | Latest non-null inbound, outbound and manual contact timestamp; first response is separately used in the uncontacted test. Inbound alone does not count as an outbound response. |
| Deal expected value | Positive INR expected_deal_value only, otherwise null; leads have typed null. Context per deal only, not a measure to total across task rows. |

**Overdue age:** calendar days = today minus due date. For timed tasks, whole elapsed hours = now minus due timestamp. Same-day timed overdue can have zero calendar days; all-day tasks have no timed-hours value. Deadline equality is not overdue.

**Important grain distinction:** Two overdue tasks on one active deal count as 2 Overdue Follow-ups but 1 Overdue Deal. Task assignee (`CRM Task.assigned_to`) is not necessarily the lead/deal owner (`lead_owner` / `deal_owner`). No Planned Next Action is a count of distinct parent records, not tasks. Parent coverage aggregates tasks before joining back to parents; a taskless record must remain present.

## 3. Query Builder data flow

```text
CRM Deal -> Converted Lead Links ------------------+
CRM Lead + Lead Status + User -> Active Lead Parents <-+
CRM Deal + Deal Status + User -> Active Deal Parents
Active Deal Parents UNION ALL Active Lead Parents -> Q_PARENTS
CRM Task + Q_PARENTS + User -> Q_TASKS
Q_TASKS (dated only, grouped by parent_key) -> Dated Follow-ups by Parent
Q_PARENTS LEFT JOIN Dated Follow-ups by Parent -> Q_COVERAGE
```

| Query title | ID | Grain / responsibility |
| --- | --- | --- |
| Converted Lead Links | `yob-follow-up-converted-leads` | One row per linked lead, grouped by lead ID. |
| Q_LEADS - Active Follow-up Parents | `yob-follow-up-lead-parents` | One row per active unconverted lead; status, assigned owner, contact flags. |
| Q_DEALS - Active Follow-up Parents | `yob-follow-up-deal-parents` | One row per active deal; owner, last interaction, expected value context. |
| Q_PARENTS - Active Leads and Deals | `yob-follow-up-parents` | One row per active parent, union of leads and deals with same output schema. |
| Q_TASKS - Follow-up Tasks | `yob-follow-up-q-tasks` | One row per visible task linked to an active parent; assignee, deadline and classification flags. |
| Dated Follow-ups by Parent | `yob-follow-up-dated-summary` | One row per parent with dated follow-ups; distinct task count, overdue count and earliest due timestamp. |
| Q_COVERAGE - Next Action Coverage | `yob-follow-up-parent-coverage` | One row per active parent; left join summarized counts, zero-filled count, no-plan flag. |

All 7 queries are in this same workbook; no dependency on Dashboard 01 or 02 and no edits to their JSONs. Source tables use Site DB with `use_live_connection=1`. Each chart references one named query. Chart configurations are editable in native Insights.

## 4. KPI cards

| KPI | Business meaning and calculation |
| --- | --- |
| Overdue Follow-ups | `COUNT DISTINCT(task_id)` where `is_overdue=1`. |
| Due Today | `COUNT DISTINCT(task_id)` where `is_due_today=1`; includes timed tasks already overdue today. |
| Upcoming Follow-ups | `COUNT DISTINCT(task_id)` where `is_upcoming=1`; tomorrow onward. |
| Overdue Today | `COUNT DISTINCT(task_id)` where `is_overdue_today=1`; subset of Overdue Follow-ups AND Due Today. |
| Overdue Leads | `COUNT DISTINCT(parent_key)` from Q_TASKS where `is_overdue=1`, `parent_type=CRM Lead`. |
| Overdue Deals | `COUNT DISTINCT(parent_key)` from Q_TASKS where `is_overdue=1`, `parent_type=CRM Deal`. |
| Uncontacted Leads | `COUNT DISTINCT(parent_key)` from Q_PARENTS where `is_uncontacted=1`. |
| No Planned Next Action | `COUNT DISTINCT(parent_key)` from Q_COVERAGE where `is_no_plan=1`; checks all dated visible open follow-ups. |
| Undated Follow-ups | `COUNT DISTINCT(task_id)` from Q_TASKS where `is_undated=1`. |
| Untyped Open Tasks | `COUNT DISTINCT(task_id)` where `is_untyped_open=1`; missing/unrecognized activity type. |

Example: one deal has two overdue calls and one future meeting. Overdue Follow-ups = 2, Overdue Deals = 1, Upcoming Follow-ups = 1, No Planned Next Action for that deal = 0. Another active deal has only a completed call or an undated follow-up: No Planned Next Action = 1.

## 5. Charts and detailed tables

The two Row charts visualize overdue task volume by priority and activity type. The assignee table is a work distribution view (not owner attribution). The remaining tables are actionable lists, not historical records; values are current. Counts can exceed table display limits. Use filters or drill-downs to inspect more records.

### Overdue by Priority

Overdue follow-up task counts in priority order.

- Type: Row
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `is_overdue` = 1
- Rows / dimensions: Priority = `priority`
- Measures:
  - `COUNT_DISTINCT(task_id)` as Overdue Tasks
- Tooltip measures: `MIN(priority_rank)` as Priority Rank
- Sort: Priority Rank ASC. Limit: 100.

### Overdue by Activity Type

Breakdown of overdue tasks by the five accepted follow-up activity types.

- Type: Row
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `is_overdue` = 1
- Rows / dimensions: Activity Type = `activity_type`
- Measures:
  - `COUNT_DISTINCT(task_id)` as Overdue Tasks
- Sort: Overdue Tasks DESC. Limit: 100.

### Task Assignee Follow-up Summary

By task assignee, not parent owner. Today includes overdue-today subset. With date filter, undated tasks drop.

- Type: Table
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `is_open_followup` = 1
- Rows / dimensions: Task Assignee = `assignee`; Assignee ID = `assigned_to`
- Measures:
  - `COUNT_DISTINCT(task_id)` as Open Follow-ups
  - `SUM(is_overdue)` as Overdue
  - `SUM(is_due_today)` as Due Today
  - `SUM(is_overdue_today)` as Overdue Today
  - `SUM(is_upcoming)` as Upcoming
  - `SUM(is_undated)` as Undated
- Sort: Overdue DESC, Assignee ID ASC. Limit: 100.

### Overdue Priority Action Queue

One task per row; high priority first, then oldest deadline. Expected amount is context only; never sum across tasks.

- Type: Table
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `is_overdue` = 1
- Rows / dimensions: Task = `task_id`; Task Title = `title`; Parent Type = `parent_type`; Parent = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Task Assignee = `assignee`; Parent Stage = `parent_stage`; Activity Type = `activity_type`; Task Status = `task_status`; Priority = `priority`; Due At = `due_date`; Last Recorded Interaction = `last_contact_at`
- Measures:
  - `MIN(priority_rank)` as Priority Rank
  - `MAX(all_day)` as All Day
  - `MAX(overdue_days)` as Calendar Days Overdue
  - `MAX(overdue_hours)` as Timed Hours Overdue
  - `MAX(expected_value)` as Deal Expected Value
- Sort: Priority Rank ASC, Due At ASC, Task ASC. Limit: 200.

### Due Today and Upcoming Queue

Open follow-ups due today or later; today includes already-overdue timed tasks.

- Type: Table
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `is_today_or_upcoming` = 1
- Rows / dimensions: Task = `task_id`; Task Title = `title`; Parent Type = `parent_type`; Parent = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Task Assignee = `assignee`; Parent Stage = `parent_stage`; Activity Type = `activity_type`; Task Status = `task_status`; Priority = `priority`; Due At = `due_date`; Last Recorded Interaction = `last_contact_at`
- Measures:
  - `MIN(priority_rank)` as Priority Rank
  - `MAX(all_day)` as All Day
  - `MAX(is_overdue_today)` as Overdue Today
- Sort: Due At ASC, Priority Rank ASC, Task ASC. Limit: 200.

### Uncontacted Lead Queue

Active unconverted leads without recorded first response or outbound/manual contact.

- Type: Table
- Query: **Q_PARENTS - Active Leads and Deals**
- Chart filters: `is_uncontacted` = 1
- Rows / dimensions: Parent Type = `parent_type`; Parent = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Stage = `parent_stage`; Created = `created_at`; Last Recorded Interaction = `last_contact_at`
- Measures:
  - `MAX(is_uncontacted)` as Uncontacted
- Sort: Created ASC, Parent ASC. Limit: 200.

### No Planned Next Action Queue

Active parents without any visible dated open follow-up; completed/canceled tasks do not count.

- Type: Table
- Query: **Q_COVERAGE - Next Action Coverage**
- Chart filters: `is_no_plan` = 1
- Rows / dimensions: Parent Type = `parent_type`; Parent = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Stage = `parent_stage`; Created = `created_at`; Last Recorded Interaction = `last_contact_at`; Deal Next Step = `next_step`
- Measures:
  - `MAX(dated_followups)` as Dated Open Follow-ups
  - `MAX(expected_value)` as Deal Expected Value
- Sort: Deal Expected Value DESC, Created ASC, Parent ASC. Limit: 200.

### Follow-up Input Exceptions

Open tasks with missing/unknown activity type or typed follow-up without a due date.

- Type: Table
- Query: **Q_TASKS - Follow-up Tasks**
- Chart filters: `has_task_input_issue` = 1
- Rows / dimensions: Task = `task_id`; Task Title = `title`; Parent Type = `parent_type`; Parent = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Task Assignee = `assignee`; Parent Stage = `parent_stage`; Activity Type = `activity_type`; Task Status = `task_status`; Priority = `priority`; Due At = `due_date`; Last Recorded Interaction = `last_contact_at`
- Measures:
  - `MAX(is_undated)` as Missing Due Date
  - `MAX(is_untyped_open)` as Missing or Unknown Type
  - `MIN(priority_rank)` as Priority Rank
- Sort: Priority Rank ASC, Task ASC. Limit: 200.

## 6. Dashboard filters and their scope

A filter is linked to a chart column explicitly; it is an additional query restriction, not a security grant. All filters default to no selection. Parent filters apply to both work and parent coverage. Task-specific filters must not change whether a parent has any planned action.

| Filter label | Linked field | Scope |
| --- | --- | --- |
| Parent Owner | `salesperson` | All 18 widgets; current lead/deal owner, not creator or task assignee. |
| Parent Type | `parent_type` | All 18 widgets; CRM Lead or CRM Deal. |
| Parent Stage | `parent_stage` | All 18 widgets; current native stage label. |
| Task Assignee (Tasks) | `assignee` | 14 task-based widgets, including quality; excludes both parent-level cards and their two queues. |
| Task Status (Tasks) | `task_status` | Task-based widgets, including quality; closed statuses return no open-task counts. |
| Priority (Tasks) | `priority` | Task-based widgets, including quality. |
| Due Date (Scheduled Tasks) | `due_day` (Date) | Scheduled/task widgets; excludes the two data-quality cards and their queue, and the four parent-level widgets. No default date restriction. |

Actual link counts below are generated from the JSON. Parent-level cards/queues intentionally ignore task-assignee, task-status, priority and date filters. Quality widgets ignore due-date filter, preserving undated exceptions. The assignee summary includes undated tasks by default, but its undated measure drops to zero when a due date restriction is selected. A parent owner or task assignee filter uses the display name; namesakes may match together. IDs are retained in underlying queries, and the assignee summary groups by ID as well as name.

| Filter | Chart links |
| --- | --- |
| Parent Owner | 18 |
| Parent Type | 18 |
| Parent Stage | 18 |
| Task Assignee (Tasks) | 14 |
| Task Status (Tasks) | 14 |
| Priority (Tasks) | 14 |
| Due Date (Scheduled Tasks) | 11 |

## 7. Permissions, maintenance and intentional scope boundaries

- Standard shipped workbook charts run as reader (`run_as_owner=0` enforced by the Insights importer). Site DB honors Frappe row and column read permissions including CRM permission-query hooks. Insights Team enablement is separate. Standard dashboard visibility defaults to Desk User when no explicit roles are shipped. No new role is defined here. A user lacking read access to a required joined DocType (including User or CRM Task) may see Not Permitted.
- **Coverage is visibility-sensitive:** a reader permitted to see a lead/deal but not all of its tasks can see a no-plan result based only on tasks visible to that reader. Likewise a hidden linked deal may not be discovered by the link check; the converted flag still excludes converted leads. Verify real manager and salesperson access before operational/customer use. Do not treat filtered metrics as a company-wide total.
- Awaiting response is deliberately omitted: the guide makes it conditional on verified direction/channel semantics of `awaiting_reply_since`. Last Recorded Interaction is shown instead. No claim about whether the customer owes a reply.
- No activity-outcome/completion timestamp fields, completion-rate reports, telephony counts or historical snapshots are added (Sales Activity Dashboard is later). No held-deal follow-up alert, stage-history or automatic follow-up generation. Use native CRM Tasks for operational work; update manual contact field only when verified.
- Import uses fixed workbook/member names; same IDs update on eligible migration. The filter cell ID is not a database PK. Standard dashboards do not show a common preview image because reader scopes may differ.
- Current INR context excludes non-INR/invalid money only from display of Deal Expected Value, never from follow-up counts. There is no currency conversion. Last-interaction display uses available timestamps without a historical or future-date quality validation.
- Existing 360-task fixture has no explicit due-today date bucket; due-today can be zero at seed time. This is not a bug. Test timed/all-day cases manually if desired. No demo records were added or changed.

## 8. Installation and verification

From bench root, create the standard workbook folder and place the provided JSON in it (keep Dashboard 01 and 02 files untouched):

```bash
mkdir -p apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up
# Place yob_follow_up.json inside that directory.
bench --site crm-demo.localhost migrate
bench --site crm-demo.localhost clear-cache
```

Open Insights > Dashboards > Follow-up, or Workbooks > Follow-up > Queries. Verify 7 Query Builder queries, 18 widgets and 7 filters. The dashboard is authored in Insights; preferred CRM placement in the original guide is a later native embedding/placement step, not implemented by this JSON alone. No custom frontend changes are required to test the workbook.

Read-only metadata verification (bench console):
```python
name = "yob-follow-up"
print(frappe.db.exists("Insights Workbook", name))
for dt in ("Insights Query v3", "Insights Chart v3", "Insights Dashboard v3"):
    print(dt, frappe.db.count(dt, {"workbook": name}))
# Expected: 7, 18, 1.
```

If changes do not appear, confirm the JSON is at the exact standard path, root `modified` is newer than the existing workbook timestamp, inspect Error Log for failed shipped workbook import, and hard-refresh. Do not delete/recreate existing workbooks to force an import. Keep the reference MD in `docs/dashboards/03-follow-up-dashboard-reference.md` relative to app root.

### Validation evidence

Static checks passed: 7 unique query IDs, topological dependencies in same workbook, all 18 widget field references, filter-link targets, chart sort labels, chart descriptions <=140 characters, chart reading references, desktop/mobile layout cell placement without overlap. Generated expressions parsed successfully. A separate Python null-aware reference interpreter ran the generated operations on reconstructed fixture rows and controlled edge cases; an independently expressed business-rule calculation matched all 10 KPI values. It also evaluated chart grouping/measure references. This is not a real Insights/Ibis/MariaDB integration test. The live site, native execution, rendering, cache behavior, and permissions remain unverified.

Fixture simulation: reference clock 9 Dec 2026 17:00 IST. 240 leads / 120 deals / 360 tasks; assumed lead status New/Contacted/Nurture active, linked leads converted, open deal stages active; manual contact timestamps reconstructed from `last_contact_days_ago`; task due dates from `days_offset` and `all_day`. Actual import dates, native status config, edits, and permissions can change counts. Simulated 154 active parents (100 leads + 54 deals) and 208 tasks linked to them, including closed tasks.

| KPI | Simulated fixture count (not live) |
| --- | --- |
| Overdue Follow-ups | 60 |
| Due Today | 0 |
| Upcoming Follow-ups | 57 |
| Overdue Today | 0 |
| Overdue Leads | 35 |
| Overdue Deals | 20 |
| Uncontacted Leads | 45 |
| No Planned Next Action | 42 |
| Undated Follow-ups | 16 |
| Untyped Open Tasks | 0 |

Controlled edge-case tests passed: two overdue tasks on one deal; same name across lead/deal; active lead linked to a deal despite stale converted flag; converted-flag-only lead; held and won deal exclusion; Done/Canceled tasks; undated task and missing type; Other not counted; all-day today not overdue; timed today already overdue; due exactly now not overdue; a past dated open task counts as planned; active parent with no tasks remains visible.

Recommended live checks: compare unrestricted Administrator dashboard results to Query Builder detail rows; open an overdue deal with multiple tasks and count distinct IDs; verify all-day due today vs past timed task; verify parent with no task appears in no-plan queue; change only task assignee/due filter and verify parent-level counts remain stable; test missing/unknown types and restricted salesperson/manager logins. The actual installed site is the source of truth.

## Technical appendix — exact Query Builder operations

Below are the generated operations in execution order. For each query, the last Select lists its public output fields. These are native builder operations and expressions, not raw SQL. Source `Site DB` tables are native Frappe DocType tables.

### Converted Lead Links

ID: `yob-follow-up-converted-leads`

1. Source: `tabCRM Deal`.
2. Select: `lead`, `name`.
3. Filter: `lead` is_set None AND `lead` != .
4. Rename `lead` → `converted_lead_id`.
5. Summarize by converted_lead_id = `converted_lead_id`; `COUNT(name)` as linked_deals.
6. Select: `converted_lead_id`.

### Q_LEADS - Active Follow-up Parents

ID: `yob-follow-up-lead-parents`

1. Source: `tabCRM Lead`.
2. Select: `name`, `lead_name`, `organization`, `status`, `lead_owner`, `creation`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `converted`.
3. Rename `name` → `parent_id`.
4. Rename `status` → `parent_stage`.
5. Rename `lead_owner` → `parent_owner`.
6. Rename `creation` → `created_at`.
7. Left join `tabCRM Lead Status`: `parent_stage` = `name`. Select right key plus `type`.
8. Rename `type` → `status_type`.
9. Select: `parent_id`, `lead_name`, `organization`, `parent_stage`, `parent_owner`, `created_at`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `converted`, `status_type`.
10. Left join `yob-follow-up-converted-leads`: `parent_id` = `converted_lead_id`. Select right key plus available helper fields.
11. Calculated column `is_active` (Integer): `if_else(is_in(status_type, 'Open', 'Ongoing') & (coalesce(converted, 0) == 0) & is_not_set(converted_lead_id), 1, 0)`.
12. Filter: `is_active` = 1.
13. Left join `tabUser`: `parent_owner` = `name`. Select right key plus `full_name`.
14. Calculated column `salesperson` (String): `coalesce(null_if(full_name, ''), null_if(parent_owner, ''), 'Unassigned')`.
15. Calculated column `parent_owner` (String): `coalesce(null_if(parent_owner, ''), 'Unassigned')`.
16. Calculated column `outbound_or_manual` (Datetime): `case(is_not_set(last_outbound_at), custom_last_manual_contact_at, is_not_set(custom_last_manual_contact_at), last_outbound_at, last_outbound_at >= custom_last_manual_contact_at, last_outbound_at, custom_last_manual_contact_at)`.
17. Calculated column `last_contact_at` (Datetime): `case(is_not_set(last_inbound_at), outbound_or_manual, is_not_set(outbound_or_manual), last_inbound_at, last_inbound_at >= outbound_or_manual, last_inbound_at, outbound_or_manual)`.
18. Calculated column `is_uncontacted` (Integer): `if_else(is_not_set(first_responded_on) & is_not_set(outbound_or_manual), 1, 0)`.
19. Calculated column `parent_type` (String): `literal('CRM Lead')`.
20. Calculated column `parent_key` (String): `concat(parent_type, ':', parent_id)`.
21. Calculated column `organization` (String): `coalesce(null_if(organization, ''), null_if(lead_name, ''), 'Not recorded')`.
22. Calculated column `expected_value` (Decimal): `literal(None)`.
23. Calculated column `next_step` (String): `literal('Not applicable')`.
24. Select: `parent_key`, `parent_type`, `parent_id`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`, `is_uncontacted`.

### Q_DEALS - Active Follow-up Parents

ID: `yob-follow-up-deal-parents`

1. Source: `tabCRM Deal`.
2. Select: `name`, `organization`, `organization_name`, `status`, `deal_owner`, `creation`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `currency`, `next_step`.
3. Rename `name` → `parent_id`.
4. Rename `status` → `parent_stage`.
5. Rename `deal_owner` → `parent_owner`.
6. Rename `creation` → `created_at`.
7. Left join `tabCRM Deal Status`: `parent_stage` = `name`. Select right key plus `type`.
8. Rename `type` → `status_type`.
9. Select: `parent_id`, `organization`, `organization_name`, `parent_stage`, `parent_owner`, `created_at`, `first_responded_on`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `currency`, `next_step`, `status_type`.
10. Calculated column `is_active` (Integer): `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)`.
11. Filter: `is_active` = 1.
12. Left join `tabUser`: `parent_owner` = `name`. Select right key plus `full_name`.
13. Calculated column `salesperson` (String): `coalesce(null_if(full_name, ''), null_if(parent_owner, ''), 'Unassigned')`.
14. Calculated column `parent_owner` (String): `coalesce(null_if(parent_owner, ''), 'Unassigned')`.
15. Calculated column `outbound_or_manual` (Datetime): `case(is_not_set(last_outbound_at), custom_last_manual_contact_at, is_not_set(custom_last_manual_contact_at), last_outbound_at, last_outbound_at >= custom_last_manual_contact_at, last_outbound_at, custom_last_manual_contact_at)`.
16. Calculated column `last_contact_at` (Datetime): `case(is_not_set(last_inbound_at), outbound_or_manual, is_not_set(outbound_or_manual), last_inbound_at, last_inbound_at >= outbound_or_manual, last_inbound_at, outbound_or_manual)`.
17. Calculated column `is_uncontacted` (Integer): `literal(0)`.
18. Calculated column `parent_type` (String): `literal('CRM Deal')`.
19. Calculated column `parent_key` (String): `concat(parent_type, ':', parent_id)`.
20. Calculated column `organization` (String): `coalesce(null_if(organization_name, ''), null_if(organization, ''), 'Not recorded')`.
21. Calculated column `expected_value` (Decimal): `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`.
22. Calculated column `next_step` (String): `coalesce(null_if(next_step, ''), 'Not recorded')`.
23. Select: `parent_key`, `parent_type`, `parent_id`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`, `is_uncontacted`.

### Q_PARENTS - Active Leads and Deals

ID: `yob-follow-up-parents`

1. Source: `yob-follow-up-deal-parents`.
2. Union all with `yob-follow-up-lead-parents`; retain common fields.
3. Select: `parent_key`, `parent_type`, `parent_id`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`, `is_uncontacted`.

### Q_TASKS - Follow-up Tasks

ID: `yob-follow-up-q-tasks`

1. Source: `tabCRM Task`.
2. Select: `name`, `title`, `status`, `custom_activity_type`, `reference_doctype`, `reference_docname`, `assigned_to`, `priority`, `due_date`, `all_day`.
3. Rename `name` → `task_id`.
4. Rename `status` → `task_status`.
5. Rename `custom_activity_type` → `activity_type`.
6. Rename `reference_doctype` → `parent_type`.
7. Rename `reference_docname` → `parent_id`.
8. Calculated column `task_parent_key` (String): `concat(parent_type, ':', parent_id)`.
9. Inner join `yob-follow-up-parents`: `task_parent_key` = `parent_key`. Select right key plus `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`.
10. Select: `task_id`, `title`, `task_status`, `activity_type`, `parent_type`, `parent_id`, `assigned_to`, `priority`, `due_date`, `all_day`, `task_parent_key`, `parent_key`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`.
11. Left join `tabUser`: `assigned_to` = `name`. Select right key plus `full_name`.
12. Calculated column `assignee` (String): `coalesce(null_if(full_name, ''), null_if(assigned_to, ''), 'Unassigned')`.
13. Calculated column `assigned_to` (String): `coalesce(null_if(assigned_to, ''), 'Unassigned')`.
14. Calculated column `priority` (String): `coalesce(null_if(priority, ''), 'Not recorded')`.
15. Calculated column `priority_rank` (Integer): `case(priority == 'High', 1, priority == 'Medium', 2, priority == 'Low', 3, 4)`.
16. Calculated column `activity_type` (String): `coalesce(null_if(activity_type, ''), 'Not recorded')`.
17. Calculated column `due_day` (Date): `due_date.cast('date')`.
18. Calculated column `is_open` (Integer): `if_else(is_in(task_status, 'Backlog', 'Todo', 'In Progress'), 1, 0)`.
19. Calculated column `is_typed_followup` (Integer): `if_else(is_in(activity_type, 'Follow-up', 'Call', 'Meeting', 'Demo', 'Email'), 1, 0)`.
20. Calculated column `is_open_followup` (Integer): `if_else((is_open == 1) & (is_typed_followup == 1), 1, 0)`.
21. Calculated column `is_dated_followup` (Integer): `if_else((is_open_followup == 1) & is_set(due_date), 1, 0)`.
22. Calculated column `is_overdue` (Integer): `if_else((is_dated_followup == 1) & (((all_day == 1) & (due_day < now().cast('date'))) | ((coalesce(all_day, 0) != 1) & (due_date < now()))), 1, 0)`.
23. Calculated column `is_due_today` (Integer): `if_else((is_dated_followup == 1) & (due_day == now().cast('date')), 1, 0)`.
24. Calculated column `is_overdue_today` (Integer): `if_else((is_overdue == 1) & (is_due_today == 1), 1, 0)`.
25. Calculated column `is_upcoming` (Integer): `if_else((is_dated_followup == 1) & (due_day > now().cast('date')), 1, 0)`.
26. Calculated column `is_undated` (Integer): `if_else((is_open_followup == 1) & is_not_set(due_date), 1, 0)`.
27. Calculated column `is_untyped_open` (Integer): `if_else((is_open == 1) & ~is_in(activity_type, 'Follow-up', 'Call', 'Meeting', 'Demo', 'Email', 'Quotation', 'Other'), 1, 0)`.
28. Calculated column `overdue_days` (Integer): `case(is_overdue == 1, date_diff(now().cast('date'), due_day, 'day'))`.
29. Calculated column `overdue_hours` (Integer): `case((is_overdue == 1) & (coalesce(all_day, 0) != 1), date_diff(now(), due_date, 'hour'))`.
30. Calculated column `is_today_or_upcoming` (Integer): `if_else((is_due_today == 1) | (is_upcoming == 1), 1, 0)`.
31. Calculated column `has_task_input_issue` (Integer): `if_else((is_undated == 1) | (is_untyped_open == 1), 1, 0)`.
32. Select: `task_id`, `title`, `task_status`, `activity_type`, `parent_type`, `parent_id`, `task_parent_key`, `assigned_to`, `assignee`, `priority`, `priority_rank`, `due_date`, `due_day`, `all_day`, `parent_key`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`, `is_open`, `is_typed_followup`, `is_open_followup`, `is_dated_followup`, `is_overdue`, `is_due_today`, `is_overdue_today`, `is_upcoming`, `is_undated`, `is_untyped_open`, `overdue_days`, `overdue_hours`, `is_today_or_upcoming`, `has_task_input_issue`.

### Dated Follow-ups by Parent

ID: `yob-follow-up-dated-summary`

1. Source: `yob-follow-up-q-tasks`.
2. Filter: `is_dated_followup` = 1.
3. Rename `parent_key` → `summary_key`.
4. Summarize by summary_key = `summary_key`; `COUNT_DISTINCT(task_id)` as dated_followups; `SUM(is_overdue)` as overdue_followups; `MIN(due_date)` as next_due_date.
5. Select: `summary_key`, `dated_followups`, `overdue_followups`, `next_due_date`.

### Q_COVERAGE - Next Action Coverage

ID: `yob-follow-up-parent-coverage`

1. Source: `yob-follow-up-parents`.
2. Left join `yob-follow-up-dated-summary`: `parent_key` = `summary_key`. Select right key plus `dated_followups`, `overdue_followups`, `next_due_date`.
3. Calculated column `dated_followups` (Integer): `coalesce(dated_followups, 0)`.
4. Calculated column `overdue_followups` (Integer): `coalesce(overdue_followups, 0)`.
5. Calculated column `is_no_plan` (Integer): `if_else(dated_followups == 0, 1, 0)`.
6. Select: `parent_key`, `parent_type`, `parent_id`, `organization`, `parent_owner`, `salesperson`, `parent_stage`, `created_at`, `last_contact_at`, `first_responded_on`, `expected_value`, `next_step`, `is_uncontacted`, `dated_followups`, `overdue_followups`, `next_due_date`, `is_no_plan`.

## Technical appendix — chart IDs and measures

| Chart title | Chart ID | Query | Measures |
| --- | --- | --- | --- |
| Overdue Follow-ups | `yob-follow-up-overdue-followups` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Overdue Follow-ups |
| Due Today | `yob-follow-up-due-today` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Due Today |
| Upcoming Follow-ups | `yob-follow-up-upcoming-followups` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Upcoming Follow-ups |
| Overdue Today | `yob-follow-up-overdue-today` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Overdue Today |
| Overdue Leads | `yob-follow-up-overdue-leads` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(parent_key)` as Overdue Leads |
| Overdue Deals | `yob-follow-up-overdue-deals` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(parent_key)` as Overdue Deals |
| Uncontacted Leads | `yob-follow-up-uncontacted-leads` | Q_PARENTS - Active Leads and Deals | `COUNT_DISTINCT(parent_key)` as Uncontacted Leads |
| No Planned Next Action | `yob-follow-up-no-planned-action` | Q_COVERAGE - Next Action Coverage | `COUNT_DISTINCT(parent_key)` as No Planned Next Action |
| Undated Follow-ups | `yob-follow-up-undated-followups` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Undated Follow-ups |
| Untyped Open Tasks | `yob-follow-up-untyped-open-tasks` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Untyped Open Tasks |
| Overdue by Priority | `yob-follow-up-overdue-by-priority` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Overdue Tasks |
| Overdue by Activity Type | `yob-follow-up-overdue-by-activity` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Overdue Tasks |
| Task Assignee Follow-up Summary | `yob-follow-up-assignee-summary` | Q_TASKS - Follow-up Tasks | `COUNT_DISTINCT(task_id)` as Open Follow-ups; `SUM(is_overdue)` as Overdue; `SUM(is_due_today)` as Due Today; `SUM(is_overdue_today)` as Overdue Today; `SUM(is_upcoming)` as Upcoming; `SUM(is_undated)` as Undated |
| Overdue Priority Action Queue | `yob-follow-up-priority-action-queue` | Q_TASKS - Follow-up Tasks | `MIN(priority_rank)` as Priority Rank; `MAX(all_day)` as All Day; `MAX(overdue_days)` as Calendar Days Overdue; `MAX(overdue_hours)` as Timed Hours Overdue; `MAX(expected_value)` as Deal Expected Value |
| Due Today and Upcoming Queue | `yob-follow-up-scheduled-queue` | Q_TASKS - Follow-up Tasks | `MIN(priority_rank)` as Priority Rank; `MAX(all_day)` as All Day; `MAX(is_overdue_today)` as Overdue Today |
| Uncontacted Lead Queue | `yob-follow-up-uncontacted-queue` | Q_PARENTS - Active Leads and Deals | `MAX(is_uncontacted)` as Uncontacted |
| No Planned Next Action Queue | `yob-follow-up-no-plan-queue` | Q_COVERAGE - Next Action Coverage | `MAX(dated_followups)` as Dated Open Follow-ups; `MAX(expected_value)` as Deal Expected Value |
| Follow-up Input Exceptions | `yob-follow-up-task-quality-queue` | Q_TASKS - Follow-up Tasks | `MAX(is_undated)` as Missing Due Date; `MAX(is_untyped_open)` as Missing or Unknown Type; `MIN(priority_rank)` as Priority Rank |

## Sources

- `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 03 / Functional Specification (page 12), and foundation custom-field/data rules.
- `yob_business_owner_query_builder.json` (existing follow-up/converted-lead rules), `yob_sales_pipeline.json` (native workbook/chart/layout convention), and the three manufacturing demo fixtures.
- [Frappe CRM v16.7.0 schema](https://github.com/frappe/crm/tree/v16.7.0/crm/fcrm/doctype).
- [Insights v3.51.0 native builder functions](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis/functions.py) and [operation implementation](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis_utils.py).
- [Standard workbook restore logic](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py), [Site DB permission decision](https://github.com/frappe/insights/blob/4684507/docs/adr/site-data-follows-desk-only.md), [Frappe timestamp-based import](https://github.com/frappe/frappe/blob/691443f/frappe/modules/import_file.py).

