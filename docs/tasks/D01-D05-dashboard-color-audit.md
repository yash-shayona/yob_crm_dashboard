# D01-D05 — Dashboard color semantics audit and correction

## Objective
Audit every existing KPI, chart and table in the first five YOB CRM Insights dashboards. Correct misleading colors only. Color must communicate a real category, condition or measured performance, not merely decoration. The owner's Win Rate example applies to **all metrics and all five dashboards**, not just that one card.

## Context and source of truth
- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`; target Insights 3.51.0 (reference commit `4684507`); demo site `crm-demo.localhost`.
- D01 Business Owner, D02 Sales Pipeline, D03 Follow-up, D04 Sales Performance and D05 Sales Forecast already exist. The separate table-height correction must be preserved, whether it has already been applied or not. This task does not alter layouts.
- Confirmed example from delivered Business Owner JSON: `yob-business-owner-win-rate-this-month` has `number_column_options[0].color` and `progress_color` set to `#16A34A`. Its value is a fractional win rate and is green at 10% as well as 90%; no business-approved target justifies that performance signal. The underlying ratio and progress feature must remain unchanged. Check the latest local version before editing.
- Native Number card value/progress color options are static; native comparison/delta indicators can reflect actual comparisons. Native table conditional formatting can reflect the existing rule condition. Inspect the locally installed version read-only, or use these pinned official references:
  - https://github.com/frappe/insights/blob/4684507/frontend/src2/charts/adapter/number.ts
  - https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts
  - https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py
- Existing local workbook JSONs, metric descriptions, queries, and approved SOP/reference documents are authoritative. Do not replace current JSONs with older downloads. No actual repository changes or live testing are implied by this task specification.

