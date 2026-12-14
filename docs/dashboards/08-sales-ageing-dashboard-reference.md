# Dashboard 08 - Sales Ageing

**Status:** Native standard workbook JSON prepared. Static schema/reference/layout checks and a standalone policy fixture model passed. Actual Insights/Ibis/MariaDB query execution, browser rendering, live permissions and current data are not verified. No site, repo or earlier workbook changed.

## 1. Install and scope

- Workbook: `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_ageing/yob_sales_ageing.json` (relative to app Git root).
- Reference: `docs/dashboards/08-sales-ageing-dashboard-reference.md`.
- Module: `YOB CRM Dashboard`; demo site `crm-demo.localhost`; workbook name `yob-sales-ageing`.
- Existing standard Site DB live Query Builder. No SQL/script queries, no new field, no new role, no new demo importer or manager registration. Existing D01-D07 remain untouched.
- Owner controls migration; check Demo Data Manager auto-run flag before `bench --site crm-demo.localhost migrate`. Do not enable it merely to import this workbook.
- On a future reimport, the workbook root `modified` must be newer than its stored timestamp; keep stable names and standard restore convention.

## 2. Contract and design choices

Source: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 08 and Foundation shared calculation contract; supplied D01 Business Owner and D07 Lost Opportunity native workbook JSONs; P04 field implementation report; existing manufacturing deal seed.

- **Active** = native CRM Deal Status.type Open or Ongoing. On Hold separate. Current Won/Lost excluded from active metrics; unknown status reported. Counts at deal grain, never multiplied by child intervals.
- **Expected value E** = positive INR expected_deal_value only. Invalid/non-INR estimates excluded from sums but not deal counts; no substitute deal_value or cross-currency mixing.
- **Deal age** = calendar days between site today and deal creation. Bands 0-7, 8-15, 16-30, 31-60, 61+, Unknown; sorted using explicit numeric band rank.
- **Stage age** = calendar days since reliable current status interval from_date. Correct parenttype and parentfield; rank all rows by idx, from_date, history_id descending. Require exactly one open row, latest row matches current native status and type, positive idx, from_date within creation and now, blank destination/end. No history or inconsistent latest row = Unknown; do not silently use an earlier matching interval or creation. This is stricter than D01 on malformed history and follows D07 latest-row principle. No change to earlier dashboards. Never use modified.
- **Stalled** = active and known stage_days strictly greater than the positive status custom_max_stage_days; fallback 14 for missing/nonpositive. **Inactive** = active and known inactivity_days strictly greater than positive custom_max_inactive_days; fallback 7. Do not add stalled and inactive values (overlap).
- **Inactivity** = calendar days since latest of native last_inbound_at, last_outbound_at and manual custom_last_manual_contact_at. If all absent, use deal creation only with explicit No recorded contact - since creation label. Future or pre-creation latest contact / invalid creation = Unknown. No use of modified, task due date, next_step or status change as contact evidence.
- **Hold policy** = native On Hold type excluded from active flags; hold_until today or past flagged for review, missing date separately, future date is scheduled hold. No configured exemption for an otherwise active deal. An active deal with future Hold Until is a data-quality conflict and is NOT silently exempted from active D01-style thresholds. No automatic stage changes.
- **Completed intervals** = separate one-history-row grain, any current deal state (including closed/reopened), correct parenttype/field, recorded end date. Require chronological valid from/to dates, timestamps within deal lifetime and as-of time, positive idx, recorded from/to stages and recognized native historical types, nonnegative stored duration and within 2 seconds of timestamp difference (tolerance for whole-second calculation). Duration in days = native stored seconds / 86400. Repeated visits count as intervals. Never average open intervals or multiply current deal estimates by interval count.
- **Possible synthetic initial interval** = otherwise valid first interval (idx=1), duration 59-62 seconds, starts more than 120 seconds after creation. Native fallback can synthesize an approximately one-minute first interval; this heuristic is conservative, not proof. Exclude and flag possible synthetic rows separately; legitimate short initial intervals beginning at creation remain eligible. This is a design decision, not new business data. Other incomplete history cannot be inferred.
- **Permission**: shared Desk User visibility follows D01-D07; native Site DB reader authorization still applies. Current owner from Deal.deal_owner, not log_owner or creator. Duplicate display names disambiguated by owner ID using grouped name counts. No territory/industry filter (established project preference). Do not broaden role/table permissions.

## 3. Existing manufacturing seed evidence

- Supplied JSON (not live DB): 120 deal definitions; 54 active, 6 On Hold, 36 Won, 24 Lost. Active expected estimates INR 138,913,750; held INR 14,650,000.
- Original active stage-days offsets range 0-34. Actual dates, custom limits, manual edits and native history determine displayed flags. Three held seed cases have future hold offsets and three past offsets. No invented counts or fixed dashboard thresholds beyond documented fallbacks.
- Original deals.py seeds status history and manual contact fields. Current site content and importer/manager changes have not been independently checked; no extra seed needed based on supplied definitions.

## 4. Query inventory

| Query | Purpose | Operations |
|---|---|---:|
| `yob-sales-ageing-deal-context` | Deal Context - Current Status, Owner and Thresholds | 24 |
| `yob-sales-ageing-owner-name-counts` | Salesperson Display Name Counts | 4 |
| `yob-sales-ageing-deal-view` | Deal Context - Age and Contact (One Deal) | 16 |
| `yob-sales-ageing-q-stage` | Q_STAGE - Native Deal Status Intervals | 18 |
| `yob-sales-ageing-history-counts` | History Row and Open Interval Counts (One Deal) | 3 |
| `yob-sales-ageing-current-stage` | Q_STAGE - Latest Reliable Current Interval (One Deal) | 7 |
| `yob-sales-ageing-q-deals` | Q_DEALS - Current Sales Ageing (One Deal) | 21 |

### Physical inputs

| Table | Selected / joined fields |
|---|---|
| `tabCRM Deal` | creation, currency, custom_hold_until, custom_last_manual_contact_at, deal_owner, expected_deal_value, last_inbound_at, last_outbound_at, name, next_step, organization, status |
| `tabCRM Deal Status` | custom_max_inactive_days, custom_max_stage_days, name, position, type |
| `tabUser` | full_name, name |
| `tabCRM Status Change Log` | duration, from, from_date, from_type, idx, name, parent, parentfield, parenttype, to, to_date, to_type |

### Exact query operation map

