# 09 — Sales Conversion Dashboard

## Runtime correction — 12 Dec 2026

The owner reported HTTP 417 / `CircularQueryReferenceError` on **Observed Stage Reach - Created Deals**. The original exported chart and its source query both used `yob-sales-conversion-stage-reach`. At Insights commit `5e46a016`, `InsightsChartv3.get_query()` gives the temporary execution query the chart name, while `IbisQueryBuilder.build()` rejects a repeated document name on its active recursion stack. This caused a false circular-reference detection even though the saved query graph was acyclic.

The corrected export retains the source query `yob-sales-conversion-stage-reach` and changes only the chart document ID to `yob-sales-conversion-stage-reach-chart`, the three filter link keys (Deal Creation Period, Deal Owner, Source), the dashboard cell's chart reference, and the workbook root `modified` timestamp. All 20 saved query definitions, all 21 chart configurations, filter target columns, metric definitions, chart cell layout IDs and positions, permissions and other dashboards remain unchanged. On standard workbook migration the replacement chart is restored; the obsolete chart is normally removed (a chart claimed by a Desk document may be retained by native restore logic). If any separate Desk link to the old chart exists, review and update it separately; no unrelated links are altered here. Export/backup any intentional local modifications before replacing a standard workbook. Make sure the root `modified` timestamp is newer than the installed workbook timestamp.

Verification for this correction: reproduced the original name-stack failure and found exactly one colliding chart/query ID; simulated every corrected chart's temporary-query build stack, verified every saved query reference, chart and dashboard filter link, and proved the JSON differs only in the named identifiers/references and modified timestamp. This is offline structural verification, not a successful live Insights request. Refresh the dashboard after owner-run migration and check the affected chart plus all three filter mappings and stage-transition charts. The original calculation tests below remain historical evidence; no formulas were changed or re-run in this correction. No schema, seed, core app, or live site changes were made. Suggested local commit after acceptance: `fix: avoid stage reach chart query ID collision`.

Official sources: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_chart_v3/insights_chart_v3.py#L528-L555 ; https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py#L352-L392 ; https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_workbook/insights_workbook.py#L195-L285

## 1. Purpose and release contract

This is a new, independent standard Frappe Insights workbook for `yob_crm_dashboard` / module `YOB CRM Dashboard`, target `crm-demo.localhost`. D01–D08 are owner-confirmed complete and are not changed. Source of truth: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Foundation calculation contract and Dashboard 09 functional specification (printed page 18). This workbook uses native Builder operations and the existing Site DB live connection only. No additional Custom Field, DocType, SQL query, server script, seed, app hook, role, or dependency is required for this integrated demo site.

The four conversion views describe different cohorts, not one end-to-end funnel. Keep the denominators separate; a quotation is not a deal, a current Won deal does not prove an order, and a lead can have more than one linked deal. Current-state conversion is evaluated at read time, not reconstructed as of a historical date. The manufacturing demo's original JSONs contain 240 distinct lead emails and 120 distinct deal lead-email references, all matched to the lead dataset (unfiltered seed expectation 120/240 = 50%). This is source fixture evidence, not a live site count or the default period-filtered rate. The existing D06 actual quotation-to-order import is owner-confirmed; actual live values and manager registration have not been independently accessed in this environment. No new demo data is needed based on available evidence.

### Native data and authority

- `CRM Lead`: name, creation, converted, lead_owner, source, industry, organization.
- `CRM Deal`: name, lead, creation, deal_owner, status, source, industry, organization, closed_date, expected_deal_value, deal_value, currency.
- `CRM Deal Status`: name, type, position; `User`: name, full_name.
- `CRM Status Change Log`: name, parent, parenttype, parentfield, idx, from, from_type, from_date, to, to_type, to_date. Only CRM Deal/status_change_log rows, and the joined Deal must be visible through the existing data connection.
- `Quotation`: name, crm_deal, company, currency, status, docstatus, transaction_date, net_total, amended_from. `Sales Order`: name, docstatus. `Sales Order Item`: parent, parenttype, parentfield, docstatus, prevdoc_docname, quotation_item. Reuse D06 native document-link contract, not a new custom field. D09 has no Pending Reason or Sent On dependency.
- The base schema is verified from the supplied prior exports and official CRM source at `b625726a5`; native ERPNext order mapping and Insights 3.51.2 (`5e46a016`) operation conventions are reused from the already-delivered D04/D06/D07/D08 workbooks. The installed site's actual version/permission behavior remains final authority.

## 2. Metrics and cohort definitions

