# 05 — Sales Forecast Dashboard: Developer Reference

**Status:** JSON generated and statically validated. Live Frappe Insights import, SQL execution, permission and visual checks pending.
**Workbook:** `yob-sales-forecast` · `Sales Forecast` · module `YOB CRM Dashboard` · timestamp `2026-12-10 19:07:07.901095` IST.
**Artifact:** `yob_sales_forecast.json` · 2 Query Builder queries · 14 KPI readings in 8 Number definitions · 4 visual charts · 4 detailed tables.

## 1. Scope and SOP
Source: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 05 (page 14) and Foundation/fixture (pages 9, 24). Follow the existing demo conventions (INR only, current assigned owner, Open/Ongoing active, On Hold separate). Native CRM forecast is a cross-check, not the same metric by assumption. No custom fields, DocType, script, fixture data, core edits, roles or previous workbook edits are required. Forecasting must already be enabled and salesperson must maintain native estimate, probability and expected closure date.

## 2. Calculation contract
One row per CRM Deal. `E` = positive expected_deal_value in INR; `W` = E × recorded probability / 100 when 0–100 inclusive; `B` = positive deal_value in INR. Invalid/missing money or probability remains null. Eligible deals still count; intentional probability zero remains zero. Gross and weighted are alternative views, never added. No quote amounts or order/invoice/cash data.
The site-local date is `now().cast('date')` (Insights now uses Frappe site time). A = status master type Open/Ongoing. Scheduled = A and expected_closure_date >= as_of_date; delayed = A and date < as_of_date; date null = unknown, neither scheduled nor delayed. Date today remains scheduled even if the time of day has passed. Calendar offset = year × 12 + month difference, handles December→January.
Current month means remaining scheduled dates through month end; next month means the next calendar month. The fixed monthly comparison uses current month and two shifted month windows. Per-window aggregate returns a row even if no deal matches; `if_else(count(deal_id) == 0, 0, sum(value))` gives zero only when empty, otherwise sums known values (null if all values unknown). Partially incomplete cohorts show a known subtotal, not a promise.
Confirmed business includes current Won only, closed_date not before creation date and not after as_of_date. Selected Closed Period filters only the confirmed card. Outlook = fixed current-month confirmed + remaining-month weighted forecast; if either component has eligible records but entirely unknown monetary values, it is blank rather than silently zero. Both empty components produce zero. Missing/invalid Won dates do not enter confirmed value. This is a current-state CRM estimate, not historical forecast accuracy, committed revenue or booked sales.
Missing Forecast Inputs counts distinct active deals with any missing/nonpositive estimate, invalid probability, missing expected closure, missing/unresolved owner or non-INR/missing currency. Unknown-date KPI is a subset. On Hold is excluded from all active figures and remains in its own current list.

## 3. Native data sources and query graph
`tabCRM Deal` → left join `tabCRM Deal Status` by status/name (type and position) → left join `tabUser` by deal_owner/name (full_name) → left join aggregated display name counts. No task, quotation, status-change history, lead or product join. Physical tables must be readable under native Insights/Frappe permissions.
The name-count helper groups User by normalized display name; duplicate names are qualified by stable owner ID. Blank owners are Unassigned; unresolved IDs are shown explicitly. Normal valid names display without email. Exceptional label-string collisions with crafted names are not independently proven; verify duplicate names on actual data.
Both queries are native Query Builder, `use_live_connection: 1`. Data Store is not enabled by this artifact. It copies source tables, not finished query results. Native result cache is separate; `now()` literal timestamps may change compiled SQL/cache keys. No runtime speed measurement has been made; multi-reading Number definitions reduce redundant definitions but request sharing and latency must be tested.

| Query | Source / purpose | Operations |
|---|---|---:|
| `yob-sales-forecast-owner-name-counts` | User display-name collision counts | 5 |
| `yob-sales-forecast-q-deals` | Deal grain, forecast fields, flags, exception reasons | 46 |