#### Deal Context - Current Status, Owner and Thresholds
`yob-sales-ageing-deal-context`

1. Source tabCRM Deal
2. Select `name`, `organization`, `creation`, `status`, `deal_owner`, `currency`, `expected_deal_value`, `next_step`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `custom_hold_until`
3. Rename `name` to `deal_id`
4. Rename `creation` to `created_at`
5. Left join `tabCRM Deal Status` on `status` = `name`; select type, position, custom_max_stage_days, custom_max_inactive_days
6. Rename `type` to `status_type`
7. Rename `position` to `stage_position`
8. Select `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `expected_deal_value`, `next_step`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `custom_hold_until`, `status_type`, `stage_position`, `custom_max_stage_days`, `custom_max_inactive_days`
9. Left join `tabUser` on `deal_owner` = `name`; select full_name
10. `missing_owner` (Integer) = `case(is_not_set(deal_owner) | (deal_owner == '') | is_not_set(name), 1, 0)`
11. `salesperson` (String) = `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')`
12. `deal_owner` (String) = `coalesce(null_if(deal_owner, ''), 'Unassigned')`
13. `organization` (String) = `coalesce(null_if(organization, ''), 'Not recorded')`
14. `status` (String) = `coalesce(null_if(status, ''), 'Unknown')`
15. `status_type` (String) = `coalesce(null_if(status_type, ''), 'Unknown')`
16. `stage_position` (Integer) = `coalesce(stage_position, 9999)`
17. `next_step` (String) = `coalesce(null_if(next_step, ''), 'Not recorded')`
18. `is_active` (Integer) = `case(is_in(status_type, 'Open', 'Ongoing'), 1, 0)`
19. `is_on_hold` (Integer) = `case(status_type == 'On Hold', 1, 0)`
20. `unknown_status` (Integer) = `case(~is_in(status_type, 'Open', 'Ongoing', 'On Hold', 'Won', 'Lost'), 1, 0)`
21. `max_stage_days` (Integer) = `case(custom_max_stage_days > 0, custom_max_stage_days, 14)`
22. `max_inactive_days` (Integer) = `case(custom_max_inactive_days > 0, custom_max_inactive_days, 7)`
23. `expected_value` (Decimal) = `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`
24. Select `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `expected_deal_value`, `next_step`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `custom_hold_until`, `status_type`, `stage_position`, `custom_max_stage_days`, `custom_max_inactive_days`, `salesperson`, `missing_owner`, `is_active`, `is_on_hold`, `unknown_status`, `max_stage_days`, `max_inactive_days`, `expected_value`

#### Salesperson Display Name Counts
`yob-sales-ageing-owner-name-counts`

1. Source yob-sales-ageing-deal-context
2. Select `deal_owner`, `salesperson`
3. Summarize {"dimensions": [{"column_name": "salesperson", "dimension_name": "display_name_key", "data_type": "String"}], "measures": [{"measure_name": "display_name_id_count", "column_name": "deal_owner", "aggregation": "count_distinct", "data_type": "Integer"}]}
4. Select `display_name_key`, `display_name_id_count`

#### Deal Context - Age and Contact (One Deal)
`yob-sales-ageing-deal-view`

1. Source yob-sales-ageing-deal-context
2. Left join `yob-sales-ageing-owner-name-counts` on `salesperson` = `display_name_key`; select display_name_id_count
3. `person_display_label` (String) = `case(coalesce(display_name_id_count, 1) > 1, concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)`
4. `current_scope` (String) = `case(is_active == 1, 'Active', is_on_hold == 1, 'On Hold', unknown_status == 1, 'Unknown', 'Closed')`
5. `invalid_creation` (Integer) = `case(is_not_set(created_at) | (created_at > now()), 1, 0)`
6. `deal_days` (Integer) = `case(invalid_creation == 0, date_diff(now().cast('date'), created_at, 'day'))`
7. `age_band` (String) = `case(is_not_set(deal_days), 'Unknown', deal_days <= 7, '0-7 days', deal_days <= 15, '8-15 days', deal_days <= 30, '16-30 days', deal_days <= 60, '31-60 days', '61+ days')`
8. `age_rank` (Integer) = `case(is_not_set(deal_days), 6, deal_days <= 7, 1, deal_days <= 15, 2, deal_days <= 30, 3, deal_days <= 60, 4, 5)`
9. `last_contact_pair` (Datetime) = `case(is_not_set(last_inbound_at), last_outbound_at, is_not_set(last_outbound_at), last_inbound_at, last_inbound_at >= last_outbound_at, last_inbound_at, last_outbound_at)`
10. `last_interaction_at` (Datetime) = `case(is_not_set(last_contact_pair), custom_last_manual_contact_at, is_not_set(custom_last_manual_contact_at), last_contact_pair, last_contact_pair >= custom_last_manual_contact_at, last_contact_pair, custom_last_manual_contact_at)`
11. `no_recorded_interaction` (Integer) = `case(is_not_set(last_interaction_at), 1, 0)`
12. `invalid_interaction` (Integer) = `case((invalid_creation == 1) | (is_set(last_interaction_at) & ((last_interaction_at > now()) | (last_interaction_at < created_at))), 1, 0)`
13. `inactivity_days` (Integer) = `case((invalid_interaction == 0) & (no_recorded_interaction == 1), deal_days, invalid_interaction == 0, date_diff(now().cast('date'), last_interaction_at, 'day'))`
14. `contact_basis` (String) = `case(invalid_interaction == 1, 'Unknown - invalid date', no_recorded_interaction == 1, 'No recorded contact - since creation', 'Latest recorded interaction')`
15. `invalid_estimate` (Integer) = `case(is_not_set(expected_value), 1, 0)`
16. Select `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `expected_deal_value`, `next_step`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `custom_hold_until`, `status_type`, `stage_position`, `custom_max_stage_days`, `custom_max_inactive_days`, `salesperson`, `missing_owner`, `is_active`, `is_on_hold`, `unknown_status`, `max_stage_days`, `max_inactive_days`, `expected_value`, `person_display_label`, `current_scope`, `invalid_creation`, `deal_days`, `age_band`, `age_rank`, `last_contact_pair`, `last_interaction_at`, `no_recorded_interaction`, `invalid_interaction`, `inactivity_days`, `contact_basis`, `invalid_estimate`

#### Q_STAGE - Native Deal Status Intervals
`yob-sales-ageing-q-stage`