| View | Population and attribution | Numerator / denominator |
| --- | --- | --- |
| Lead conversion | One lead per native name; lead creation date, current lead_owner/source | Distinct lead IDs where converted=1 OR at least one visible linked deal / all distinct eligible lead IDs. Multiple linked deals still one converted lead. |
| Unconverted leads | Same lead cohort | Neither conversion flag nor visible linked deal; do not infer from lead status. |
| Lead conversion time | Same lead cohort, valid dates and a visible linked deal | Average calendar days from lead creation to earliest linked deal creation; sample counts separately. Flag-only conversion does not invent a timing observation. Earliest linked creation before lead creation or in future excluded. |
| Deal creation | One native deal per name; current deal_owner/source | Direct deals have null/blank `lead`; do not affect lead conversion. Nonblank but not visible/missing lead link is separately labeled unverified, not direct. |
| Stage reach | Created-deal cohort; one row per deal and observed stage | Distinct deals observed entering that stage from valid history endpoints or current status observation. Current status without history contributes undated reach, not timed transition evidence. |
| Observed transition | Same created-deal cohort, explicit stage pair, one row per source deal | Distinct deals with any strictly later dated entry into designated next stage / distinct deals with a valid dated source-stage entry. |
| Win rate | Closure cohort, current Won and Lost only | Won / (Won + Lost). Current Won uses valid native closed_date; current Lost uses latest reliable current Lost interval from_date. Reopened deals excluded from closure outcomes. |
| Won sales cycle | Same closure cohort | Mean calendar days from creation to Won closed_date; show sample size. |
| Confirmed / lost values | Same closure cohort | Won: positive INR deal_value; Lost: positive INR expected_deal_value. Not invoice revenue, cash, or historical snapshots. |
| Quote-to-order | Current submitted, linked, non-superseded Quotation IDs by transaction_date; linked Deal owner/source | Distinct eligible quote IDs with >=1 submitted linked SO / eligible quote IDs. Dedupe order-item rows and orders before joining. Drafts and cancelled ancestors excluded. Lost and expired offers remain in denominator. |
| Submitted offer value | Same quote cohort | Positive INR net_total, pre-tax offered amount, not order value or earned revenue. |

All date comparisons and day calculations follow the site timezone (Asia/Kolkata for this demo). Missing/future lead/deal creation dates are excluded from dated cohorts; unknown closure and quote dates have separate all-date counts. Counts do not depend on currency or positive monetary value; invalid/non-INR amounts are excluded from monetary aggregates only. Percent measures store fraction (0.5 displayed as 50.0%); `null_if` protects zero denominator. Absent groups have no observation, not a rate of zero. Current fields may be changed by the user after initial import; no writeback or auto-reset. Average (not median) is the selected optional timing metric.

### Lead reconciliation and permission boundary

Aggregate linked deals by `CRM Deal.lead` before the left join to Lead. Native converted flag OR visible linked existence determines the metric per SOP. `Flag only / no visible link` and `Link only / flag unset` are reconciliation labels in the Lead Conversion Detail table, not automatic corrections. The first can result from reader visibility rather than corrupt data. Deal attribution distinguishes a direct deal from a nonblank reference whose lead is not visible. Both owner labels deliberately append the exact user ID to prevent merging two people with the same full name across lead and deal domains; an empty owner is `Unassigned`. No owner or source filters are security grants. Existing Desk User dashboard placement and existing native table/query permissions apply. Do not add roles or bypass permissions.

### Stage reach / transition semantics

Filter native child history to the exact parent type/field, join permitted deals, and use dates from the actual history. `from` + `from_date` provides a dated entry; `to` + `to_date` provides entry into the destination at a valid completed transition. Validate positive idx, nonblank stage IDs, start at/after deal creation and at/before now, end at/after start and at/before now when present. Add current status as an undated observation only. Union the three event streams; group by deal and stage; take earliest/latest dated entry. A repeated Proposal visit therefore remains one deal-stage fact. History status IDs are preserved even if a master is missing; stage order uses native master position (unknown position sorts last). A historical status can still be reached even when today the deal has moved on. This is observed reach, not a monotonic funnel or inferred ordered path. Current-only and dated-history deal counts are available on the reach chart; `No Dated Stage History` and the coverage table expose lack of evidence. If history is insufficient on a different deployment, use an accurately labeled current-stage distribution rather than claim historical progression.

The selected manufacturing progression pairs (explicitly based on the existing seed stage path) are:

| Source | Designated next stage |
|---|---|
| Qualification | Demo/Making |
| Demo/Making | Proposal/Quotation |
| Proposal/Quotation | Negotiation |
| Negotiation | Ready to Close |
| Ready to Close | Won |

