# Dashboard 07 - Lost Opportunity

**Status:** Standard native Insights workbook JSON prepared; static structure and standalone policy model checked. Live installation, SQL execution, browser rendering and role access must be verified by the owner. No site or repository was changed.

## 1. Installation and scope

- Workbook: `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lost_opportunity/yob_lost_opportunity.json` (relative to app Git root).
- Reference: `docs/dashboards/07-lost-opportunity-dashboard-reference.md`.
- Module: `YOB CRM Dashboard`; demo site `crm-demo.localhost`; workbook name `yob-lost-opportunity`.
- Use existing native Site DB, live connection, standard workbook restore on migration; no schema changes, no new custom field, no SQL/script query, no new role. Do not modify D01-D06 or Demo Data Manager. Check automation configuration before owner-controlled `bench --site crm-demo.localhost migrate`.
- D06 reported complete by owner; actual live data and manager registration have not been independently inspected.

## 2. Business contract and decisions

Source: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 07 and shared-query/native selling foundations; existing D04/D06 JSON. Current Lost means CRM Deal Status.type = Lost; one row per permitted Deal, never per quotation or history row. Estimate E is positive INR `expected_deal_value`, not earned revenue, cash or order value. Counts include invalid amounts, which are excluded from sums and flagged. Loss date is the start of the latest reliable open Lost interval, not modified or closed_date. Rank all child log rows by idx, from_date, name descending; only latest matching open current Lost interval with `from_type=Lost` and valid from_date is accepted. Preceding stage requires a completed transition with native to_type=Lost, matching destination, earlier idx, chronological start/end, and either exact end/start timestamp or adjacent idx with end no later than current start. Select latest reliable match by idx/end/name. Native CRM uses separate datetime.now calls for the previous end and new start, so exact equality is not required for adjacent rows. Otherwise Unknown. The current-interval selection is deliberately conservative for malformed histories. D04 uses latest matching open Lost interval; on malformed logs D07 may exclude a date that D04 accepts. Do not silently change D04.

Current status, owner, reason and value are mutable; reopened deals leave the loss report; re-lost deals use latest interval. No historical snapshots implied. Win rate uses D04 definition: current Won with valid native closed_date / (that Won + current Lost with known derived loss date), same period and owner/source; missing closure dates excluded. Reason/stage filters intentionally do not affect win-rate denominator. If denominator zero, expression returns null (N/A; verify native renderer does not misrepresent null as zero).

Blank lost_reason = Missing. Organization is the prospect/company name on CRM Deal. No industry/territory filter (existing owner preference). Optional competitor field is omitted; no inferred competitor. Manager-only lost_notes is NOT selected anywhere in the shared Desk User workbook (including underlying queries/exports); authorized managers can review native CRM Deal notes subject to existing permissions. Manager-only Insights notes table is not included because separate authorization was not requested; do not add it to shared workbook. No automated re-engagement.

Native lost quotation subsection is independent, all document dates. Require docstatus=1, status=Lost, no submitted amendment successor, and actual crm_deal link to permitted deal. Count quotation IDs; sum positive INR net_total; no requirement linked deal is Lost. Never sum offer value with lost deal estimates. On CRM-only deployments the quote subsection requires omission/disable; this workbook targets integrated demo.

## 3. Existing demo seed evidence

From supplied manufacturing-deals.json (not current DB): 120 deal definitions, 24 Lost, INR 62,620,000 total expected Lost value. Reasons: Budget Constraints: 1, Competition: 3, Long Sales Cycle: 2, Missing Features: 6, Pricing: 6, Unresponsive Prospect: 6.
The supplied deals.py has the same pre-Lost stage path ending in Negotiation for all Lost seed records. A one-stage distribution is legitimate for this seed, not a reason to fabricate stages or mutate existing records. Relative dates and actual post-import edits affect live totals. No extra fixture required to start.

## 4. Query inventory

