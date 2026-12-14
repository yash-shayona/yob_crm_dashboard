# Dashboard 02 — Sales Pipeline | KPI & Query Reference

Developer and functional reference · `yob_crm_dashboard` · Frappe CRM v16.7.0 / Insights v3.51.0

**Purpose:** Detailed current pipeline, weighted opportunity value, stage/owner distribution and missing deal inputs.

## Workbook identification

| Property | Value |
| --- | --- |
| Module | YOB CRM Dashboard |
| Workbook ID | `yob-sales-pipeline` |
| Dashboard ID | `yob-sales-pipeline-sales-pipeline` |
| Standard workbook | 1 |
| Queries | 2 Query Builder queries |
| Widgets | 14 (6 Number cards, 2 horizontal bar chart(s), 0 line chart(s), 6 tables) |
| Shipped JSON path (relative to app root) | `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json` |
| Inspected reference JSON | `yob_sales_pipeline.json` |
| Reference JSON modified | `2026-12-09 14:00:31.682496` |
| Reference JSON SHA-256 | `f414e8df89d89c6379a06eaf8d686b410f10f21c9dd3abc4239e1b710f5c163c` |

## How to read and maintain this workbook

- **Source:** `Site DB`, the same Frappe site's database. Every query in this workbook is a native Insights Query Builder query with live connection enabled. There are no native SQL or script query operations.
- **Query Builder workflow:** open **Insights > Workbooks > [workbook name] > Queries**. Select the query named below and inspect Source, Select, Join, Filter, Calculated Column and Summarize operations. Run the query to inspect the resulting rows. The Technical Appendix lists the actual operations and expressions for maintenance.
- **Chart workflow:** open the corresponding chart from the workbook's Charts tab. Check Query, Filters, dimensions, measures and sort/limit. The Number cards aggregate query results; their info icon explains the metric. A chart's filter is in addition to dashboard filters. Supported drill-downs can help identify underlying rows; for SUM-of-flag metrics, explicitly filter the flag to 1 when checking contributing records.
- **Aggregation vocabulary:** `SUM` adds values; `COUNT DISTINCT` counts unique record IDs; `MAX`/`MIN` chooses the largest/smallest value; `AVG` averages known values. A 1/0 flag means yes/no. `case` without an else returns null for unmatched records; null monetary amounts are not valid zero-value deals. Number cards format money in INR (no currency conversion); the configured monetary readings round the display to whole rupees, not the stored amounts.
- **Identity:** Frappe's document primary key is `name`. In these standard workbooks, IDs are fixed by the shipped JSON. The workbook's `queries`, `charts` and `dashboards` are keyed by these names. Each chart's `query` references a query ID; dashboard `items[].chart` references a chart ID; filter `items[].links` maps chart IDs to query IDs and column names. `layout.i` is a cell ID, not a separate DocType primary key.
- **Security:** standard shipped charts run with the reader's permissions (`run_as_owner` is forced to 0 on standard import). The Site DB applies Frappe Desk row/column permissions, including CRM permission-query hooks. Turning off Insights Team permissions does not bypass these rules. No custom roles are configured by these workbook files; the standard dashboard importer defaults to `Desk User` where no roles are supplied. Visibility is not the same as row-level authorization. A reader lacking access to a joined required table may get Not Permitted. A shared thumbnail is intentionally unavailable for standard dashboards. Test with actual users before customer deployment.
- **Maintenance:** keep the JSON IDs and internal references stable when changing a workbook. Update the root `modified` timestamp (using site time) when manually changing the shipped file, then run `bench --site crm-demo.localhost migrate` and refresh. Migrate can skip an older JSON timestamp; Insights also logs and rolls back a failed workbook import, so check Error Log if an expected change is missing. Back up before changes. This document is documentation only and does not modify the app or data.

## Business rules and reporting periods