Lost and On Hold appear in reach but are not forced next steps. Per pair, denominator = one distinct deal with earliest valid source entry; numerator = same deal's latest valid designated destination entry strictly later than earliest source entry. It is an **ever-later observed entry**, not necessarily the immediately following event or the only route. A current-only status without a valid date cannot establish a transition. If a stage has no dated source observation, its rate is N/A (absent pair row, not a fabricated zero). No presumed skipped visits. Explicit pair list must be updated intentionally for a new sales process; new stages still appear in observed reach.

### Closure and order semantics

Use the latest native history row for a current Lost deal, sorted by idx, from_date, history name descending. The latest row must be open, match current status and Lost type, have positive idx and valid from_date, and have no recorded destination. Missing/inconsistent row => unknown date; do not fallback to modified, closed_date or an older lost visit. A reclosed deal uses its latest current loss interval. D04 win-rate cohort contract is retained. Quote links follow D06: require SOI parenttype Sales Order, parentfield items, docstatus 1, nonblank prevdoc_docname, and a submitted SO parent. Aggregate distinct SO IDs to one row per quotation. No status inference or quote-to-deal-value replacement. Native cancelled ancestors excluded; submitted amendment parents also excluded. Independent offers on a single deal remain separate quotes. Pure CRM-only sites cannot run the optional quotation section of this particular integrated workbook without adapting/removing its ERPNext queries and charts; no fake fields should be created. The target site has native same-site ERPNext per D06.

## 3. Filters and navigation

| Filter | Default | Scope |
| --- | --- | --- |
| Lead Creation Period | Last 3 months plus current | Lead section only |
| Deal Creation Period | Last 3 months plus current | Deal creation, reach, transition and coverage only |
| Closure Period | Current month | Win-rate, outcome trend, cycle and owner performance only; unknown-date count stays all dates |
| Quotation Document Period | Last 2 months plus current | Quote conversion, trends and details only; unknown-date count stays all dates |
| Lead Owner | All | Native lead_owner label; lead section only |
| Deal Owner | All | Native deal_owner label; deal, closure, quote sections |
| Source | All | Native Lead.source for lead section; native Deal.source elsewhere, including linked quotes |

No industry/territory filter per established project scope; industry remains visible in lead detail. Defaults chosen for the demo's multi-month data and D04/D06 conventions. Do not add a shared date filter that accidentally crosses cohorts. Clear/reselect each period separately to compare. Full desktop tables, compact numeric KPIs, neutral KPI readings, categorical series and semantic Won/Lost colors. All detail tables have 500-row cap, charts/group summaries 100-row cap (this is presentation, not the conversion denominator). Inspect pagination/export if real dataset outgrows those limits.

## 4. Query inventory and exact dependencies

All queries are in this workbook, Builder-only, `use_live_connection=1`; each join is on explicit native or derived key. No cross-workbook reads. The 20 query definitions intentionally isolate lead, closure, stage and quote branches so chart queries do not need unrelated history/order joins.

| Order | Query suffix | Meaning / inputs |
| --- | --- | --- |
| 1 | `deal-context` | Deal Context - one CRM Deal; tabCRM Deal, tabCRM Deal Status, tabUser |
| 2 | `lead-links` | Visible linked deals per lead; deal-context |
| 3 | `q-leads` | Q_LEADS - one lead, conversion as of now; tabCRM Lead, tabUser, lead-links |
| 4 | `q-stage` | Q_STAGE - native deal status history; tabCRM Status Change Log, deal-context |
| 5 | `current-lost-interval` | Latest reliable current Lost interval; q-stage |
| 6 | `q-deals` | Q_DEALS - Current closure outcomes; deal-context, current-lost-interval |
| 7 | `stage-to-events` | History - observed entry at completed transition; q-stage |
| 8 | `stage-current-events` | Current status observation (no inferred entry date); deal-context |
| 9 | `stage-events` | Observed stage entries and current status; q-stage, stage-to-events, stage-current-events |
| 10 | `stage-facts` | Distinct deal-stage reach and entry dates; stage-events |
| 11 | `history-coverage` | Dated history coverage per deal; stage-facts |
| 12 | `lead-identities` | Visible native lead IDs; tabCRM Lead |
| 13 | `deal-cohort` | Created-deal cohort - one deal; deal-context, history-coverage, lead-identities |
| 14 | `stage-reach` | Created-deal cohort - observed stage reach; stage-facts, tabCRM Deal Status, deal-context |
| 15 | `transition-targets` | Latest observed entry into target stage; stage-facts |
| 16 | `stage-transitions` | Observed adjacent-stage transition - distinct source deals; stage-reach, transition-targets |
| 17 | `submitted-orders` | Submitted Sales Order Parents; tabSales Order |
| 18 | `submitted-amendments` | Submitted Amendment Parents; tabQuotation |
| 19 | `q-order-link` | Q_ORDER_LINK - Submitted Orders per Quotation; tabSales Order Item, submitted-orders |
| 20 | `q-quote` | Q_QUOTE - current submitted linked quotations; tabQuotation, deal-context, submitted-amendments, q-order-link |