| Query ID | Role | Operations |
|---|---|---:|
| `yob-lost-opportunity-deal-context` | Deal Context - Status and Owner | 20 |
| `yob-lost-opportunity-current-lost-interval` | Q_STAGE - Latest Reliable Current Lost Interval | 16 |
| `yob-lost-opportunity-previous-stage` | Q_STAGE - Preceding Completed Transition to Lost | 14 |
| `yob-lost-opportunity-owner-name-counts` | Salesperson Display Name Counts | 4 |
| `yob-lost-opportunity-q-deals` | Q_DEALS - Current Lost and Closed Cohort | 22 |
| `yob-lost-opportunity-submitted-amendments` | Submitted Quotation Amendment Parents | 6 |
| `yob-lost-opportunity-q-lost-quotes` | Q_QUOTE - Native Lost Offers (All Document Dates) | 15 |

### Physical sources and fields

| Table | Fields |
|---|---|
| `tabCRM Deal` | closed_date, creation, currency, deal_owner, deal_value, expected_deal_value, lost_reason, name, organization, source, status |
| `tabCRM Deal Status` | name, type |
| `tabUser` | full_name, name |
| `tabCRM Status Change Log` | from, from_date, from_type, idx, name, parent, parentfield, parenttype, to, to_date, to_type |
| `tabQuotation` | amended_from, company, crm_deal, currency, docstatus, name, net_total, status, transaction_date |

### Derived columns and expressions

