# 11 — Sales Activity Dashboard

## 1. Delivery and scope

- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`.
- Workbook: `yob-sales-activity`; dashboard: `yob-sales-activity-sales-activity`.
- Target site: `crm-demo.localhost`; reference versions CRM 16.7.0 and Insights 3.51.0 (prior references pin `4684507`).
- One independent standard workbook; native visual Query Builder; Site DB live queries. No SQL/script queries, Python automation, new fields, demo data writes, permission changes, core changes, other workbook changes, or pilot consolidation.
- Owner confirmed the D11-S01 field installation and demo data population. Latest live metadata and updated record counts have not been independently read in this delivery. Previous D03 query JSON, D04 and D10 exported workbook formats, the D11-S01 contract, and the dashboard SOP were used as source evidence. Exact pinned GitHub source retrieval failed; current official docs and previously delivered workbook structures were used instead. Runtime verification remains required.

Install the JSON at this app-relative path (from the app Git root):

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_activity/yob_sales_activity.json
```

Run from the bench or app directory:

```bash
bench --site crm-demo.localhost migrate
```

Do not replace the existing D01–D10 or pilot files. Resolve any unrelated invalid/empty standard JSON files before migration. Check existing Demo Data Manager flags before migrating; this delivery does not authorize a reset/reseed. No `bench build` or new server code is required for this workbook-only change. If reimporting later, ensure root `modified` is newer than the installed workbook timestamp.

## 2. Required schema and business contract

| Table | Columns |
|---|---|
| CRM Task | `name`, `title`, `status`, `custom_activity_type`, `custom_activity_outcome`, `custom_completed_on`, `reference_doctype`, `reference_docname`, `assigned_to`, `priority`, `due_date`, `all_day`, `creation` |
| User | `name`, `full_name` |

Custom fields use the existing Activity Type, Activity Outcome and Completed On definitions. Native CRM Task status is `Canceled`; the custom outcome option is `Cancelled`. Do not confuse them. Outcomes are recorded results, not status. `Done` does not imply Connected or a successful sale. Blank outcome displays `Not recorded`; a nonempty unknown value is retained and flagged. Known types: Follow-up, Call, Meeting, Demo, Email, Quotation, Other. Known open statuses: Backlog, Todo, In Progress. Unknown types/statuses are exceptions, not counted as legitimate sales activity. Blank assignee is Unassigned; unresolved user names fall back to the ID. Duplicate full names receive an ID suffix via a grouped helper. All metrics use unique CRM Task names and current assigned_to, not the historical actor or parent owner. No parent-status filter: activities on closed/held parents remain visible; D03's active-parent restriction is intentionally not reused. Missing parent links are flagged when type or name is blank; this workbook does not join parent tables to check referential existence.

### Cohorts and periods

- **Scheduled:** recognized typed tasks currently Open or Done with a valid creation timestamp. Group by creation date and current assignee. Canceled tasks are excluded per SOP acceptance check. This is a created-work cohort, not a count of tasks due in the period or a historical snapshot of original status.
- **Completed:** recognized typed tasks currently Done with actual `custom_completed_on` at or after creation and no later than now. Completion date is derived from that value. No fallback to modified, creation or due date. A task reopened from Done leaves this cohort; a retained completion timestamp on a non-Done task is a quality issue.
- **Eligible completion:** completed task with a recorded due date. For all-day tasks, completed calendar date <= due calendar date; otherwise completed timestamp <= due timestamp. Null all_day uses timed semantics, matching D03. Unknown due date is not a late result and is excluded from the rate denominator. On-time rate = sum(on_time) / null_if(sum(eligible_completion), 0). N/A for zero eligible tasks. Counts of on-time, late and no due date partition completed activities.
- **Current workload:** recognized typed tasks currently Backlog/Todo/In Progress, regardless of creation/completion period or parent status. All-day task due today is not overdue until tomorrow; timed deadline strictly before now is overdue. Open = overdue + not yet overdue + undated. Calendar days overdue can be zero for timed tasks late today.
- **Quality:** independent all-date distinct task list. Includes untyped/unknown types, invalid creation, unknown status, missing/unresolved assignee, missing parent reference, Done without completion, invalid completion, stale completion on non-Done tasks, missing/invalid outcome and open/Done without due date. Flag counts overlap; never add them to infer unique exception tasks.
- Site time convention: Asia/Kolkata, native `now()` and date casts; verify database/Insights timezone on site. Dates are selectable using native date filters, default current month for both cohorts.
- Optional CRM Call Log is intentionally omitted: no validated telephony schema/actor coverage or need to double count task-based calls. No inferred Communication activities. This follows the SOP's optional-call-log boundary. Shared queries across independent workbooks remain deferred to the separate consolidation project.

