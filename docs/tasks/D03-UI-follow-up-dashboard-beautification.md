# D03-UI — Follow-up Dashboard: native Insights beautification

## Objective

Refine the existing Follow-up Dashboard into a compact, color-coded, interactive operational dashboard, consistent with D01-UI and D02-UI. Preserve every existing KPI, report, filter and calculation. Use only native Insights workbook configuration. The owner will migrate and verify the UI once all three dashboard tasks are complete.

## Mandatory parallel-session isolation

**Other Codex sessions are independently implementing D01-UI (Business Owner) and D02-UI (Sales Pipeline). You own only D03-UI (Follow-up). Focus exclusively on this task. Do not wait for, inspect their task changes, coordinate, repair, overwrite, stage, commit, revert or otherwise interfere with the other sessions.**

- The shared repository may be dirty and HEAD may advance. Confirm the current branch and exact target, but never switch branches, pull, merge, rebase, reset, stash, clean, create/switch worktrees or restore other files. Concurrent changes to unrelated paths are expected, not a verification failure.
- Capture a private baseline of your target before editing. If it is already dirty, preserve its contents and never include someone else's changes in your commit. Check for intervening changes to your target immediately before saving; stop and report if a concurrent target edit is detected. Use uniquely named temporary files outside the repo.
- Do not run migrations, builds, cache clearing, database writes, UI edits, service starts/restarts/stops or package installs. Do not stop any existing process. Do not modify shared scripts, documentation or assets.
- Never use `git add .`, `git add -A`, `git commit -a`, an unscoped commit or removal of Git lock files. See scoped Git handoff below.

## Context and source of truth

App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`. Expected bench: `/home/frappe/frappe-bench`; site: `crm-demo.localhost`.

**Only permitted project file**, relative to the app repository root:

`yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json`

Workbook ID: `yob-follow-up`; dashboard ID: `yob-follow-up-follow-up`. Reference inspected: the previously supplied `yob_follow_up.json` (7 native builder queries, 10 Number, 2 Row, 6 Table charts, 18 total, 7 filters). Local JSON is authoritative. Do not replace it with an older export. `03-follow-up-dashboard-reference.md`, if available, is read-only. Confirm the local Insights version and native schema; expected Insights 3.51.0, reviewed commit `4684507`.

Queries to preserve exactly:

| Query ID suffix (prefix `yob-follow-up-`) | Purpose |
| --- | --- |
| `converted-leads` | Converted Lead Links |
| `deal-parents` | Active deal parents |
| `lead-parents` | Active unconverted lead parents |
| `parents` | Unified active lead/deal parents |
| `q-tasks` | Follow-up tasks and flags |
| `dated-summary` | Dated follow-ups by parent |
| `parent-coverage` | Next-action coverage |

Important existing business contracts: active parents only (Open/Ongoing; converted leads excluded); open tasks are Backlog/Todo/In Progress; typed follow-ups are Follow-up/Call/Meeting/Demo/Email. Overdue is deadline passed (all-day dates before today, timed due timestamp before now). Due Today includes Overdue Today; Upcoming means due after today. Overdue Leads/Deals count distinct parent keys, not task rows. No Planned Next Action is active parent with zero open dated follow-ups. Uncontacted means no recorded first response or outbound/manual contact, not proof of no actual contact. Undated and unknown-type tasks are data-quality issues. All these rules are frozen. Awaiting Response was deliberately omitted; do not add it.

## Scope and frozen contract

Allowed: native presentation keys, semantic number/series colors, number formatting, native text headings, grid placement, supported table formatting/width/wrap, exactly two new native charts using existing `q-tasks`, and new links for those charts. Increase root `modified` for standard import.

Preserve all seven complete query objects exactly. Keep every existing chart ID, type, title, description/info, query reference, reading ID, business filter, measure, dimension, sort, limit and aggregation. Retain all 18 original charts and dashboard cells. Preserve all seven existing filters, labels, defaults, links and filter semantics, standard metadata, access and permissions. Do not introduce new fields, queries, raw SQL, data, custom frontend code, role changes or other dashboards. If the local baseline differs materially, report the discrepancy instead of silently replacing it or fixing unrelated issues.

## Implementation

### 1. Inspect and baseline

Confirm target path, current branch and its scoped Git status. Read the actual local workbook and inventory chart IDs, queries, filter links, chart readings and placements. Store a private baseline. Read locally installed Insights source for native chart configuration, responsive breakpoints, grid width, minimum sizes and Number cell height rules. No build or migration is needed for these checks.

### 2. Native visual styling

Use existing `number_column_options` entries, preserving `info` and all non-presentation keys. Apply these static number text colors (not custom backgrounds):

| Existing KPI | Color |
| --- | --- |
| Overdue Follow-ups | `#DC2626` |
| Overdue Today | `#DC2626` |
| Due Today | `#D97706` |
| Upcoming Follow-ups | `#2563EB` |
| Overdue Leads | `#DC2626` |
| Overdue Deals | `#DC2626` |
| Uncontacted Leads | `#D97706` |
| No Planned Next Action | `#D97706` |
| Undated Follow-ups | `#D97706` |
| Untyped Open Tasks | `#D97706` |