1. Source tabCRM Status Change Log
2. Select `parent`, `parenttype`, `parentfield`, `name`, `idx`, `from`, `from_type`, `from_date`, `to`, `to_type`, `to_date`, `duration`
3. Filter [{"column": {"type": "column", "column_name": "parenttype"}, "operator": "=", "value": "CRM Deal"}, {"column": {"type": "column", "column_name": "parentfield"}, "operator": "=", "value": "status_change_log"}]
4. Rename `name` to `history_id`
5. Rename `from` to `from_stage`
6. Rename `to` to `to_stage`
7. Inner join `yob-sales-ageing-deal-view` on `parent` = `deal_id`; select created_at, status, status_type, deal_owner, person_display_label, organization
8. `is_open_interval` (Integer) = `case(is_not_set(to_date), 1, 0)`
9. `completed_interval` (Integer) = `case(is_set(to_date), 1, 0)`
10. `valid_completed_base` (Integer) = `case((completed_interval == 1) & is_set(created_at) & (created_at <= now()) & is_set(from_date) & (from_date >= created_at) & (from_date <= to_date) & (to_date <= now()) & (idx > 0) & is_set(from_stage) & (from_stage != '') & is_set(to_stage) & (to_stage != '') & is_in(from_type, 'Open', 'Ongoing', 'On Hold', 'Won', 'Lost') & is_in(to_type, 'Open', 'Ongoing', 'On Hold', 'Won', 'Lost') & is_set(duration) & (duration >= 0) & (abs(duration - date_diff(to_date, from_date, 'second')) <= 2), 1, 0)`
11. `suspected_initial_fallback` (Integer) = `case((valid_completed_base == 1) & (idx == 1) & (duration >= 59) & (duration <= 62) & (date_diff(from_date, created_at, 'second') > 120), 1, 0)`
12. `valid_completed` (Integer) = `case((valid_completed_base == 1) & (suspected_initial_fallback == 0), 1, 0)`
13. `invalid_completed` (Integer) = `case((completed_interval == 1) & (valid_completed == 0), 1, 0)`
14. `exit_date` (Date) = `case(is_set(to_date), to_date.cast('date'))`
15. `duration_days` (Decimal) = `case(valid_completed == 1, duration / 86400.0)`
16. `history_stage` (String) = `coalesce(null_if(from_stage, ''), 'Unknown')`
17. `history_issue` (String) = `case(suspected_initial_fallback == 1, 'Possible synthetic initial interval', invalid_completed == 1, 'Invalid completed interval', is_open_interval == 1, 'Open interval', 'Valid completed interval')`
18. Select `parent`, `history_id`, `idx`, `from_stage`, `from_type`, `from_date`, `to_stage`, `to_type`, `to_date`, `duration`, `created_at`, `status`, `status_type`, `deal_owner`, `person_display_label`, `organization`, `is_open_interval`, `completed_interval`, `valid_completed_base`, `suspected_initial_fallback`, `valid_completed`, `invalid_completed`, `exit_date`, `duration_days`, `history_stage`, `history_issue`

#### History Row and Open Interval Counts (One Deal)
`yob-sales-ageing-history-counts`

1. Source yob-sales-ageing-q-stage
2. Summarize {"dimensions": [{"column_name": "parent", "dimension_name": "history_deal_id", "data_type": "String"}], "measures": [{"measure_name": "history_count", "column_name": "history_id", "aggregation": "count_distinct", "data_type": "Integer"}, {"measure_name": "open_count", "column_name": "is_open_interval", "aggregation": "sum", "data_type": "Integer"}]}
3. Select `history_deal_id`, `history_count`, `open_count`

#### Q_STAGE - Latest Reliable Current Interval (One Deal)
`yob-sales-ageing-current-stage`

1. Source yob-sales-ageing-q-stage
2. Left join `yob-sales-ageing-history-counts` on `parent` = `history_deal_id`; select history_count, open_count
3. `latest_interval` (Integer) = `is_first_row(group_by=parent, order_by=[desc(idx), desc(from_date), desc(history_id)])`
4. Filter [{"column": {"type": "column", "column_name": "latest_interval"}, "operator": "=", "value": 1}]
5. `stage_entered_at` (Datetime) = `case((open_count == 1) & (is_open_interval == 1) & (idx > 0) & (from_stage == status) & (from_type == status_type) & is_in(status_type, 'Open', 'Ongoing', 'On Hold', 'Won', 'Lost') & is_set(created_at) & is_set(from_date) & (from_date >= created_at) & (from_date <= now()) & (coalesce(to_stage, '') == '') & (coalesce(to_type, '') == ''), from_date)`
6. Rename `parent` to `stage_deal_id`
7. Select `stage_deal_id`, `stage_entered_at`, `history_count`, `open_count`

#### Q_DEALS - Current Sales Ageing (One Deal)
`yob-sales-ageing-q-deals`