### Exact operation and formula references

The workbook JSON is the executable source of truth. The following list captures its computed fields and grouping/joins for review without reverse-engineering the entire JSON. Native expression syntax is preserved.

#### Deal Context - one CRM Deal

ID: `yob-sales-conversion-deal-context`.

- Left join `tabCRM Deal Status` on `status` = `name`; selected right fields: `type`.
- Left join `tabUser` on `deal_owner` = `name`; selected right fields: `full_name`.
- `owner_label` (String) = `case(is_not_set(null_if(deal_owner, '')), 'Unassigned', concat(coalesce(null_if(full_name, ''), deal_owner), ' [', deal_owner, ']'))`.
- `deal_owner` (String) = `coalesce(null_if(deal_owner, ''), 'Unassigned')`.
- `organization` (String) = `coalesce(null_if(organization, ''), 'Not recorded')`.
- `source` (String) = `coalesce(null_if(source, ''), 'Unknown')`.
- `industry` (String) = `coalesce(null_if(industry, ''), 'Unknown')`.
- `status_type` (String) = `coalesce(status_type, 'Unknown')`.
- `is_won` (Integer) = `if_else(status_type == 'Won', 1, 0)`.
- `is_lost` (Integer) = `if_else(status_type == 'Lost', 1, 0)`.
- `valid_created` (Integer) = `if_else(is_set(created_at) & (created_at <= now()), 1, 0)`.

#### Visible linked deals per lead

ID: `yob-sales-conversion-lead-links`.

- Filters: `lead_id` is_set None, `lead_id` != .
- Group by `linked_lead_id`; `linked_deals` = COUNT_DISTINCT(`deal_id`), `first_deal_at` = MIN(`created_at`).

#### Q_LEADS - one lead, conversion as of now

ID: `yob-sales-conversion-q-leads`.

- Left join `tabUser` on `lead_owner` = `name`; selected right fields: `full_name`.
- `owner_label` (String) = `case(is_not_set(null_if(lead_owner, '')), 'Unassigned', concat(coalesce(null_if(full_name, ''), lead_owner), ' [', lead_owner, ']'))`.
- `lead_owner` (String) = `coalesce(null_if(lead_owner, ''), 'Unassigned')`.
- `organization` (String) = `coalesce(null_if(organization, ''), 'Not recorded')`.
- `source` (String) = `coalesce(null_if(source, ''), 'Unknown')`.
- `industry` (String) = `coalesce(null_if(industry, ''), 'Unknown')`.
- Left join `yob-sales-conversion-lead-links` on `lead_id` = `linked_lead_id`; selected right fields: `linked_deals`, `first_deal_at`.
- `linked_deals` (Integer) = `coalesce(linked_deals, 0)`.
- `native_converted` (Integer) = `coalesce(native_converted, 0)`.
- `is_converted` (Integer) = `if_else((native_converted == 1) | (linked_deals > 0), 1, 0)`.
- `converted_id` (String) = `case(is_converted == 1, lead_id)`.
- `unconverted_id` (String) = `case(is_converted == 0, lead_id)`.
- `conversion_state` (String) = `if_else(is_converted == 1, 'Converted', 'Unconverted')`.
- `link_issue` (String) = `case((native_converted == 1) & (linked_deals == 0), 'Flag only / no visible link', (native_converted != 1) & (linked_deals > 0), 'Link only / flag unset', 'Consistent')`.
- `valid_created` (Integer) = `if_else(is_set(lead_created_at) & (lead_created_at <= now()), 1, 0)`.
- `conversion_days` (Integer) = `case((valid_created == 1) & is_set(first_deal_at) & (first_deal_at >= lead_created_at) & (first_deal_at <= now()), date_diff(first_deal_at, lead_created_at, 'day'))`.
- `time_sample_id` (String) = `case(is_set(conversion_days), lead_id)`.

#### Q_STAGE - native deal status history

ID: `yob-sales-conversion-q-stage`.

- Filters: `parenttype` = CRM Deal, `parentfield` = status_change_log.
- Inner join `yob-sales-conversion-deal-context` on `parent` = `deal_id`; selected right fields: `created_at`, `status`, `status_type`, `is_lost`.

#### Latest reliable current Lost interval

ID: `yob-sales-conversion-current-lost-interval`.