### Derived columns (exact expressions)
| Column | Type | Expression |
|---|---|---|
| `person_display_label` | String | `case((missing_owner == 1) & (deal_owner == 'Unassigned'), 'Unassigned', missing_owner == 1, concat(deal_owner, ' [unresolved owner]'), (coalesce(display_name_id_count, 1) > 1) &#124; (salesperson == 'Unassigned'), concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)` |
| `organization` | String | `coalesce(null_if(organization, ''), 'Not recorded')` |
| `next_step` | String | `coalesce(null_if(next_step, ''), 'Not recorded')` |
| `status_type` | String | `coalesce(null_if(status_type, ''), 'Unknown')` |
| `stage_position` | Integer | `coalesce(stage_position, 9999)` |
| `as_of_date` | Date | `now().cast('date')` |
| `is_active` | Integer | `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)` |
| `is_on_hold` | Integer | `if_else(status_type == 'On Hold', 1, 0)` |
| `is_won` | Integer | `if_else(status_type == 'Won', 1, 0)` |
| `invalid_currency` | Integer | `if_else(is_not_set(currency) &#124; (currency != 'INR'), 1, 0)` |
| `missing_estimate` | Integer | `if_else(is_not_set(expected_deal_value) &#124; (expected_deal_value <= 0), 1, 0)` |
| `invalid_probability` | Integer | `if_else(is_not_set(probability) &#124; (probability < 0) &#124; (probability > 100), 1, 0)` |
| `missing_expected_date` | Integer | `if_else(is_not_set(expected_closure_date), 1, 0)` |
| `expected_value` | Decimal | `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)` |
| `weighted_value` | Decimal | `case(is_set(expected_value) & (probability >= 0) & (probability <= 100), expected_value * probability / 100)` |
| `confirmed_value` | Decimal | `case((currency == 'INR') & (deal_value > 0), deal_value)` |
| `is_future` | Integer | `if_else((is_active == 1) & (expected_closure_date >= as_of_date), 1, 0)` |
| `is_delayed` | Integer | `if_else((is_active == 1) & (expected_closure_date < as_of_date), 1, 0)` |
| `month_offset` | Integer | `(year(expected_closure_date) * 12 + month(expected_closure_date)) - (year(as_of_date) * 12 + month(as_of_date))` |
| `is_this_month` | Integer | `if_else((is_future == 1) & (month_offset == 0), 1, 0)` |
| `is_next_month` | Integer | `if_else((is_future == 1) & (month_offset == 1), 1, 0)` |
| `days_delayed` | Integer | `case(is_delayed == 1, date_diff(as_of_date, expected_closure_date, 'day'))` |
| `valid_won` | Integer | `if_else((is_won == 1) & (closed_date <= as_of_date) & (closed_date >= created_at.cast('date')), 1, 0)` |
| `is_won_this_month` | Integer | `if_else((valid_won == 1) & (year(closed_date) == year(as_of_date)) & (month(closed_date) == month(as_of_date)), 1, 0)` |
| `confirmed_this_month_value` | Decimal | `case(is_won_this_month == 1, confirmed_value)` |
| `remaining_this_month_weighted` | Decimal | `case(is_this_month == 1, weighted_value)` |
| `has_missing_inputs` | Integer | `if_else((is_active == 1) & ((missing_estimate + invalid_probability + missing_expected_date + missing_owner + invalid_currency) > 0), 1, 0)` |
| `input_issues` | String | `concat(if_else(missing_estimate == 1, 'Missing/nonpositive estimate; ', ''), if_else(invalid_probability == 1, 'Invalid probability; ', ''), if_else(missing_expected_date == 1, 'Missing closure date; ', ''), if_else(missing_owner == 1, 'Missing/invalid owner; ', ''), if_else(invalid_currency == 1, 'Missing/non-INR currency; ', ''))` |
| `active_date_missing_id` | String | `case((is_active == 1) & (missing_expected_date == 1), deal_id)` |
| `missing_inputs_id` | String | `case(has_missing_inputs == 1, deal_id)` |
| `forecast_bucket` | String | `case(is_on_hold == 1, 'On Hold', (is_active == 1) & (missing_expected_date == 1), 'Unknown closure date', is_delayed == 1, 'Delayed', is_future == 1, 'Scheduled', 'Outside forecast')` |

## 4. Filter routing
Expected Closure Horizon defaults to `next 2 months (include current)` = current plus the next two complete calendar months, not four months. A future-date guard still excludes elapsed dates in the current month. Users may change the horizon; fixed rolling chart and fixed month cards remain independent. Territory/Industry omitted per earlier demo decision.
| Filter | Applies to |
|---|---|
| Expected Closure Horizon | Selected horizon metrics, owner/stage visualizations, forecast deal details |
| Salesperson | All cards, charts and tables (current assigned owner) |
| Stage | Forecast, delayed, quality and hold widgets; not confirmed or fixed outlook |
| Closed Period (This Month) | Confirmed Business (Closed Period) only |
The current-month outlook is deliberately fixed to this calendar month and owner only, so an arbitrary historical closure filter or an active-only stage selection cannot corrupt the calculation. Fixed overview is not a dynamic horizon chart; selected-period analysis lives in its own section. Actual site-local as-of date appears on detail table rows, with an explanatory dashboard header. Empty detail lists cannot show a live date cell.