1. Source yob-sales-ageing-deal-view
2. Left join `yob-sales-ageing-current-stage` on `deal_id` = `stage_deal_id`; select stage_entered_at, history_count, open_count
3. `history_count` (Integer) = `coalesce(history_count, 0)`
4. `open_count` (Integer) = `coalesce(open_count, 0)`
5. `stage_days` (Integer) = `case(is_set(stage_entered_at), date_diff(now().cast('date'), stage_entered_at, 'day'))`
6. `unknown_stage_age` (Integer) = `case(is_not_set(stage_days), 1, 0)`
7. `is_stalled` (Integer) = `case((is_active == 1) & is_set(stage_days) & (stage_days > max_stage_days), 1, 0)`
8. `is_inactive` (Integer) = `case((is_active == 1) & is_set(inactivity_days) & (inactivity_days > max_inactive_days), 1, 0)`
9. `stalled_value` (Decimal) = `case(is_stalled == 1, expected_value, 0)`
10. `inactive_value` (Decimal) = `case(is_inactive == 1, expected_value, 0)`
11. `hold_due` (Integer) = `case((is_on_hold == 1) & is_set(custom_hold_until) & (custom_hold_until <= now().cast('date')), 1, 0)`
12. `hold_date_missing` (Integer) = `case((is_on_hold == 1) & is_not_set(custom_hold_until), 1, 0)`
13. `active_future_hold` (Integer) = `case((is_active == 1) & is_set(custom_hold_until) & (custom_hold_until > now().cast('date')), 1, 0)`
14. `hold_review` (String) = `case(hold_date_missing == 1, 'No review date', hold_due == 1, 'Review due', is_on_hold == 1, 'Future hold', 'Not on hold')`
15. `deal_age_label` (String) = `case(is_set(deal_days), concat(deal_days.cast('string'), ' days'), 'Unknown')`
16. `stage_age_label` (String) = `case(is_set(stage_days), concat(stage_days.cast('string'), ' days'), 'Unknown')`
17. `inactivity_label` (String) = `case(is_set(inactivity_days), concat(inactivity_days.cast('string'), ' days'), 'Unknown')`
18. `attention` (String) = `case(is_on_hold == 1, hold_review, (is_stalled == 1) & (is_inactive == 1), 'Stalled & inactive', is_stalled == 1, 'Stalled', is_inactive == 1, 'Inactive', (unknown_stage_age == 1) | (invalid_interaction == 1), 'Unknown age', 'No ageing flag')`
19. `has_current_exception` (Integer) = `case((current_scope != 'Closed') & ((unknown_status == 1) | (unknown_stage_age == 1) | (invalid_creation == 1) | (invalid_interaction == 1) | (invalid_estimate == 1) | (missing_owner == 1) | (hold_date_missing == 1) | (active_future_hold == 1)), 1, 0)`
20. `ageing_issues` (String) = `concat(case(unknown_status == 1, 'Unknown status; ', ''), case(history_count == 0, 'No status history; ', (unknown_stage_age == 1) & (open_count != 1), 'Missing/multiple open intervals; ', unknown_stage_age == 1, 'Current interval inconsistent; ', ''), case(invalid_creation == 1, 'Invalid creation date; ', ''), case(invalid_interaction == 1, 'Invalid interaction date; ', ''), case(invalid_estimate == 1, 'Invalid INR estimate; ', ''), case(missing_owner == 1, 'Missing owner; ', ''), case(hold_date_missing == 1, 'Hold review date missing; ', ''), case(active_future_hold == 1, 'Future hold date on active deal; ', ''))`
21. Select `deal_id`, `organization`, `created_at`, `status`, `deal_owner`, `currency`, `expected_deal_value`, `next_step`, `last_inbound_at`, `last_outbound_at`, `custom_last_manual_contact_at`, `custom_hold_until`, `status_type`, `stage_position`, `custom_max_stage_days`, `custom_max_inactive_days`, `salesperson`, `missing_owner`, `is_active`, `is_on_hold`, `unknown_status`, `max_stage_days`, `max_inactive_days`, `expected_value`, `person_display_label`, `current_scope`, `invalid_creation`, `deal_days`, `age_band`, `age_rank`, `last_contact_pair`, `last_interaction_at`, `no_recorded_interaction`, `invalid_interaction`, `inactivity_days`, `contact_basis`, `invalid_estimate`, `stage_entered_at`, `history_count`, `open_count`, `stage_days`, `unknown_stage_age`, `is_stalled`, `is_inactive`, `stalled_value`, `inactive_value`, `hold_due`, `hold_date_missing`, `active_future_hold`, `hold_review`, `deal_age_label`, `stage_age_label`, `inactivity_label`, `attention`, `has_current_exception`, `ageing_issues`

## 5. Filter behavior

| Filter | Default | Scope |
|---|---|---|
| Salesperson | Unset | All current and historical charts, current deal owner |
| Current Stage | Unset | Current charts, held/action/quality; never completed history |
| Deal Age Band | Unset | Current charts, held/action/quality; never completed history |
| Action List Scope | Unset | Combined action list only; Active or On Hold |
| Interval Exit Period | Unset (all exit dates) | Valid completed interval metrics, charts, summary only |
| Completed Stage | Unset | Completed history and its all-date exceptions |

Current age uses site today (Asia/Kolkata); changing exit-period filter does not change the current snapshot. Current active KPI cards always use active scope; held cards always held. Current quality excludes closed deals but can show unknown status. History-quality exceptions remain visible even if an exit period is selected.

## 6. Widgets (7 queries, 20 chart definitions, 23 Number readings, 6 visual charts, 7 tables)

| Widget | Type | Scope | Meaning |
|---|---|---|---|
| Active Deals - Current Ageing | Number | current | Current active deals only; On Hold, Won and Lost excluded. |
| Active Deals - Ageing Attention | Number | current | Strict per-stage threshold breaches; stalled and inactive can overlap. Do not add values together. |
| Active Ageing Coverage | Number | current | Unknown ages are not zero-day ages and are excluded from the corresponding averages. |
| Active Deals by Deal Age | Bar | current | Calendar-day age bands; Unknown contains invalid/missing creation dates. |
| Active Expected Value by Deal Age | Bar | current | Positive INR expected value in each creation-age band. |
| Current Stage Age - Average and Maximum | Row | current | Known reliable stage ages only; unknown counts are in the stage summary. |
| Stalled and Inactive Deals by Stage | Row | current | Flags may overlap within a stage. Positive thresholds are stage-specific; defaults are 14 and 7 days. |
| Active Ageing by Current Stage | Table | current | Per-stage active counts, known-age statistics, unknown-age coverage and effective limits. |
| Active Ageing by Salesperson | Table | current | Current owner, not history log owner. Stalled and inactive amounts overlap. |
| Ageing Action List - Current Active and Held | Table | queue | One current deal per row; stalled first, then expected value. Held deals have no active risk flags. |
| On Hold - Separate from Active | Number | current | On Hold deals are separate and do not contribute to active stalled/inactive counts. |
| On Hold Review Queue | Table | current | Review due or missing dates require follow-up, not automatic status changes. |
| Current Deal Data Exceptions | Number | quality | Current non-closed deal exceptions, including unknown status; not affected by history period. |
| Current Ageing Data Exceptions | Table | quality | Missing/ambiguous current interval, invalid timestamps, estimate/owner or hold-state data issues. |
| Completed Stage Intervals | Number | history | All readable deals, including closed and reopened; only valid completed intervals in exit-period selection. |
| Average Completed Duration by Stage | Row | history | Completed interval durations only; repeated visits count separately, current open intervals excluded. |
| Completed Intervals by Stage | Row | history | Number of valid completed status intervals; not unique deals or conversion funnel counts. |
| Completed Stage Duration Summary | Table | history | Aggregate stored duration only across valid completed intervals; historical type retained. |
| Excluded History - All Exit Dates | Number | history_quality | History defects across all exit dates, unaffected by period; possible fallback is a conservative heuristic. |
| Excluded Completed History - All Dates | Table | history_quality | Invalid or suspicious completed intervals are excluded from duration averages, not repaired automatically. |