Keep counts as integers, monetary amounts in INR with existing table formatting. The colors communicate metric category, not conditional severity; zero may retain the same static color. Do not fake dynamic thresholds. No arbitrary targets, progress bars, sparkline or historical trends: current task flags are not historical snapshots. Never stack or sum overlapping Due Today/Overdue Today/Overdue counts as if mutually exclusive.

- **Overdue by Priority** (Row): use red/orange series coloring as supported; keep High/Medium/Low/Not recorded priority ordering and existing tooltip. Do not invent per-category color configuration. Enable native data labels if readable.
- **Overdue by Activity Type** (Row): use a red series and readable count labels. Preserve measure, sort and filters.
- **Task Assignee Follow-up Summary**: conditional formatting for positive `Overdue` and `Overdue Today` counts (red); positive `Undated` (amber). Due Today is not necessarily overdue; use a restrained visual treatment. Do not aggregate overlapping columns into a total.
- **Overdue Priority Action Queue**: use native formatting on displayed Priority, Calendar Days Overdue, Timed Hours Overdue when supported; High priority red, Medium amber. Timed overdue today can have zero calendar days and zero whole elapsed hours; do not interpret that as not overdue. Preserve null timed hours for all-day tasks.
- **Due Today and Upcoming Queue**: highlight `Overdue Today = 1` and supported Priority labels. Do not label every due-today task overdue.
- **Follow-up Input Exceptions**: highlight positive `Missing Due Date` and `Missing or Unknown Type` flags. Keep zero neutral. Do not treat missing dates as zero or remove untyped/undated records.
- **Uncontacted Lead Queue** and **No Planned Next Action Queue**: preserve all columns and limits; use supported sticky identity columns, text wrapping, reasonable widths and selective amber attention formatting if useful. Avoid coloring helper fields such as Priority Rank. Do not hide required fields, alter ordering or change table semantics.

Use native `conditional_formatting` formats and accepted color/operator/column descriptors from installed source. Formatting rules must target actual displayed columns (not guessed field names). Avoid unsupported row-wide coloring. Use native sticky columns and text wrap only if supported. Retain existing descriptions <=140 characters.

### 3. Add exactly two native visuals (no new queries)

Both charts use `yob-follow-up-q-tasks` and chart filter `is_overdue = 1`. They count overdue tasks, not distinct lead/deal parents. Preserve all existing charts.

1. `yob-follow-up-overdue-parent-distribution` — **Donut**, title `Overdue Follow-ups by Parent Type`. Dimension `parent_type` (CRM Lead/CRM Deal); value `COUNT DISTINCT(task_id)`. Use native `label_column`, `value_column`, inline labels if supported/legible, native legend and palette. No fake per-slice colors. This shows distribution of overdue *tasks*; the values may exceed distinct Overdue Leads and Overdue Deals. Description must clarify that distinction.
2. `yob-follow-up-overdue-by-assignee` — **Row**, title `Overdue Follow-ups by Assignee`. Dimension stable `assigned_to`; `COUNT DISTINCT(task_id)` as `Overdue Tasks`, red series, descending by count, ascending ID tie-break if supported. Include `MIN(assignee)` as readable tooltip where supported, retaining stable assignee identity (do not merge people with same display name). Use native readable labels if possible without changing queries. Preserve Unassigned. Keep the existing assignee summary table for full details.

