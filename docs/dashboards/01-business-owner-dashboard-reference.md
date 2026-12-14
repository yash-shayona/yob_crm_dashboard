# Dashboard 01 — Business Owner | KPI & Query Reference

Developer and functional reference · `yob_crm_dashboard` · Frappe CRM v16.7.0 / Insights v3.51.0

**Purpose:** A business owner’s live overview of pipeline, forecast, confirmed/lost business, outstanding follow-ups, quotations and revenue risk.

## Workbook identification

| Property | Value |
| --- | --- |
| Module | YOB CRM Dashboard |
| Workbook ID | `yob-business-owner` |
| Dashboard ID | `yob-business-owner-business-owner` |
| Standard workbook | 1 |
| Queries | 13 Query Builder queries |
| Widgets | 32 (24 Number cards, 1 horizontal bar chart(s), 1 line chart(s), 6 tables) |
| Shipped JSON path (relative to app root) | `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_business_owner/yob_business_owner.json` |
| Inspected reference JSON | `yob_business_owner_query_builder.json` |
| Reference JSON modified | `2026-12-09 11:20:41.247740` |
| Reference JSON SHA-256 | `213d79d75ebe7e78b3db9504d835921ae202b2d440676749741a9b6cb58be941` |

**Local-change note:** The downloaded reference JSON contains Salesperson, Territory and Industry filter objects. The user confirmed removing Territory and Industry from the installed Business Owner dashboard and successfully migrating. This document treats Salesperson as the current intended filter; all queries and chart definitions are taken from the original Query Builder artifact. The edited local JSON was not available for byte-for-byte comparison.

## How to read and maintain this workbook

- **Source:** `Site DB`, the same Frappe site's database. Every query in this workbook is a native Insights Query Builder query with live connection enabled. There are no native SQL or script query operations.
- **Query Builder workflow:** open **Insights > Workbooks > [workbook name] > Queries**. Select the query named below and inspect Source, Select, Join, Filter, Calculated Column and Summarize operations. Run the query to inspect the resulting rows. The Technical Appendix lists the actual operations and expressions for maintenance.
- **Chart workflow:** open the corresponding chart from the workbook's Charts tab. Check Query, Filters, dimensions, measures and sort/limit. The Number cards aggregate query results; their info icon explains the metric. A chart's filter is in addition to dashboard filters. Supported drill-downs can help identify underlying rows; for SUM-of-flag metrics, explicitly filter the flag to 1 when checking contributing records.
- **Aggregation vocabulary:** `SUM` adds values; `COUNT DISTINCT` counts unique record IDs; `MAX`/`MIN` chooses the largest/smallest value; `AVG` averages known values. A 1/0 flag means yes/no. `case` without an else returns null for unmatched records; null monetary amounts are not valid zero-value deals. Number cards format money in INR (no currency conversion); the configured monetary readings round the display to whole rupees, not the stored amounts.
- **Identity:** Frappe's document primary key is `name`. In these standard workbooks, IDs are fixed by the shipped JSON. The workbook's `queries`, `charts` and `dashboards` are keyed by these names. Each chart's `query` references a query ID; dashboard `items[].chart` references a chart ID; filter `items[].links` maps chart IDs to query IDs and column names. `layout.i` is a cell ID, not a separate DocType primary key.
- **Security:** standard shipped charts run with the reader's permissions (`run_as_owner` is forced to 0 on standard import). The Site DB applies Frappe Desk row/column permissions, including CRM permission-query hooks. Turning off Insights Team permissions does not bypass these rules. No custom roles are configured by these workbook files; the standard dashboard importer defaults to `Desk User` where no roles are supplied. Visibility is not the same as row-level authorization. A reader lacking access to a joined required table may get Not Permitted. A shared thumbnail is intentionally unavailable for standard dashboards. Test with actual users before customer deployment.
- **Maintenance:** keep the JSON IDs and internal references stable when changing a workbook. Update the root `modified` timestamp (using site time) when manually changing the shipped file, then run `bench --site crm-demo.localhost migrate` and refresh. Migrate can skip an older JSON timestamp; Insights also logs and rolls back a failed workbook import, so check Error Log if an expected change is missing. Back up before changes. This document is documentation only and does not modify the app or data.

## Business rules and reporting periods

### Deal values and statuses

- `CRM Deal.status` joins `CRM Deal Status.name`. The status master's `type`, not a hardcoded stage label, decides whether a deal is active (`Open` or `Ongoing`), `On Hold`, `Won` or `Lost`. Missing/unrecognized types are flagged as Unknown; `position` controls stage order (fallback 9999).
- `expected_value` (E) is `CRM Deal.expected_deal_value` only when currency is INR and value is positive; otherwise null. `weighted_value` (W) = E × stored `probability` / 100 when probability is 0–100 inclusive. Zero probability is valid, not a missing value. `confirmed_value` (B) is the positive INR `CRM Deal.deal_value` only on current Won deals. Do not add E, W and B together or substitute quotation totals for E/B.
- Active and held counts do not require a valid monetary amount. Monetary sums exclude unknown/ineligible amounts. `deal_owner`, not the creator (`owner`), identifies salesperson; User.full_name is used for display with a fallback to the assigned ID (or Unassigned). Owner Performance groups by both display name and owner ID.

### Time logic

| Metric group | Date field / period | Meaning |
|---|---|---|
| Active / held pipeline | Current status; no creation/closure date restriction | Current opportunities of any creation month |
| Next-month forecast | `expected_closure_date` in next calendar month | Active deal count and gross/weighted estimate for that month |
| Won this month | `closed_date` in current calendar month, not before creation and not after today | Current Won records only |
| Lost this month | Date of current reliable Lost interval (`stage_entered_at`) in current month, no future date | Current Lost records only; never `modified` |
| Win rate | Current-month Won and Lost counts | Won / (Won + Lost); zero denominator is null/N/A |
| Confirmed Business by Month | Valid `closed_date`, grouped by calendar month | All available current Won closure months; not an immutable historical ledger |
| Follow-ups, uncontacted leads, quotations and risk | As of query execution | Current work queue; not a monthly total |

`now()` is the site's timestamp (Asia/Kolkata for the demo) and `now().cast('date')` is today's date. Example: on 9 December 2026, This Month covers valid outcomes from 1–9 December and Next Month means January 2027. Months roll forward automatically. The workbook has no report-period/date selector and no separate dynamic as-of-date card. Past pipeline snapshots are not stored; reopening or reassigning a deal changes the current-state report.

### Reliable stage history and interaction

`Current Deal Stage History` reads the child `CRM Status Change Log`: `parenttype=CRM Deal`, `parentfield=status_change_log`, `to_date` unset, `from_date` set. It joins the deal by `parent`, keeps logs whose `from` equals current deal status and whose start is between creation and now, then keeps the first row per deal ordered by `idx`, `from_date`, `name` descending. This prevents multiple log rows duplicating deal money. If none qualifies, `stage_entered_at` remains null (no creation fallback for stage entry); Lost date and stage-age-dependent rules are unknown. Stage days = calendar date difference from entry to now.

The latest of `last_inbound_at`, `last_outbound_at` and `custom_last_manual_contact_at` is the deal's `last_interaction_at`. `inactivity_days` is calendar days from that valid timestamp; if there is no recorded interaction and creation is valid, it uses creation age (not proof of no customer contact). Invalid future/before-creation interaction dates are flagged and inactivity stays unknown.

### Leads and follow-ups