| Query | Column | Type | Expression |
|---|---|---|---|
| `deal-context` | `missing_owner` | Integer | `if_else(is_not_set(deal_owner) &#124; (deal_owner == '') &#124; is_not_set(name), 1, 0)` |
| `deal-context` | `salesperson` | String | `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')` |
| `deal-context` | `deal_owner` | String | `coalesce(null_if(deal_owner, ''), 'Unassigned')` |
| `deal-context` | `source` | String | `coalesce(null_if(source, ''), 'Unknown')` |
| `deal-context` | `organization` | String | `coalesce(null_if(organization, ''), 'Not recorded')` |
| `deal-context` | `lost_reason` | String | `coalesce(null_if(lost_reason, ''), 'Missing')` |
| `deal-context` | `status_type` | String | `coalesce(status_type, 'Unknown')` |
| `deal-context` | `is_active` | Integer | `if_else(is_in(status_type, 'Open', 'Ongoing'), 1, 0)` |
| `deal-context` | `is_won` | Integer | `if_else(status_type == 'Won', 1, 0)` |
| `deal-context` | `is_lost` | Integer | `if_else(status_type == 'Lost', 1, 0)` |
| `deal-context` | `invalid_currency` | Integer | `if_else(is_not_set(currency) &#124; (currency != 'INR'), 1, 0)` |
| `current-lost-interval` | `latest_interval` | Integer | `is_first_row(group_by=parent, order_by=[desc(idx), desc(from_date), desc(history_id)])` |
| `previous-stage` | `previous_rank` | Integer | `is_first_row(group_by=parent, order_by=[desc(idx), desc(to_date), desc(history_id)])` |
| `q-deals` | `lost_date` | Date | `case(is_lost == 1, lost_entered_at.cast('date'))` |
| `q-deals` | `expected_value` | Decimal | `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)` |
| `q-deals` | `valid_won` | Integer | `if_else((is_won == 1) & is_set(created_at) & (created_at <= now()) & is_set(closed_date) & (closed_date >= created_at.cast('date')) & (closed_date <= now().cast('date')), 1, 0)` |
| `q-deals` | `valid_lost` | Integer | `if_else((is_lost == 1) & is_set(lost_date), 1, 0)` |
| `q-deals` | `outcome_date` | Date | `case(valid_won == 1, closed_date, valid_lost == 1, lost_date)` |
| `q-deals` | `won_id` | String | `case(valid_won == 1, deal_id)` |
| `q-deals` | `lost_id` | String | `case(valid_lost == 1, deal_id)` |
| `q-deals` | `closed_id` | String | `case((valid_won == 1) &#124; (valid_lost == 1), deal_id)` |
| `q-deals` | `lost_amount` | Decimal | `case(valid_lost == 1, expected_value)` |
| `q-deals` | `person_display_label` | String | `if_else(coalesce(display_name_id_count, 1) > 1, concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)` |
| `q-deals` | `stage_at_loss` | String | `coalesce(null_if(previous_stage, ''), 'Unknown')` |
| `q-deals` | `unknown_loss_date` | Integer | `if_else((is_lost == 1) & is_not_set(lost_date), 1, 0)` |
| `q-deals` | `unknown_loss_stage` | Integer | `if_else((is_lost == 1) & (stage_at_loss == 'Unknown'), 1, 0)` |
| `q-deals` | `missing_loss_reason` | Integer | `if_else((is_lost == 1) & (lost_reason == 'Missing'), 1, 0)` |
| `q-deals` | `invalid_loss_value` | Integer | `if_else((is_lost == 1) & is_not_set(expected_value), 1, 0)` |
| `q-deals` | `has_loss_exception` | Integer | `if_else((is_lost == 1) & ((unknown_loss_date == 1) &#124; (unknown_loss_stage == 1) &#124; (missing_loss_reason == 1) &#124; (invalid_loss_value == 1) &#124; (missing_owner == 1) &#124; (source == 'Unknown') &#124; (organization == 'Not recorded')), 1, 0)` |
| `q-deals` | `loss_issues` | String | `concat(if_else(unknown_loss_date == 1, 'Missing/invalid loss date; ', ''), if_else(unknown_loss_stage == 1, 'Unknown preceding stage; ', ''), if_else(missing_loss_reason == 1, 'Missing reason; ', ''), if_else(invalid_loss_value == 1, 'Invalid INR estimate; ', ''), if_else(missing_owner == 1, 'Missing owner; ', ''), if_else(source == 'Unknown', 'Unknown source; ', ''), if_else(organization == 'Not recorded', 'Missing organization; ', ''))` |
| `q-lost-quotes` | `person_display_label` | String | `if_else(coalesce(display_name_id_count, 1) > 1, concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)` |
| `q-lost-quotes` | `quote_value` | Decimal | `case((quote_currency == 'INR') & (net_total > 0), net_total)` |
| `q-lost-quotes` | `invalid_quote_value` | Integer | `if_else(is_not_set(quote_value), 1, 0)` |

### Filter scope

| Filter | Default | Links |
|---|---|---|
| Loss Period | current month | loss: `lost_date`, benchmark: `outcome_date` |
| Salesperson | Unset | loss: `person_display_label`, benchmark: `person_display_label`, quality: `person_display_label`, quote: `person_display_label` |
| Source | Unset | loss: `source`, benchmark: `source`, quality: `source`, quote: `source` |
| Lost Reason | Unset | loss: `lost_reason`, quality: `lost_reason` |
| Stage at Loss | Unset | loss: `stage_at_loss`, quality: `stage_at_loss` |

`loss` = selected-period current Lost; `benchmark` = selected-period Won+Lost; `quality` = all-date Lost exceptions; `quote` = all-document-date native Lost quotes. A filter narrows data, never grants access. Default Loss Period is `current month`. Select a wider period for the monthly charts.

## 5. Widget inventory (7 queries, 17 charts, 15 Number readings)