## 5. Dashboard widgets (from generated JSON)
### This Month Forecast
`yob-sales-forecast-this-month-forecast` · Number · scope `fixed`
Weighted value of remaining active deals this calendar month.
Chart filter: `is_this_month` = 1.
- **This Month Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
Sort (primary first): none; row limit 100.

### Next Month Forecast
`yob-sales-forecast-next-month-forecast` · Number · scope `fixed`
Probability-weighted active deals expected next calendar month.
Chart filter: `is_next_month` = 1.
- **Next Month Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
Sort (primary first): none; row limit 100.

### Confirmed Business (Closed Period)
`yob-sales-forecast-confirmed-business` · Number · scope `closed`
Confirmed CRM business in the independently selected closed period.
Chart filter: `valid_won` = 1.
- **Confirmed Business (Closed Period):** `if_else(count(deal_id) == 0, 0, sum(confirmed_value))`
Sort (primary first): none; row limit 100.

### This Month Outlook
`yob-sales-forecast-this-month-outlook` · Number · scope `outlook`
Current-month confirmed business plus remaining weighted forecast, at current deal status.
Chart filter: None (conditional measures).
- **This Month Outlook:** `if_else(coalesce(sum(is_won_this_month), 0) == 0, 0, sum(confirmed_this_month_value)) + if_else(coalesce(sum(is_this_month), 0) == 0, 0, sum(remaining_this_month_weighted))`
Sort (primary first): none; row limit 100.

### Monthly Forecast - Rolling 3 Months
`yob-sales-forecast-monthly-forecast` · Bar · scope `fixed`
Current month remaining plus next two calendar months; empty cohorts zero, all-unknown amounts blank.
Fixed rolling 3-month overview. Expected Closure Horizon does not change these windows; Salesperson and Stage do. Gross and weighted are alternative readings, not additive.
Chart filter: `is_future` = 1.
Dimensions: Month (`expected_closure_date`).
Windows: current month, current month shifted +1 month, current month shifted +2 months. Native span aggregation returns null metrics for empty windows before our empty-cohort expression converts amounts to zero.
- **Gross Expected Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Weighted Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
- **Expected Deals:** `count_distinct(deal_id)`
Sort (primary first): Month asc; row limit 3.

### Selected Horizon Metrics
`yob-sales-forecast-horizon-metrics` · Number · scope `horizon`
Gross, weighted and distinct active future deals for the selected expected closure horizon.
Chart filter: `is_future` = 1.
- **Gross Expected Closures:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Weighted Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
- **Expected Deals:** `count_distinct(deal_id)`
Sort (primary first): none; row limit 100.

### Forecast by Salesperson
`yob-sales-forecast-forecast-by-owner` · Row · scope `horizon`
Gross and weighted future deal value by current assigned owner for the selected horizon.
Uses full name with ID where needed; gross and weighted are not additive.
Chart filter: `is_future` = 1.
Dimensions: Salesperson (`person_display_label`).
- **Gross Expected Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Weighted Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
- **Expected Deals:** `count_distinct(deal_id)`
Sort (primary first): Gross Expected Value desc; row limit 100.

### Forecast by Stage
`yob-sales-forecast-forecast-by-stage` · Row · scope `horizon`
Expected and weighted future values by active CRM stage, in status-master order.
Chart filter: `is_future` = 1.
Dimensions: Stage (`status`).
- **Gross Expected Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Weighted Forecast:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
- **Stage Position:** `min(stage_position)`
- **Expected Deals:** `count_distinct(deal_id)`
Sort (primary first): Stage Position asc, Stage asc; row limit 100.

### Delayed Closures
`yob-sales-forecast-delayed-metrics` · Number · scope `all_dates`
Current active delayed closures across all past expected dates.
Chart filter: `is_delayed` = 1.
- **Delayed Deals:** `count_distinct(deal_id)`
- **Delayed Deal Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Delayed Weighted Value:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
Sort (primary first): none; row limit 100.