Active lead = status type Open/Ongoing, `converted` is 0 (null treated as 0), and no deal links to the lead. A lead with a linked deal is excluded even if its converted flag is not set. Uncontacted = active lead with no `first_responded_on` and no outbound/manual contact timestamp. This is a missing-recorded-contact indicator, not proof nobody ever contacted the customer.

A dated follow-up is a `CRM Task` with status Backlog, Todo or In Progress, `custom_activity_type` in Follow-up, Call, Meeting, Demo, Email, and a set `due_date`. For all-day tasks overdue means due date **before today**; otherwise due timestamp **before now**. Done/Canceled, untyped or undated tasks do not qualify. Tasks join existing lead/deal parents using `reference_doctype:reference_docname` to avoid mixing different DocTypes. The KPI counts distinct active parent IDs, not tasks. The task's `assigned_to` is separate from the parent salesperson; dashboard filtering is by the parent owner. For task filtering the user-label fallback comes from the joined User record (`task_salesperson`), so an unresolved owner can appear as Unassigned even when the deal itself falls back to an ID.

### Quotations

`Quotation.crm_deal` links to the existing CRM Deal (inner join); the deal supplies salesperson/organization. `Submitted Quotation Amendments` identifies an original quote named in `amended_from` by a submitted quote. `Q_QUOTE` excludes these superseded originals from eligible flags and requires `docstatus=1`. The logic does not collapse all independent offers to one latest quote per deal.

| Classification | Exact eligibility |
|---|---|
| Pending | Current eligible submitted quote, status Open/Replied, `valid_till >= today` |
| Expired | Current eligible submitted quote, native status Expired OR Open/Replied with `valid_till < today` |
| Unknown validity | Current eligible submitted Open/Replied quote with no `valid_till` |
| Invalid amount | Pending or expired quote whose `quote_value` is null (not positive INR `net_total`) |

Quote money uses `net_total` (before tax), not `grand_total`. Counts may include quotes with invalid monetary amounts. The pending/expired quote totals are gross offered values, not guaranteed orders, and are not restricted to active parent deals. Distinct deals with pending quotes are counted separately. The queue also includes unknown-validity quotes (Pending and Expired flags both 0). Draft, cancelled, superseded, Ordered and Lost quotes do not contribute to these metrics. Native Expired status is sufficient even if validity is missing. No quote amount replaces a deal estimate.

### Revenue-at-risk rules

`Q_RISK` first restricts `Q_DEALS` to active deals. It left-joins dated follow-up summaries and expired quote counts **already aggregated per deal**. A missing task/quote aggregate means 0. Each rule is a 1/0 flag and contributes once per deal.

| Rule | Exact test | Points |
|---|---|---:|
| R1 — Overdue follow-up | `overdue_followups > 0` | 25 |
| R2 — Inactive | `inactivity_days > max_inactive_days` | 20 |
| R3 — Stalled stage | `stage_days > max_stage_days` | 25 |
| R4 — Closure overdue | `expected_closure_date < today` | 20 |
| R5 — No dated follow-up | `dated_followups == 0` | 10 |

Risk score = 25×R1 + 20×R2 + 25×R3 + 20×R4 + 10×R5. High ≥60; Medium 30–59; Low 1–29; None detected = 0. This is a heuristic, not a win/loss probability. Count a deal with score >0 once; add its E once to Revenue at Risk. A missing E still permits a flagged deal count. Expired quotes are context in the action table, not an extra risk score. Missing dates can make a specific rule unknown/false; zero score is not a guarantee the deal is healthy.

**Known scope gap:** actual On Hold status is excluded from active pipeline/risk. `custom_hold_until` is selected and carried through to Q_RISK, but is not used as a condition, score, hold-expiry action or displayed table column. The guide's future-hold suppression for an otherwise active deal is not implemented. No automatic CRM status update occurs.

## Main native data sources

| DocType | Principal source fields / relationship |
|---|---|
| CRM Deal | `name`, `status`, `creation`, `deal_owner`, `lead`, `organization`, `currency`, `expected_deal_value`, `deal_value`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `last_inbound_at`, `last_outbound_at` |
| CRM Deal Status | `name`, `type`, `position`; joins current deal status |
| CRM Lead | `name`, `lead_name`, `organization`, `status`, `lead_owner`, `creation`, `converted`, `first_responded_on`, `last_outbound_at` |
| CRM Lead Status | `name`, `type`; joins current lead status |
| CRM Status Change Log | `parent`, `parenttype`, `parentfield`, `from`, `from_date`, `to_date`, `idx`, `name` |
| CRM Task | `name`, `title`, `status`, `reference_doctype`, `reference_docname`, `assigned_to`, `priority`, `due_date`, `all_day` |
| Quotation | `name`, `crm_deal`, `company`, `currency`, `status`, `docstatus`, `transaction_date`, `valid_till`, `net_total`, `amended_from` |
| User | `name`, `full_name`; salesperson display labels |

The queries also retain territory/industry context and the deal source field. See the appendix for exact selected columns. This workbook requires the already-installed ERPNext same-site quotation integration and the six custom fields below; it is not a CRM-only workbook as shipped.

## Custom field inventory and exact impact

Six fields were introduced for Dashboard 01; five participate in calculations and one is read-only in the query pipeline.

| DocType | Fieldname | Implemented usage | Widgets affected |
|---|---|---|---|
| CRM Lead | `custom_last_manual_contact_at` | Q_LEADS derives latest outbound/manual `last_contact_at`; non-null contact prevents `is_uncontacted=1` | Uncontacted Leads; Uncontacted Lead Queue |
| CRM Deal | `custom_last_manual_contact_at` | Deal Context → Q_DEALS latest `last_interaction_at`; inactivity age and invalid interaction date | Deals at Risk, Revenue at Risk, Top 10 At-Risk Deals by Value, Deal Data Quality by Status Type |
| CRM Deal | `custom_hold_until` | Selected in Deal Context, Q_DEALS and Q_RISK; not used in any formula/filter/widget | None in current implementation |
| CRM Task | `custom_activity_type` | Renamed `activity_type` in Q_TASKS; determines dated follow-up eligibility | Overdue Leads, Overdue Deals, Overdue Follow-up Queue; risk via R1/R5 and action table |
| CRM Deal Status | `custom_max_stage_days` | Positive configured value; otherwise 14 days. Q_RISK R3 tests strictly greater than threshold | Risk cards/table |
| CRM Deal Status | `custom_max_inactive_days` | Positive configured value; otherwise 7 days. Q_RISK R2 tests strictly greater than threshold | Risk cards/table |

Other custom CRM fields from the wider 14-dashboard plan (activity outcome/completion, target etc.) are not required by this workbook. `Quotation.crm_deal` is the same-site integration link, not a newly authored Dashboard 01 field.

## Dashboard filter mapping

| Filter | Current intended state | Query column / scope |
|---|---|---|
| Salesperson | Retained | `salesperson` across all 32 widgets (lead owner for lead metrics, deal owner for deal/quote/risk metrics, parent owner for tasks). No preselected value. |
| Territory | Removed locally | Original JSON linked `territory` to all 32 charts; query columns remain, but no dashboard filter is required. |
| Industry | Removed locally | Original JSON linked `industry` to all 32 charts; query columns remain, but no dashboard filter is required. |
| Date | Not present | Each KPI uses its own time semantics above; no universal date filter. |

The original Salesperson filter uses display names, not unique user IDs. Identical names could select more than one owner; the owner table retains the owner ID for distinction. These are analytic filters, not access-control rules.

