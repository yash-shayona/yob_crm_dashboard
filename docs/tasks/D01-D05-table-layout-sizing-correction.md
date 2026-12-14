# D01-D05 — Dashboard table layout sizing correction (layout only)

## Objective
Increase the visible height of tables in the five existing YOB CRM dashboards so users can read several rows without immediately scrolling. The owner requested compact **KPI cards**, not compact detail tables. This is a presentation-only correction; do not change any dashboard's functionality.

## Current state and source of truth
- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`. Target Insights version: 3.51.0 (reference commit `4684507`). Demo site: `crm-demo.localhost` (owner will verify before migration).
- Dashboards 01–03 have the UI V2 refinements; 04 Sales Performance and 05 Sales Forecast are already created. The owner has confirmed the Forecast horizon result. Do not revisit those implementations.
- Observed issue: Sales Forecast's On Hold Deal List has six rows, but only about one row is properly visible at its current height. Similar undersizing occurs in other dashboards.
- The latest delivered JSONs were inspected: 22 visible table cells across the five dashboards, all full width (`w: 20`). The table height inventory below is a reference, not permission to replace a newer local workbook. Read the actual local files first; preserve any newer user-approved configuration.
- Native behavior: Insights uses a 20-column grid, 22 px per height unit; `cellRulesFor` sizes Number cards automatically from their config and aligns cards in the same row. Tables have no content-based auto-height rule. Responsive layouts can be stored in `layouts.sm`; vertical compaction closes gaps, not table-content sizing.
  - https://github.com/frappe/insights/blob/4684507/frontend/src2/dashboard/grid_placement.ts
  - https://github.com/frappe/insights/blob/4684507/frontend/src2/dashboard/view.ts
  - https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/number.ts
  - Confirm the matching native rules in the locally installed Insights version if available. Do not edit Insights.

## Strict scope — only these five JSON files
From the **app Git repository root**, the expected standard workbook paths are:

```
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_business_owner/yob_business_owner.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_performance/yob_sales_performance.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_forecast/yob_sales_forecast.json
```

Verify paths, workbook names and Git root before modifying anything. Do not create replacement workbooks if a target is missing. Use existing local JSON, never an older downloaded baseline. If the local table inventory differs, record it, size only existing visible table cells in these five workbooks and do not add or restore any widget.

**Allowed JSON changes only:**
1. `dashboards[...].items[...].layout.h` for existing visible `Table` chart cells, and their corresponding existing responsive `layouts.sm.h` (and any existing relevant breakpoint height).
2. `layout.y` / `layouts.<breakpoint>.y` for cells displaced by those height increases. Preserve reading order, grouping, original x and w, and non-table heights. If a breakpoint placement is absent, keep native derived behavior; do not create a new responsive scheme. All inspected table cells are already full width; no width changes needed.
3. Root workbook `modified` timestamp, only when layout changes, to support standard import. Use current Asia/Kolkata time, formatted as existing Frappe timestamps, strictly newer than the prior export timestamp. If a future timestamp or an import conflict prevents safe handling, report it; do not edit the database to force an import.

**Everything else is forbidden.** Preserve query definitions and operations, every chart definition/config, formulas, measures, titles, descriptions, data types, sorts, chart limits, column order, widths, wrapping, formatting/colors, chart/reading IDs, workbook/dashboard identities, chart visibility, filters and their defaults/links, data store/live connection flags, roles/access, native KPI card sizing, chart and text sizes, and `vertical_compact_layout`. No new charts or queries, no hidden chart restoration, no new customization, data changes, code changes, performance optimization, documentation regeneration, dependency upgrades, or cleanup/refactor. No edits to any file outside the five JSONs. Do not change the Forecast default horizon in this task.

## Sizing targets
These are **minimum starting heights in 22 px grid units**, not guarantees of exact visible row counts. Increase rather than shrink: `new_h = max(existing_h, target_h)` for each existing table cell and breakpoint. Use this explicit mapping for the inspected chart titles/IDs (IDs are prefixed with `yob-<workbook>-`). If current titles differ, use existing IDs and table purpose, never rename them. Prefer about 6–8 visible summary rows, 6–10 held rows, 10 top-deal rows and 8–12 action-queue rows at a normal laptop width. Keep exception tables reasonably bounded; do not grow all tables to the entire result set. Long wrapped content may need more height; select a conservative size from this mapping and report any extra adjustment with reason. On narrow screens visible row count can be lower due to wrapping; preserve responsive width and scrolling.

| Dashboard / visible table ID suffix | Current reference h | Target minimum h |
|---|---:|---:|
| 01 `top-risk-deals` | 15 | 30 |
| 01 `overdue-followup-queue` | 15 | 28 |
| 01 `uncontacted-lead-queue` | 15 | 24 |
| 01 `owner-performance` | 15 | 20 |
| 01 `unresolved-quotation-queue` | 15 | 26 |
| 01 `deal-data-quality` | 10 | 18 |
| 02 `large-open-deals` | 16 | 30 |
| 02 `held-deals` | 12 | 24 |
| 02 `input-quality` | 10 | 18 |
| 02 `input-exceptions` | 10 | 18 |
| 03 `priority-action-queue` | 12 | 28 |
| 03 `scheduled-queue` | 12 | 28 |
| 03 `uncontacted-queue` | 12 | 24 |
| 03 `no-plan-queue` | 12 | 24 |
| 03 `task-quality-queue` | 10 | 18 |
| 04 `owner-summary` | 13 | 20 |
| 04 `closed-deal-details` | 14 | 26 |
| 04 `closure-exception-details` | 9 | 18 |
| 05 `forecast-deal-details` | 14 | 28 |
| 05 `delayed-deal-details` | 13 | 28 |
| 05 `forecast-input-exceptions` | 10 | 18 |
| 05 `on-hold-details` | 10 | 24 |

Example: Forecast On Hold `h: 10` → `h: 24` (~528 px base cell height). This is a sizing estimate, not a verified number of visible rows. For additional existing visible tables not in the reference inventory, use their purpose: compact summaries 18–20, held 24, top 10 30, detail queues 24–28, exceptions 18. Do not resize charts that are only present in the workbook but not shown on the dashboard.

## Implementation and verification
1. Confirm current branch, app repo root and `git status --short`; capture a read-only baseline of all five targets before edits. No branch switching, pull, rebase, stash, reset or restoration. If any target contains pre-existing uncommitted changes, do not overwrite it or accidentally commit the owner's changes; report the blocker for that target and continue only on independently clean targets. Preserve unrelated work. Check for concurrent changes immediately before saving.
2. Parse each JSON; resolve dashboard chart cell references via `charts[item.chart].chart_type == "Table"`. Apply the above height targets to the actual visible table cells. Keep all non-table settings unchanged, including native Number cards. Reposition only cells below an enlarged table when necessary; for existing full-width table rows, shift subsequent y positions by the added height. Compute shifts independently for each stored layout/breakpoint from the original baseline (do not double-count). Preserve x/w, reading order, section sequence, spacing and horizontal chart groupings. If a non-full-width arrangement needs a different collision resolution, use minimal downward movement while preserving those constraints; report any unresolved layout rather than redesigning it.
3. Update root `modified` for changed workbooks. Preserve JSON indentation/key order/style and avoid unrelated serialization churn. Do not write a migration/patch or a shared utility file; use temporary verification code outside the repo if necessary.
4. Reparse the five results. For every dashboard, verify all original chart/query/cell IDs, reading IDs and counts remain identical. Prove strict semantic equivalence by deep-comparing before/after JSON after normalizing **only** root `modified`, allowed table height fields and allowed y fields. Assert every other value is identical; separately assert that every changed height belongs to a visible Table cell, and all heights satisfy the target without shrinking. Check coordinates remain integers, grid bounds (0 <= x, x+w <= 20), no overlap for each stored layout/breakpoint, correct section/order and no new gaps. Account for native Number/filter row rules and vertical compaction when checking; do not force a KPI size to make a test pass. If already-existing layout defects unrelated to these changes are found, report rather than fixing them.
5. Run scoped `git diff --check -- <five paths>`; inspect exact semantic diff and changed-file list. Only the five target files may change. Report counts, before/after h for every visible table and proof that all non-layout values are unchanged. Confirm no query/filter/sort/limit/config changes.

## Resource and Git rules (mandatory)
- Static JSON validation is sufficient for this coding task. Do not start bench, run migrate, build, clear cache, restart services, run live database queries, alter settings, or make site writes. Do not start any other temporary service. Reuse existing resources only if a read-only check truly needs them; leave unrelated processes untouched. Clean up task-owned temporary files, reset any task-owned test state and report resources left running (normally none started).
- After successful static verification, create one local Git commit containing **only** the task's clean, changed target JSON files, with explicit paths (e.g. `git commit --only -m "style: improve CRM dashboard table heights" -- <changed target paths>`). Do not use `git add .`, `git add -A`, `git commit -a`, unscoped commit or push. Do not stage/commit/revert unrelated work. Verify the actual new commit's changed paths. If target baseline was dirty, concurrent edits occur, a Git lock exists, or commit isolation is uncertain, do not force or remove locks; leave the affected changes uncommitted and explain why. Never commit secrets. No push.

## Acceptance and report
- Table heights are increased as needed in existing wide/narrow layouts, without resizing KPI cards, ordinary charts, filters or text blocks.
- All 22 reference visible table cells are accounted for, or differences from the actual local inventory are explicitly listed. All original business and presentation configuration outside allowed layout fields is identical.
- No overlap introduced; each section retains its original ordering. Only authorized JSON paths and fields changed. Static verification passes; report any actual blockers honestly.
- In your final Codex response (no additional report file), provide branch, paths changed, per-table before/after heights, verification commands/results, timestamp and local commit hash (or reason not committed), any discrepancies/blockers, and resource status. Clearly distinguish static verification from actual rendering. Do not claim visible row counts or browser verification without evidence.

## Exact next handoff
Stop after the scoped layout correction and report. The owner will review the diff, then run `bench --site crm-demo.localhost migrate` once on the confirmed demo site. Owner checks that tables have adequate visible rows (especially all six On Hold rows where practical), native KPI cards stay compact, filters and chart results remain unchanged, and both desktop and narrow layouts render correctly. If heights still need adjustment, report the specific table only. Do not start Dashboard 06, make other fixes, or perform migration yourself.