### Exact visual measures, filters and layout

#### Active Deals - Current Ageing
`yob-sales-ageing-active-overview` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Active Deals** = `count_distinct(deal_id)`; **Active Expected Value** = `if_else(count(deal_id) == 0, 0, sum(expected_value))`; **Average Deal Age (days)** = `avg(deal_days)`; **Average Stage Age (days)** = `avg(stage_days)`.
- Sort/limit: `[]`; 100.
- Formats: `{"Active Deals": {"decimals": 0, "shorten": false}, "Active Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}, "Average Deal Age (days)": {"decimals": 1, "shorten": false}, "Average Stage Age (days)": {"decimals": 1, "shorten": false}}`.
- Layout Active Deals: desktop `{'i': 'reading-active-overview-active-deals', 'x': 0, 'y': 5, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 10, 'w': 10, 'h': 4}`.
- Layout Active Expected Value: desktop `{'i': 'reading-active-overview-active-expected-value', 'x': 5, 'y': 5, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 10, 'w': 10, 'h': 4}`.
- Layout Average Deal Age (days): desktop `{'i': 'reading-active-overview-average-deal-age-days', 'x': 10, 'y': 5, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 14, 'w': 10, 'h': 4}`.
- Layout Average Stage Age (days): desktop `{'i': 'reading-active-overview-average-stage-age-days', 'x': 15, 'y': 5, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 14, 'w': 10, 'h': 4}`.

#### Active Deals - Ageing Attention
`yob-sales-ageing-attention-metrics` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Stalled Deals** = `coalesce(sum(is_stalled), 0)`; **Stalled Expected Value** = `if_else(count(deal_id) == 0, 0, sum(stalled_value))`; **Inactive Deals** = `coalesce(sum(is_inactive), 0)`; **Inactive Expected Value** = `if_else(count(deal_id) == 0, 0, sum(inactive_value))`.
- Sort/limit: `[]`; 100.
- Formats: `{"Stalled Deals": {"decimals": 0, "shorten": false}, "Stalled Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}, "Inactive Deals": {"decimals": 0, "shorten": false}, "Inactive Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}}`.
- Layout Stalled Deals: desktop `{'i': 'reading-attention-metrics-stalled-deals', 'x': 0, 'y': 9, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 18, 'w': 10, 'h': 4}`.
- Layout Stalled Expected Value: desktop `{'i': 'reading-attention-metrics-stalled-expected-value', 'x': 5, 'y': 9, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 18, 'w': 10, 'h': 4}`.
- Layout Inactive Deals: desktop `{'i': 'reading-attention-metrics-inactive-deals', 'x': 10, 'y': 9, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 22, 'w': 10, 'h': 4}`.
- Layout Inactive Expected Value: desktop `{'i': 'reading-attention-metrics-inactive-expected-value', 'x': 15, 'y': 9, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 22, 'w': 10, 'h': 4}`.

#### Active Ageing Coverage
`yob-sales-ageing-coverage` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Unknown Stage Age** = `coalesce(sum(unknown_stage_age), 0)`; **No Recorded Contact** = `coalesce(sum(no_recorded_interaction), 0)`; **Unknown Inactivity Age** = `coalesce(sum(invalid_interaction), 0)`; **Invalid Estimates** = `coalesce(sum(invalid_estimate), 0)`.
- Sort/limit: `[]`; 100.
- Formats: `{"Unknown Stage Age": {"decimals": 0, "shorten": false}, "No Recorded Contact": {"decimals": 0, "shorten": false}, "Unknown Inactivity Age": {"decimals": 0, "shorten": false}, "Invalid Estimates": {"decimals": 0, "shorten": false}}`.
- Layout Unknown Stage Age: desktop `{'i': 'reading-coverage-unknown-stage-age', 'x': 0, 'y': 141, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 193, 'w': 10, 'h': 4}`.
- Layout No Recorded Contact: desktop `{'i': 'reading-coverage-no-recorded-contact', 'x': 5, 'y': 141, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 193, 'w': 10, 'h': 4}`.
- Layout Unknown Inactivity Age: desktop `{'i': 'reading-coverage-unknown-inactivity-age', 'x': 10, 'y': 141, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 197, 'w': 10, 'h': 4}`.
- Layout Invalid Estimates: desktop `{'i': 'reading-coverage-invalid-estimates', 'x': 15, 'y': 141, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 197, 'w': 10, 'h': 4}`.

#### Active Deals by Deal Age
`yob-sales-ageing-deal-age-count` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Active Deals** = `count_distinct(deal_id)`; **Band Order** = `min(age_rank)`; **Expected Value** = `sum(expected_value)`.
- Axis: `age_band`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Band Order"}, "direction": "asc"}]`; 100.
- Formats: `{"Active Deals": {"decimals": 0, "shorten": false}, "Band Order": {"decimals": 0, "shorten": false}, "Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}}`.
- Layout : desktop `{'i': 'chart-deal-age-count', 'x': 0, 'y': 13, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 26, 'w': 20, 'h': 16}`.

#### Active Expected Value by Deal Age
`yob-sales-ageing-deal-age-value` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Expected Value** = `sum(expected_value)`; **Band Order** = `min(age_rank)`; **Active Deals** = `count_distinct(deal_id)`.
- Axis: `age_band`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Band Order"}, "direction": "asc"}]`; 100.
- Formats: `{"Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}, "Band Order": {"decimals": 0, "shorten": false}, "Active Deals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-deal-age-value', 'x': 10, 'y': 13, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 42, 'w': 20, 'h': 16}`.

#### Current Stage Age - Average and Maximum
`yob-sales-ageing-current-stage-days` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}, {"column": {"type": "column", "column_name": "stage_days"}, "operator": "is_set", "value": null}]}`.
- Measures: **Average Days** = `avg(stage_days)`; **Maximum Days** = `max(stage_days)`; **Stage Order** = `min(stage_position)`; **Known Deals** = `count_distinct(deal_id)`.
- Axis: `status`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Stage Order"}, "direction": "asc"}]`; 100.
- Formats: `{"Average Days": {"decimals": 1, "shorten": false}, "Maximum Days": {"decimals": 1, "shorten": false}, "Stage Order": {"decimals": 0, "shorten": false}, "Known Deals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-current-stage-days', 'x': 0, 'y': 29, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 58, 'w': 20, 'h': 16}`.