- Filters: `is_lost` = 1.
- `latest_interval` (Integer) = `is_first_row(group_by=parent, order_by=[desc(idx), desc(from_date), desc(history_id)])`.
- Filters: `latest_interval` = 1, `to_date` is_not_set None, `(from_stage == status) & (from_type == 'Lost') & (idx > 0) & is_set(created_at) & is_set(from_date) & (from_date >= created_at) & (from_date <= now()) & (coalesce(to_stage, '') == '') & (coalesce(to_type, '') == '')`.

#### Q_DEALS - Current closure outcomes

ID: `yob-sales-conversion-q-deals`.

- Left join `yob-sales-conversion-current-lost-interval` on `deal_id` = `lost_deal_id`; selected right fields: `lost_entered_at`.
- `lost_date` (Date) = `case(is_lost == 1, lost_entered_at.cast('date'))`.
- `expected_value` (Decimal) = `case((currency == 'INR') & (expected_deal_value > 0), expected_deal_value)`.
- `confirmed_value` (Decimal) = `case((is_won == 1) & (currency == 'INR') & (deal_value > 0), deal_value)`.
- `valid_won` (Integer) = `if_else((is_won == 1) & is_set(created_at) & (created_at <= now()) & is_set(closed_date) & (closed_date >= created_at.cast('date')) & (closed_date <= now().cast('date')), 1, 0)`.
- `valid_lost` (Integer) = `if_else((is_lost == 1) & is_set(lost_date), 1, 0)`.
- `outcome_date` (Date) = `case(valid_won == 1, closed_date, valid_lost == 1, lost_date)`.
- `won_id` (String) = `case(valid_won == 1, deal_id)`.
- `lost_id` (String) = `case(valid_lost == 1, deal_id)`.
- `closed_id` (String) = `case((valid_won == 1) | (valid_lost == 1), deal_id)`.
- `won_amount` (Decimal) = `case(valid_won == 1, confirmed_value)`.
- `lost_amount` (Decimal) = `case(valid_lost == 1, expected_value)`.
- `won_cycle_days` (Integer) = `case(valid_won == 1, date_diff(closed_date, created_at.cast('date'), 'day'))`.
- `invalid_event_date` (Integer) = `if_else(((is_won == 1) | (is_lost == 1)) & is_not_set(outcome_date), 1, 0)`.

#### History - observed entry at completed transition

ID: `yob-sales-conversion-stage-to-events`.

- Filters: `(idx > 0) & is_set(from_date) & is_set(to_date) & is_set(created_at) & (from_date >= created_at) & (from_date <= to_date) & (to_date <= now()) & is_set(null_if(from_stage, '')) & is_set(null_if(to_stage, ''))`.

#### Current status observation (no inferred entry date)

ID: `yob-sales-conversion-stage-current-events`.

- Filters: `valid_created` = 1, `status` is_set None, `status` != .
- `entry_at` (Datetime) = `case(is_not_set(created_at), created_at)`.

#### Observed stage entries and current status

ID: `yob-sales-conversion-stage-events`.

- Filters: `(idx > 0) & is_set(from_date) & is_set(created_at) & (from_date >= created_at) & (from_date <= now()) & (is_not_set(to_date) | ((to_date >= from_date) & (to_date <= now()))) & is_set(null_if(from_stage, ''))`.
- UNION ALL `yob-sales-conversion-stage-to-events`.
- UNION ALL `yob-sales-conversion-stage-current-events`.

#### Distinct deal-stage reach and entry dates

ID: `yob-sales-conversion-stage-facts`.

- Group by `event_deal_id`, `stage_id`; `first_entry_at` = MIN(`entry_at`), `last_entry_at` = MAX(`entry_at`).

#### Dated history coverage per deal

ID: `yob-sales-conversion-history-coverage`.

- Group by `coverage_deal_id`; `dated_stage_count` = COUNT(`first_entry_at`).

#### Visible native lead IDs

ID: `yob-sales-conversion-lead-identities`.


#### Created-deal cohort - one deal

ID: `yob-sales-conversion-deal-cohort`.

- Left join `yob-sales-conversion-history-coverage` on `deal_id` = `coverage_deal_id`; selected right fields: `dated_stage_count`.
- Left join `yob-sales-conversion-lead-identities` on `lead_id` = `visible_lead_id`; selected right fields: `visible_lead_id`.
- `dated_stage_count` (Integer) = `coalesce(dated_stage_count, 0)`.
- `no_history_id` (String) = `case(dated_stage_count == 0, deal_id)`.
- `direct_id` (String) = `case(is_not_set(null_if(lead_id, '')), deal_id)`.
- `unverified_link_id` (String) = `case(is_set(null_if(lead_id, '')) & is_not_set(visible_lead_id), deal_id)`.
- `link_state` (String) = `case(is_set(direct_id), 'Direct / no lead', is_set(unverified_link_id), 'Link not visible / missing', 'Linked lead')`.

#### Created-deal cohort - observed stage reach

