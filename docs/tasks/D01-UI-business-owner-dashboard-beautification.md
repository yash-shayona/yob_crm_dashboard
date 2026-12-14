# D01-UI — Business Owner Dashboard: native Insights beautification

## Objective

Improve the existing Business Owner dashboard's visual presentation using only supported Frappe Insights v3.51.0 workbook configuration. Make it compact, executive-friendly, colorful where meaningful, and easy to explore. **This is a presentation-only task. Do not fix, refactor, or extend anything else.** The owner will run migration and verify the live UI after delivery.

## Context and source of truth

- Custom app: `yob_crm_dashboard`; module: `YOB CRM Dashboard`.
- Expected bench: `/home/frappe/frappe-bench`; expected site: `crm-demo.localhost`. Confirm actual working directory, branch, app, and target file first. Never switch branch or site automatically.
- **Only permitted project file to edit**, relative to the app repository root:
  `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_business_owner/yob_business_owner.json`
- Existing standard workbook ID: `yob-business-owner`; dashboard ID: `yob-business-owner-business-owner`.
- Reviewed reference export has 13 native Query Builder queries, 24 Number charts, 2 existing visual charts and 6 existing tables (32 charts total). The owner's current local JSON is authoritative; do not replace it with an older downloaded export. The owner already removed Territory and Industry filters, leaving Salesperson. Verify this before editing; if unexpected drift affects the plan, report it rather than restoring older content.
- Target Insights version: 3.51.0, previously verified commit `4684507`. Inspect the locally installed Insights implementation before writing configuration. Do not upgrade dependencies/apps.
- Existing documentation: `01-business-owner-dashboard-reference.md`, if available in the project. Read only; this task must not edit documentation or any other repository file.

## Frozen scope and constraints

**Allowed:** native chart presentation config, dashboard cell placement and compact layout, native rich-text section headings, and exactly two additional visual charts described below that reuse the existing `Q_DEALS` query. Add links for those charts to the existing Salesperson filter. Refresh the workbook root `modified` timestamp so the standard import recognizes the update.

**Preserve unchanged:** all 13 query objects (including their operations, flags, source, IDs, and formulas); all 32 existing chart IDs, chart types, query references, titles, descriptions/info, measures, business filters, sorting, limits and table dimensions; existing dashboard/workbook IDs and standard status; Salesperson filter's existing settings and links; permissions/visibility/Run as Owner; all underlying records, custom fields, hooks, fixtures and other dashboards. Keep all existing cards and tables accessible on the same dashboard. Do not reintroduce Territory/Industry.

**Forbidden:** modifying Sales Pipeline or Follow-up dashboard, Dashboard 04, adding custom fields/roles/DocTypes, changing any metric semantics, adding raw SQL, new queries or Python/JS/CSS/Vue code, modifying Insights/Frappe/CRM core, fake trend data, unsupported config fields, package install, build, migration, cache clear, database writes, restarts, deployment, push, and unrelated cleanups. Do not run `bench migrate`; the owner will do this. Do not edit the workbook through the live UI or database.

## Implementation

### 1. Inspect and establish baseline

- Run read-only `git status --short`, `git branch --show-current`, inspect the exact workbook file and the installed Insights version/source. Do not reset, stash, overwrite, or discard user changes.
- Parse the current JSON, inventory query/chart/dashboard IDs, filter links, number readings and layout items. Keep a baseline copy in memory or outside the repository for semantic comparison; no backup files in the repo.
- Confirm 20-column grid, actual breakpoints, allowed item sizes and native Number card height calculation. Adapt geometry to the installed source; do not force undersized cards or overlap cells.

### 2. Apply consistent native presentation

Use the existing `number_column_options` entries, preserving their `info` and all unrelated keys. Set static reading `color` by business meaning (not conditional card backgrounds):

| Color | Meaning | Existing cards |
| --- | --- | --- |
| `#2563EB` | Pipeline | Active Pipeline Value, Active Deals |
| `#16A34A` | Confirmed business | Confirmed Business This Month, Won Deals This Month, Win Rate This Month |
| `#7C3AED` | Forecast | Expected Orders Next Month, Gross Forecast Next Month, Forecast Deals Next Month |
| `#D97706` | Pending / hold / attention | On Hold Value, On Hold Deals, Pending Quotation Value, Pending Quotations, Deals with Pending Quotations, Uncontacted Leads |
| `#DC2626` | Risk / overdue / lost / expired / exceptions | Revenue at Risk, Deals at Risk, Overdue Leads, Overdue Deals, Lost Value This Month, Lost Deals This Month, Expired Quotation Value, Expired Quotations, Quotation Data Exceptions |
| Neutral default | Supporting count | Closed Outcomes This Month |