- Pipeline is **potential business currently pursued**, not confirmed orders, invoice revenue or cash. This is a live snapshot of current CRM deals, not a past-month snapshot.
- The query starts from CRM Deal, joins `CRM Deal Status` using `status = name` and keeps only types Open, Ongoing, On Hold. Active = Open/Ongoing. Held = On Hold. Current Won, Lost and missing/unknown status-master types are excluded before charts run. Stage names can be configured differently in other deployments; `position` determines the order (fallback 9999).
- A deal can be counted even without a valid estimate. `expected_value` = positive INR `expected_deal_value`, otherwise null. `weighted_value` = `expected_value * probability / 100` when stored probability is between 0 and 100 inclusive. Stored zero is valid; null, negative or >100 is invalid. The report does not replace probability with the stage default. Example: INR 100,000 at 70% gives INR 70,000 weighted value.
- `deal_owner` is the assigned salesperson, not the creator. `User.full_name` provides the display label; fallback to nonblank owner ID or Unassigned. Missing/invalid owner is flagged when the owner is blank/null or the User join fails. Blank organization/next step display Not recorded.
- Q_LINKED_QUOTATIONS groups **submitted** quotation documents (`docstatus=1`) with nonblank `crm_deal` by deal and counts distinct quote IDs. This is a presence/exception signal only, not quotation value or pending quotation status. It does not filter by expiry, status, or the amendment chain. Unlike Dashboard 01's quotation KPIs, all submitted linked quotes can qualify here. Joining this aggregate back gives one row per deal; extra quotes cannot multiply pipeline value.
- `quote_without_estimate=1` only when a submitted quote exists and raw expected estimate is missing or nonpositive. It does not mean the quote amount is a valid pipeline estimate. Quote amount is never substituted for CRM Deal.expected_deal_value.

### Date and dashboard filters

| Filter | Column | Scope and default |
|---|---|---|
| Salesperson | `salesperson` (display name / ID fallback) | All 14 widgets; unset initially |
| Deal Stage | `status` | All 14 widgets; unset initially |
| Expected Closure Date | `expected_closure_date` | 11 widgets; unset initially. Filters current deal rows by expected closure date, not creation date or historic closure outcomes |

No Territory or Industry filter. No global creation-date filter or selected-month historical snapshot. By default all dates are included in current active/hold pipeline. A date selection can restrict active **and held** widgets to the expected-closure cohort, excluding records with a missing date; it does not change a deal's status. **Deals with Missing Inputs, Missing Pipeline Inputs by Stage, Pipeline Input Exceptions** deliberately do not receive the closure-date filter so missing-date exceptions remain visible. Salesperson/Stage still apply to these three. Choosing a month answers “which of today's deals are expected to close in that month?”, not “what was our pipeline at the end of that month?”.

### Data-quality flags

| Calculated field | When the flag is 1 |
|---|---|
| `missing_estimate` | `expected_deal_value` null or <=0 |
| `invalid_probability` | Probability null, <0 or >100 |
| `missing_expected_date` | `expected_closure_date` null (past dates are not missing) |
| `missing_owner` | Assigned owner null/empty or User lookup missing |
| `invalid_currency` | Currency null or not INR |
| `quote_without_estimate` | Submitted linked quote count >0 and `missing_estimate=1` |
| `has_missing_inputs` | Any of the first five flags true; one affected deal even if multiple issues |
| `input_issues` | Concatenated human-readable reasons, including the quote-without-estimate signal |

Quality cards/tables restrict to **active** deals. Issue counts by category overlap, so do not add them to calculate the number of affected deals. On Hold deals are listed separately, but their issues do not contribute to the active exception checks. A past closure date is not an input error in this workbook; risk/ageing belongs in its own view.

## Custom fields and required data

**No new custom field or custom DocType.** Dashboard 02 uses none of the six Dashboard 01 custom fields. The already-installed native CRM/ERPNext integration's `Quotation.crm_deal` link is required for the quote presence helper. Without ERPNext/Quotation or permission to read that table, the current query is not standalone CRM-only; a CRM-only variant would need to omit that helper and its exception columns. The current workbook is generic across sales industries, but its monetary rules intentionally assume INR.

| DocType | Fields read |
|---|---|
| CRM Deal | `name`, `organization`, `creation`, `status`, `deal_owner`, `currency`, `probability`, `expected_closure_date`, `next_step`, `expected_deal_value` |
| CRM Deal Status | `name`, `type`, `position` |
| User | `name`, `full_name` |
| Quotation | `name`, `crm_deal`, `docstatus` |