#### Stalled and Inactive Deals by Stage
`yob-sales-ageing-thresholds-by-stage` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Stalled Deals** = `coalesce(sum(is_stalled), 0)`; **Inactive Deals** = `coalesce(sum(is_inactive), 0)`; **Stage Order** = `min(stage_position)`; **Active Deals** = `count_distinct(deal_id)`.
- Axis: `status`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Stage Order"}, "direction": "asc"}]`; 100.
- Formats: `{"Stalled Deals": {"decimals": 0, "shorten": false}, "Inactive Deals": {"decimals": 0, "shorten": false}, "Stage Order": {"decimals": 0, "shorten": false}, "Active Deals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-thresholds-by-stage', 'x': 10, 'y': 29, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 74, 'w': 20, 'h': 16}`.

#### Active Ageing by Current Stage
`yob-sales-ageing-stage-summary` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Active Deals** = `count_distinct(deal_id)`; **Expected Value** = `sum(expected_value)`; **Average Deal Days** = `avg(deal_days)`; **Average Stage Days** = `avg(stage_days)`; **Maximum Stage Days** = `max(stage_days)`; **Known Stage Ages** = `count(stage_days)`; **Unknown Stage Ages** = `coalesce(sum(unknown_stage_age), 0)`; **Stage Limit Days** = `max(max_stage_days)`; **Inactivity Limit Days** = `max(max_inactive_days)`; **Stalled Deals** = `coalesce(sum(is_stalled), 0)`; **Inactive Deals** = `coalesce(sum(is_inactive), 0)`.
- Rows: Current Stage (`status`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Stalled Deals"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "Current Stage"}, "direction": "asc"}]`; 100.
- Formats: `{"Active Deals": {"decimals": 0, "shorten": false}, "Expected Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Average Deal Days": {"decimals": 1, "shorten": false}, "Average Stage Days": {"decimals": 1, "shorten": false}, "Maximum Stage Days": {"decimals": 1, "shorten": false}, "Known Stage Ages": {"decimals": 0, "shorten": false}, "Unknown Stage Ages": {"decimals": 0, "shorten": false}, "Stage Limit Days": {"decimals": 0, "shorten": false}, "Inactivity Limit Days": {"decimals": 0, "shorten": false}, "Stalled Deals": {"decimals": 0, "shorten": false}, "Inactive Deals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-stage-summary', 'x': 0, 'y': 45, 'w': 20, 'h': 19}`, small `{'x': 0, 'y': 90, 'w': 20, 'h': 19}`.

#### Active Ageing by Salesperson
`yob-sales-ageing-owner-summary` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_active"}, "operator": "=", "value": 1}]}`.
- Measures: **Active Deals** = `count_distinct(deal_id)`; **Expected Value** = `sum(expected_value)`; **Stalled Deals** = `coalesce(sum(is_stalled), 0)`; **Stalled Value** = `sum(stalled_value)`; **Inactive Deals** = `coalesce(sum(is_inactive), 0)`; **Inactive Value** = `sum(inactive_value)`; **Unknown Stage Ages** = `coalesce(sum(unknown_stage_age), 0)`; **No Recorded Contact** = `coalesce(sum(no_recorded_interaction), 0)`.
- Rows: Salesperson (`person_display_label`), Owner ID (`deal_owner`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Stalled Deals"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "Expected Value"}, "direction": "desc"}]`; 200.
- Formats: `{"Active Deals": {"decimals": 0, "shorten": false}, "Expected Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Stalled Deals": {"decimals": 0, "shorten": false}, "Stalled Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Inactive Deals": {"decimals": 0, "shorten": false}, "Inactive Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Unknown Stage Ages": {"decimals": 0, "shorten": false}, "No Recorded Contact": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-owner-summary', 'x': 0, 'y': 64, 'w': 20, 'h': 19}`, small `{'x': 0, 'y': 109, 'w': 20, 'h': 19}`.

#### Ageing Action List - Current Active and Held
`yob-sales-ageing-action-queue` | `yob-sales-ageing-q-deals` | queue

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "current_scope"}, "operator": "in", "value": ["Active", "On Hold"]}]}`.
- Measures: **Expected Value** = `max(expected_value)`; **Stage Limit Days** = `max(max_stage_days)`; **Inactivity Limit Days** = `max(max_inactive_days)`; **Stalled Flag** = `max(is_stalled)`; **Inactive Flag** = `max(is_inactive)`.
- Rows: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Current Stage (`status`), Scope (`current_scope`), Deal Age Band (`age_band`), Deal Age (`deal_age_label`), Stage Age (`stage_age_label`), Inactivity Age (`inactivity_label`), Contact Basis (`contact_basis`), Attention (`attention`), Next Action (`next_step`), Hold Until (`custom_hold_until`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Stalled Flag"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "Expected Value"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "Deal"}, "direction": "asc"}]`; 500.
- Formats: `{"Expected Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Stage Limit Days": {"decimals": 0, "shorten": false}, "Inactivity Limit Days": {"decimals": 0, "shorten": false}, "Stalled Flag": {"decimals": 0, "shorten": false}, "Inactive Flag": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-action-queue', 'x': 0, 'y': 88, 'w': 20, 'h': 24}`, small `{'x': 0, 'y': 134, 'w': 20, 'h': 24}`.

#### On Hold - Separate from Active
`yob-sales-ageing-hold-metrics` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_on_hold"}, "operator": "=", "value": 1}]}`.
- Measures: **On Hold Deals** = `count_distinct(deal_id)`; **On Hold Expected Value** = `if_else(count(deal_id) == 0, 0, sum(expected_value))`; **Hold Review Due** = `coalesce(sum(hold_due), 0)`; **Missing Hold Date** = `coalesce(sum(hold_date_missing), 0)`.
- Sort/limit: `[]`; 100.
- Formats: `{"On Hold Deals": {"decimals": 0, "shorten": false}, "On Hold Expected Value": {"decimals": 1, "prefix": "₹", "shorten": true}, "Hold Review Due": {"decimals": 0, "shorten": false}, "Missing Hold Date": {"decimals": 0, "shorten": false}}`.
- Layout On Hold Deals: desktop `{'i': 'reading-hold-metrics-on-hold-deals', 'x': 0, 'y': 115, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 162, 'w': 10, 'h': 4}`.
- Layout On Hold Expected Value: desktop `{'i': 'reading-hold-metrics-on-hold-expected-value', 'x': 5, 'y': 115, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 162, 'w': 10, 'h': 4}`.
- Layout Hold Review Due: desktop `{'i': 'reading-hold-metrics-hold-review-due', 'x': 10, 'y': 115, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 166, 'w': 10, 'h': 4}`.
- Layout Missing Hold Date: desktop `{'i': 'reading-hold-metrics-missing-hold-date', 'x': 15, 'y': 115, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 166, 'w': 10, 'h': 4}`.