| Widget | Type | Scope | Calculation / purpose |
|---|---|---|---|
| Lost Opportunity - Selected Period | Number | loss | Current Lost deals with a reliable derived loss date in the selected period. |
| Lost Deals by Reason | Row | loss | Current lost reason; blank is Missing. |
| Lost Potential Value by Reason | Row | loss | Positive INR current expected value by recorded loss reason. |
| Lost Deals by Stage at Loss | Row | loss | Previous reliable completed interval into current Lost; Unknown if not provable. |
| Lost Potential Value by Lead Source | Row | loss | Source on current CRM Deal; comparison is descriptive, not causal. |
| Monthly Lost Deals | Bar | loss | Count by month of current Lost interval start; widen Loss Period to see a trend. |
| Monthly Lost Potential Value | Bar | loss | Positive INR expected value by month of current Lost interval start. |
| Lost Opportunity by Salesperson | Table | loss | Current owner, not log owner. Grouping does not establish who caused loss. |
| Lost Opportunity by Source | Table | loss | Loss counts and positive INR potential values by current CRM Deal source. |
| Closed Outcome Benchmark | Number | benchmark | D04-style closed outcome win rate; reason/stage filters deliberately do not apply. |
| Closed Outcomes & Win Rate by Salesperson | Table | benchmark | Benchmark by current owner, selected outcome period; reason/stage filters not applied. |
| Closed Outcomes & Win Rate by Source | Table | benchmark | Benchmark by source, selected outcome period; reason/stage filters not applied. |
| Lost Opportunity Details | Table | loss | One row per deal, highest positive INR estimate first; no sensitive notes in shared workbook. |
| Lost Data Quality - All Dates | Number | quality | Current Lost data issues across all dates; period filter does not hide unknown loss dates. |
| Current Lost Data Exceptions - All Dates | Table | quality | Date-unknown, prior-stage-unknown, missing reason, invalid amount, owner/source/organization exceptions. |
| Native Lost Quotations - All Dates | Number | quote | Separate native submitted Lost offers, linked to readable deals; never added to lost opportunity value. |
| Native Lost Quotation Details - All Dates | Table | quote | One current eligible Lost quotation per row. Quote and Deal outcomes are independent. |

### Exact widget measures and display

#### Lost Opportunity - Selected Period
`yob-lost-opportunity-loss-metrics` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`; **Lost Potential Value** = `if_else(count(deal_id) == 0, 0, sum(lost_amount))`; **Average Lost Value** = `avg(lost_amount)`; **Missing Reasons** = `coalesce(sum(missing_loss_reason), 0)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}, "Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}, "Average Lost Value": {"decimals": 1, "shorten": true, "prefix": "₹"}, "Missing Reasons": {"decimals": 0, "shorten": false}}`.

#### Lost Deals by Reason
`yob-lost-opportunity-reason-count` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`; **Lost Potential Value** = `sum(lost_amount)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}, "Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}}`.

#### Lost Potential Value by Reason
`yob-lost-opportunity-reason-value` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Potential Value** = `sum(lost_amount)`; **Lost Deals** = `count_distinct(deal_id)`.
- Number formats: `{"Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}, "Lost Deals": {"decimals": 0, "shorten": false}}`.

#### Lost Deals by Stage at Loss
`yob-lost-opportunity-stage-at-loss` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`; **Lost Potential Value** = `sum(lost_amount)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}, "Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}}`.

#### Lost Potential Value by Lead Source
`yob-lost-opportunity-source-loss` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Potential Value** = `sum(lost_amount)`; **Lost Deals** = `count_distinct(deal_id)`.
- Number formats: `{"Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}, "Lost Deals": {"decimals": 0, "shorten": false}}`.

#### Monthly Lost Deals
`yob-lost-opportunity-monthly-count` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}}`.

#### Monthly Lost Potential Value
`yob-lost-opportunity-monthly-value` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Potential Value** = `sum(lost_amount)`.
- Number formats: `{"Lost Potential Value": {"decimals": 1, "shorten": true, "prefix": "₹"}}`.

#### Lost Opportunity by Salesperson
`yob-lost-opportunity-owner-loss-summary` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`; **Lost Potential Value** = `sum(lost_amount)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}, "Lost Potential Value": {"decimals": 0, "shorten": false, "prefix": "₹"}}`.

