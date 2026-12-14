# 04 — Sales Performance Dashboard

**App:** `yob_crm_dashboard`  
**Module:** YOB CRM Dashboard  
**Workbook:** `yob-sales-performance`  
**Dashboard:** `yob-sales-performance-sales-performance`  
**JSON:** `yob_sales_performance.json`  
**File modified:** `2026-12-10 14:47:32.303109` (Asia/Kolkata timestamp generated in the authoring environment)  
**SHA-256:** `cbaaa9876b76e6fa6df46d2d0094a692b5701f17d7b268c8a7a7ac1947b6ad1e`

## 1. Business purpose and SOP scope

This is Dashboard 04 of `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Sales Performance Dashboard (printed page 13; controlled fixture on page 24). It measures actual CRM closed outcomes, not activity volume, quotations, invoiced revenue, or received cash. It answers who is winning business, how much potential business was lost, how many deals closed, and how quickly Won deals closed.

The workbook contains **5 native Query Builder queries, 11 KPI cards, 5 visual charts and 3 tables**. It follows the latest compact, color-coded dashboard design: analytical charts first, one meaningful salesperson comparison table, one closed-deal details table and one data-quality table. It is independent of Dashboards 01–03; no cross-workbook query dependency or modifications to those workbooks.

| SOP requirement | Implementation |
| --- | --- |
| Confirmed business from current Won deals using B | Confirmed Business, Won/Lost owner chart, monthly chart and tables |
| Lost potential value from current Lost deals using E and derived loss date | Lost Potential Value and the corresponding charts/tables |
| Distinct Won and Lost counts and denominator | Won Deals, Lost Deals, Closed Outcomes |
| Win rate = Won / (Won + Lost) | Win Rate KPI, owner chart and team table; null denominator returns N/A |
| Average won value and cycle | Average Won Value, Average Sales Cycle; owner table and tooltip |
| Team comparison | Grouped value bars, Win Rate by Salesperson, Salesperson Performance Summary |
| Current active pipeline independent of closure period | Separate current KPI pair and owner chart (rather than repeating a date-independent column inside a period-filtered table) |
| Closure Period, owner, source and optional dimensions | Dynamic current-month default, Salesperson and Source; no Territory/Industry per existing project decision |
| Record-level detail and data quality | Closed Deal Details and all-date Closure Data Quality Exceptions |

### Scope and decisions

- All calculations are native CRM Site DB data through Query Builder. No custom fields, new DocType, role creation, SQL query, script query, custom JS/CSS, server script, scheduled job, or persisted calculated values.
- Reuse the native `CRM Deal`, `CRM Deal Status`, `CRM Status Change Log` and `User` schema. Do not require any existing custom fields for this dashboard.
- The period-filtered team table contains owners with qualifying closed outcomes. The separate current-pipeline chart also shows owners who have only active opportunities; it is not a historical snapshot and does not receive the closure-date filter.
- Native deal source (not Lead Source attribution) is the Source filter; blanks become Unknown. Lead conversion/source attribution belongs in Dashboard 13.
- Keep INR-only monetary totals. Missing, zero, negative or foreign-currency amounts are excluded from monetary measures, not from otherwise valid closed counts. No silent fallback to quote amount or another field. Raw amounts in exceptions are shown with their actual Currency column, not labelled INR.
- Current `deal_owner` is attribution, not document creator `owner`. Owners may change after closing; historical owner credit and immutable historical pipeline require snapshots, not provided here.
- Monthly chart is a grouped bar chart (not a line) so the default single-month period still renders meaningfully. A wider period displays the monthly comparison. No synthetic zero months or invented historical trend.
- Native donut palette is used; labels identify Won and Lost. Green/red is explicitly configured on the amount series and cards. The win rate card uses native percent progress.

## 2. Data requirements

| Native DocType/table | Fields used | Purpose |
| --- | --- | --- |
| CRM Deal / `tabCRM Deal` | name, organization, creation, status, deal_owner, source, currency, closed_date, expected_deal_value, deal_value, lost_reason | One row per opportunity, current owner and values |
| CRM Deal Status / `tabCRM Deal Status` | name, type | Status type determines active/closed eligibility, not hardcoded stage names |
| CRM Status Change Log / `tabCRM Status Change Log` | name, parent, parenttype, parentfield, from, from_date, to_date, idx | Latest reliable open current Lost interval |
| User / `tabUser` | name, full_name | Current owner display and missing-owner flag |

No new demo import is required to start. The existing manufacturing fixture has 120 deals: 54 active, 6 held, 36 Won and 24 Lost. These are source-fixture status counts only; closure-period totals depend on imported dates/status history and are not live results. The existing importer populates historical stage intervals for the demo. Verify actual imported records before evaluating the dashboard.

## 3. Canonical calculation contract

**Grain:** Exactly one row per visible CRM Deal throughout the final query. Left join status master and User by name. For history, filter to correct parent type/field, current Lost status, matching `from`, `to_date` unset, nonnull `from_date`, `creation <= from_date <= now()`. Pick one row per parent in descending idx, from_date and name order. Join the resulting single row per deal. Do not join products, quotations, tasks or other children directly into the deal-level monetary grain.

**Status:** Active = Open or Ongoing status type; On Hold is not active. Current Won and Lost are the two closed types. A reopened deal no longer qualifies as a closed outcome. A Lost deal's stale `closed_date` must never be used as its loss date.

| Derived field | Definition |
| --- | --- |
| E (`expected_value`) | `expected_deal_value` only when currency = INR and value > 0, else NULL |
| B (`confirmed_value`) | `deal_value` only when current type = Won, currency = INR and value > 0, else NULL |
| `valid_won` | Current Won, nonnull creation not in future, valid `closed_date` between creation calendar date and today, inclusive |
| `valid_lost` | Current Lost with reliable selected Lost entry; no fallback to creation/modified/closed_date |
| `outcome_date` | Valid Won closed_date; else valid Lost entry date; else NULL |
| `won_id`, `lost_id`, `closed_id` | Nullable deal ID for each qualifying outcome; COUNT DISTINCT ignores NULL |
| `won_amount`, `lost_amount` | B for valid Won; E for valid Lost; NULL otherwise |
| `won_cycle_days` | Calendar-day difference of valid Won closed_date minus creation date; zero is valid; missing/invalid chronology excluded |
| `invalid_event_date` | Current Won/Lost whose outcome_date is NULL |
| `invalid_outcome_value` | Current Won with invalid B, or current Lost with invalid E |
| `is_closed_exception` | Current Won/Lost with invalid event date, invalid outcome value, or missing/invalid owner; count each affected deal once |
| `closure_issues` | Human-readable reasons; several reasons may apply to one deal |

Reporting time uses the site's local clock (`now()` in the native Insights expression engine). Configure the site timezone as Asia/Kolkata. A selected calendar period is applied to the derived outcome date, not deal creation, expected closure or modification. Future-dated Won or Lost events do not enter closed outcomes. A valid zero-day cycle is not an error.

**Null handling:** The count is based on IDs, not amounts. SUM/AVG skip NULL values; a completely empty/unknown amount aggregate may appear blank rather than falsely representing known zero. Win rate is a fraction in the query and formatted as percent by the renderer, not multiplied twice. AVG is over the valid monetary or duration values, not all Won deals. Never average salesperson win rates to get team win rate.

### Owner label and filtering

The underlying assigned owner ID is retained in all rows. Use native User.full_name when available; otherwise owner ID or Unassigned. One helper groups the full-name fallback by distinct owner ID. The chart-view label uses full name for unique names and `Full Name [ID: owner_id]` if a name maps to multiple owner IDs in the visible dataset. This prevents ordinary same-name grouping collisions. All widgets use the identical final view and label filter; the owner table retains the ID for auditing. The label is a presentation value, not a new CRM field. Permission-dependent visible datasets may have different label disambiguation.

## 4. KPI cards

| Card | Exact aggregate / condition | Period | Business meaning |
| --- | --- | --- | --- |
| Confirmed Business | SUM(won_amount) | Closure Period | Confirmed CRM business, not invoiced/collected sales |
| Lost Potential Value | SUM(lost_amount) | Closure Period | Potential business from current Lost deals, not actual lost revenue |
| Won Deals | COUNT DISTINCT(won_id) | Closure Period | Includes valid-dated Won with missing B |
| Lost Deals | COUNT DISTINCT(lost_id) | Closure Period | Includes valid-dated Lost with missing E |
| Win Rate | SUM(valid_won) / NULL_IF(SUM(valid_won) + SUM(valid_lost), 0) | Closure Period | Fraction rendered as percent, native progress bar; N/A if none closed |
| Closed Outcomes | COUNT DISTINCT(closed_id) | Closure Period | Win-rate denominator |
| Average Won Value | AVG(won_amount) | Closure Period | Only known positive INR Won amounts |
| Average Sales Cycle | AVG(won_cycle_days) | Closure Period | Average calendar days among valid-dated Won, independent of amount validity |
| Active Pipeline Value (Current) | SUM(expected_value) where is_active = 1 | Current all dates | Current potential business; not a closed-period value |
| Active Deals (Current) | COUNT DISTINCT(deal_id) where is_active = 1 | Current all dates | Current active opportunities |
| Closure Data Exceptions (All Dates) | COUNT DISTINCT(deal_id) where is_closed_exception = 1 | All dates | Current Won/Lost records needing correction, including unknown dates |

The first eight are period-specific. The next two are current pipeline. The last is an all-date diagnostic, intentionally not restricted by date; otherwise missing dates could be hidden.

## 5. Visual analysis and detail tables

| Chart / table | Native type | Logic and interaction |
| --- | --- | --- |
| Won vs Lost Value by Salesperson | Row (grouped horizontal bars) | Group by person_display_label; SUM(won_amount), SUM(lost_amount); non-stacked, green/red. Tooltip includes Won/Lost counts, average won value, average cycle, owner ID. Order by confirmed value then name. |
| Closed Deal Distribution | Donut | status_type Won/Lost; COUNT DISTINCT(closed_id); labels and hover; palette native. |
| Monthly Sales Performance | Bar (grouped) | outcome_date month; two value series and Won/Lost count tooltip; order by month ascending. A wider closure period enables multi-month comparisons. |
| Win Rate by Salesperson | Row | Same fraction per owner; hover counts and denominator and owner ID; order by number of outcomes, not losses or rank by win percentage alone. |
| Salesperson Performance Summary | Table | One row per display label and ID; confirmed and lost values, Won/Lost/closed counts, rate, averages, eligible denominators. Current pipeline is displayed separately. |
| Active Pipeline by Salesperson (Current) | Row | SUM(E), COUNT DISTINCT(deal_id) tooltip; only Open/Ongoing, all closure dates, sorted by active expected value. |
| Closed Deal Details | Table | One row per deal ID with organization, current owner, outcome, event date, source, lost reason, currency, confirmed or lost amount and valid Won cycle. Latest event first. Display limit 200, not a cap on totals. |
| Closure Data Quality Exceptions | Table | All-date affected Won/Lost, deal/organization/owner/status, raw Won date, derived Lost date, currency, reasons and raw values. Display limit 100, not a cap on KPI. |

Native linked dashboard filters, chart hover/tooltips and supported Insights drill-downs are used; no simulated cross-filter or custom click action is encoded. Exact renderer behavior, available drill actions and formatted labels must be checked after importing on the target site. Table IDs remain available to locate records if deep links are unavailable.

## 6. Filters and layout

| Filter | Type | Default | Scope |
| --- | --- | --- | --- |
| Closure Period | Date | `within` / `current month` (native relative timespan) | 14 widgets: 8 closed-period KPIs, 4 closed visual charts, team summary and closed detail table |
| Salesperson | String | Unset (all visible owners) | All 19 charts, `person_display_label` |
| Source | String | Unset (all visible sources) | All 19 charts, native normalized deal source |

Closure Period does not link to the three current-pipeline widgets or the two all-date exception widgets. It can be cleared to view all valid past closed outcomes. Territory and Industry filters are intentionally not restored. Dashboard default role is the existing native Desk User role; no custom role changes or Run as Owner configuration.

Layout uses `vertical_compact_layout: 1`, stable chart and cell IDs, explicit wide and small-screen placements, native HTML section headings, compact currency numbers, green Won, red Lost, blue active pipeline, neutral data-quality count, and conditional table cells. As-of semantics are the last successful live query refresh; there is no stored as-of snapshot or extra timestamp field.

## 7. Native query definitions

All five query documents use `is_builder_query=1`, `is_native_query=0`, `is_script_query=0`, `use_live_connection=1`. Dependencies are within this workbook only.

| Query | Purpose | Grain |
| --- | --- | --- |
| Deal Context - Status and Owner | Select native fields and join masters, normalize source and owner | One row per Deal |
| Current Lost Stage History | Filter correct current Lost interval and select deterministic latest row | At most one row per Lost Deal |
| Q_DEALS - Sales Performance | Left join history and derive amounts, outcome date, flags, cycle and exceptions | One row per Deal |
| Salesperson Labels - Name Counts | Count distinct IDs for display name | One row per display name |
| Sales Performance - Chart View | Left join label counts onto deal metrics, derive disambiguated label | One row per Deal |

The chart view reads the same base for all KPI/chart/table calculations. Dashboard filter links target this view rather than a differently pre-aggregated query. No chart silently falls back to SQL.

### Exact Query Builder operations

The following inventory is generated from the delivered JSON; the JSON itself remains the executable source of truth.

#### Deal Context - Status and Owner

ID: `yob-sales-performance-deal-context` · 20 operations
1. Source `tabCRM Deal`
2. Select: `name`, `organization`, `creation`, `status`, `deal_owner`, `source`, `currency`, `closed_date`, `expected_deal_value`, `deal_value`, `lost_reason`
3. Rename `name` → `deal_id`
4. Rename `creation` → `created_at`
5. Left join `tabCRM Deal Status` on `status` = `name`; read `type`
6. Rename `type` → `status_type`
7. Select: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `source`, `currency`, `closed_date`, `expected_deal_value`, `deal_value`, `lost_reason`, `status_type`
8. Left join `tabUser` on `deal_owner` = `name`; read `full_name`
9. Mutate `missing_owner` (Integer) = `if_else(is_not_set(deal_owner) | (deal_owner == '') | is_not_set(name), 1, 0)`
10. Mutate `salesperson` (String) = `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')`
11. Mutate `deal_owner` (String) = `coalesce(null_if(deal_owner, ''), 'Unassigned')`
12. Mutate `source` (String) = `coalesce(null_if(source, ''), 'Unknown')`
13. Mutate `organization` (String) = `coalesce(null_if(organization, ''), 'Not recorded')`
14. Mutate `lost_reason` (String) = `coalesce(null_if(lost_reason, ''), 'Not recorded')`
15. Mutate `status_type` (String) = `coalesce(status_type, 'Unknown')`
16. Mutate `is_active` (Integer) = `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)`
17. Mutate `is_won` (Integer) = `if_else(status_type == 'Won', 1, 0)`
18. Mutate `is_lost` (Integer) = `if_else(status_type == 'Lost', 1, 0)`
19. Mutate `invalid_currency` (Integer) = `if_else(is_not_set(currency) | (currency != 'INR'), 1, 0)`
20. Select: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `source`, `currency`, `closed_date`, `expected_deal_value`, `deal_value`, `lost_reason`, `status_type`, `salesperson`, `missing_owner`, `is_active`, `is_won`, `is_lost`, `invalid_currency`