#### On Hold Review Queue
`yob-sales-ageing-hold-details` | `yob-sales-ageing-q-deals` | current

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "is_on_hold"}, "operator": "=", "value": 1}]}`.
- Measures: **Expected Value** = `max(expected_value)`; **Review Due Flag** = `max(hold_due)`.
- Rows: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Hold Until (`custom_hold_until`), Review Status (`hold_review`), Stage Age (`stage_age_label`), Next Action (`next_step`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Review Due Flag"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "Hold Until"}, "direction": "asc"}, {"column": {"type": "column", "column_name": "Expected Value"}, "direction": "desc"}]`; 500.
- Formats: `{"Expected Value": {"decimals": 0, "prefix": "₹", "shorten": false}, "Review Due Flag": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-hold-details', 'x': 0, 'y': 119, 'w': 20, 'h': 19}`, small `{'x': 0, 'y': 170, 'w': 20, 'h': 19}`.

#### Current Deal Data Exceptions
`yob-sales-ageing-current-quality` | `yob-sales-ageing-q-deals` | quality

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "has_current_exception"}, "operator": "=", "value": 1}]}`.
- Measures: **Deals with Ageing Exceptions** = `count_distinct(deal_id)`.
- Sort/limit: `[]`; 100.
- Formats: `{"Deals with Ageing Exceptions": {"decimals": 0, "shorten": false}}`.
- Layout Deals with Ageing Exceptions: desktop `{'i': 'reading-current-quality-deals-with-ageing-exceptions', 'x': 0, 'y': 145, 'w': 10, 'h': 4}`, small `{'x': 0, 'y': 201, 'w': 20, 'h': 4}`.

#### Current Ageing Data Exceptions
`yob-sales-ageing-current-exceptions` | `yob-sales-ageing-q-deals` | quality

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "has_current_exception"}, "operator": "=", "value": 1}]}`.
- Measures: **History Rows** = `max(history_count)`; **Open Intervals** = `max(open_count)`.
- Rows: Deal (`deal_id`), Organization (`organization`), Salesperson (`person_display_label`), Current Stage (`status`), Scope (`current_scope`), Issues (`ageing_issues`), Stage Age (`stage_age_label`), Inactivity Age (`inactivity_label`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Deal"}, "direction": "asc"}]`; 500.
- Formats: `{"History Rows": {"decimals": 0, "shorten": false}, "Open Intervals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-current-exceptions', 'x': 0, 'y': 149, 'w': 20, 'h': 19}`, small `{'x': 0, 'y': 205, 'w': 20, 'h': 19}`.

#### Completed Stage Intervals
`yob-sales-ageing-history-metrics` | `yob-sales-ageing-q-stage` | history

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "valid_completed"}, "operator": "=", "value": 1}]}`.
- Measures: **Completed Intervals** = `count_distinct(history_id)`; **Average Duration (days)** = `avg(duration_days)`; **Maximum Duration (days)** = `max(duration_days)`; **Distinct Deals Represented** = `count_distinct(parent)`.
- Sort/limit: `[]`; 100.
- Formats: `{"Completed Intervals": {"decimals": 0, "shorten": false}, "Average Duration (days)": {"decimals": 1, "shorten": false}, "Maximum Duration (days)": {"decimals": 1, "shorten": false}, "Distinct Deals Represented": {"decimals": 0, "shorten": false}}`.
- Layout Completed Intervals: desktop `{'i': 'reading-history-metrics-completed-intervals', 'x': 0, 'y': 173, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 232, 'w': 10, 'h': 4}`.
- Layout Average Duration (days): desktop `{'i': 'reading-history-metrics-average-duration-days', 'x': 5, 'y': 173, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 232, 'w': 10, 'h': 4}`.
- Layout Maximum Duration (days): desktop `{'i': 'reading-history-metrics-maximum-duration-days', 'x': 10, 'y': 173, 'w': 5, 'h': 4}`, small `{'x': 0, 'y': 236, 'w': 10, 'h': 4}`.
- Layout Distinct Deals Represented: desktop `{'i': 'reading-history-metrics-distinct-deals-represented', 'x': 15, 'y': 173, 'w': 5, 'h': 4}`, small `{'x': 10, 'y': 236, 'w': 10, 'h': 4}`.

#### Average Completed Duration by Stage
`yob-sales-ageing-completed-stage-duration` | `yob-sales-ageing-q-stage` | history

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "valid_completed"}, "operator": "=", "value": 1}]}`.
- Measures: **Average Days** = `avg(duration_days)`; **Maximum Days** = `max(duration_days)`; **Intervals** = `count_distinct(history_id)`.
- Axis: `history_stage`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Average Days"}, "direction": "desc"}]`; 100.
- Formats: `{"Average Days": {"decimals": 1, "shorten": false}, "Maximum Days": {"decimals": 1, "shorten": false}, "Intervals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-completed-stage-duration', 'x': 0, 'y': 177, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 240, 'w': 20, 'h': 16}`.

#### Completed Intervals by Stage
`yob-sales-ageing-completed-stage-visits` | `yob-sales-ageing-q-stage` | history

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "valid_completed"}, "operator": "=", "value": 1}]}`.
- Measures: **Intervals** = `count_distinct(history_id)`; **Distinct Deals** = `count_distinct(parent)`.
- Axis: `history_stage`; colors by series, not blanket good/bad KPI coloring.
- Sort/limit: `[{"column": {"type": "column", "column_name": "Intervals"}, "direction": "desc"}]`; 100.
- Formats: `{"Intervals": {"decimals": 0, "shorten": false}, "Distinct Deals": {"decimals": 0, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-completed-stage-visits', 'x': 10, 'y': 177, 'w': 10, 'h': 16}`, small `{'x': 0, 'y': 256, 'w': 20, 'h': 16}`.

#### Completed Stage Duration Summary
`yob-sales-ageing-completed-duration-summary` | `yob-sales-ageing-q-stage` | history

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "valid_completed"}, "operator": "=", "value": 1}]}`.
- Measures: **Intervals** = `count_distinct(history_id)`; **Distinct Deals** = `count_distinct(parent)`; **Average Days** = `avg(duration_days)`; **Maximum Days** = `max(duration_days)`; **Minimum Days** = `min(duration_days)`.
- Rows: Completed Stage (`history_stage`), Historical Type (`from_type`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Average Days"}, "direction": "desc"}]`; 200.
- Formats: `{"Intervals": {"decimals": 0, "shorten": false}, "Distinct Deals": {"decimals": 0, "shorten": false}, "Average Days": {"decimals": 1, "shorten": false}, "Maximum Days": {"decimals": 1, "shorten": false}, "Minimum Days": {"decimals": 1, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-completed-duration-summary', 'x': 0, 'y': 193, 'w': 20, 'h': 19}`, small `{'x': 0, 'y': 272, 'w': 20, 'h': 19}`.