ID: `yob-sales-conversion-stage-reach`.

- Left join `tabCRM Deal Status` on `stage_id` = `name`; selected right fields: `position`.
- `stage_position` (Integer) = `coalesce(position, 9999)`.
- Inner join `yob-sales-conversion-deal-context` on `event_deal_id` = `deal_id`; selected right fields: `created_at`, `deal_owner`, `owner_label`, `source`, `industry`, `organization`, `status`, `valid_created`.
- `dated_deal_id` (String) = `case(is_set(first_entry_at), event_deal_id)`.
- `current_only_id` (String) = `case(is_not_set(first_entry_at), event_deal_id)`.

#### Latest observed entry into target stage

ID: `yob-sales-conversion-transition-targets`.

- `target_key` (String) = `concat(event_deal_id, '|', stage_id)`.

#### Observed adjacent-stage transition - distinct source deals

ID: `yob-sales-conversion-stage-transitions`.

- Filters: `first_entry_at` is_set None.
- `next_stage` (String) = `case(stage_id == 'Qualification', 'Demo/Making', stage_id == 'Demo/Making', 'Proposal/Quotation', stage_id == 'Proposal/Quotation', 'Negotiation', stage_id == 'Negotiation', 'Ready to Close', stage_id == 'Ready to Close', 'Won')`.
- Filters: `next_stage` is_set None.
- `next_key` (String) = `concat(event_deal_id, '|', next_stage)`.
- Left join `yob-sales-conversion-transition-targets` on `next_key` = `target_key`; selected right fields: `target_last_entry_at`.
- `transition_pair` (String) = `concat(stage_id, ' -> ', next_stage)`.
- `transition_rank` (Integer) = `case(stage_id == 'Qualification', 1, stage_id == 'Demo/Making', 2, stage_id == 'Proposal/Quotation', 3, stage_id == 'Negotiation', 4, stage_id == 'Ready to Close', 5, 9999)`.
- `transitioned_id` (String) = `case(is_set(target_last_entry_at) & (target_last_entry_at > first_entry_at), event_deal_id)`.
- `is_transitioned` (Integer) = `if_else(is_set(transitioned_id), 1, 0)`.

#### Submitted Sales Order Parents

ID: `yob-sales-conversion-submitted-orders`.

- Filters: `docstatus` = 1.

#### Submitted Amendment Parents

ID: `yob-sales-conversion-submitted-amendments`.

- Filters: `docstatus` = 1, `amended_from` is_set None, `amended_from` != .
- Group by `superseded_quote`; `amendment_count` = COUNT(`name`).

#### Q_ORDER_LINK - Submitted Orders per Quotation

ID: `yob-sales-conversion-q-order-link`.

- Filters: `parenttype` = Sales Order, `parentfield` = items, `docstatus` = 1, `prevdoc_docname` is_set None, `prevdoc_docname` != .
- Inner join `yob-sales-conversion-submitted-orders` on `parent` = `submitted_order_id`; selected right fields: `submitted_order_id`.
- Group by `order_quote_id`; `submitted_order_count` = COUNT_DISTINCT(`submitted_order_id`).

#### Q_QUOTE - current submitted linked quotations

ID: `yob-sales-conversion-q-quote`.

- Filters: `docstatus` = 1.
- Inner join `yob-sales-conversion-deal-context` on `linked_deal_id` = `deal_id`; selected right fields: `owner_label`, `deal_owner`, `source`, `industry`.
- Left join `yob-sales-conversion-submitted-amendments` on `quotation_id` = `superseded_quote`; selected right fields: `superseded_quote`.
- Filters: `superseded_quote` is_not_set None.
- Left join `yob-sales-conversion-q-order-link` on `quotation_id` = `order_quote_id`; selected right fields: `submitted_order_count`.
- `submitted_order_count` (Integer) = `coalesce(submitted_order_count, 0)`.
- `is_converted` (Integer) = `if_else(submitted_order_count > 0, 1, 0)`.
- `converted_quote_id` (String) = `case(is_converted == 1, quotation_id)`.
- `quote_value` (Decimal) = `case((quote_currency == 'INR') & (net_total > 0), net_total)`.
- `invalid_date` (Integer) = `if_else(is_not_set(transaction_date) | (transaction_date > now().cast('date')), 1, 0)`.

## 5. Chart inventory