## 3. Query inventory and dependency structure

All query IDs have prefix `yob-sales-activity-`. Every calculation originates in one task-level query within D11.

| Suffix | Operations | Purpose |
|---|---:|---|
| `q-tasks` | 48 | Read CRM Task; select required columns, rename, left join User by assignee, normalize labels, compute dates and integer flags, select task-grain output. |
| `assignee-name-counts` | 4 | Source q-tasks, select assignee/ID, group by assignee display name with distinct IDs, select unique name-level count. |
| `activity-view` | 4 | Source q-tasks, left join helper by assignee display name, disambiguate repeated full names, select canonical fields. |
| `scheduled` | 3 | Source activity-view; filter is_scheduled=1; project creation cohort columns. |
| `completed` | 3 | Source activity-view; filter is_typed=1 and valid_completion=1; project completion cohort columns. |
| `current` | 3 | Source activity-view; filter is_open_activity=1; project workload columns. |
| `quality` | 3 | Source activity-view; filter has_quality_issue=1; project quality columns. |

Dependencies: CRM Task + User -> q-tasks -> assignee-name-counts -> activity-view (also reads q-tasks) -> the four cohort queries. The single User join and one-row-per-label helper should not multiply tasks. Distinct task IDs are used for cohort count measures; boolean sums assume one task row. No joining raw call, quotation, lead or deal rows. The base can be re-evaluated through multiple chart queries: shared definitions do not imply one database execution or materialized cache. Inspect runtime query cost if data grows.

## 4. Number cards (4 definitions, 14 readings)

| Chart suffix | Reading | Calculation / source |
|---|---|---|
| `scheduled` | Activities Scheduled | Distinct task_id in scheduled cohort |
| `completed` | Completed Activities | Distinct task_id in completed cohort |
| `completed` | Completed On Time | Sum on_time |
| `completed` | Completed Late | Sum late |
| `completed` | On-Time Rate | Sum on_time / null_if(sum eligible_completion, 0); fraction formatted percent |
| `completed` | No Due Date | Sum unknown_timeliness |
| `current` | Open Activities | Distinct task_id in current cohort |
| `current` | Overdue Activities | Sum is_overdue |
| `current` | Not Yet Overdue | Sum open_not_overdue |
| `current` | Undated Activities | Sum open_undated |
| `quality` | Tasks with Exceptions | Distinct task_id in quality cohort |
| `quality` | Done without Completion | Sum missing_completion |
| `quality` | Invalid Completion Time | Sum invalid_completion |
| `quality` | Done without Outcome | Sum missing_outcome |

Counts use count-distinct or null-safe sums. Numeric formats have no unapproved performance target or static good/bad rate color. The rate is not a completion percentage of scheduled tasks (different time cohorts). It is a deadline-discipline measure.

## 5. Analytical charts (6)

| Chart | Type | Grouping / measures | Scope |
|---|---|---|---|
| Scheduled by Activity Type | Row | activity_type / distinct task count | Creation |
| Scheduled by Assignee | Row | person_display_label / distinct task count | Creation |
| Daily Completed Activity Trend | Bar | completed_day / distinct task count, ascending dates | Completion |
| Completed by Activity Type | Stacked Row | activity_type / on-time, late, no due date | Completion |
| Activity Outcomes | Row | activity_outcome / distinct completed tasks | Completion |
| Overdue by Activity Type (Current) | Row | activity_type / distinct overdue tasks | Current |

Daily trend is bounded to 366 returned day groups, ordered ascending; use a shorter period when inspecting a longer history. Zero-activity days are not artificially generated. Other visual charts limit returned groups to 100. Activity type breakdowns answer different scheduled/completed questions; stacked completion categories are mutually exclusive. Green/red/gray timing series reflect actual on-time/late/unknown classification, not performance targets. Outcomes remain neutral because result categories are not an agreed success scoring system.

## 6. Tables (5)

| Table | Row grain | Important columns / metrics |
|---|---|---|
| Assignee Completion Summary | Assignee + stable ID | Completed, Eligible Completed, On Time, Late, On-Time Rate, No Due Date |
| Assignee Workload Summary (Current) | Assignee + stable ID | Open, Overdue, Not Yet Overdue, Undated |
| Completed Activity Details | Task | title, assignee, type, outcome, timeliness, actual completion, due, parent and status, all-day |
| Current Overdue Activity List | Task | title, assignee, type, priority, due, parent and status, calendar days overdue, all-day |
| Activity Data Quality Exceptions | Task | title, assignee, type/outcome, creation/completion/due, parent/status, individual validity flags |