Salesperson is a display-name filter, not a unique user-ID filter; names can collide. The owner table groups by owner ID too. Filters do not grant access to unauthorized rows.

## Query map

| Query (exact title) | Grain and responsibility |
| --- | --- |
| Q_LINKED_QUOTATIONS - Submitted by Deal | One row per deal with at least one submitted linked quotation. Groups by CRM deal ID and counts distinct quotation names. Used only by Q_PIPELINE; no chart directly reads this helper. |
| Q_PIPELINE - Current Deals | One row per active or held deal. Reads CRM Deal, joins native status master, User, and submitted-quote count helper. Derives E/W, status flags, labels and data-quality flags. All 14 widgets use this query. Won/Lost/unknown statuses excluded at query level. |

## KPI cards — exact implementation

Each card uses the Query Builder query named below. The measure column shows the actual aggregation or expression in the chart configuration. Blank chart filters mean inclusion flags are already calculated upstream, not that all rows contribute money or counts.

| KPI title | Source query | Business meaning | Chart filter (in addition to query/dashboard) | Reading |
| --- | --- | --- | --- | --- |
| Active Deals | Q_PIPELINE - Current Deals | Current Open/Ongoing deals; Won, Lost and On Hold excluded. | `is_active` = `1` | `COUNT DISTINCT(deal_id)` |
| Active Pipeline Value | Q_PIPELINE - Current Deals | Sum of positive INR estimates for active deals; unknown values excluded. | `is_active` = `1` | `SUM(expected_value)` |
| Weighted Pipeline Value | Q_PIPELINE - Current Deals | Active deals only. Stored zero probability is valid. Non-INR, missing/nonpositive estimates and invalid probabilities are excluded from weighted value. | `is_active` = `1` | `SUM(weighted_value)` |
| On Hold Deals | Q_PIPELINE - Current Deals | Current On Hold opportunities, excluded from active pipeline. | `is_on_hold` = `1` | `COUNT DISTINCT(deal_id)` |
| On Hold Value | Q_PIPELINE - Current Deals | Sum of positive INR estimates for current On Hold deals. | `is_on_hold` = `1` | `SUM(expected_value)` |
| Deals with Missing Inputs | Q_PIPELINE - Current Deals | Missing/nonpositive estimate, invalid probability, missing closure date, missing/invalid owner or missing/non-INR currency. The Expected Closure Date filter does not apply to this card. | `is_active` = `1` AND `has_missing_inputs` = `1` | `COUNT DISTINCT(deal_id)` |

## Charts and tables — exact implementation

The chart title, source, grouping, filters, all configured measures, sort order and result limit below are read directly from the workbook. A table with a deal/task/quotation ID groups on that ID and other displayed dimensions; MAX of a deal-level metric displays the single value rather than adding it again.

### Pipeline Value by Stage

Active pipeline and weighted value; status master order.

- Type: Row
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1`
- Group by: Stage = `status`
- Measures:
  - Expected Value: `SUM(expected_value)`
  - Weighted Value: `SUM(weighted_value)`
- Tooltip measures: Stage Position = `MIN(stage_position)`; Deals = `COUNT DISTINCT(deal_id)`
- Sort: Stage Position ASC. Result limit: 100.

### Active Deals by Stage

Distinct active deals, including those with unknown values.

- Type: Row
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1`
- Group by: Stage = `status`
- Measures:
  - Deals: `COUNT DISTINCT(deal_id)`
- Tooltip measures: Stage Position = `MIN(stage_position)`; Expected Value = `SUM(expected_value)`
- Sort: Stage Position ASC. Result limit: 100.

### Stage-wise Pipeline Summary

One row per active stage; the status master controls the stage order.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1`
- Row columns (display name = source field): Stage = `status`
- Measures:
  - Stage Position: `MIN(stage_position)`
  - Deals: `COUNT DISTINCT(deal_id)`
  - Expected Value: `SUM(expected_value)`
  - Weighted Value: `SUM(weighted_value)`
- Sort: Stage Position ASC. Result limit: 100.

### Salesperson-wise Pipeline

Current assigned owner, including Unassigned; average uses known positive INR estimates.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1`
- Row columns (display name = source field): Salesperson = `salesperson`; Owner ID = `deal_owner`
- Measures:
  - Deals: `COUNT DISTINCT(deal_id)`
  - Expected Value: `SUM(expected_value)`
  - Weighted Value: `SUM(weighted_value)`
  - Average Deal Value: `AVG(expected_value)`