### Delayed Closures by Salesperson
`yob-sales-forecast-delayed-by-owner` · Row · scope `all_dates`
Gross value of current delayed active deals by salesperson, all past expected dates.
Chart filter: `is_delayed` = 1.
Dimensions: Salesperson (`person_display_label`).
- **Delayed Deal Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
- **Delayed Deals:** `count_distinct(deal_id)`
- **Delayed Weighted Value:** `if_else(count(deal_id) == 0, 0, sum(weighted_value))`
Sort (primary first): Delayed Deal Value desc; row limit 100.

### Forecast Input Quality
`yob-sales-forecast-input-quality` · Number · scope `all_dates`
All active deals with missing forecast inputs, independent of horizon.
Chart filter: `is_active` = 1.
- **Deals with Missing Forecast Inputs:** `count_distinct(missing_inputs_id)`
- **Deals without Closure Date:** `count_distinct(active_date_missing_id)`
Sort (primary first): none; row limit 100.

### Held Opportunities
`yob-sales-forecast-hold-metrics` · Number · scope `all_dates`
Current held opportunities; separate from forecast.
Chart filter: `is_on_hold` = 1.
- **On Hold Deals:** `count_distinct(deal_id)`
- **On Hold Value:** `if_else(count(deal_id) == 0, 0, sum(expected_value))`
Sort (primary first): none; row limit 100.

### Forecast Deal Details
`yob-sales-forecast-forecast-deal-details` · Table · scope `horizon`
One row per active scheduled deal in selected horizon, including incomplete estimates.
Exact expected date, recorded probability, valid INR amounts and missing-input flags. Use record ID or native drill-down.
Chart filter: `is_future` = 1.
Dimensions: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Stage (`status`), Expected Closure (`expected_closure_date`), Next Action (`next_step`), Input Issues (`input_issues`), As Of (`as_of_date`).
- **Expected Value:** `max(expected_value)`
- **Probability:** `max(probability)`
- **Weighted Value:** `max(weighted_value)`
Sort (primary first): Expected Closure asc, Expected Value desc, Deal asc; row limit 200.

### Delayed Deal Action Queue
`yob-sales-forecast-delayed-deal-details` · Table · scope `all_dates`
One row per active deal with closure date before today; reschedule or resolve.
Chart filter: `is_delayed` = 1.
Dimensions: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Stage (`status`), Expected Closure (`expected_closure_date`), Next Action (`next_step`), Input Issues (`input_issues`), As Of (`as_of_date`).
- **Expected Value:** `max(expected_value)`
- **Probability:** `max(probability)`
- **Weighted Value:** `max(weighted_value)`
- **Days Delayed:** `max(days_delayed)`
Sort (primary first): Days Delayed desc, Expected Value desc, Deal asc; row limit 200.

### Forecast Input Exceptions
`yob-sales-forecast-forecast-input-exceptions` · Table · scope `all_dates`
Active deals needing input corrections; includes unknown dates across all horizons.
Recorded Estimate is the raw amount in the row Currency; do not sum across currencies. No substitution from quotations.
Chart filter: `has_missing_inputs` = 1.
Dimensions: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Stage (`status`), Forecast Bucket (`forecast_bucket`), Expected Closure (`expected_closure_date`), Currency (`currency`), Input Issues (`input_issues`), As Of (`as_of_date`).
- **Recorded Estimate:** `max(expected_deal_value)`
- **Probability:** `max(probability)`
Sort (primary first): Forecast Bucket asc, Deal asc; row limit 200.

### On Hold Deal List
`yob-sales-forecast-on-hold-details` · Table · scope `all_dates`
Held deals shown separately; their values are not part of scheduled or delayed active totals.
Chart filter: `is_on_hold` = 1.
Dimensions: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Stage (`status`), Expected Closure (`expected_closure_date`), Next Action (`next_step`), Input Issues (`input_issues`), As Of (`as_of_date`).
- **Expected Value:** `max(expected_value)`
- **Probability:** `max(probability)`
- **Weighted Value:** `max(weighted_value)`
Sort (primary first): Expected Value desc, Deal asc; row limit 200.