| Chart | Type | Source | Readings / measures |
| --- | --- | --- | --- |
| Lead Creation Cohort | Number | `q-leads` | Leads: `COUNT_DISTINCT(lead_id)`; Converted Leads: `COUNT_DISTINCT(converted_id)`; Unconverted Leads: `COUNT_DISTINCT(unconverted_id)`; Lead-to-Deal Conversion: `count(converted_id) / null_if(count(lead_id), 0)` |
| Lead Conversion Time | Number | `q-leads` | Average Days to First Deal: `AVG(conversion_days)`; Timing Sample: `COUNT_DISTINCT(time_sample_id)` |
| Lead Conversion by Source | Row | `q-leads` | Converted Leads: `COUNT_DISTINCT(converted_id)`; Unconverted Leads: `COUNT_DISTINCT(unconverted_id)` |
| Lead Creation Cohort by Month | Bar | `q-leads` | Leads: `COUNT_DISTINCT(lead_id)`; Converted Leads: `COUNT_DISTINCT(converted_id)` |
| Lead Owner Conversion | Table | `q-leads` | Leads: `COUNT_DISTINCT(lead_id)`; Converted Leads: `COUNT_DISTINCT(converted_id)`; Unconverted Leads: `COUNT_DISTINCT(unconverted_id)`; Lead-to-Deal Conversion: `count(converted_id) / null_if(count(lead_id), 0)`; Average Days: `AVG(conversion_days)`; Timing Sample: `COUNT_DISTINCT(time_sample_id)` |
| Lead Conversion Detail | Table | `q-leads` | Native Flag: `MAX(native_converted)`; Visible Deals: `MAX(linked_deals)`; Days to Convert: `MAX(conversion_days)` |
| Deal Creation Cohort | Number | `deal-cohort` | Created Deals: `COUNT_DISTINCT(deal_id)`; Direct Deals: `COUNT_DISTINCT(direct_id)`; Unverified Lead Links: `COUNT_DISTINCT(unverified_link_id)`; No Dated Stage History: `COUNT_DISTINCT(no_history_id)` |
| Observed Stage Reach - Created Deals | Row | `stage-reach-chart` | Deals Reaching Stage: `COUNT_DISTINCT(event_deal_id)` |
| Observed Next-Stage Transition | Row | `stage-transitions` | Observed Transition Rate: `count(transitioned_id) / null_if(count(event_deal_id), 0)` |
| Stage Transition Evidence | Table | `stage-transitions` | Observed Source Deals: `COUNT_DISTINCT(event_deal_id)`; Later Next-Stage Deals: `COUNT_DISTINCT(transitioned_id)`; Observed Transition Rate: `count(transitioned_id) / null_if(count(event_deal_id), 0)`; Pair Order: `MIN(transition_rank)` |
| Created Deals - Attribution and History Coverage | Table | `deal-cohort` | Dated Stages: `MAX(dated_stage_count)` |
| Closure Period - Current Outcomes | Number | `q-deals` | Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)`; Closed Deals: `COUNT_DISTINCT(closed_id)`; Win Rate: `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)` |
| Won Cycle and Outcome Value | Number | `q-deals` | Average Won Cycle Days: `AVG(won_cycle_days)`; Won Timing Sample: `COUNT(won_cycle_days)`; Confirmed Business: `SUM(won_amount)`; Lost Potential Value: `SUM(lost_amount)` |
| Current Closed Outcomes by Month | Bar | `q-deals` | Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)` |
| Deal Owner Win Rate | Table | `q-deals` | Won Deals: `COUNT_DISTINCT(won_id)`; Lost Deals: `COUNT_DISTINCT(lost_id)`; Closed Deals: `COUNT_DISTINCT(closed_id)`; Win Rate: `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)`; Confirmed Business: `SUM(won_amount)`; Lost Potential Value: `SUM(lost_amount)` |
| Closure Dates - All Dates | Number | `q-deals` | Unknown Closure Dates: `COUNT_DISTINCT(deal_id)` |
| Quotation Document Cohort | Number | `q-quote` | Submitted Quotations: `COUNT_DISTINCT(quotation_id)`; Converted Quotations: `COUNT_DISTINCT(converted_quote_id)`; Quote-to-Order Conversion: `count(converted_quote_id) / null_if(count(quotation_id), 0)`; Submitted Offer Value: `SUM(quote_value)` |
| Quotation Conversion by Document Month | Bar | `q-quote` | Submitted Quotations: `COUNT_DISTINCT(quotation_id)`; Converted Quotations: `COUNT_DISTINCT(converted_quote_id)` |
| Quote Conversion by Deal Owner | Table | `q-quote` | Submitted Quotations: `COUNT_DISTINCT(quotation_id)`; Converted Quotations: `COUNT_DISTINCT(converted_quote_id)`; Quote-to-Order Conversion: `count(converted_quote_id) / null_if(count(quotation_id), 0)`; Submitted Offer Value: `SUM(quote_value)` |
| Quotation Conversion Detail | Table | `q-quote` | Submitted Orders: `MAX(submitted_order_count)`; Offer Value: `MAX(quote_value)`; Converted Flag: `MAX(is_converted)` |
| Quotation Dates - All Dates | Number | `q-quote` | Unknown / Future Quote Dates: `COUNT_DISTINCT(quotation_id)` |