- Sort: Expected Value DESC, Owner ID ASC. Result limit: 100.

### Top 10 Large Open Deals

Top 10 active deals with valid positive INR estimates; one row per deal.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1` AND `expected_value` is set
- Row columns (display name = source field): Deal = `deal_id`; Organization = `organization`; Salesperson = `salesperson`; Stage = `status`; Expected Closure = `expected_closure_date`; Next Action = `next_step`
- Measures:
  - Expected Value: `MAX(expected_value)`
  - Probability: `MAX(probability)`
  - Weighted Value: `MAX(weighted_value)`
- Sort: Expected Value DESC, Deal ASC. Result limit: 10.

### On Hold Deal List

Current held opportunities; excluded from active pipeline totals.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_on_hold` = `1`
- Row columns (display name = source field): Deal = `deal_id`; Organization = `organization`; Salesperson = `salesperson`; Stage = `status`; Expected Closure = `expected_closure_date`; Next Action = `next_step`
- Measures:
  - Expected Value: `MAX(expected_value)`
- Sort: Expected Value DESC, Deal ASC. Result limit: 100.

### Missing Pipeline Inputs by Stage

Active deal input checks across all closure dates. Issue counts may overlap.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1`
- Row columns (display name = source field): Stage = `status`
- Measures:
  - Stage Position: `MIN(stage_position)`
  - Affected Deals: `SUM(has_missing_inputs)`
  - Missing / Zero Estimate: `SUM(missing_estimate)`
  - Invalid Probability: `SUM(invalid_probability)`
  - Missing Closure Date: `SUM(missing_expected_date)`
  - Missing Owner: `SUM(missing_owner)`
  - Non-INR / Missing Currency: `SUM(invalid_currency)`
  - Quote Without Estimate: `SUM(quote_without_estimate)`
- Sort: Stage Position ASC. Result limit: 100.
- Closure-date filter intentionally not linked.

### Pipeline Input Exceptions

Active deals needing data correction, across all closure dates; quote amount never substitutes for estimate.

- Type: Table
- Query: **Q_PIPELINE - Current Deals**
- Chart filters: `is_active` = `1` AND `has_missing_inputs` = `1`
- Row columns (display name = source field): Deal = `deal_id`; Organization = `organization`; Salesperson = `salesperson`; Stage = `status`; Expected Closure = `expected_closure_date`; Currency = `currency`; Input Issues = `input_issues`
- Measures:
  - Recorded Estimate: `MAX(expected_deal_value)`
  - Recorded Probability: `MAX(probability)`
  - Submitted Quotes: `MAX(submitted_quotes)`
- Sort: Deal ASC. Result limit: 100.
- Closure-date filter intentionally not linked.

## Verify against the running demo (read-only)

1. Open the Sales Pipeline workbook. Expect two Query Builder queries, 14 charts and one dashboard. Ensure the Business Owner workbook remains separate. Confirm filters are Salesperson, Deal Stage and Expected Closure Date.
2. Run Q_PIPELINE - Current Deals. One row per unique deal ID; original demo baseline was 54 active + 6 held = 60 retained rows out of 120 CRM deals. If data changed, use current CRM counts rather than hardcoded expectations. Q_LINKED_QUOTATIONS should have at most one row per `quote_deal_id`.
3. Clear filters; compare Active Deals, Active Pipeline Value, On Hold Deals and On Hold Value with Dashboard 01 under the same authorized reader. Pipeline totals must match the active stage summary and owner table aggregates (when all rows are included). Compare weighted value with the sum of W across active rows, not the next-month forecast.
4. Inspect active deals with probability 0, invalid/missing amount or missing date. Zero probability contributes zero weighted amount; missing/invalid inputs remain countable deals. A deal with multiple submitted quotes must still appear once in Q_PIPELINE.
5. Select a salesperson and a stage; all widgets should reflect them. Set an Expected Closure Date period; the 11 linked widgets should narrow, but the three exception widgets should still include missing-date deals within the salesperson/stage selection.
6. Confirm Top 10 Large Open Deals sorts by expected value descending then deal ID ascending; unknown-value deals are excluded there but remain in active count. Other tables are capped at 100. Inspect all rows in the query if the display limit is reached.
7. Test with actual salesperson/manager/owner logins. CRM native permissions apply, and required joined tables (including User and Quotation) must be readable. Confirm visibility and user-wise data before delivering to clients.

**Verification boundary:** these checks describe expected behavior of the shipped JSON. The running site's latest data, import and per-user execution were not independently inspected for this document. No new demo records, roles, fields, queries or files in the app were modified.

## Official implementation references (pinned versions)

- [Frappe CRM v16.7.0 DocType definitions](https://github.com/frappe/crm/tree/v16.7.0/crm/fcrm/doctype) and [native CRM workbook](https://github.com/frappe/crm/blob/v16.7.0/crm/fcrm/insights_workbook/crm/crm.json).
- [Insights v3.51.0 features](https://github.com/frappe/insights/blob/4684507/docs/features.md), [Query Builder operation types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/query.types.ts) and [expression functions](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis/functions.py).
- [Standard workbook restore and ID mapping](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py), [shipped workbook migration](https://github.com/frappe/insights/blob/4684507/insights/standard.py) and [Frappe timestamp-based import](https://github.com/frappe/frappe/blob/691443f/frappe/modules/import_file.py).
- [Site DB permissions decision](https://github.com/frappe/insights/blob/4684507/docs/adr/site-data-follows-desk-only.md), [actual Site DB permission implementation](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_table_v3/insights_table_v3.py) and [CRM permission hooks](https://github.com/frappe/crm/blob/8daa5ca/crm/hooks.py).
- Project requirement: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx` (Dashboard 01/02 functional specification). The shipped JSON is the source of truth for the **implemented** calculations; this reference does not silently substitute guide requirements for missing implementation.