#### Lost Opportunity by Source
`yob-lost-opportunity-source-loss-summary` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Lost Deals** = `count_distinct(deal_id)`; **Lost Potential Value** = `sum(lost_amount)`.
- Number formats: `{"Lost Deals": {"decimals": 0, "shorten": false}, "Lost Potential Value": {"decimals": 0, "shorten": false, "prefix": "₹"}}`.

#### Closed Outcome Benchmark
`yob-lost-opportunity-closed-benchmark` | `yob-lost-opportunity-q-deals` | benchmark

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "outcome_date", "type": "column"}, "operator": "is_set", "value": null}]}`.
- Measures: **Won Deals** = `count_distinct(won_id)`; **Lost Deals** = `count_distinct(lost_id)`; **Closed Outcomes** = `count_distinct(closed_id)`; **Win Rate** = `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`.
- Number formats: `{"Won Deals": {"decimals": 0, "shorten": false}, "Lost Deals": {"decimals": 0, "shorten": false}, "Closed Outcomes": {"decimals": 0, "shorten": false}, "Win Rate": {"decimals": 1, "shorten": false}}`.

#### Closed Outcomes & Win Rate by Salesperson
`yob-lost-opportunity-owner-benchmark` | `yob-lost-opportunity-q-deals` | benchmark

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "outcome_date", "type": "column"}, "operator": "is_set", "value": null}]}`.
- Measures: **Won Deals** = `count_distinct(won_id)`; **Lost Deals** = `count_distinct(lost_id)`; **Closed Outcomes** = `count_distinct(closed_id)`; **Win Rate** = `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`.
- Number formats: `{"Won Deals": {"decimals": 0, "shorten": false}, "Lost Deals": {"decimals": 0, "shorten": false}, "Closed Outcomes": {"decimals": 0, "shorten": false}, "Win Rate": {"decimals": 1, "shorten": false}}`.