#### Current Lost Stage History

ID: `yob-sales-performance-lost-history` · 10 operations
1. Source `tabCRM Status Change Log`
2. Select: `parent`, `parenttype`, `parentfield`, `from`, `from_date`, `to_date`, `idx`, `name`
3. Filter (AND): `parenttype = "CRM Deal"` AND `parentfield = "status_change_log"` AND `to_date is_not_set null` AND `from_date is_set null`
4. Inner join `yob-sales-performance-deal-context` on `parent` = `deal_id`; read `status`, `created_at`, `is_lost`
5. Filter (AND): `is_lost = 1` AND `(q['from'] == status) & (from_date >= created_at) & (from_date <= now())`
6. Mutate `latest_interval` (Integer) = `is_first_row(group_by=parent, order_by=[desc(idx), desc(from_date), desc(name)])`
7. Filter (AND): `latest_interval = 1`
8. Rename `parent` → `lost_deal_id`
9. Rename `from_date` → `lost_entered_at`
10. Select: `lost_deal_id`, `lost_entered_at`

#### Q_DEALS - Sales Performance

ID: `yob-sales-performance-q-deals` · 19 operations
1. Source `yob-sales-performance-deal-context`
2. Left join `yob-sales-performance-lost-history` on `deal_id` = `lost_deal_id`; read `lost_entered_at`
3. Mutate `lost_date` (Date) = `case(is_lost == 1, lost_entered_at.cast('date'))`
4. Mutate `expected_value` (Decimal) = `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`
5. Mutate `confirmed_value` (Decimal) = `case((is_won == 1) & (currency == 'INR') & (deal_value > 0), deal_value)`
6. Mutate `valid_won` (Integer) = `if_else((is_won == 1) & is_set(created_at) & (created_at <= now()) & is_set(closed_date) & (closed_date >= created_at.cast('date')) & (closed_date <= now().cast('date')), 1, 0)`
7. Mutate `valid_lost` (Integer) = `if_else((is_lost == 1) & is_set(lost_date), 1, 0)`
8. Mutate `outcome_date` (Date) = `case(valid_won == 1, closed_date, valid_lost == 1, lost_date)`
9. Mutate `won_id` (String) = `case(valid_won == 1, deal_id)`
10. Mutate `lost_id` (String) = `case(valid_lost == 1, deal_id)`
11. Mutate `closed_id` (String) = `case((valid_won == 1) | (valid_lost == 1), deal_id)`
12. Mutate `won_amount` (Decimal) = `case(valid_won == 1, confirmed_value)`
13. Mutate `lost_amount` (Decimal) = `case(valid_lost == 1, expected_value)`
14. Mutate `won_cycle_days` (Integer) = `case(valid_won == 1, date_diff(closed_date, created_at.cast('date'), 'day'))`
15. Mutate `invalid_event_date` (Integer) = `if_else(((is_won == 1) | (is_lost == 1)) & is_not_set(outcome_date), 1, 0)`
16. Mutate `invalid_outcome_value` (Integer) = `if_else(((is_won == 1) & is_not_set(confirmed_value)) | ((is_lost == 1) & is_not_set(expected_value)), 1, 0)`
17. Mutate `is_closed_exception` (Integer) = `if_else(((is_won == 1) | (is_lost == 1)) & ((invalid_event_date == 1) | (invalid_outcome_value == 1) | (missing_owner == 1)), 1, 0)`
18. Mutate `closure_issues` (String) = `concat(if_else(invalid_event_date == 1, 'Missing/invalid outcome date; ', ''), if_else(invalid_outcome_value == 1, 'Missing/invalid outcome amount; ', ''), if_else(missing_owner == 1, 'Missing/invalid owner; ', ''), if_else(invalid_currency == 1, 'Missing/non-INR currency; ', ''))`
19. Select: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `source`, `currency`, `closed_date`, `expected_deal_value`, `deal_value`, `lost_reason`, `status_type`, `salesperson`, `missing_owner`, `is_active`, `is_won`, `is_lost`, `invalid_currency`, `lost_entered_at`, `lost_date`, `expected_value`, `confirmed_value`, `valid_won`, `valid_lost`, `outcome_date`, `won_id`, `lost_id`, `closed_id`, `won_amount`, `lost_amount`, `won_cycle_days`, `invalid_event_date`, `invalid_outcome_value`, `is_closed_exception`, `closure_issues`