## 6. Installation
Place the JSON at `apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_forecast/yob_sales_forecast.json` from the bench root. Back up if that path already exists; retain the workbook/member IDs.
```bash
mkdir -p apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_forecast
# Copy the downloaded JSON into that directory.
bench --site crm-demo.localhost migrate
```
Use actual site name if different. Standard import uses workbook modified timestamp; if a previously installed standard document is newer, update/export the file timestamp intentionally after backup. No build needed for JSON-only change. No migration was run here.

## 7. Validation
Static checks performed: JSON reparse; exact query/physical-column references; expression AST name references; chart aliases, measures, sorts, number-format and conditional-format aliases; every visible chart/read ID; filter links and scopes; native 20-column layouts with no overlap at both breakpoints; description length; two builder-only queries; no source tables beyond CRM Deal, CRM Deal Status and User.
Independent Python calculation simulation using SOP D1–D7 as of 7 Dec 2026 (not an actual Insights query execution):
| Scenario | Expected / simulated |
|---|---|
| December remaining D2 | 1 deal; ₹3.00L gross; ₹2.10L weighted |
| January D1 + D4 | 2 deals; ₹3.50L gross; ₹2.35L weighted |
| February no eligible deals | 0 deals; ₹0 gross and weighted |
| Selected default 3 months | 3 deals; ₹6.50L gross; ₹4.45L weighted |
| Delayed D3 | 1 deal; ₹1.00L gross; ₹0.25L weighted |
| Held D5 | Excluded from forecast |
| Confirmed D6 | ₹2.50L |
| This month outlook | ₹4.60L |
| Today date and zero probability | Scheduled; zero weighted valid |
| Missing/zero amount, invalid probability, missing date, USD | Null relevant amount or date excluded; flagged |
| All amounts unknown vs empty cohort | Null vs zero |
| Future Won date / reopened deal | Excluded from confirmed |
The simulation checks the business predicates and expected outputs separately from the Insights runtime; it does not prove generated SQL compilation or renderer behavior.

### Required live checks before approval
1. Import on `crm-demo.localhost`; open workbook and run both queries. Check one row per visible Deal and required table permissions.
2. Compare default KPI totals with actual CRM deals, including 0 probability, missing estimate/date, held, delayed and today. Verify that all three month windows appear; check zero vs N/A and hover/drill-down on populated and empty months.
3. Change horizon to January only; fixed cards and monthly chart stay stable, selected horizon metrics/charts/list change, delayed and quality lists retain all past/missing dates. Change Closed Period; only confirmed card changes. Salesperson affects all; Stage does not affect confirmed/outlook.
4. Verify two different users with duplicate full name stay distinct; also test missing owner and permissions as Manager and two sales users. Visible role setting follows existing demo (Desk User), not newly granted broad data access. Do not use for salesperson security until Frappe row/column scope verified.
5. Check actual date labels, reading titles, compact layout, chart tooltips and action tables; native table limits show only first sorted rows, not the entire dataset. Use native record/drill views for remaining rows.
6. Measure cold vs warm chart/query time in Insights before enabling Data Store. Test actual read performance, cache hit behavior, and KPI parity before changing database or sync mode.

## 8. Native source evidence
- CRM fields: https://github.com/frappe/crm/blob/8daa5ca/crm/fcrm/doctype/crm_deal/crm_deal.json and CRM Deal Status master.
- Chart schema: https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts
- Dimension, Timespan and measure schema: https://github.com/frappe/insights/blob/4684507/frontend/src2/types/query.types.ts
- Windowed summarization and chart derivation: https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis_utils.py and https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_chart_v3/chart_query.py
- Relative-period parser: https://github.com/frappe/insights/blob/4684507/insights/insights/query_builders/sql_functions.py
- Date and aggregate functions: https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis/functions.py
- Native standard workbook restoration: https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py

## 9. Decisions / limitations
Fixed rolling 3-month monthly chart is intentional so months with no deals do not disappear or become false zeros when an arbitrary horizon excludes them. Selected horizon has separate comparison charts and detail table. The native span support is present in pinned Insights source, but actual date-axis display and drilling must be verified after migration. Optional outlook is intentionally included. No new configuration, forecasting enablement, data import, application file or Git operation was performed. Data quality of invalid Won dates is not given an extra dedicated queue here; Sales Performance Dashboard already reports closure data exceptions. No measured performance gain claimed. Next step: owner imports and validates Dashboard 05 before moving to Quotation Tracking.

JSON SHA256: `e841baf22618f94aa58e3271749e1342b1e7667a1d145d1f573931ce9d84adb5`.