## Query map

| Query (exact title) | Grain and responsibility |
| --- | --- |
| Q_DEALS | One row per deal. Sources Deal Context + current stage history. Centralizes expected, weighted and confirmed values; calendar-month flags, owner/currency checks, interaction/age calculations and deal data-quality flags. Feeds deal-related cards plus the stage, confirmed-month, owner and quality views. |
| Q_LEADS | One row per lead. Reads CRM Lead, left-joins CRM Lead Status, User and Converted Lead Links. Derives active unconverted/uncontacted flags and owner label. Feeds uncontacted KPI/queue and lead task parent helper. |
| Q_TASKS | One row per linked task. Reads CRM Task and joins the unified parent list by composite key. Calculates dated follow-up and overdue flags. Feeds overdue cards/queue and per-deal follow-up summary. |
| Q_QUOTE | One row per linked quotation. Reads Quotation, inner joins Deal Context and left joins submitted amendment helper. Calculates pending/expired eligibility and pre-tax value flags. Feeds quote cards/queue and expired-quote summary. |
| Q_RISK | One row per current active deal. Q_DEALS + dated follow-up and expired-quote aggregates. Derives five risk rules, score, level, reason string and at-risk amount. |
| Deal Context - Status and Owner | One row per deal. CRM Deal → left join CRM Deal Status on status=name, then User on deal_owner=name. Selects native/context fields, status flags, owner labels, custom threshold defaults. Shared helper, not a dashboard chart. |
| Current Deal Stage History | At most one reliable current log row per deal. Filters CRM Status Change Log and joins Deal Context; ranks valid current rows by descending idx/start/name. Returns deal ID and stage entry timestamp. |
| Converted Lead Links | One row per nonblank CRM Deal.lead. Groups linked deals by lead ID and keeps existence only; prevents one lead with multiple deals inflating the lead query. |
| Lead Task Parents | One row per lead with a composite `CRM Lead:<id>` key and active/owner context from Q_LEADS. |
| Task Parents - Deals and Leads | One row per valid lead/deal parent. Builds `CRM Deal:<id>` and unions lead parent keys. Used to match tasks by both DocType and ID. |
| Submitted Quotation Amendments | One row per superseded quotation ID from `amended_from` of submitted quotations. An existence join excludes superseded offers from quote metrics. |
| Dated Follow-ups by Deal | One row per CRM Deal with qualifying dated open tasks. Counts dated tasks, sums overdue flags and takes minimum due date. Prevents task joins inflating deal value. |
| Expired Quotations by Deal | One row per deal with expired eligible quotes. Counts quote IDs; supplies context to risk table without duplicating deals. |

## KPI cards — exact implementation

Each card uses the Query Builder query named below. The measure column shows the actual aggregation or expression in the chart configuration. Blank chart filters mean inclusion flags are already calculated upstream, not that all rows contribute money or counts.

| KPI title | Source query | Business meaning | Chart filter (in addition to query/dashboard) | Reading |
| --- | --- | --- | --- | --- |
| Active Pipeline Value | Q_DEALS | Current Open/Ongoing deals; valid positive INR estimates only. | None beyond query and linked dashboard filters | `SUM(active_pipeline_value)` |
| Active Deals | Q_DEALS | Current Open/Ongoing deals, regardless of value completeness. | None beyond query and linked dashboard filters | `SUM(is_active)` |
| On Hold Value | Q_DEALS | Current On Hold deals; outside active pipeline. | None beyond query and linked dashboard filters | `SUM(hold_pipeline_value)` |
| On Hold Deals | Q_DEALS | Count of current On Hold opportunities. | None beyond query and linked dashboard filters | `SUM(is_on_hold)` |
| Expected Orders Next Month | Q_DEALS | Probability-weighted INR estimate of active deals expected in next calendar month; not an order guarantee. | None beyond query and linked dashboard filters | `SUM(forecast_weighted_value)` |
| Gross Forecast Next Month | Q_DEALS | Unweighted positive INR estimate; not additive to weighted forecast. | None beyond query and linked dashboard filters | `SUM(forecast_gross_value)` |
| Forecast Deals Next Month | Q_DEALS | Active deals with expected closure in next calendar month. | None beyond query and linked dashboard filters | `SUM(forecast_deal_count)` |
| Confirmed Business This Month | Q_DEALS | Current Won deals closed this calendar month, positive agreed INR value; not invoices or cash. | None beyond query and linked dashboard filters | `SUM(won_this_month_value)` |
| Won Deals This Month | Q_DEALS | Won deals with valid closure date this month. | None beyond query and linked dashboard filters | `SUM(won_this_month_count)` |
| Lost Value This Month | Q_DEALS | Current Lost deals entering Lost this month, positive INR estimate. | None beyond query and linked dashboard filters | `SUM(lost_this_month_value)` |
| Lost Deals This Month | Q_DEALS | Current Lost deals with valid current Lost interval this month. | None beyond query and linked dashboard filters | `SUM(lost_this_month_count)` |
| Win Rate This Month | Q_DEALS | Won / (Won + Lost) for the current-month closed cohort. Empty denominator is N/A. | None beyond query and linked dashboard filters | `sum(won_this_month_count) / null_if(sum(closed_this_month_count), 0)` (formatted as %) |
| Overdue Leads | Q_TASKS | Distinct active unconverted leads with overdue open typed follow-up tasks. | `parent_type` = `"CRM Lead"` AND `is_active_parent` = `1` AND `is_overdue` = `1` | `COUNT DISTINCT(parent_id)` |
| Overdue Deals | Q_TASKS | Distinct active deals with overdue open typed follow-up tasks. | `parent_type` = `"CRM Deal"` AND `is_active_parent` = `1` AND `is_overdue` = `1` | `COUNT DISTINCT(parent_id)` |
| Uncontacted Leads | Q_LEADS | Active unconverted leads without a recorded first response or outbound/manual contact. | None beyond query and linked dashboard filters | `SUM(is_uncontacted)` |
| Pending Quotation Value | Q_QUOTE | Submitted, valid, unresolved linked quotations; positive INR net_total, before tax. | None beyond query and linked dashboard filters | `SUM(pending_value)` |
| Pending Quotations | Q_QUOTE | Count distinct submitted valid open/replied offers. | None beyond query and linked dashboard filters | `SUM(is_pending)` |
| Deals with Pending Quotations | Q_QUOTE | Distinct deals linked to valid pending quotations. | `is_pending` = `1` | `COUNT DISTINCT(deal_id)` |
| Expired Quotation Value | Q_QUOTE | Expired unresolved submitted linked quotes; separate from valid pending offers. | None beyond query and linked dashboard filters | `SUM(expired_value)` |
| Expired Quotations | Q_QUOTE | Unresolved expired linked quotation documents. | None beyond query and linked dashboard filters | `SUM(is_expired)` |
| Revenue at Risk | Q_RISK | Active deals with at least one risk rule; positive INR expected value counted once per deal. | None beyond query and linked dashboard filters | `SUM(at_risk_value)` |
| Deals at Risk | Q_RISK | Distinct active deals with a positive risk score. | None beyond query and linked dashboard filters | `SUM(is_at_risk)` |
| Closed Outcomes This Month | Q_DEALS | Denominator of the current-month win rate. | None beyond query and linked dashboard filters | `SUM(closed_this_month_count)` |
| Quotation Data Exceptions | Q_QUOTE | Missing validity or nonpositive/non-INR amounts on unresolved submitted offers; counts issue flags. | None beyond query and linked dashboard filters | `sum(unknown_validity) + sum(invalid_quote_value)` |

