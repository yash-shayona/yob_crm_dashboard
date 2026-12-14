# D02-UI — Sales Pipeline Dashboard: native Insights beautification

## Objective

Improve the existing Sales Pipeline dashboard using the same compact, restrained, semantic-color design language as D01-UI (Business Owner). This is a presentation-only task. Preserve the business logic, filters, and existing reports. The owner will migrate and check the live UI after all dashboard tasks finish.

## Mandatory parallel-session isolation

**Other Codex sessions are independently implementing D01-UI (Business Owner) and D03-UI (Follow-up). You own only D02-UI. Do not inspect, coordinate, repair, overwrite, stage, commit, revert, or otherwise interfere with their task files or changes. Do not wait for those tasks to finish; your design is self-contained.**

- The local repository may be dirty and its HEAD may advance during your work. Changes to other files are expected, not a reason to reset or clean the worktree. Do not use a whole-repository diff as a requirement that other files remain unchanged.
- Confirm the current branch and exact target; never switch branches, create/switch worktrees, pull, merge, rebase, reset, stash, clean, or restore other files. Work only on your target JSON. Do not modify shared scripts, configuration, documentation, or generated assets.
- Keep a private baseline of your own target, check for concurrent changes to it before saving, and stop/report if another session appears to be editing the same target. Use temporary files with unique names outside the repository. Never overwrite another session's work or temporary files.
- Do not start, stop, or restart any shared services, run migration/build/cache-clear, or write to the database. Other sessions may be running their own tools.
- Do not use `git add .`, `git add -A`, `git commit -a`, or an unscoped commit. See the scoped commit rules below. Never remove a Git lock file; if another session holds the lock, retry only after the lock is released, or report the commit as pending.

## Context and source of truth

- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`. Expected bench `/home/frappe/frappe-bench`, site `crm-demo.localhost`.
- **Only permitted project file**, relative to the app repository root:
  `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json`
- Workbook `yob-sales-pipeline`; dashboard `yob-sales-pipeline-sales-pipeline`.
- Reference export inspected: `yob_sales_pipeline.json`, 2 native builder queries, 6 Number charts, 2 Row charts, 6 Table charts (14 charts total), and 3 dashboard filters. The actual current local JSON is authoritative; do not replace it with an old export. The reference documentation `02-sales-pipeline-dashboard-reference.md`, if present, is read-only.
- Expected Insights 3.51.0 (reviewed commit `4684507`). Confirm native configuration and the locally installed grid/card layout implementation before editing. Do not upgrade anything.
- Existing query IDs: `yob-sales-pipeline-q-pipeline` (Q_PIPELINE - Current Deals) and `yob-sales-pipeline-linked-quotations` (Q_LINKED_QUOTATIONS - Submitted by Deal). All existing measures are based on Q_PIPELINE. Active status type is Open/Ongoing, On Hold separate, Won/Lost excluded. Expected Value means valid positive INR estimate; Weighted Value uses stored probability. Average Deal Value averages known positive INR estimates only. None of these rules may change.

## Scope and frozen contract

**Allowed:** native presentation configuration, chart series colors, compact number formatting, native text headings, cell layout/size, conditional table formatting, and the two additional native visual charts defined below using the existing Q_PIPELINE query. Add only the new charts' links to the existing filters. Increase root `modified` for standard import.

**Preserve:** both complete query objects exactly; all 14 existing chart IDs, types, query references, reading IDs, titles, descriptions/info, measures, filters, sorting, limits, row/column dimensions and aggregation semantics. Preserve all 3 existing filters and every existing link/default. Preserve dashboard/workbook IDs, standard status, access settings and permission behavior. All original cards and reports stay on the dashboard.

**Forbidden:** changing D01 Business Owner, D03 Follow-up, any other dashboard or project file; changing data, field definitions, demo fixtures, CRM/ERPNext/Insights/Frappe core, hooks, roles, access, custom CSS/JS/Vue/Python, SQL, new queries, fake history/targets, package installs, migration, build, cache clear, restart, deployment, push, and unrelated fixes. Do not edit via the live UI or database. If an unexpected baseline differs materially from the reference, preserve it and report the blocker; do not restore the older export.

## Implementation

### 1. Inspect the existing target

Run read-only Git status/branch checks scoped to this task as appropriate. Confirm the file path and inventory all queries, charts, filter links and layout items. Save an in-memory or private temporary copy of the target for comparison. Inspect local Insights source for supported configuration, breakpoints, grid width, minimum sizes and Number cell height rules.

### 2. Apply native KPI and chart styling

Use the existing `number_column_options` entries, preserving their `info` and other keys. Apply static number text colors (not unsupported custom card backgrounds):

| Existing KPI | Color | Meaning |
| --- | --- | --- |
| Active Deals | `#2563EB` | Pipeline |
| Active Pipeline Value | `#2563EB` | Gross opportunity value |
| Weighted Pipeline Value | `#7C3AED` | Probability-adjusted value |
| On Hold Deals | `#D97706` | Held opportunities |
| On Hold Value | `#D97706` | Held opportunity value |
| Deals with Missing Inputs | `#DC2626` | Data-quality attention |