#### Excluded History - All Exit Dates
`yob-sales-ageing-history-quality` | `yob-sales-ageing-q-stage` | history_quality

- Filters: `{"logical_operator": "And", "filters": []}`.
- Measures: **Invalid Completed Intervals** = `coalesce(sum(invalid_completed), 0)`; **Possible Initial Fallbacks** = `coalesce(sum(suspected_initial_fallback), 0)`.
- Sort/limit: `[]`; 100.
- Formats: `{"Invalid Completed Intervals": {"decimals": 0, "shorten": false}, "Possible Initial Fallbacks": {"decimals": 0, "shorten": false}}`.
- Layout Invalid Completed Intervals: desktop `{'i': 'reading-history-quality-invalid-completed-intervals', 'x': 0, 'y': 215, 'w': 10, 'h': 4}`, small `{'x': 0, 'y': 295, 'w': 10, 'h': 4}`.
- Layout Possible Initial Fallbacks: desktop `{'i': 'reading-history-quality-possible-initial-fallbacks', 'x': 10, 'y': 215, 'w': 10, 'h': 4}`, small `{'x': 10, 'y': 295, 'w': 10, 'h': 4}`.

#### Excluded Completed History - All Dates
`yob-sales-ageing-history-exceptions` | `yob-sales-ageing-q-stage` | history_quality

- Filters: `{"logical_operator": "And", "filters": [{"column": {"type": "column", "column_name": "invalid_completed"}, "operator": "=", "value": 1}]}`.
- Measures: **Recorded Seconds** = `max(duration)`.
- Rows: History ID (`history_id`), Deal (`parent`), Organization (`organization`), Salesperson (`person_display_label`), Completed Stage (`history_stage`), Entered At (`from_date`), Exited At (`to_date`), Issue (`history_issue`).
- Sort/limit: `[{"column": {"type": "column", "column_name": "Exited At"}, "direction": "desc"}, {"column": {"type": "column", "column_name": "History ID"}, "direction": "asc"}]`; 500.
- Formats: `{"Recorded Seconds": {"decimals": 1, "shorten": false}}`.
- Layout : desktop `{'i': 'chart-history-exceptions', 'x': 0, 'y': 219, 'w': 20, 'h': 20}`, small `{'x': 0, 'y': 299, 'w': 20, 'h': 20}`.

## 7. Verification and acceptance

Completed locally: JSON parse/round-trip; query dependency ordering and native-only flags; source columns checked against supplied prior workbook fields and native history schema; operation/expression identifiers, join keys, chart dimensions/measures, formatting/ordering/conditional references, filter-link scope, widget mounts, unique IDs, and desktop/small grid overlap checks. Standalone Python policy assertions at 2026-12-07 12:00 IST (not execution of actual Insights expressions):

| Check | Expected / model result |
|---|---|
| D1 20 > 14; D3 9 > 7 | Stalled |
| D2 5 <= 14; D4 recent; exactly at limit | Not stalled |
| Ordinary-field edit | Stage age unchanged |
| Native move from Proposal to Negotiation yesterday | Latest valid stage age 1 |
| No history / mismatched current stage / multiple open rows | Unknown |
| On Hold with old stage | No active stalled flag |
| No interaction, creation 30 days ago | 30, explicitly no recorded contact |
| Recorded inbound/outbound/manual 15/4/2 days ago | Latest interaction age 2 |
| Future latest interaction | Unknown |
| Valid two-day completed interval | 2 days; eligible |
| Open interval, inconsistent duration | Excluded |
| Approximate one-minute first interval with delayed entry | Possible fallback; excluded |
| One-minute real first interval starting at creation | Eligible |

### Required owner live verification

1. Confirm site and backup/automatic demo-manager settings; copy files to standard paths; manually migrate. Confirm workbook renders and every chart/query executes against actual Site DB. If a field is absent, report rather than create new customization without approval.
2. Compare native Deal/Status/Status Change Log counts to Q_DEALS and Q_STAGE, including one row per deal, native correct parenttype/field, and one reliable current interval. Confirm active/held counts and positive INR sums against current data; do not force original seed counts.
3. Reconcile stalled and inactive flags with effective status-specific thresholds, strict > comparisons and real timestamps. Verify Unknown display for missing/inconsistent age. Check native Number/table null rendering (may coerce null numeric values); keep known/unknown coverage and labels visible, and do not interpret null aggregate as zero days. No live record edits required; any mutation test should be owner-approved in a disposable fixture/site.
4. Check active/held separation, Hold Until review, combined action sorting, filter scope including completed period, no recorded contact labels, and value overlap. Reconcile sample completed interval durations against native stored seconds and timestamps. Verify possible fallback heuristic on any flagged rows; do not automatically repair them.
5. Inspect desktop/mobile spacing and readable tables; verify existing reader roles and authorized data/exports. No role expansion. Check performance with actual data and native reader permissions.
6. Confirm D01-D07 unchanged. Return any errors, screenshots, count reconciliations and sample history checks. D08 is complete only after live acceptance.

## 8. References and limitations

- Official CRM pinned source: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.py (status-change interval creation, duration calculation, one-minute fallback).
- Official CRM field metadata: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.json and https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.json .
- Official Insights pinned functions and native builder conventions from prior work: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis/functions.py and `frontend/src2/types/workbook.types.ts`.
- Data contracts based on prior accepted app reports/workbooks, not a current live site connection. Current owner and value may change; report is not an immutable history snapshot. No inferred synthetic duration repairs.
- For historical intervals, current-stage, deal-age, held and exit-date scopes are intentionally separate. Date filter unset initially. No changes to manager, hooks, fixtures or permissions.