- Use `number_formats[measure_name]` with `shorten: true` and an appropriate decimal precision (e.g. 1) for currency **KPI cards and chart axes/series**; keep the existing INR prefix and actual numeric values. Use native K/M/B format, not a custom lakh/crore converter. Keep count cards integers and detailed table currency amounts unshortened. Preserve the existing percent format and precision.
- Win Rate This Month already uses a fractional ratio formatted as `percent`. Enable its native `number_column_options[0].progress = true`, with green `progress_color`; do not add a fake target or rescale the expression. A missing denominator must remain N/A.
- Existing Active Pipeline by Stage (Row): blue native `y_axis.series[].color` array; retain current stage order, filters, measure and tooltip. Turn on native value labels only where legible.
- Existing Confirmed Business by Month (Line): green series, native `y_axis.show_area = true`, data points in the correct supported config location. Preserve month grain, valid Won filter, confirmed value, and chronology. Do not add misleading prior-period comparisons or sparklines to current-snapshot cards.
- Use native table conditional formatting for the existing **Top 10 At-Risk Deals by Value** (`Risk Level`: High red, Medium amber, Low neutral/amber; or verified equivalent), **Overdue Follow-up Queue** (High priority red / Medium amber), **Deal Data Quality by Status Type** (numeric issue counts greater than zero red or amber), and **Pending and Expired Quotation Queue** (expired status red if an appropriate output column exists). Inspect actual displayed column names and types first. Native rules must target the rendered column/measure, not blindly the query's raw field. Add only rules that the installed renderer supports. Preserve existing rows, sort, filter, limit and exact monetary values. Avoid blanket color scales that misrepresent normal zero/missing data.

### 3. Add two native visual charts, no new queries

- `yob-business-owner-deal-status-distribution`: **Donut**, title `Current Deal Status`, source `yob-business-owner-q-deals`, group by the existing `status_type`, count distinct `deal_id`, all current deals. Use actual status types (Open and Ongoing remain separate; On Hold, Won, Lost, Unknown if present). Use native legend/palette and inline labels where legible. Do not claim custom slice colors are supported unless verified; no query change to merge statuses. Do not interpret all-time current status as a month's win rate.
- `yob-business-owner-active-pipeline-by-owner`: **Row/Bar**, title `Active Pipeline by Owner`, same source. Filter `is_active = 1`; group by stable `deal_owner` (including Unassigned), sum `expected_value`; show readable salesperson name in a native tooltip (`MIN(salesperson)`) if supported. Keep owner identity distinct even if two users share the same name. Sort by value descending, use blue/purple series and compact INR formatting. This is an extra visualization, not a replacement for Owner Performance table.
- Follow existing native chart object shape, with unique stable names/sort order/layout IDs, supported chart config, description at most 140 characters, and `workbook` reference. Link both to existing Salesperson filter as `` `yob-business-owner-q-deals`.`salesperson` ``. Do not modify old links. Preserve standard workbook permission behavior. Expected total after addition: 34 charts (24 KPI cards, 4 visuals, 6 tables); 13 queries unchanged.

### 4. Compact executive layout

Set dashboard `vertical_compact_layout: 1`. Use native `type: "text"`, `text` and layout objects for simple section headings, only if supported by the local version. Use a clean 20-column desktop grid (four 5-column KPI cards across where width permits; two 10-column visuals; full-width detailed tables). Preserve every existing chart cell and its `reading` ID. Generate explicit responsive placements matching supported breakpoints, typically 2 cards across on `sm`, full-width charts/tables/headings; allow one card across where labels need more room. Use supported minimum height, especially for the progress card. Do not shrink text with custom CSS. No empty spacer rows or overlapping cells.

Arrange sections in this order:

1. **Salesperson filter** (only existing filter).
2. **Business overview:** Active Pipeline Value, Confirmed Business This Month, Expected Orders Next Month, Revenue at Risk. Second row: Active Deals, Won Deals This Month, Deals at Risk, Win Rate This Month.
3. **Business trends:** existing Active Pipeline by Stage and Confirmed Business by Month side by side; then new Current Deal Status donut and Active Pipeline by Owner side by side. Keep drill-down and tooltip behavior native.
4. **Attention required:** Overdue Leads, Overdue Deals, Uncontacted Leads, Expired Quotations; then Top 10 At-Risk Deals by Value and Overdue Follow-up Queue, followed by Uncontacted Lead Queue.
5. **Forecast and sales outcomes:** Gross Forecast Next Month, Forecast Deals Next Month, Lost Value This Month, Lost Deals This Month, Closed Outcomes This Month; Owner Performance table.
6. **Quotation and held opportunities:** Pending Quotation Value, Pending Quotations, Deals with Pending Quotations, Expired Quotation Value, On Hold Value, On Hold Deals; Pending and Expired Quotation Queue.
7. **Data quality:** Quotation Data Exceptions and Deal Data Quality by Status Type.