Use native `number_formats[measure_name]` compact formatting (`shorten: true`, typically one decimal, existing INR prefix) for currency KPI cards and chart series/axes. Keep count KPIs integer and detailed tables unshortened. Do not change numeric values, currency logic, or create a custom lakh/crore formatter. Do not add arbitrary progress bars, targets, comparisons or sparklines to current-snapshot metrics; no historical pipeline snapshot data has been established.

- **Pipeline Value by Stage** (existing Row): Expected Value blue, Weighted Value purple via verified native `y_axis.series[].color` arrays. Retain grouped, non-stacked bars, stage order, existing measures and tooltip. Do not stack expected and weighted values, as they are related rather than additive.
- **Active Deals by Stage** (existing Row): blue series, native count labels where legible. Preserve stage order and tooltip.
- **Missing Pipeline Inputs by Stage**: native conditional formatting for positive issue counts, including Affected Deals, Missing / Zero Estimate, Invalid Probability, Missing Closure Date, Missing Owner, Non-INR / Missing Currency, Quote Without Estimate. Zero remains neutral. Do not color Stage Position.
- **Pipeline Input Exceptions**: conditionally highlight Input Issues or invalid Recorded Estimate / Recorded Probability using actual displayed columns and supported rules. Missing values are not zero; do not create a misleading rule. Recorded Estimate is not necessarily INR, so preserve its existing unprefixed display. Inspect the local rule renderer before setting exact column descriptors, mode, operator, and accepted colors.
- **Salesperson-wise Pipeline**, **Stage-wise Pipeline Summary**, **Top 10 Large Open Deals**, **On Hold Deal List**: preserve data, sorting and columns. Use supported sticky columns, sensible column widths and text wrapping only when confirmed and useful. Optional restrained native color scale on comparable positive amounts, not indiscriminate coloring. Do not add unsupported row coloring or hide owner identity.

### 3. Add exactly two native visual charts (no new queries)

Both charts use `yob-sales-pipeline-q-pipeline`, filter `is_active = 1`, and have no creation-date restriction. Keep existing charts intact.

1. `yob-sales-pipeline-stage-distribution` — **Donut**, title `Active Deal Distribution`. Group `status` and count distinct `deal_id` (not expected value). Native `label_column`, `value_column`, legend and inline labels where supported/legible. Show all active stage categories within native slice limits; use a native Others grouping if necessary, rather than hardcoding the demo stages. Follow native donut ordering/palette; do not invent per-slice color config or call this a historical conversion funnel.
2. `yob-sales-pipeline-value-by-owner` — **Row**, title `Pipeline Value by Salesperson`. Group by stable `deal_owner` (use readable owner labels where native behavior supports it without merging different users with the same name), with `SUM(expected_value)` and `SUM(weighted_value)` as two grouped, non-stacked series, blue/purple. Native tooltip can show `MIN(salesperson)` and count distinct deal IDs if supported. Sort Expected Value descending, use compact INR formatting, and keep the existing owner summary table for full names, IDs and averages.

Use supported native chart schemas, unique stable IDs, matching workbook reference, concise descriptions <=140 characters, and new dashboard cell IDs. Add both charts to all three existing filters with the appropriate existing link syntax:

- Salesperson: `` `yob-sales-pipeline-q-pipeline`.`salesperson` ``
- Deal Stage: `` `yob-sales-pipeline-q-pipeline`.`status` ``
- Expected Closure Date: `` `yob-sales-pipeline-q-pipeline`.`expected_closure_date` ``

Original links stay unchanged. In the reference, Salesperson and Deal Stage each link to 14 charts, Expected Closure Date to 11; the 3 quality widgets intentionally ignore closure date. After two new charts, expect 16/16/13 links, respectively. Never add date links to those quality widgets or change default filters. No Territory/Industry filters.

### 4. Compact, interactive layout

Set `vertical_compact_layout: 1` and use native text items (`type: "text"`, `text`, valid layout) for short section headings if supported. Match the locally installed grid (reference: 20 columns) and Number card automatic heights. Provide explicit supported responsive placements; on narrow screens use 1-2 cards per row and full-width charts/tables where required. Keep all old chart cells and reading IDs, reposition only. No overlapping cells, off-grid placements, or arbitrary CSS.

Suggested order, with widths adjusted to fit actual titles:

| Section | Contents |
| --- | --- |
| Filters | Existing Salesperson, Deal Stage, Expected Closure Date |
| Pipeline overview | Active Pipeline Value, Weighted Pipeline Value, Active Deals; On Hold Value, On Hold Deals, Deals with Missing Inputs |
| Stage analysis | Pipeline Value by Stage (grouped bars), Active Deal Distribution (donut); Active Deals by Stage, Stage-wise Pipeline Summary |
| Salesperson analysis | New Pipeline Value by Salesperson, existing Salesperson-wise Pipeline table |
| Opportunities to act on | Top 10 Large Open Deals; On Hold Deal List |
| Data quality | Missing Pipeline Inputs by Stage; Pipeline Input Exceptions |

Use native tooltips, linked dashboard filters, drill-down and local chart controls. Do not promise arbitrary chart-click cross-filtering, custom card icons, progress unrelated to targets, custom buttons, or identical ERPNext Desk visuals. Do not implement a separate frontend.

### 5. Save and verify offline

Only edit the allowed JSON. Preserve native serialization and minimize unrelated diff noise. Set root `modified` to the current valid Asia/Kolkata timestamp, newer than the prior value; leave other root metadata intact. The owner will migrate later; do not update live DB timestamps.

Run focused static verification (temporary scripts outside the repo only):

- JSON parses; complete `queries` map is semantically identical before/after. Existing charts remain identical after excluding only explicit permitted presentation keys. Every original measure, business filter, order, limit, description, reading, existing link, ID, and chart type preserved.
- Expected final count: 2 unchanged builder queries; 16 charts (6 Number, 4 visuals, 6 tables); 1 dashboard; 3 filters; all existing and new cells present. Validate unique IDs, references, new query fields, filter links, descriptions, layout sizes and no overlaps at each supported breakpoint. Confirm no new SQL or unsupported config.
- Verify target against the baseline immediately before writing and confirm only the intended change to your target. Run `git diff --check -- <target-path>` and inspect the scoped diff. Do not fail or attempt cleanup because other sessions have changed unrelated files. If a native visual option is unsupported, omit it and report the limitation rather than adding custom code. Do not claim live verification.

## Native source references

Inspect the installed version as final authority. Reviewed version links:

- [Chart configuration schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts)
- [Number chart form](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/NumberChartConfigForm.vue), [number card sizing and formatting](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/number.ts), [axis adapter](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/axis.ts)
- [Dashboard item schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/workbook.types.ts), [compact layout](https://github.com/frappe/insights/blob/4684507/frontend/src2/dashboard/builder.ts)
- [Table formatting form](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/TableChartConfigForm.vue), [formatting rule schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/query/components/formatting_utils.ts)
- [Standard workbook import](https://github.com/frappe/insights/blob/4684507/insights/standard.py), [feature inventory](https://github.com/frappe/insights/blob/4684507/docs/features.md)

## Acceptance criteria and parallel-safe Git handoff

- [ ] D02 JSON only edited by this task; no interference with D01/D03 or unrelated changes.
- [ ] Both queries and all 14 original chart semantics preserved; two native visuals added using Q_PIPELINE only.
- [ ] Existing three filter defaults/links preserved; new links valid; quality widgets still independent of closure-date filter.
- [ ] Compact responsive layout, semantic colors, native conditional formatting, no unsupported UI config or fake trends.
- [ ] Static JSON/reference/semantic/layout checks pass, root timestamp increased and scoped diff check passes.
- [ ] No build, migration, database writes, restarts or push.

**Resource management:** No Bench, Redis, browser, emulator, build or test services need to be started for this static task. Do not stop shared or other-session processes. Remove only your own temporary files; report any task-owned processes left running.

**Git:** After successful verification, make a local task-only commit if safe. On a shared branch/worktree, first confirm your target had no pre-existing uncommitted/staged changes that would be swept into the commit and no conflicting edit. Use an explicit path-only commit (from repo root, `git commit --only -m "style: refine sales pipeline dashboard presentation" -- yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json`). Do not stage other paths, change shared staging state intentionally, or use `git commit -a`. Git locking serializes concurrent writes; do not bypass locks. Verify the actual returned commit contains only the target path, not whatever happens to be HEAD when another session commits. If isolation is uncertain, the target was already dirty at start, or locking prevents a safe commit, leave task changes uncommitted and report the exact reason. Never push. Preserve all unrelated staged/unstaged work.

**Implementation report:** Return in the Codex final response only (no project report file): target path/branch, original and final query/chart/item/filter counts, visual changes, tests actually run and results, timestamp, commit hash or reason pending, unsupported options/blockers, and confirmation that other sessions' files/processes were not touched by this task. Explicitly state live migration/rendering is pending. Stop; do not advance to D01, D03 or D04.

**Owner handoff:** Once all three independent sessions finish, owner reviews their reports/diffs and runs one `bench --site crm-demo.localhost migrate` from bench root (not Codex). Reload and verify D02 KPI parity using same filters/as-of time, responsive layout, colors, new charts, Salesperson/Stage/Closure Date filtering, and date-independent data-quality widgets. No automatic live changes are authorized here.