#### Salesperson Labels - Name Counts

ID: `yob-sales-performance-owner-name-counts` · 4 operations
1. Source `yob-sales-performance-deal-context`
2. Select: `deal_owner`, `salesperson`
3. Group `display_name_key` = `salesperson`; `display_name_id_count` = `COUNT_DISTINCT(deal_owner)`
4. Select: `display_name_key`, `display_name_id_count`

#### Sales Performance - Chart View

ID: `yob-sales-performance-performance-view` · 4 operations
1. Source `yob-sales-performance-q-deals`
2. Left join `yob-sales-performance-owner-name-counts` on `salesperson` = `display_name_key`; read `display_name_id_count`
3. Mutate `person_display_label` (String) = `if_else(coalesce(display_name_id_count, 1) > 1, concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)`
4. Select: `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `source`, `currency`, `closed_date`, `expected_deal_value`, `deal_value`, `lost_reason`, `status_type`, `salesperson`, `missing_owner`, `is_active`, `is_won`, `is_lost`, `invalid_currency`, `lost_entered_at`, `lost_date`, `expected_value`, `confirmed_value`, `valid_won`, `valid_lost`, `outcome_date`, `won_id`, `lost_id`, `closed_id`, `won_amount`, `lost_amount`, `won_cycle_days`, `invalid_event_date`, `invalid_outcome_value`, `is_closed_exception`, `closure_issues`, `person_display_label`

## 8. Exact chart inventory

| Chart title | Type | ID | Scope | Measures |
| --- | --- | --- | --- | --- | --- |
| Confirmed Business | Number | `yob-sales-performance-confirmed-business` | Closure Period | Confirmed Business: `SUM(won_amount)` |
| Lost Potential Value | Number | `yob-sales-performance-lost-potential-value` | Closure Period | Lost Potential Value: `SUM(lost_amount)` |
| Won Deals | Number | `yob-sales-performance-won-deals` | Closure Period | Won Deals: `COUNT_DISTINCT(won_id)` |
| Lost Deals | Number | `yob-sales-performance-lost-deals` | Closure Period | Lost Deals: `COUNT_DISTINCT(lost_id)` |
| Win Rate | Number | `yob-sales-performance-win-rate` | Closure Period | Win Rate: `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)` |
| Closed Outcomes | Number | `yob-sales-performance-closed-outcomes` | Closure Period | Closed Outcomes: `COUNT_DISTINCT(closed_id)` |
| Average Won Value | Number | `yob-sales-performance-average-won-value` | Closure Period | Average Won Value: `AVG(won_amount)` |
| Average Sales Cycle | Number | `yob-sales-performance-average-sales-cycle` | Closure Period | Average Sales Cycle: `AVG(won_cycle_days)` |
| Won vs Lost Value by Salesperson | Row | `yob-sales-performance-value-by-owner` | Closure Period | Confirmed Business: `SUM(won_amount)`; Lost Potential Value: `SUM(lost_amount)`; Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)`; Average Won Value: `AVG(won_amount)`; Average Sales Cycle: `AVG(won_cycle_days)`; Owner ID: `MIN(deal_owner)` |
| Closed Deal Distribution | Donut | `yob-sales-performance-closed-distribution` | Closure Period | Closed Outcomes: `COUNT_DISTINCT(closed_id)` |
| Monthly Sales Performance | Bar | `yob-sales-performance-monthly-outcomes` | Closure Period | Confirmed Business: `SUM(won_amount)`; Lost Potential Value: `SUM(lost_amount)`; Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)` |
| Win Rate by Salesperson | Row | `yob-sales-performance-win-rate-by-owner` | Closure Period | Win Rate: `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`; Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)`; Closed Outcomes: `COUNT_DISTINCT(closed_id)`; Owner ID: `MIN(deal_owner)` |
| Salesperson Performance Summary | Table | `yob-sales-performance-owner-summary` | Closure Period | Confirmed Business: `SUM(won_amount)`; Lost Potential Value: `SUM(lost_amount)`; Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)`; Closed Outcomes: `COUNT_DISTINCT(closed_id)`; Win Rate: `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`; Average Won Value: `AVG(won_amount)`; Average Sales Cycle: `AVG(won_cycle_days)`; Won with Valid Value: `COUNT(won_amount)`; Won with Valid Cycle: `COUNT(won_cycle_days)` |
| Active Pipeline Value (Current) | Number | `yob-sales-performance-current-active-pipeline` | Current active | Active Pipeline Value: `SUM(expected_value)` |
| Active Deals (Current) | Number | `yob-sales-performance-current-active-deals` | Current active | Active Deals: `COUNT_DISTINCT(deal_id)` |
| Active Pipeline by Salesperson (Current) | Row | `yob-sales-performance-current-pipeline-by-owner` | Current active | Active Pipeline Value: `SUM(expected_value)`; Active Deals: `COUNT_DISTINCT(deal_id)`; Owner ID: `MIN(deal_owner)` |
| Closed Deal Details | Table | `yob-sales-performance-closed-deal-details` | Closure Period | Confirmed Business: `MAX(won_amount)`; Lost Potential Value: `MAX(lost_amount)`; Sales Cycle Days: `MAX(won_cycle_days)` |
| Closure Data Exceptions (All Dates) | Number | `yob-sales-performance-closure-exceptions` | All dates / data quality | Closure Data Exceptions: `COUNT_DISTINCT(deal_id)` |
| Closure Data Quality Exceptions | Table | `yob-sales-performance-closure-exception-details` | All dates / data quality | Recorded Estimate: `MAX(expected_deal_value)`; Recorded Won Value: `MAX(deal_value)` |

## 9. Installation and change ownership

From the bench root (existing installed app/module):

```bash
mkdir -p apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_performance
```

Place the downloaded file as:

```text
apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_performance/yob_sales_performance.json
```

Store this reference as `apps/yob_crm_dashboard/docs/dashboards/04-sales-performance-dashboard-reference.md` (create the directory if needed). Verify the workbook name and module match the existing app's conventions. Run the migration manually on the demo site:

```bash
bench --site crm-demo.localhost migrate
```

No bench build, service restart or new fixture import is needed for this JSON-only change. Leave previous workbook files in place. A standard workbook import preserves fixed member names; the standard import may delete members no longer supplied in a workbook, so do not rename or remove existing shipped workbook files. This is a new workbook, not a replacement for any previous dashboard. If reimporting an edited file, make its root `modified` newer than the site's stored workbook modification timestamp using site time; touching the filesystem alone is not sufficient.

## 10. Verification evidence and required live acceptance

### Completed offline

- JSON round-trip, same-workbook query dependencies, native-only flags, schema/column references, measure expressions, chart/reading IDs, order-by/format/conditional references and filter links were statically checked.
- Desktop and small-screen rectangles were checked for overlap and grid bounds. Actual rendering/card auto-height not exercised.
- The generated operations and KPI expressions were exercised using a local simplified relational/SQL-null-semantics fixture simulator. This is not actual Frappe/Insights/Ibis execution.
- Official CRM fields and Insights expression/config contracts were checked against the pinned versions below.

| Controlled fixture check | Expected | Local simulation |
| --- | --- | --- |
| SOP D1–D7, as of 7 Dec 2026, December closed cohort | Confirmed ₹250,000; lost potential ₹120,000 | Pass |
| D6 Won, D7 Lost | Won 1, Lost 1, closed 2, win rate 50% | Pass |
| Current active deals D1–D4; held D5 excluded | ₹750,000, 4 deals | Pass |
| D6 valid Won amount | Average Won Value ₹250,000 | Pass |
| D6 synthetic creation 1 Nov, closure 5 Dec | 34 calendar days (additional synthetic cycle test; creation date is not specified by SOP) | Pass |
| Amit/Priya separate | One closed outcome each, 100%/0%; active ₹300,000/₹450,000 | Pass |
| Select November with no closed outcomes | Denominator 0, N/A win rate and mean; active pipeline remains ₹750,000 | Pass |
| Reopen D7 to an active stage | Lost count 0, win rate 100%, active ₹870,000 | Pass |
| Extra wrong-parent, closed, mismatched-status, future and duplicate Lost log rows | D7 remains one deal, latest valid Lost date Dec 4 | Pass |
| Won with zero amount and valid closure date; non-INR Won | Count both, exclude invalid values from sum and average | Pass |
| Missing Lost history, Won date before creation, future Won date | Not in closed period; retain as all-date exceptions | Pass |
| Two people share full name, blank owner | Distinct labels for both IDs, Unassigned for blank | Pass |
| Same-day Won | Cycle 0 days | Pass |
| Source filter and no-closure-date exception scope | Source isolates matching deals; date cannot hide missing-date exceptions | Pass |

### Pending on actual site

1. After migration, open Insights → Sales Performance. Confirm all 19 widgets render without query/permission errors. Confirm native default Closure Period is This Month, and the compact layout fits laptop and narrow displays. This is the runtime gate, not claimed complete by the offline checks.
2. Compare current-month Won and Lost against native CRM records and status logs. If required, use an isolated controlled fixture rather than modifying production history. Confirm amounts use correct INR fields, not quotes/invoices.
3. Change Closure Period to a different month or a wider range. Confirm all 14 linked widgets update and the five current/quality widgets stay independent. Change Salesperson and Source; confirm all 19 widgets respond. Check duplicate display names and Unassigned if present.
4. Confirm the period with no closed outcomes gives N/A/blank win rate and average rather than 0%. Confirm the donut, grouped bars, monthly bars, labels, tooltips and native drill-downs. On a wider period, monthly buckets must be chronological. Do not interpret the chart as a frozen historical snapshot.
5. Test records with missing date/value, non-INR currency, current Lost without matching history, and reopened deals. Confirm exception rows are visible even for a narrow period and do not inflate sums or duplicate deal counts.
6. Verify manager and two different salesperson sessions if sharing beyond demo admin. Current native Site DB permissions may restrict tables/rows; a user with missing source access may see Not Permitted rather than empty data. No permissions bypass or custom roles have been introduced. Verify underlying record/query access, exports, and chart drills separately. Keep scope restricted until actual access is proven.
7. Record actual query results, screenshots and any rendering problems. Confirm Dashboards 01–03 unchanged. If rollback of this new workbook is needed, remove only this new shipped definition under controlled change and follow the standard workbook import/removal rules; do not modify existing workbooks or CRM data.

## 11. Source and compatibility references

- User's SOP: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 04 printed p.13, fixture p.24, foundation rules p.9, general verification checklist p.25.
- Authoring template: latest delivered `crm-dashboard-ui-v2/yob_business_owner.json` and companion Sales Pipeline/Follow-up JSONs (same standard workbook and chart schema; no edit to originals).
- Frappe CRM v16.7.0 commit `8daa5ca`: [CRM Deal schema](https://github.com/frappe/crm/blob/8daa5ca/crm/fcrm/doctype/crm_deal/crm_deal.json), [CRM Deal Status schema](https://github.com/frappe/crm/blob/8daa5ca/crm/fcrm/doctype/crm_deal_status/crm_deal_status.json), [CRM Status Change Log schema](https://github.com/frappe/crm/blob/8daa5ca/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.json).
- Frappe Insights 3.51.0 commit `4684507`: [query types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/query.types.ts), [chart types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/chart.types.ts), [dashboard types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/workbook.types.ts), [native expressions](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis/functions.py), [query builder](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis_utils.py), [standard workbook restore](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py).

**Completion boundary:** JSON and reference are generated and offline-verified. Live import, query execution, permissions, actual rendering and native interaction checks remain pending. No application or database changes, builds, migrations, commits or pushes have been performed in the user's environment.