## 6. Installation and ownership

App Git root `/home/frappe/frappe-bench/apps/yob_crm_dashboard`. Place `yob_sales_conversion.json` at:

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_conversion/yob_sales_conversion.json
```

Place this reference at `docs/dashboards/09-sales-conversion-dashboard-reference.md` relative to the app root. Do not replace or modify earlier workbooks. Review the two files, confirm branch and scoped status. Before migrating check Demo Data Manager automatic flags/pending datasets; a migration may seed pending registered demo datasets if automation is enabled. Owner performs normal backup and migration manually, from bench root:

```bash
bench --site crm-demo.localhost migrate
```

No bench build, restart, schema change or additional seed is requested by D09. Existing workbook standard restore uses fixed IDs; if revising this file later, bump the root modified timestamp beyond the stored workbook timestamp rather than merely touching the filesystem. After successful live verification, commit only the two D09 paths locally if this follows current owner Git policy. Suggested commit: `feat: add sales conversion insights dashboard`. Preserve unrelated staged/untracked work; no push without authorization.

## 7. Verification

**Completed offline in this session:** JSON round-trip, native Builder flags, query dependency order and input/output column references, joins and union output shape, expression identifier references, measures/filters/number formats, dashboard reading IDs, and desktop/small-screen grid bounds and pairwise overlap checks. All 20 emitted query operation graphs were independently translated to a simplified relational SQLite fixture simulator. This verifies the controlled calculation behavior, **not** actual Insights/Ibis/MariaDB execution, type inference, reader permissions, native renderer or real performance. No access to the local live demo site or repository was used; no code or DB changes were applied there.

| Controlled case | Expected result | Offline result |
| --- | --- | --- |
| Six leads; three converted by flag/link; one has two linked deals | 3/6 = 50%, not 4/6 | Pass |
| Flag-only and link-only records | Distinct discrepancy labels; no forced data change | Pass |
| Direct deals with blank link | Excluded from lead conversion; counted in deal cohort | Pass |
| Repeated Proposal stage visits | One deal-stage row | Pass |
| Qualification skips Demo | No inferred Demo reach/transition for that deal | Pass |
| Current status with wrong-parent/no valid history | Current reach only, undated; no timed transition | Pass |
| Later observed Proposal → Negotiation | One qualifying deal, no duplicate transition | Pass |
| Current loss reclosed after reopening | Latest loss date, not earlier transition | Pass |
| Reopened / current non-Lost and missing loss history | Reopened excluded; unknown date flagged | Pass |
| Current one Won and one dated Lost | 1/2 = 50% win rate | Pass |
| Four eligible current submitted quotes incl. amendment | 1/4 = 25% quote-to-order, cancelled ancestor/draft excluded | Pass |
| Two submitted SO items for same order, cancelled/draft parents, wrong child parenttype | Only one distinct valid order-linked quote | Pass |
| Empty denominator for all three KPI rates | Null / N/A rather than fabricated 0% | Pass |

**Required owner live acceptance:** Open Sales Conversion after migration; refresh live data; confirm native queries/charts run without schema/permission errors. Independently reconcile lead/linked deal counts, discrepancy labels and average time; stage reach and pair rates using the actual native stage history (sample repeat and skipped stage), unknown-history count; closure counts against D04/D07 using the identical period and owner/source; quote cohort against D06 with matching period/owner/source and actual submitted order links. Check individual date filter scope, cross-domain owner separation, source mapping, empty filters and same-name owner distinction. Confirm intended existing sales reader permissions, no expanded access; verify compact KPI readability, labels, scroll/table heights and small-screen layout. If stage history proves insufficient, accurately label the fallback; if native chart null display differs, document the renderer behavior instead of claiming zero conversion. Recheck unknown dates, source/owner mappings, and original seed counts as current records may differ. If any query fails, provide exact chart/query ID, error and installed version; do not change demo data to force a metric. No production-site actions. D10 begins only after D09 is accepted.

## 8. Source references

- User-provided `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Foundation and D09; original manufacturing lead/deal JSON and deals importer; prior D04, D06, D07 and D08 workbook exports.
- Official CRM version reference: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_lead/crm_lead.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal_status/crm_deal_status.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.py
- ERPNext native mapping (verified during D06): https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/selling/doctype/quotation/quotation.py
- Insights pinned Builder operations and native expressions (verified during prior dashboards): https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py ; https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis/functions.py ; https://github.com/frappe/insights/blob/5e46a016/frontend/src2/types/workbook.types.ts