## Strict scope
From the **app Git repository root**, inspect these expected existing files (verify exact paths and workbook identities first):

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_business_owner/yob_business_owner.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_performance/yob_sales_performance.json
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_forecast/yob_sales_forecast.json
```

Review all existing chart definitions, including Number cards with multiple readings and table rules. Identify which are visible vs retained only in the workbook. Do not restore hidden widgets. Change a retained definition only if it has the same objectively misleading color issue, and account for it in the report. No new dashboard, chart, query, file or core customization.

## Frozen color policy
| Color usage | Decision |
| --- | --- |
| KPI value or progress with no justified good/bad threshold | Use native neutral/default styling. Remove misleading static success/warning/danger colors; confirm the resulting fallback really is neutral in the installed renderer. If the fallback for progress is a semantic color, use a supported neutral token/value instead. |
| KPI with existing valid target/comparison | Preserve truthful native target/comparison/delta behavior. Static value/progress color must not impersonate target attainment. Do not create a target or comparison just to color a KPI. |
| Numeric/chart series categories | Keep meaningful, distinguishable categorical colors, e.g. Won vs Lost, Gross vs Weighted, Pipeline vs Forecast. A series color is an identity, not an assessment of the magnitude or profitability. Do not indiscriminately remove colors or introduce a new palette. |
| Actual risks/exceptions/statuses in tables | Keep accurate native conditional formatting, e.g. existing High Risk red, Medium amber, valid overdue condition highlighted only when true. Zero/no exception must not be presented as an active alarm; check null/unknown cases and existing rule semantics. |
| Ambiguous business thresholds or conditions | Do not invent rules or infer performance from an absolute number. Neutralize misleading static colors where safe; report any ambiguous conditional rule for owner decision rather than rewriting it. |

Use each reading's actual business meaning, not its label or color alone. Examples to inspect (not an exhaustive list and not prescribed changes): win rate, conversion %, confirmed/forecast amounts, pipeline counts, delayed/overdue counts, held amounts, lost business, risk totals, exception counts, activity counts and target achievement. For a fixed red/green/amber KPI, ask whether a zero, small, large or null result would still communicate the right meaning. Default to neutral if a viewer could interpret the color as an unjustified good/bad flag. A clearly identified categorical color may remain only if the audit explains why it cannot reasonably be mistaken for a performance verdict. Do not claim low win rate proves loss, high forecast proves success, or zero overdue items indicates a problem.

## Allowed changes / preserve
- Only the five existing workbook JSONs may change, and only the native color/presentation keys proven necessary by the audit: Number reading `config.number_column_options[i].color` / `progress_color`; existing chart series/legend color configuration; existing table conditional-format color values. Keep already meaningful colors untouched. A clearly misleading color-only formatting rule may be removed only when necessary and justified; do not add, change or reinterpret its predicate, threshold, operator or column. If a correction needs new business rules, custom code, or broader changes, leave it pending for approval.
- Change root workbook `modified` only for genuinely changed workbooks, to current Asia/Kolkata timestamp in the existing format, strictly newer than the prior export. Report unsafe timestamp/import conflicts; no direct database edits.
- Preserve everything else: all query operations, formulas, data types, measures, chart types, titles/IDs, chart/readings count and order, filters/defaults/links, date windows, limits, sorting, number formats, progress enablement, targets/comparison settings, conditional rule predicates, table columns and wrapping, every layout coordinate/size and breakpoint, visibility, roles/access, Data Store/live mode and all other settings. Do not modify the default forecast horizon or undo the table height correction. No docs regeneration, other dashboard changes, data edits, refactoring or new customization.

## Implementation and verification
1. Confirm app Git root, branch, version and `git status --short`. Capture the actual five JSONs as before-state outside the repo. Never switch branches, stash, reset, pull, rebase or overwrite owner changes. If a target is dirty or missing, report it and continue only on independently clean targets. Recheck for concurrent changes before writing.
2. Audit first: parse the files, resolve dashboard item/chart/reading references and inspect every chart config. Record workbook, chart ID/title, reading or rule, current color behavior, classification (neutral / category / conditional / performance / ambiguous), decision (keep / change / report), and justification. Include multi-reading cards, progress colors, series and table rules; do not stop at Win Rate. Reconcile inventory with local files rather than assuming a fixed number of widgets.
3. Implement only justified, supported color corrections. Prefer native theme-aware defaults for neutral value colors. Verify default/fallback progress styling in renderer code; do not set text to hardcoded black/white or use unsupported conditional color properties. Retain progress bar and its value. Keep correct conditional rules and meaningful chart series palettes. Preserve original formatting/key order as much as possible. Update timestamps only when needed. Do not commit temporary audit scripts.
4. Validate all five JSONs. Produce a path-level before/after semantic diff; allow only the exact audited color changes (or approved removal of a color-only rule) and root `modified`. Assert deep equality after normalizing only these explicit allowed changes. Confirm query/measure/filter/role/layout structures and all chart/reading IDs are identical. Verify every remaining conditional rule references the same column/operator/value as baseline, and all new color settings are supported by native config. For each changed KPI, check the color decision conceptually for zero, low, high and null, and ensure an existing target/delta still behaves as before. This is static verification, not a browser test.
5. Run `git diff --check -- <changed paths>` and inspect scoped diffs. Ensure no outside files were changed. If an unrelated issue is found, report it; do not fix it. An audit with no necessary changes is valid.

## Mandatory Git and resource rules
- No `bench migrate`, build, restart, cache clear, database write, demo data import, live query, dependency installation or service start. Static checks are sufficient. Do not access production. Do not stop unrelated or user-owned processes. Only reuse existing session resources if truly required for a read-only check; remove task-owned temporary files and reset any temporary state. Report resources left running (normally none started).
- After successful verification, make one local commit containing **only** clean, task-related changed JSONs, using explicit paths (for example `git commit --only -m "style: correct CRM dashboard color semantics" -- <changed target paths>`). Do not stage or commit unrelated work or secrets. No `git add .`, `git add -A`, unscoped commit, push, destructive reset or forced lock removal. If baseline is dirty, concurrent edits or locks prevent isolation, do not commit affected files; report the blocker. If no changes are required, do not create an empty commit. Verify changed paths in the commit.

## Acceptance / implementation report
Return the report **in the Codex response**; do not create another repository file. Include:
- Branch, version, actual reviewed workbook paths and inventory counts (Number readings, series, tables/rules, visible vs retained charts), plus any missing/blocked file.
- Compact audit inventory grouped by dashboard: every inspected reading/chart/rule accounted for, changed items with old/new colors and reason, retained meaningful colors/rules and reason, ambiguous items needing owner decision. Explicitly report Win Rate This Month and every other KPI found with the same issue.
- Exact changed paths, static verification commands/results, proof that all non-color configuration (including layout) is unchanged, timestamp and local commit hash (or reason not committed), limitations and resource status. Distinguish verified config from actual rendering; do not claim live verification.

**Exit condition:** All five dashboards audited; safe color-only corrections applied and verified; meaningful colors and business logic intact; no unrelated changes. Stop here. Owner reviews the report and diff, then manually migrates the confirmed demo site and visually checks low/high/zero/N/A KPI styling, progress bars, category legends and conditional table rules. Apply this same policy when designing D06-D14 later; do not start those dashboards in this task.