#### Closed Outcomes & Win Rate by Source
`yob-lost-opportunity-source-benchmark` | `yob-lost-opportunity-q-deals` | benchmark

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "outcome_date", "type": "column"}, "operator": "is_set", "value": null}]}`.
- Measures: **Won Deals** = `count_distinct(won_id)`; **Lost Deals** = `count_distinct(lost_id)`; **Closed Outcomes** = `count_distinct(closed_id)`; **Win Rate** = `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`.
- Number formats: `{"Won Deals": {"decimals": 0, "shorten": false}, "Lost Deals": {"decimals": 0, "shorten": false}, "Closed Outcomes": {"decimals": 0, "shorten": false}, "Win Rate": {"decimals": 1, "shorten": false}}`.

#### Lost Opportunity Details
`yob-lost-opportunity-lost-details` | `yob-lost-opportunity-q-deals` | loss

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "valid_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Expected Value** = `max(expected_value)`.
- Number formats: `{"Expected Value": {"decimals": 0, "shorten": false, "prefix": "₹"}}`.

#### Lost Data Quality - All Dates
`yob-lost-opportunity-quality-metrics` | `yob-lost-opportunity-q-deals` | quality

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "is_lost", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Unknown Loss Dates** = `coalesce(sum(unknown_loss_date), 0)`; **Unknown Stage at Loss** = `coalesce(sum(unknown_loss_stage), 0)`; **Invalid Lost Values** = `coalesce(sum(invalid_loss_value), 0)`; **Lost Deals with Exceptions** = `coalesce(sum(has_loss_exception), 0)`.
- Number formats: `{"Unknown Loss Dates": {"decimals": 0, "shorten": false}, "Unknown Stage at Loss": {"decimals": 0, "shorten": false}, "Invalid Lost Values": {"decimals": 0, "shorten": false}, "Lost Deals with Exceptions": {"decimals": 0, "shorten": false}}`.

#### Current Lost Data Exceptions - All Dates
`yob-lost-opportunity-exceptions` | `yob-lost-opportunity-q-deals` | quality

- Chart filters: `{"logical_operator": "And", "filters": [{"column": {"column_name": "is_lost", "type": "column"}, "operator": "=", "value": 1}, {"column": {"column_name": "has_loss_exception", "type": "column"}, "operator": "=", "value": 1}]}`.
- Measures: **Expected Value** = `max(expected_value)`.
- Number formats: `{"Expected Value": {"decimals": 0, "shorten": false, "prefix": "₹"}}`.

#### Native Lost Quotations - All Dates
`yob-lost-opportunity-quote-loss-metrics` | `yob-lost-opportunity-q-lost-quotes` | quote

- Chart filters: `{"logical_operator": "And", "filters": []}`.
- Measures: **Lost Quotations** = `count_distinct(quotation_id)`; **Lost Quote Value** = `if_else(count(quotation_id) == 0, 0, sum(quote_value))`; **Invalid Quote Values** = `coalesce(sum(invalid_quote_value), 0)`.
- Number formats: `{"Lost Quotations": {"decimals": 0, "shorten": false}, "Lost Quote Value": {"decimals": 1, "shorten": true, "prefix": "₹"}, "Invalid Quote Values": {"decimals": 0, "shorten": false}}`.

#### Native Lost Quotation Details - All Dates
`yob-lost-opportunity-lost-quote-details` | `yob-lost-opportunity-q-lost-quotes` | quote

- Chart filters: `{"logical_operator": "And", "filters": []}`.
- Measures: **Lost Quote Value** = `max(quote_value)`.
- Number formats: `{"Lost Quote Value": {"decimals": 0, "shorten": false, "prefix": "₹"}}`.

## 6. Verification and acceptance

- Static verification passed: 7 builder queries in dependency order; physical/source/projection/join/filter/measure column checks; expression syntax; all chart references and reading IDs; all 37 desktop/small layout items non-overlapping within 20 columns. Python validation does not execute Ibis expressions or prove DB permissions.
- Standalone policy model passed: Proposal -> Lost; adjacent transition with a small native timestamp gap; reopen removes it; re-loss uses newest interval and preceding Negotiation; missing history produces unknown date; missing predecessor produces unknown stage. SOP fixture to reconcile on live/disposable site: D7 INR 120,000, Price, Proposal. These are model tests, not live CRM writes.
- On live site verify native column metadata and role access for Deal, Deal Status, Status Change Log, User, Quotation. Inspect actual latest child rows and previous transitions. Confirm one row per deal, correct owner/source/amount/reason, no multiplication after joins; compare selected-period loss counts/value and D04 benchmark. Validate default current month and wider period, reason/stage filters do not narrow closed benchmark, unknown-date count stays visible even with date filter. Check missing reasons, invalid/non-INR values and null rate handling.
- Compare native Lost quote count and INR net total with D06 (all document dates); ensure independent offers and superseded/cancelled exclusion; do not equate quotation Lost with Deal Lost. Verify one row per quote.
- Test a manager and existing salesperson/Desk User with actual site permissions, check chart exports and query data for no notes leakage. Do not grant new roles. No production writes or fixture reimport. On authorized disposable test only, validate real reopen/re-loss and absent history; do not mutate original 120 demo deals just for testing.
- Inspect browser layout at desktop and small widths. KPI h4; axis h15-16; full-width tables h19-24 with sticky key column and wrap. Red for actual loss series, blue/violet for categorical views, neutral KPI numbers; amber only explicit missing/exception rules.

## 7. Native source references (installed versions from prior owner report)

- CRM status child schema and native transition code: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.py
- CRM Deal fields and validation: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.py
- Insights 3.51.2 expressions and query operations: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis/functions.py ; https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py
- Existing D04 and D06 native workbook JSON and reference documents.

Next: owner reviews, places workbook/reference files, migrates manually and verifies live D07. Continue D08 only after acceptance. No new demo manager changes required for D07.