## Charts and tables — exact implementation

The chart title, source, grouping, filters, all configured measures, sort order and result limit below are read directly from the workbook. A table with a deal/task/quotation ID groups on that ID and other displayed dimensions; MAX of a deal-level metric displays the single value rather than adding it again.

### Active Pipeline by Stage

Active deals only; stage order follows the native status master.

- Type: Row
- Query: **Q_DEALS**
- Chart filters: `is_active` = `1`
- Group by: Stage = `status`
- Measures:
  - Expected Value: `SUM(expected_value)`
- Tooltip measures: Stage Position = `MIN(stage_position)`; Deals = `COUNT DISTINCT(deal_id)`
- Sort: Stage Position ASC. Result limit: 100.

### Confirmed Business by Month

Historical current Won deals by their recorded closure month; no invoice revenue.

- Type: Line
- Query: **Q_DEALS**
- Chart filters: `is_won` = `1` AND `invalid_won_date` = `0`
- Group by: Month = `closed_date` (month)
- Measures:
  - Confirmed Business: `SUM(confirmed_value)`
- Sort: Month ASC. Result limit: 100.

### Owner Performance - This Month and Pipeline

Current assigned owner attribution; the active pipeline is a live snapshot.

- Type: Table
- Query: **Q_DEALS**
- Chart filters: None beyond query and linked dashboard filters
- Row columns (display name = source field): Salesperson = `salesperson`; Owner ID = `deal_owner`
- Measures:
  - Active Pipeline: `SUM(active_pipeline_value)`
  - Confirmed This Month: `SUM(won_this_month_value)`
  - Won: `SUM(won_this_month_count)`
  - Lost: `SUM(lost_this_month_count)`
  - Lost Value: `SUM(lost_this_month_value)`
  - Win Rate: `sum(won_this_month_count) / null_if(sum(closed_this_month_count), 0)` (formatted as %)
- Sort: Confirmed This Month DESC. Result limit: 100.

### Top 10 At-Risk Deals by Value

One row per flagged deal. Risk score is a heuristic, not win probability. Expired quotes are a separate alert, not a score component.

- Type: Table
- Query: **Q_RISK**
- Chart filters: `is_at_risk` = `1`
- Row columns (display name = source field): Deal = `deal_id`; Organization = `organization`; Salesperson = `salesperson`; Stage = `status`; Risk Level = `risk_level`; Risk Reasons = `risk_reasons`; Next Action = `next_step`
- Measures:
  - Expected Value: `MAX(expected_value)`
  - Risk Score: `MAX(risk_score)`
  - Stage Days: `MAX(stage_days)`
  - Overdue Tasks: `MAX(overdue_followups)`
  - Expired Quotes: `MAX(expired_quotes)`
- Sort: Expected Value DESC, Deal ASC. Result limit: 10.
- Ranking is expected value, not risk score; null estimate is not explicitly excluded. Expired quote count is context only.

### Overdue Follow-up Queue

One row per overdue typed task; parent KPI cards count distinct records.

- Type: Table
- Query: **Q_TASKS**
- Chart filters: `is_active_parent` = `1` AND `is_overdue` = `1`
- Row columns (display name = source field): Task = `task_id`; Parent Type = `parent_type`; Lead / Deal = `parent_id`; Organization = `organization`; Parent Owner = `salesperson`; Assigned To = `assigned_to`; Priority = `priority`; Due = `due_date`
- Measures:
  - Overdue: `MAX(is_overdue)`
- Sort: Due ASC. Result limit: 30.

### Uncontacted Lead Queue

No recorded first response or outbound/manual contact; not proof that no contact occurred.

- Type: Table
- Query: **Q_LEADS**
- Chart filters: `is_uncontacted` = `1`
- Row columns (display name = source field): Lead = `lead_id`; Lead Name = `lead_name`; Organization = `organization`; Lead Owner = `salesperson`; Stage = `status`; Created = `created_at`
- Measures:
  - Uncontacted: `MAX(is_uncontacted)`
- Sort: Created ASC. Result limit: 30.

### Pending and Expired Quotation Queue

Pending, expired and unknown-validity linked quotations. Draft and cancelled offers excluded.

- Type: Table
- Query: **Q_QUOTE**
- Chart filters: `is_pending` = `1` OR `is_expired` = `1` OR `unknown_validity` = `1`
- Row columns (display name = source field): Quotation = `quotation_id`; Deal = `deal_id`; Organization = `organization`; Salesperson = `salesperson`; Native Status = `status`; Valid Till = `valid_till`
- Measures:
  - Net Value: `MAX(quote_value)`
  - Pending: `MAX(is_pending)`
  - Expired: `MAX(is_expired)`
- Sort: Expired DESC, Pending DESC, Valid Till ASC. Result limit: 30.

### Deal Data Quality by Status Type

Issue counts may overlap. Unknown dates or values are not replaced with today or quoted values.

- Type: Table
- Query: **Q_DEALS**
- Chart filters: None beyond query and linked dashboard filters
- Row columns (display name = source field): Status Type = `status_type`
- Measures:
  - Missing Active Estimate: `SUM(missing_active_value)`
  - Missing Won Value: `SUM(missing_won_value)`
  - Invalid Probability: `SUM(invalid_probability)`
  - Missing Expected Date: `SUM(missing_expected_date)`
  - Invalid Won Date: `SUM(invalid_won_date)`
  - Missing Stage History: `SUM(missing_stage_history)`
  - Missing Owner: `SUM(missing_owner)`
  - Non-INR / Missing Currency: `SUM(invalid_currency)`
  - Invalid Interaction Date: `SUM(invalid_interaction_date)`
  - Unknown Status: `SUM(unknown_status)`
- Sort: Status Type ASC. Result limit: 100.

## Verify against the running demo (read-only)

1. Open the Business Owner workbook. Expect 13 Query Builder queries, 32 charts and one dashboard. After the user's filter removal, only Salesperson should be visible. Inspect Q_DEALS and confirm there is one row per `deal_id`. Open a chart and use its info tooltip and Query/Filters/Measures settings.
2. With Salesperson unset and an authorized administrator, compare Q_DEALS rows where `is_active=1` and `is_on_hold=1` against CRM Deal list grouped by status type. The original manufacturing demo was seeded with 120 deals (54 active, 6 held, 36 won and 24 lost); the previously displayed dashboard had Active Deals 54 and On Hold Deals 6. These are baseline checks only, not guaranteed live counts after edits. The sum of `active_pipeline_value` must match the unfiltered Sales Pipeline dashboard's Active Pipeline Value, under the same user and source data.
3. Check current-month flags by filtering `won_this_month_count=1` or `lost_this_month_count=1`, inspect `closed_date`/`lost_date`, and sum the associated values. Check next month using `forecast_deal_count=1`; a deal with probability 0 counts but contributes zero weighted value. Missing estimates must not inflate monetary sums.
4. Check Q_TASKS with `is_active_parent=1` and `is_overdue=1`. Count distinct `parent_id` separately for CRM Lead and CRM Deal. An opportunity with two overdue tasks contributes once to the KPI, twice to the task queue before its display limit.
5. Check Q_QUOTE pending/expired/unknown flags; count distinct deal IDs only for the Deals with Pending Quotations KPI. Pending and expired sums must not duplicate deal money. Compare the quote queue to these flags; the queue has a 30-row cap, so its visible rows need not equal total counts.
6. Inspect Q_RISK per deal. Verify its score by summing rule points and confirm no held deals; the Top 10 table is capped and sorted by expected value rather than score. Verify the threshold custom fields from the status master.
7. Log in separately as intended owner/manager/salesperson accounts and compare permitted CRM Deal/Lead lists with chart outputs. Test all joined source tables and ensure dashboard visibility is appropriate. Do not enable owner execution to bypass missing permissions.