This accounts for all 24 existing KPI readings and all 6 detail tables. Use static semantic accents, restrained labels and practical table heights. Exact native controls are sufficient; do not attempt to clone custom card icons, backgrounds, inline drill-down panels, tabs, or global chart-click cross-filter behavior shown in a concept mockup. The native Salesperson filter, chart tooltips, chart drill-down and local card controls are the intended interactions.

### 5. Save and validate offline

- Update only the allowed JSON and root `modified` to a new valid local/site timestamp strictly newer than the existing export; use the site timezone (Asia/Kolkata). Do not change creation, name, owner or other metadata. Preserve readable native JSON serialization and minimize diff noise. Do not alter the live database to force import.
- Parse both before/after JSON; assert semantic equality of the complete `queries` map. Confirm every old chart ID/measure/filter/order/limit/description/reading and old filter link survives unchanged, except explicitly allowlisted visual fields. Compare old charts after stripping only those visual keys. Check new charts and filter links reference existing query columns. Verify 34 chart definitions, one dashboard, 13 builder queries, unique chart/item IDs, all required items, no collisions or out-of-grid placements at desktop and mobile, supported text item shape and <=140-character chart descriptions.
- Run focused JSON syntax and structure checks using an in-memory or temporary script; do not create permanent test scripts. `git diff --check` and inspect the full task diff. Verify no unrelated files changed. If native config cannot be confirmed, omit the unsupported styling and report the exact limitation; do not modify core or add a workaround.

## Native implementation references

Use local source as final authority; the links below are the reviewed version:

- [Chart configuration schema](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts)
- [Number chart options](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/NumberChartConfigForm.vue) and [number adapter / progress / height](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/number.ts)
- [Axis adapter](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/axis.ts)
- [Dashboard item types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/workbook.types.ts) and [compact layout builder](https://github.com/frappe/insights/blob/4684507/frontend/src2/dashboard/builder.ts)
- [Table formatting form](https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/components/TableChartConfigForm.vue) and [rule types](https://github.com/frappe/insights/blob/4684507/frontend/src2/query/components/formatting_utils.ts)
- [Standard workbook import](https://github.com/frappe/insights/blob/4684507/insights/standard.py), [workbook restoration](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py), [native feature inventory](https://github.com/frappe/insights/blob/4684507/docs/features.md).

## Acceptance and handoff

- [ ] Only Business Owner JSON changed; no other app or repository files touched.
- [ ] All 13 queries and 32 existing chart semantics preserved; two new native visual charts only.
- [ ] Original Salesperson filter retained, existing links unchanged, new links valid; no Territory/Industry.
- [ ] Compact, coherent desktop/mobile layout; all original readings and reports retained; no overlap.
- [ ] Color/format/progress/area/conditional rules grounded in installed source; no fabricated data or targets.
- [ ] JSON and semantic regression checks pass; timestamp increased; `git diff --check` passes.
- [ ] No migration, build, server operation, DB writes, or push performed.

Resource management: this is static file editing; do not start Bench, Redis, browser, build workers, emulators or other services. Reuse any necessary existing read-only context. Remove task-owned temporary files, leave user-owned processes untouched, report any task-owned resources left running.

Git: after successful static verification, create a local commit containing only the task-related JSON changes, e.g. `style: refine business owner dashboard presentation`. Preserve pre-existing changes and staged work. If the target already has unrelated uncommitted changes and task-only staging cannot be safely isolated, leave the file uncommitted and report why; never commit user changes accidentally. Do not push.

Return a concise **implementation report in the Codex final response** (no separate repo report file): exact target path, branch, diff summary, old/new query/chart/item counts, static checks and results, unsupported/omitted config, timestamp, commit hash or reason not committed, and any blockers. State explicitly that live rendering and migration remain pending. Stop after this task.

**Owner's next step (do not run as Codex):** from bench root, run `bench --site crm-demo.localhost migrate`, reload Insights, compare existing KPI values with the pre-change dashboard under the same filter and as-of time, verify section layout, colors, win-rate progress, new charts, salesperson filtering and native drill-down. If the site or actual workbook differs from the expected context, report it before migration. Do not move to other dashboards until the owner approves the design.