Use unique IDs, native chart schemas, matching workbook reference, appropriate positive limits (matching current aggregate charts where practical), concise descriptions and unique layout cell IDs. New charts link to all seven existing filters exactly as the existing Overdue by Priority chart does. In the current export:

| Existing filter label | Q_TASKS column | Original link count | After both new charts |
| --- | --- | ---: | ---: |
| Parent Owner | `salesperson` | 18 | 20 |
| Parent Type | `parent_type` | 18 | 20 |
| Parent Stage | `parent_stage` | 18 | 20 |
| Task Assignee (Tasks) | `assignee` | 14 | 16 |
| Task Status (Tasks) | `task_status` | 14 | 16 |
| Priority (Tasks) | `priority` | 14 | 16 |
| Due Date (Scheduled Tasks) | `due_day` | 11 | 13 |

Use existing link syntax `` `yob-follow-up-q-tasks`.`column` ``. Copy the actual local filter labels/defaults; append only the new chart links. Never link Task Assignee, Task Status, Priority or Due Date to the four parent-level charts: No Planned Next Action, No Planned Next Action Queue, Uncontacted Leads, Uncontacted Lead Queue. Due Date must also remain unlinked from Undated Follow-ups, Untyped Open Tasks and Follow-up Input Exceptions. This prevents a filtered-away task or missing date from yielding misleading coverage/quality counts. Do not add territory/industry filters.

### 4. Compact layout and interaction

Set `vertical_compact_layout: 1`. Use native text items (`type: "text"`, `text`, valid layout) for section headings and concise explanatory notes, if supported by installed version. Use the real grid (reference 20 columns), automatic Number card heights and supported responsive placements. Preserve all existing cell identities and reading IDs. Ensure no overlaps, off-grid placements, clipping or unnecessary gaps. Wide layouts should show 4-5 readable KPI cards per row where space permits; smaller breakpoints show 1-2 cards per row and full-width charts/tables.

Suggested layout order (all originals retained):

| Section | Contents |
| --- | --- |
| Filters | Existing parent filters, followed by existing task filters |
| Follow-up overview | Overdue Follow-ups, Due Today, Overdue Today, Upcoming Follow-ups |
| Opportunities requiring attention | Overdue Leads, Overdue Deals, Uncontacted Leads, No Planned Next Action |
| Overdue analysis | Overdue by Priority + new parent-type donut; Overdue by Activity Type + new assignee chart |
| Workload and action queues | Task Assignee Follow-up Summary; Overdue Priority Action Queue; Due Today and Upcoming Queue |
| Coverage and outreach | Uncontacted Lead Queue; No Planned Next Action Queue |
| Input quality | Undated Follow-ups, Untyped Open Tasks, Follow-up Input Exceptions |

Keep the parent-vs-task filter distinction visible. Add a short native note that Due Today includes Overdue Today, and parent-level coverage ignores task-specific filters; use existing KPI descriptions for detail. Use native linked filters, tooltips, drill-down and chart-local interaction. Do not promise universal chart-click cross-filtering, custom icons/backgrounds, new buttons or pixel-identical ERPNext Desk cards. No custom frontend or unsupported JSON keys.

### 5. Save and verify offline

Only edit the target JSON, retaining its serialization style and minimizing unrelated changes. Set root `modified` to current valid Asia/Kolkata timestamp newer than baseline; do not write DB timestamps or touch other metadata.

Run focused static validation with temporary scripts outside the repo:

- JSON parses. Deep-compare all seven queries before/after. Compare every original chart after excluding only explicitly allowed presentation keys. Verify existing measures, filters, IDs, query refs, reading IDs, descriptions, limits, order and dimensions remain identical. Original filter link maps and defaults must be preserved exactly except the two new links each.
- Reference baseline 18 charts -> 20 final (10 Number, 4 visual charts, 6 Table), 7 unchanged builder queries, one dashboard, seven filters. Verify all original cells retained, new native text/visual cells valid, unique IDs, references, field availability, valid description lengths and all supported breakpoint placements. If local baseline differs, report actual baseline; do not erase valid local modifications.
- New visuals use existing task query only, exact overdue flag and distinct task counts. Verify all new filter links resolve. Explicitly assert the four parent-level charts never gain task-specific links, and the three additional quality charts never gain due-date links. No SQL or unsupported keys added.
- Check the private baseline for intervening target edits before writing. Run `git diff --check -- <target-path>` and inspect target-only diff. Do not fail or attempt cleanup merely because D01/D02 or unrelated files changed concurrently. If a presentation feature is unsupported, omit it and report the limitation rather than modifying core or adding custom code. No live verification claims.

## Native source references

Installed source is final authority; reviewed version references:

- [Chart schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts), [Number chart form](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/NumberChartConfigForm.vue), [number adapter and cell height](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/number.ts), [axis adapter](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/axis.ts)
- [Workbook dashboard item schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/workbook.types.ts), [compact layout](https://github.com/frappe/insights/blob/4684507/frontend/src2/dashboard/builder.ts)
- [Table formatting UI](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/TableChartConfigForm.vue), [rule schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/query/components/formatting_utils.ts)
- [Standard import](https://github.com/frappe/insights/blob/4684507/insights/standard.py), [feature inventory](https://github.com/frappe/insights/blob/4684507/docs/features.md)

## Acceptance criteria

- [ ] Only D03 JSON edited by this session. No interference with D01/D02, staging, services or unrelated files.
- [ ] Seven original queries and eighteen original chart semantics unchanged; two new native overdue visuals using existing Q_TASKS.
- [ ] Existing seven filters, defaults and links preserved. All new links valid. Parent-level and due-date-exempt metrics retain their independent scope.
- [ ] Compact responsive layout, semantic KPI/series colors and useful native conditional formatting; no misleading totals, fake trends or custom UI code.
- [ ] JSON, scoped semantic diff, reference/layout checks and `git diff --check` pass; timestamp updated.
- [ ] No build, migration, database writes, restart or push.

## Resource management and parallel-safe Git handoff

This is static JSON work. Do not start Bench, Redis, browsers, build processes or other services. Do not stop shared/user-owned/session-owned processes from another task. Remove only your own temporary files; report any of your task-owned processes left running.

After successful static verification, create a local task-only commit if safe. Confirm target had no pre-existing staged/unstaged changes that would be swept into it, and no conflicting edit. Use a path-specific commit from app repository root:

```bash
git commit --only -m "style: refine follow-up dashboard presentation" -- yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json
```

Do not stage other paths or disturb the shared index. Git locking serializes commits; never bypass locks. If another session holds a lock, retry after it releases or report pending. Verify the actual returned commit includes only the allowed target, not whichever commit happens to be HEAD later. If the target was dirty at start, isolation is uncertain, or a safe scoped commit cannot be made, leave the task changes uncommitted and report why. Never push.

## Implementation report and exact next handoff

Return a concise report in the Codex final response only (no project report file): actual branch/target path, before/after query/chart/item/filter-link counts, visual changes, static checks and results, timestamp, local commit hash or precise reason pending, unsupported options/blockers, confirmation that other sessions' files/staged work/processes were not touched. State that actual Insights rendering is pending. Stop; do not advance to another dashboard.

After all three independent sessions complete, the owner reviews reports/diffs and runs one `bench --site crm-demo.localhost migrate` from bench root. The owner reloads and checks D03 KPI parity at the same as-of time and filters, drill-down, responsive layout, colors, new charts, task filter behavior, due-today/overdue-today overlap, and coverage/quality filter exemptions. No automatic migration or runtime changes are authorized for this task.