## Technical appendix — exact Query Builder steps

Use this section only when debugging/editing the queries. The preceding sections explain the business logic without needing SQL. Each list below follows the stored `operations` array in order; column names and expressions are copied from the reference JSON. A Join includes the selected right-side columns and its matching key automatically.

### Q_LINKED_QUOTATIONS - Submitted by Deal

ID: `yob-sales-pipeline-linked-quotations` · 6 operations

1. Source: `tabQuotation` (`Site DB`)
2. Select columns: `name`, `crm_deal`, `docstatus`
3. Filter (AND): `docstatus` = `1` AND `crm_deal` is set AND `crm_deal` != `""`
4. Rename `crm_deal` → `quote_deal_id`
5. Summarize by quote_deal_id = `quote_deal_id`; submitted_quotes = `COUNT DISTINCT(name)`
6. Select columns: `quote_deal_id`, `submitted_quotes`

### Q_PIPELINE - Current Deals

ID: `yob-sales-pipeline-q-pipeline` · 31 operations

1. Source: `tabCRM Deal` (`Site DB`)
2. Select columns: `name`, `organization`, `creation`, `status`, `deal_owner`, `currency`, `probability`, `expected_closure_date`, `next_step`, `expected_deal_value`
3. Rename `name` → `deal_id`
4. Rename `creation` → `created_at`
5. Left join `tabCRM Deal Status` (`Site DB`) on `status` = `name`. Bring `type`, `position`.
6. Rename `type` → `status_type`
7. Rename `position` → `stage_position`
8. Select columns: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `probability`, `expected_closure_date`, `next_step`, `expected_deal_value`, `status_type`, `stage_position`
9. Filter (AND): `status_type` in `["Open", "Ongoing", "On Hold"]`
10. Left join `tabUser` (`Site DB`) on `deal_owner` = `name`. Bring `full_name`.
11. Calculated column `missing_owner` (Integer): `if_else(is_not_set(deal_owner) | (deal_owner == '') | is_not_set(name), 1, 0)`
12. Calculated column `salesperson` (String): `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')`
13. Calculated column `deal_owner` (String): `coalesce(null_if(deal_owner, ''), 'Unassigned')`
14. Calculated column `organization` (String): `coalesce(null_if(organization, ''), 'Not recorded')`
15. Calculated column `next_step` (String): `coalesce(null_if(next_step, ''), 'Not recorded')`
16. Calculated column `stage_position` (Integer): `coalesce(stage_position, 9999)`
17. Select columns: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `probability`, `expected_closure_date`, `next_step`, `expected_deal_value`, `status_type`, `stage_position`, `missing_owner`, `salesperson`
18. Left join **Q_LINKED_QUOTATIONS - Submitted by Deal** (`yob-sales-pipeline-linked-quotations`) on `deal_id` = `quote_deal_id`. Bring `submitted_quotes`.
19. Calculated column `submitted_quotes` (Integer): `coalesce(submitted_quotes, 0)`
20. Calculated column `is_active` (Integer): `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)`
21. Calculated column `is_on_hold` (Integer): `if_else(status_type == 'On Hold', 1, 0)`
22. Calculated column `invalid_currency` (Integer): `if_else(is_not_set(currency) | (currency != 'INR'), 1, 0)`
23. Calculated column `missing_estimate` (Integer): `if_else(is_not_set(expected_deal_value) | (expected_deal_value <= 0), 1, 0)`
24. Calculated column `invalid_probability` (Integer): `if_else(is_not_set(probability) | (probability < 0) | (probability > 100), 1, 0)`
25. Calculated column `missing_expected_date` (Integer): `if_else(is_not_set(expected_closure_date), 1, 0)`
26. Calculated column `expected_value` (Decimal): `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`
27. Calculated column `weighted_value` (Decimal): `case(is_set(expected_value) & (probability >= 0) & (probability <= 100), expected_value * probability / 100)`
28. Calculated column `quote_without_estimate` (Integer): `if_else((submitted_quotes > 0) & (missing_estimate == 1), 1, 0)`
29. Calculated column `has_missing_inputs` (Integer): `if_else((missing_estimate + invalid_probability + missing_expected_date + missing_owner + invalid_currency) > 0, 1, 0)`
30. Calculated column `input_issues` (String): `concat(if_else(missing_estimate == 1, 'Missing/nonpositive estimate; ', ''), if_else(invalid_probability == 1, 'Invalid probability; ', ''), if_else(missing_expected_date == 1, 'Missing closure date; ', ''), if_else(missing_owner == 1, 'Missing/invalid owner; ', ''), if_else(invalid_currency == 1, 'Missing/non-INR currency; ', ''), if_else(quote_without_estimate == 1, 'Submitted quote without estimate; ', ''))`
31. Select columns: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `probability`, `expected_closure_date`, `next_step`, `expected_deal_value`, `status_type`, `stage_position`, `salesperson`, `submitted_quotes`, `is_active`, `is_on_hold`, `invalid_currency`, `missing_estimate`, `invalid_probability`, `missing_expected_date`, `missing_owner`, `expected_value`, `weighted_value`, `quote_without_estimate`, `has_missing_inputs`, `input_issues`

## Chart ID index

| Chart title | Document ID |
| --- | --- |
| Active Deals | `yob-sales-pipeline-active-deals` |
| Active Pipeline Value | `yob-sales-pipeline-pipeline-value` |
| Weighted Pipeline Value | `yob-sales-pipeline-weighted-value` |
| On Hold Deals | `yob-sales-pipeline-on-hold-deals` |
| On Hold Value | `yob-sales-pipeline-on-hold-value` |
| Deals with Missing Inputs | `yob-sales-pipeline-missing-inputs` |
| Pipeline Value by Stage | `yob-sales-pipeline-value-by-stage` |
| Active Deals by Stage | `yob-sales-pipeline-deals-by-stage` |
| Stage-wise Pipeline Summary | `yob-sales-pipeline-stage-summary` |
| Salesperson-wise Pipeline | `yob-sales-pipeline-owner-summary` |
| Top 10 Large Open Deals | `yob-sales-pipeline-large-open-deals` |
| On Hold Deal List | `yob-sales-pipeline-held-deals` |
| Missing Pipeline Inputs by Stage | `yob-sales-pipeline-input-quality` |
| Pipeline Input Exceptions | `yob-sales-pipeline-input-exceptions` |