**Verification boundary:** this file documents the downloaded Query Builder JSON and the user's reported successful filter removal. The actual local modified workbook and current live database are not accessible here. This is not a live data reconciliation or permission certification. No query, database or app was changed in creating this document.

## Official implementation references (pinned versions)

- [Frappe CRM v16.7.0 DocType definitions](https://github.com/frappe/crm/tree/v16.7.0/crm/fcrm/doctype) and [native CRM workbook](https://github.com/frappe/crm/blob/v16.7.0/crm/fcrm/insights_workbook/crm/crm.json).
- [Insights v3.51.0 features](https://github.com/frappe/insights/blob/4684507/docs/features.md), [Query Builder operation types](https://github.com/frappe/insights/blob/4684507/frontend/src2/types/query.types.ts) and [expression functions](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_data_source_v3/ibis/functions.py).
- [Standard workbook restore and ID mapping](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_workbook/insights_workbook.py), [shipped workbook migration](https://github.com/frappe/insights/blob/4684507/insights/standard.py) and [Frappe timestamp-based import](https://github.com/frappe/frappe/blob/691443f/frappe/modules/import_file.py).
- [Site DB permissions decision](https://github.com/frappe/insights/blob/4684507/docs/adr/site-data-follows-desk-only.md), [actual Site DB permission implementation](https://github.com/frappe/insights/blob/4684507/insights/insights/doctype/insights_table_v3/insights_table_v3.py) and [CRM permission hooks](https://github.com/frappe/crm/blob/8daa5ca/crm/hooks.py).
- Project requirement: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx` (Dashboard 01/02 functional specification). The shipped JSON is the source of truth for the **implemented** calculations; this reference does not silently substitute guide requirements for missing implementation.

## Technical appendix — exact Query Builder steps

Use this section only when debugging/editing the queries. The preceding sections explain the business logic without needing SQL. Each list below follows the stored `operations` array in order; column names and expressions are copied from the reference JSON. A Join includes the selected right-side columns and its matching key automatically.

### Q_DEALS

ID: `yob-business-owner-q-deals` · 29 operations

1. Source: **Deal Context - Status and Owner** (`yob-business-owner-deal-context`)
2. Left join **Current Deal Stage History** (`yob-business-owner-stage-history`) on `deal_id` = `stage_deal_id`. Bring `stage_entered_at`.
3. Calculated column `lost_date` (Date): `case(is_lost == 1, stage_entered_at.cast('date'))`
4. Calculated column `last_contact_pair` (Datetime): `case(is_not_set(last_inbound_at), last_outbound_at, is_not_set(last_outbound_at), last_inbound_at, last_inbound_at >= last_outbound_at, last_inbound_at, last_outbound_at)`
5. Calculated column `last_interaction_at` (Datetime): `case(is_not_set(last_contact_pair), custom_last_manual_contact_at, is_not_set(custom_last_manual_contact_at), last_contact_pair, last_contact_pair >= custom_last_manual_contact_at, last_contact_pair, custom_last_manual_contact_at)`
6. Calculated column `expected_value` (Decimal): `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`
7. Calculated column `weighted_value` (Decimal): `case(is_set(expected_value) & (probability >= 0) & (probability <= 100), expected_value * probability / 100)`
8. Calculated column `confirmed_value` (Decimal): `case((is_won == 1) & (currency == 'INR') & (deal_value > 0), deal_value)`
9. Calculated column `active_pipeline_value` (Decimal): `if_else(is_active == 1, expected_value, 0)`
10. Calculated column `hold_pipeline_value` (Decimal): `if_else(is_on_hold == 1, expected_value, 0)`
11. Calculated column `forecast_deal_count` (Integer): `if_else((is_active == 1) & ((year(expected_closure_date) * 12 + month(expected_closure_date)) == (year(now().cast('date')) * 12 + month(now().cast('date'))) + 1), 1, 0)`
12. Calculated column `forecast_gross_value` (Decimal): `if_else(forecast_deal_count == 1, expected_value, 0)`
13. Calculated column `forecast_weighted_value` (Decimal): `if_else(forecast_deal_count == 1, weighted_value, 0)`
14. Calculated column `won_this_month_count` (Integer): `if_else((is_won == 1) & (closed_date <= now().cast('date')) & (closed_date >= created_at.cast('date')) & ((year(closed_date) * 12 + month(closed_date)) == (year(now().cast('date')) * 12 + month(now().cast('date')))), 1, 0)`
15. Calculated column `won_this_month_value` (Decimal): `if_else(won_this_month_count == 1, confirmed_value, 0)`
16. Calculated column `lost_this_month_count` (Integer): `if_else((is_lost == 1) & (lost_date <= now().cast('date')) & ((year(lost_date) * 12 + month(lost_date)) == (year(now().cast('date')) * 12 + month(now().cast('date')))), 1, 0)`
17. Calculated column `lost_this_month_value` (Decimal): `if_else(lost_this_month_count == 1, expected_value, 0)`
18. Calculated column `closed_this_month_count` (Integer): `won_this_month_count + lost_this_month_count`
19. Calculated column `missing_active_value` (Integer): `if_else((is_active == 1) & is_not_set(expected_value), 1, 0)`
20. Calculated column `missing_won_value` (Integer): `if_else((is_won == 1) & is_not_set(confirmed_value), 1, 0)`
21. Calculated column `invalid_probability` (Integer): `if_else((is_active == 1) & (is_not_set(probability) | (probability < 0) | (probability > 100)), 1, 0)`
22. Calculated column `missing_expected_date` (Integer): `if_else((is_active == 1) & is_not_set(expected_closure_date), 1, 0)`
23. Calculated column `invalid_won_date` (Integer): `if_else((is_won == 1) & (is_not_set(closed_date) | (closed_date > now().cast('date')) | (closed_date < created_at.cast('date'))), 1, 0)`
24. Calculated column `missing_stage_history` (Integer): `if_else(((is_active == 1) | (is_lost == 1)) & is_not_set(stage_entered_at), 1, 0)`
25. Calculated column `invalid_interaction_date` (Integer): `if_else((is_set(last_interaction_at) & ((last_interaction_at > now()) | (last_interaction_at < created_at))) | is_not_set(created_at) | (created_at > now()), 1, 0)`
26. Calculated column `stage_days` (Integer): `date_diff(now().cast('date'), stage_entered_at, 'day')`
27. Calculated column `inactivity_days` (Integer): `case(is_set(created_at) & (created_at <= now()) & is_not_set(last_interaction_at), date_diff(now().cast('date'), created_at, 'day'), (last_interaction_at >= created_at) & (last_interaction_at <= now()), date_diff(now().cast('date'), last_interaction_at, 'day'))`
28. Calculated column `no_recorded_interaction` (Integer): `if_else(is_not_set(last_interaction_at), 1, 0)`
29. Select columns: `deal_id`, `organization`, `lead_id`, `created_at`, `status`, `status_type`, `stage_position`, `deal_owner`, `salesperson`, `territory`, `industry`, `source`, `currency`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `custom_hold_until`, `stage_entered_at`, `lost_date`, `last_interaction_at`, `max_stage_days`, `max_inactive_days`, `expected_value`, `weighted_value`, `confirmed_value`, `is_active`, `is_on_hold`, `is_won`, `is_lost`, `unknown_status`, `missing_owner`, `invalid_currency`, `active_pipeline_value`, `hold_pipeline_value`, `forecast_deal_count`, `forecast_gross_value`, `forecast_weighted_value`, `won_this_month_count`, `won_this_month_value`, `lost_this_month_count`, `lost_this_month_value`, `closed_this_month_count`, `missing_active_value`, `missing_won_value`, `invalid_probability`, `missing_expected_date`, `invalid_won_date`, `missing_stage_history`, `invalid_interaction_date`, `stage_days`, `inactivity_days`, `no_recorded_interaction`

### Q_LEADS

ID: `yob-business-owner-q-leads` · 19 operations

1. Source: `tabCRM Lead` (`Site DB`)
2. Select columns: `name`, `lead_name`, `organization`, `status`, `lead_owner`, `territory`, `industry`, `creation`, `first_responded_on`, `last_outbound_at`, `custom_last_manual_contact_at`, `converted`
3. Rename `name` → `lead_id`
4. Rename `creation` → `created_at`
5. Left join `tabCRM Lead Status` (`Site DB`) on `status` = `name`. Bring `type`.
6. Rename `type` → `status_type`
7. Select columns: `lead_id`, `lead_name`, `organization`, `status`, `lead_owner`, `territory`, `industry`, `created_at`, `first_responded_on`, `last_outbound_at`, `custom_last_manual_contact_at`, `converted`, `status_type`
8. Left join `tabUser` (`Site DB`) on `lead_owner` = `name`. Bring `full_name`.
9. Calculated column `task_salesperson` (String): `coalesce(null_if(full_name, ''), null_if(name, ''), 'Unassigned')`
10. Calculated column `salesperson` (String): `coalesce(null_if(full_name, ''), null_if(lead_owner, ''), 'Unassigned')`
11. Left join **Converted Lead Links** (`yob-business-owner-converted-leads`) on `lead_id` = `converted_lead_id`. Bring `converted_lead_id`.
12. Calculated column `is_active` (Integer): `if_else(is_in(status_type, 'Open', 'Ongoing') & (coalesce(converted, 0) == 0) & is_not_set(converted_lead_id), 1, 0)`
13. Calculated column `status_type` (String): `coalesce(status_type, 'Unknown')`
14. Calculated column `lead_owner` (String): `coalesce(null_if(lead_owner, ''), 'Unassigned')`
15. Calculated column `territory` (String): `coalesce(null_if(territory, ''), 'Unknown')`
16. Calculated column `industry` (String): `coalesce(null_if(industry, ''), 'Unknown')`
17. Calculated column `last_contact_at` (Datetime): `case(is_not_set(last_outbound_at), custom_last_manual_contact_at, is_not_set(custom_last_manual_contact_at), last_outbound_at, last_outbound_at >= custom_last_manual_contact_at, last_outbound_at, custom_last_manual_contact_at)`
18. Calculated column `is_uncontacted` (Integer): `if_else((is_active == 1) & is_not_set(first_responded_on) & is_not_set(last_contact_at), 1, 0)`
19. Select columns: `lead_id`, `lead_name`, `organization`, `status`, `status_type`, `lead_owner`, `salesperson`, `territory`, `industry`, `created_at`, `first_responded_on`, `last_contact_at`, `is_active`, `is_uncontacted`, `task_salesperson`

### Q_TASKS

ID: `yob-business-owner-q-tasks` · 11 operations

1. Source: `tabCRM Task` (`Site DB`)
2. Select columns: `name`, `title`, `status`, `custom_activity_type`, `reference_doctype`, `reference_docname`, `assigned_to`, `priority`, `due_date`, `all_day`
3. Rename `name` → `task_id`
4. Rename `custom_activity_type` → `activity_type`
5. Rename `reference_doctype` → `parent_type`
6. Rename `reference_docname` → `parent_id`
7. Calculated column `task_parent_key` (String): `concat(parent_type, ':', parent_id)`
8. Inner join **Task Parents - Deals and Leads** (`yob-business-owner-task-parents`) on `task_parent_key` = `parent_key`. Bring `organization`, `parent_owner`, `salesperson`, `territory`, `industry`, `is_active_parent`.
9. Calculated column `is_dated_followup` (Integer): `if_else(is_in(status, 'Backlog', 'Todo', 'In Progress') & is_in(activity_type, 'Follow-up', 'Call', 'Meeting', 'Demo', 'Email') & is_set(due_date), 1, 0)`
10. Calculated column `is_overdue` (Integer): `if_else((is_dated_followup == 1) & (((all_day == 1) & (due_date.cast('date') < now().cast('date'))) | ((coalesce(all_day, 0) != 1) & (due_date < now()))), 1, 0)`
11. Select columns: `task_id`, `title`, `status`, `activity_type`, `parent_type`, `parent_id`, `organization`, `parent_owner`, `salesperson`, `territory`, `industry`, `assigned_to`, `priority`, `due_date`, `all_day`, `is_active_parent`, `is_overdue`, `is_dated_followup`

### Q_QUOTE

ID: `yob-business-owner-q-quote` · 14 operations

1. Source: `tabQuotation` (`Site DB`)
2. Select columns: `name`, `crm_deal`, `company`, `currency`, `status`, `docstatus`, `transaction_date`, `valid_till`, `net_total`
3. Rename `name` → `quotation_id`
4. Rename `crm_deal` → `linked_deal_id`
5. Inner join **Deal Context - Status and Owner** (`yob-business-owner-deal-context`) on `linked_deal_id` = `deal_id`. Bring `organization`, `deal_owner`, `salesperson`, `territory`, `industry`.
6. Left join **Submitted Quotation Amendments** (`yob-business-owner-submitted-amendments`) on `quotation_id` = `superseded_quote`. Bring `superseded_quote`.
7. Calculated column `quote_value` (Decimal): `case((currency == 'INR') & (net_total > 0), net_total)`
8. Calculated column `is_pending` (Integer): `if_else((docstatus == 1) & is_not_set(superseded_quote) & is_in(status, 'Open', 'Replied') & (valid_till >= now().cast('date')), 1, 0)`
9. Calculated column `is_expired` (Integer): `if_else((docstatus == 1) & is_not_set(superseded_quote) & ((status == 'Expired') | (is_in(status, 'Open', 'Replied') & (valid_till < now().cast('date')))), 1, 0)`
10. Calculated column `pending_value` (Decimal): `if_else(is_pending == 1, quote_value, 0)`
11. Calculated column `expired_value` (Decimal): `if_else(is_expired == 1, quote_value, 0)`
12. Calculated column `unknown_validity` (Integer): `if_else((docstatus == 1) & is_not_set(superseded_quote) & is_in(status, 'Open', 'Replied') & is_not_set(valid_till), 1, 0)`
13. Calculated column `invalid_quote_value` (Integer): `if_else(((is_pending == 1) | (is_expired == 1)) & is_not_set(quote_value), 1, 0)`
14. Select columns: `quotation_id`, `deal_id`, `organization`, `deal_owner`, `salesperson`, `territory`, `industry`, `company`, `currency`, `status`, `docstatus`, `transaction_date`, `valid_till`, `quote_value`, `is_pending`, `is_expired`, `pending_value`, `expired_value`, `unknown_validity`, `invalid_quote_value`

### Q_RISK

ID: `yob-business-owner-q-risk` · 22 operations

1. Source: **Q_DEALS** (`yob-business-owner-q-deals`)
2. Filter (AND): `is_active` = `1`
3. Left join **Dated Follow-ups by Deal** (`yob-business-owner-deal-followup-summary`) on `deal_id` = `followup_deal_id`. Bring `dated_followups`, `overdue_followups`, `next_due_date`.
4. Left join **Expired Quotations by Deal** (`yob-business-owner-expired-quote-summary`) on `deal_id` = `expired_deal_id`. Bring `expired_quotes`.
5. Calculated column `dated_followups` (Integer): `coalesce(dated_followups, 0)`
6. Calculated column `overdue_followups` (Integer): `coalesce(overdue_followups, 0)`
7. Calculated column `expired_quotes` (Integer): `coalesce(expired_quotes, 0)`
8. Calculated column `r1` (Integer): `if_else(overdue_followups > 0, 1, 0)`
9. Calculated column `r2` (Integer): `if_else(inactivity_days > max_inactive_days, 1, 0)`
10. Calculated column `r3` (Integer): `if_else(stage_days > max_stage_days, 1, 0)`
11. Calculated column `r4` (Integer): `if_else(expected_closure_date < now().cast('date'), 1, 0)`
12. Calculated column `r5` (Integer): `if_else(dated_followups == 0, 1, 0)`
13. Calculated column `risk_score` (Integer): `25 * r1 + 20 * r2 + 25 * r3 + 20 * r4 + 10 * r5`
14. Calculated column `risk_reasons` (String): `if_else(r1 == 1, 'Overdue follow-up', '')`
15. Calculated column `risk_reasons` (String): `case(r2 == 0, risk_reasons, risk_reasons == '', 'Inactive', concat(risk_reasons, ', ', 'Inactive'))`
16. Calculated column `risk_reasons` (String): `case(r3 == 0, risk_reasons, risk_reasons == '', 'Stalled stage', concat(risk_reasons, ', ', 'Stalled stage'))`
17. Calculated column `risk_reasons` (String): `case(r4 == 0, risk_reasons, risk_reasons == '', 'Closure overdue', concat(risk_reasons, ', ', 'Closure overdue'))`
18. Calculated column `risk_reasons` (String): `case(r5 == 0, risk_reasons, risk_reasons == '', 'No dated follow-up', concat(risk_reasons, ', ', 'No dated follow-up'))`
19. Calculated column `risk_level` (String): `case(risk_score >= 60, 'High', risk_score >= 30, 'Medium', risk_score > 0, 'Low', 'None detected')`
20. Calculated column `is_at_risk` (Integer): `if_else(risk_score > 0, 1, 0)`
21. Calculated column `at_risk_value` (Decimal): `if_else(is_at_risk == 1, expected_value, 0)`
22. Select columns: `deal_id`, `organization`, `lead_id`, `created_at`, `status`, `status_type`, `stage_position`, `deal_owner`, `salesperson`, `territory`, `industry`, `source`, `currency`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `custom_hold_until`, `stage_entered_at`, `lost_date`, `last_interaction_at`, `max_stage_days`, `max_inactive_days`, `expected_value`, `weighted_value`, `confirmed_value`, `is_active`, `is_on_hold`, `is_won`, `is_lost`, `unknown_status`, `missing_owner`, `invalid_currency`, `active_pipeline_value`, `hold_pipeline_value`, `forecast_deal_count`, `forecast_gross_value`, `forecast_weighted_value`, `won_this_month_count`, `won_this_month_value`, `lost_this_month_count`, `lost_this_month_value`, `closed_this_month_count`, `missing_active_value`, `missing_won_value`, `invalid_probability`, `missing_expected_date`, `invalid_won_date`, `missing_stage_history`, `invalid_interaction_date`, `stage_days`, `inactivity_days`, `no_recorded_interaction`, `dated_followups`, `overdue_followups`, `next_due_date`, `expired_quotes`, `r1`, `r2`, `r3`, `r4`, `r5`, `risk_score`, `risk_reasons`, `risk_level`, `is_at_risk`, `at_risk_value`

### Deal Context - Status and Owner

ID: `yob-business-owner-deal-context` · 28 operations

1. Source: `tabCRM Deal` (`Site DB`)
2. Select columns: `name`, `organization`, `lead`, `creation`, `status`, `deal_owner`, `territory`, `industry`, `source`, `currency`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `custom_hold_until`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `deal_value`
3. Rename `name` → `deal_id`
4. Rename `lead` → `lead_id`
5. Rename `creation` → `created_at`
6. Left join `tabCRM Deal Status` (`Site DB`) on `status` = `name`. Bring `type`, `position`, `custom_max_stage_days`, `custom_max_inactive_days`.
7. Rename `type` → `status_type`
8. Rename `position` → `stage_position`
9. Select columns: `deal_id`, `organization`, `lead_id`, `created_at`, `status`, `deal_owner`, `territory`, `industry`, `source`, `currency`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `custom_hold_until`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `deal_value`, `status_type`, `stage_position`, `custom_max_stage_days`, `custom_max_inactive_days`
10. Left join `tabUser` (`Site DB`) on `deal_owner` = `name`. Bring `full_name`.
11. Calculated column `missing_owner` (Integer): `if_else(is_not_set(deal_owner) | (deal_owner == '') | is_not_set(name), 1, 0)`
12. Calculated column `task_salesperson` (String): `coalesce(null_if(full_name, ''), null_if(name, ''), 'Unassigned')`
13. Calculated column `salesperson` (String): `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')`
14. Calculated column `deal_owner` (String): `coalesce(null_if(deal_owner, ''), 'Unassigned')`
15. Calculated column `territory` (String): `coalesce(null_if(territory, ''), 'Unknown')`
16. Calculated column `industry` (String): `coalesce(null_if(industry, ''), 'Unknown')`
17. Calculated column `next_step` (String): `coalesce(null_if(next_step, ''), 'Not recorded')`
18. Calculated column `status_type` (String): `coalesce(status_type, 'Unknown')`
19. Calculated column `stage_position` (Integer): `coalesce(stage_position, 9999)`
20. Calculated column `is_active` (Integer): `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)`
21. Calculated column `is_on_hold` (Integer): `if_else(status_type == 'On Hold', 1, 0)`
22. Calculated column `is_won` (Integer): `if_else(status_type == 'Won', 1, 0)`
23. Calculated column `is_lost` (Integer): `if_else(status_type == 'Lost', 1, 0)`
24. Calculated column `unknown_status` (Integer): `if_else(~is_in(status_type, 'Open', 'Ongoing', 'On Hold', 'Won', 'Lost'), 1, 0)`
25. Calculated column `invalid_currency` (Integer): `if_else(is_not_set(currency) | (currency != 'INR'), 1, 0)`
26. Calculated column `max_stage_days` (Integer): `if_else(custom_max_stage_days > 0, custom_max_stage_days, 14)`
27. Calculated column `max_inactive_days` (Integer): `if_else(custom_max_inactive_days > 0, custom_max_inactive_days, 7)`
28. Select columns: `deal_id`, `organization`, `lead_id`, `created_at`, `status`, `deal_owner`, `territory`, `industry`, `source`, `currency`, `probability`, `expected_closure_date`, `closed_date`, `next_step`, `lost_reason`, `custom_hold_until`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `expected_deal_value`, `deal_value`, `status_type`, `stage_position`, `salesperson`, `task_salesperson`, `is_active`, `is_on_hold`, `is_won`, `is_lost`, `unknown_status`, `missing_owner`, `invalid_currency`, `max_stage_days`, `max_inactive_days`

### Current Deal Stage History

ID: `yob-business-owner-stage-history` · 10 operations

1. Source: `tabCRM Status Change Log` (`Site DB`)
2. Select columns: `parent`, `parenttype`, `parentfield`, `from`, `from_date`, `to_date`, `idx`, `name`
3. Filter (AND): `parenttype` = `"CRM Deal"` AND `parentfield` = `"status_change_log"` AND `to_date` is unset AND `from_date` is set
4. Inner join **Deal Context - Status and Owner** (`yob-business-owner-deal-context`) on `parent` = `deal_id`. Bring `status`, `created_at`.
5. Filter (AND): `(q['from'] == status) & (from_date >= created_at) & (from_date <= now())`
6. Calculated column `latest_interval` (Integer): `is_first_row(group_by=parent, order_by=[desc(idx), desc(from_date), desc(name)])`
7. Filter (AND): `latest_interval` = `1`
8. Rename `parent` → `stage_deal_id`
9. Rename `from_date` → `stage_entered_at`
10. Select columns: `stage_deal_id`, `stage_entered_at`

### Converted Lead Links

ID: `yob-business-owner-converted-leads` · 6 operations

1. Source: `tabCRM Deal` (`Site DB`)
2. Select columns: `lead`, `name`
3. Filter (AND): `lead` is set AND `lead` != `""`
4. Rename `lead` → `converted_lead_id`
5. Summarize by converted_lead_id = `converted_lead_id`; linked_deals = `COUNT(name)`
6. Select columns: `converted_lead_id`

### Lead Task Parents

ID: `yob-business-owner-lead-task-parents` · 6 operations

1. Source: **Q_LEADS** (`yob-business-owner-q-leads`)
2. Calculated column `parent_key` (String): `concat(literal('CRM Lead:'), lead_id)`
3. Rename `lead_owner` → `parent_owner`
4. Calculated column `salesperson` (String): `task_salesperson`
5. Rename `is_active` → `is_active_parent`
6. Select columns: `parent_key`, `organization`, `parent_owner`, `salesperson`, `territory`, `industry`, `is_active_parent`

### Task Parents - Deals and Leads

ID: `yob-business-owner-task-parents` · 8 operations

1. Source: **Deal Context - Status and Owner** (`yob-business-owner-deal-context`)
2. Calculated column `parent_key` (String): `concat(literal('CRM Deal:'), deal_id)`
3. Rename `deal_owner` → `parent_owner`
4. Calculated column `salesperson` (String): `task_salesperson`
5. Rename `is_active` → `is_active_parent`
6. Select columns: `parent_key`, `organization`, `parent_owner`, `salesperson`, `territory`, `industry`, `is_active_parent`
7. Union **Lead Task Parents** (`yob-business-owner-lead-task-parents`); distinct = False
8. Select columns: `parent_key`, `organization`, `parent_owner`, `salesperson`, `territory`, `industry`, `is_active_parent`

### Submitted Quotation Amendments

ID: `yob-business-owner-submitted-amendments` · 6 operations

1. Source: `tabQuotation` (`Site DB`)
2. Select columns: `name`, `docstatus`, `amended_from`
3. Filter (AND): `docstatus` = `1` AND `amended_from` is set AND `amended_from` != `""`
4. Rename `amended_from` → `superseded_quote`
5. Summarize by superseded_quote = `superseded_quote`; amendment_count = `COUNT(name)`
6. Select columns: `superseded_quote`

### Dated Follow-ups by Deal

ID: `yob-business-owner-deal-followup-summary` · 5 operations

1. Source: **Q_TASKS** (`yob-business-owner-q-tasks`)
2. Filter (AND): `parent_type` = `"CRM Deal"` AND `is_dated_followup` = `1`
3. Rename `parent_id` → `followup_deal_id`
4. Summarize by followup_deal_id = `followup_deal_id`; dated_followups = `COUNT(task_id)`; overdue_followups = `SUM(is_overdue)`; next_due_date = `MIN(due_date)`
5. Select columns: `followup_deal_id`, `dated_followups`, `overdue_followups`, `next_due_date`

### Expired Quotations by Deal

ID: `yob-business-owner-expired-quote-summary` · 5 operations

1. Source: **Q_QUOTE** (`yob-business-owner-q-quote`)
2. Filter (AND): `is_expired` = `1`
3. Rename `deal_id` → `expired_deal_id`
4. Summarize by expired_deal_id = `expired_deal_id`; expired_quotes = `COUNT(quotation_id)`
5. Select columns: `expired_deal_id`, `expired_quotes`

## Chart ID index

| Chart title | Document ID |
| --- | --- |
| Active Pipeline Value | `yob-business-owner-active-pipeline-value` |
| Active Deals | `yob-business-owner-active-deals` |
| On Hold Value | `yob-business-owner-on-hold-value` |
| On Hold Deals | `yob-business-owner-on-hold-deals` |
| Expected Orders Next Month | `yob-business-owner-expected-orders-next-month` |
| Gross Forecast Next Month | `yob-business-owner-gross-forecast-next-month` |
| Forecast Deals Next Month | `yob-business-owner-forecast-deals-next-month` |
| Confirmed Business This Month | `yob-business-owner-confirmed-business-this-month` |
| Won Deals This Month | `yob-business-owner-won-deals-this-month` |
| Lost Value This Month | `yob-business-owner-lost-value-this-month` |
| Lost Deals This Month | `yob-business-owner-lost-deals-this-month` |
| Win Rate This Month | `yob-business-owner-win-rate-this-month` |
| Overdue Leads | `yob-business-owner-overdue-leads` |
| Overdue Deals | `yob-business-owner-overdue-deals` |
| Uncontacted Leads | `yob-business-owner-uncontacted-leads` |
| Pending Quotation Value | `yob-business-owner-pending-quotation-value` |
| Pending Quotations | `yob-business-owner-pending-quotations` |
| Deals with Pending Quotations | `yob-business-owner-pending-quotation-deals` |
| Expired Quotation Value | `yob-business-owner-expired-quotation-value` |
| Expired Quotations | `yob-business-owner-expired-quotations` |
| Revenue at Risk | `yob-business-owner-revenue-at-risk` |
| Deals at Risk | `yob-business-owner-deals-at-risk` |
| Closed Outcomes This Month | `yob-business-owner-closed-outcomes-this-month` |
| Quotation Data Exceptions | `yob-business-owner-quote-data-exceptions` |
| Active Pipeline by Stage | `yob-business-owner-pipeline-by-stage` |
| Confirmed Business by Month | `yob-business-owner-won-business-by-month` |
| Owner Performance - This Month and Pipeline | `yob-business-owner-owner-performance` |
| Top 10 At-Risk Deals by Value | `yob-business-owner-top-risk-deals` |
| Overdue Follow-up Queue | `yob-business-owner-overdue-followup-queue` |
| Uncontacted Lead Queue | `yob-business-owner-uncontacted-lead-queue` |
| Pending and Expired Quotation Queue | `yob-business-owner-unresolved-quotation-queue` |
| Deal Data Quality by Status Type | `yob-business-owner-deal-data-quality` |