The SOP requests completion and overdue by assignee; these appear in two complementary tables instead of one mixed-date table. This preserves current workload when completion filters change. The detail tables show task IDs and wrap important text. All tables are full-width, with heights 15–19 grid units, capped at 200 returned rows. No grand totals for percentages; use the KPI denominator-safe rate. Flags and overdue cells use conditional colors. Missing due, parent and unexpected status are visible in their raw columns; flags need not be mutually exclusive.

## 7. Dashboard filters and links

| Filter | Type | Default | Chart cohorts |
|---|---|---|---|
| Creation Period | Date | current month | Scheduled only; created_day |
| Completion Period | Date | current month | Completed only; completed_day |
| Assignee | String | All | All; person_display_label |
| Activity Type | String | All | All; activity_type |
| Outcome (Completed) | String | All | Completed only; activity_outcome |
| Parent Type | String | All | All; parent_type |

Explicit native chart-level links use each chart's query ID and column. Separate query projections intentionally avoid placing both date columns in one cohort. Outcome does not filter scheduled/current/quality panels; filtering quality by outcome could conceal missing outcomes. These choices are also labeled in dashboard section text. No Territory or Industry filter. Existing demo `Desk User` visibility convention is retained, not a production row-level permission policy. Do not publish publicly. Verify access before exposing to actual users.

## 8. Offline verification and limitations

JSON output is nonempty, parsed successfully and round-tripped. Static assertions passed for: 7 native builder queries, acyclic dependency order, source/select/rename/join/summarize column references against declared input schema, expression parse and symbol checks, 15 chart definitions and 14 reading IDs, chart filter/order/format/conditional formatting references, dashboard filter links, unique item IDs, chart visibility, desktop and small-screen grid bounds and non-overlap. Collision check was run against locally retrieved D01–D05 subset (D01–D04), D10 and the pilot separately; global live IDs not checked. The `yob-sales-activity` prefix is unique among inspected workbooks. JSON byte length and checksum below.

A local scalar fixture interpreter executed the generated base mutate expressions with simplified SQL-like NULL semantics; it is not Ibis, MariaDB or actual Insights. Passed checks include SOP's one on-time + one late = 50%, all-day completion by midnight of due date, missing completion, Canceled exclusion, reopen/stale completion, missing due excluded from timeliness, pre-creation/future completion invalid, blank outcome/type, all-day today not overdue, timed today overdue, undated open, future open and Done excluded from overdue. This is offline evidence only. No site migration, live queries, chart execution, permissions test, screenshots or pixel rendering performed.

### Required live acceptance

1. Verify installed CRM Task metadata and the two custom fields, `all_day`/`due_date` types, recognized statuses and outcomes; verify populated demo counts (do not assume old 360-row dataset still matches site). Sync Site DB metadata if new custom columns are not visible.
2. Install JSON and migrate once. Open Sales Activity in Insights and confirm all 15 chart definitions render; inspect console/bench logs for errors. Verify both current-month defaults and layout widths/heights, including smaller screens. Preserve existing dashboards.
3. Compare completed count to Done tasks with valid actual completion; compare on-time/late/unknown and eligible denominator with representative task records. Verify current overdue against native due/status/all_day rules. Confirm that duplicate full names do not combine IDs and that blank outcomes remain Not recorded.
4. Change Creation Period and Completion Period independently; verify only the intended panels change and the current workload and all-date exceptions remain stable. Test assignee, type, outcome and parent filters. Compare all-date exceptions including Done missing completion; verify empty eligible cohort returns N/A, not 0%.
5. Confirm no optional call-log or other activity source is silently added to task totals. Report any runtime discrepancies; correct narrowly without editing core or other workbooks. Confirm access before sharing.

## 9. Source references

- Internal `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Foundation and D11 functional specification / acceptance checks, printed page 20.
- `03-follow-up-dashboard-reference.md` / `yob_follow_up.json` for task status/type and overdue logic; `yob_sales_performance.json` and `yob_revenue_at_risk.json` for native chart, filter, layout, and standard workbook format.
- `D11-S01-sales-activity-fields-and-demo-data.md` for the two-field preparation contract; completion reported by owner, no implementation report independently inspected.
- Official CRM Task docs: https://docs.frappe.io/crm/task
- Official Insights Query Builder docs: https://docs.frappe.io/insights/workbooks/queries
- Official Insights dashboard docs: https://docs.frappe.io/insights/workbooks/dashboards
- Pinned source locations attempted but unavailable during this run: https://github.com/frappe/crm/blob/v16.7.0/crm/fcrm/doctype/crm_task/crm_task.json ; https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts . Recheck actual installed source if runtime behavior differs.

## 10. Artifact fingerprint

- Modified (IST): `2026-12-12 14:10:09.154065`
- Size: 76,592 bytes
- SHA-256: `e221490f6068bb208d64191e0e2fcaff590c8bd49152c65948faf39dee1ea0d2`
