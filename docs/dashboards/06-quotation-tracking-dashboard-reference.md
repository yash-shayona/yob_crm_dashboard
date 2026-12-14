# 06 - Quotation Tracking Dashboard: Developer Reference

**Status:** Standard native Query Builder workbook generated and statically validated. Real Insights query execution, import, reader permissions, visual rendering and post-seed reconciliation are pending. This document is the implementation and owner validation handoff (D06-S04), not a claim of a successful live deployment.
**Workbook:** `yob-quotation-tracking` | Quotation Tracking | `YOB CRM Dashboard` | standard workbook.
**Artifact:** `yob_quotation_tracking.json` | 8 live Query Builder queries | 18 KPI readings in 6 Number definitions | 4 visual charts | 5 tables.

## 1. Scope and approved requirement
Source: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Foundation native selling/shared queries and Dashboard 06 (page 15), D06-S01 readiness report, revised D06-S02, D06-S03. The senior explicitly declined Sent On: no `custom_sent_on` or actual transmission-age metric. Quotation document age uses `transaction_date`. Only `Quotation.custom_pending_reason` is needed in addition to the native CRM integration link `crm_deal`. The D06-S03 preflight reported this field present with the approved Select options, optional, and editable after submit; source and live field should be checked again on the target. The owner subsequently reported the SO/demo data task done; no final implementation report or post-apply data inventory was supplied. Do not infer the manager registration or actual case counts from that confirmation.
Preserve D01-D05, demo importers, customizations, hooks, roles and settings. No schema or data changes are needed for this workbook. Use same-site CRM/ERPNext integration with INR company, Asia/Kolkata and native Site DB permissions. If a CRM-only site lacks ERPNext/Quotation, do not install/enable this workbook there; do not simulate quotations in CRM Deal.

## 2. Business contract
- One row per native Quotation linked to a readable CRM Deal (`Quotation.crm_deal = CRM Deal.name`). Inner join to the permitted Deal context; never join by customer/organization name. Owner is the current assigned Deal owner, not quotation creator. Name collisions get an ID-qualified label. Missing/unreadable owners and organizations remain distinguishable.
- Current submitted = `docstatus=1` and no submitted successor pointing to the quote through `amended_from`. Draft and cancelled excluded from submitted denominator. History includes cancelled originals and amended documents. Independent offers on a deal remain separate; never select latest quotation per deal. A cancelled original may be visible in history but cannot enter submitted counts. Direct amendment-parent helper is grouped to one row per parent. Native cancelled predecessors remain excluded at any chain depth.
- The period cohort counts current submitted offers with a valid document date (not null or future) and the selected document-date filter. Invalid dates are surfaced in all-date exceptions. Draft reading and native-status distribution include current drafts in the selected period. Lost, Ordered, Partially Ordered and native Expired belong to the submitted cohort when eligible; native status is not a CRM Deal status.
- Valid pending = current submitted Open/Replied with `valid_till >= today`. Expired unresolved = current submitted native Expired OR Open/Replied with past validity. Missing validity on Open/Replied is an exception, not expired. Both sets are disjoint. Ordered, Partially Ordered, Lost, draft and cancelled never enter unresolved exposure. Distinct linked-deal counts are separate from quote counts; the same deal may belong to both pending and expired groups.
- Values use only positive INR `net_total` (pre-tax offered value). Other currencies and missing/nonpositive amounts are excluded from monetary totals but do not remove the quote from the relevant count. Zero on empty eligible group; otherwise subtotal of known amounts (null if all amounts invalid). Partial-order quote value is never labelled remaining balance. `grand_total` retained as source context, not aggregated. Offered value is not booked revenue, forecast, invoice, cash or order amount.
- Conversion = number of current submitted quotation IDs with at least one submitted Sales Order parent / current submitted quotation IDs in the selected document-date cohort. No CRM Won inference; both native full and partial orders count once if actual submitted links exist. Multiple SO lines/orders cannot inflate numerator or quote values. SO date does not constrain conversion: this is current outcome of a selected quote cohort, not historical as-of conversion. A zero denominator has null ratio; confirm the installed renderer does not misrepresent it as measured 0%.
- Native statuses Ordered/Partially Ordered are reported separately even if a mismatch exists; actual order-link numerator is authoritative for conversion. Mismatches appear in data-quality table. No amount ratio or outstanding quantity inference from quotation status.
- Age = calendar-day `date_diff(now().cast('date'), transaction_date, 'day')`, using the site-local date. Buckets 0-7, 8-15 (label `08-15` for chronological sorting), 16-30, 31+, Unknown. No arbitrary aging targets. Blank pending reason becomes `Not recorded`; no inferred or backfilled reason. Reason and age filters can narrow other metrics, so clear them before reconciling the overall cohort.
- Next task uses reference_doctype CRM Deal, open Backlog/Todo/In Progress, activity type Follow-up/Call/Meeting/Demo/Email and nonnull due_date. Select the first row by due datetime then native numeric task ID (ascending). Show task ID/title and due date-only for all-day or datetime for timed tasks; missing/unreadable tasks = Not recorded. The selection includes overdue and future tasks, not completed/canceled/undated. Task query is joined only for the action queue.
- Current linked submitted/draft exceptions: invalid document date/value, missing validity, unknown native status, unresolved on Won/Lost deal, mismatch between order link and native ordered status, missing owner/organization or unknown deal status. Unlinked/orphan quotes are excluded by the permission-preserving Deal join, not labelled zero: audit them separately in an Administrator read-only check. Role filtering can also hide order/task rows; verify reader semantics explicitly.

## 3. Query graph and physical sources
All query definitions use native builder operations with `use_live_connection: 1`, no raw SQL/script queries, external connector or Data Store copy. The order-link helper filters both parent and child docstatus and the exact child parenttype/parentfield. A left join of the one-row-per-quote summary cannot multiply quote amounts. The task helper returns at most one row per deal. All joins are within the workbook; no dependency on D01-D05. Native reader permissions are not bypassed. No measured runtime or cache behavior is claimed.

| Query | Purpose | Operations |
|---|---|---:|
| `yob-quotation-tracking-deal-context` | Deal Context - Owner and Status | 13 |
| `yob-quotation-tracking-owner-name-counts` | Salesperson Display Name Counts | 4 |
| `yob-quotation-tracking-submitted-amendments` | Submitted Amendment Parents | 6 |
| `yob-quotation-tracking-submitted-orders` | Submitted Sales Order Parents | 5 |
| `yob-quotation-tracking-q-order-link` | Q_ORDER_LINK - Submitted Orders per Quotation | 7 |
| `yob-quotation-tracking-next-task` | Earliest Open Dated Follow-up per Deal | 12 |
| `yob-quotation-tracking-q-quote` | Q_QUOTE - Current Eligibility and History | 48 |
| `yob-quotation-tracking-q-action` | Q_ACTION - Quotation Next Task | 6 |

| Physical table | Required columns |
|---|---|
| tabQuotation | name, crm_deal, company, currency, status, docstatus, transaction_date, valid_till, net_total, grand_total, amended_from, custom_pending_reason |
| tabCRM Deal | name, organization, status, deal_owner |
| tabCRM Deal Status | name, type |
| tabUser | name, full_name |
| tabSales Order | name, docstatus |
| tabSales Order Item | parent, parenttype, parentfield, docstatus, prevdoc_docname, quotation_item |
| tabCRM Task | name, title, reference_doctype, reference_docname, status, custom_activity_type, due_date, all_day, assigned_to |

### Derived columns (exact expressions from JSON)

| Query | Column | Type | Expression |
|---|---|---|---|
| `deal-context` | `missing_owner` | Integer | `if_else(is_not_set(deal_owner) &#124; (deal_owner == '') &#124; is_not_set(name), 1, 0)` |
| `deal-context` | `salesperson` | String | `coalesce(null_if(full_name, ''), null_if(deal_owner, ''), 'Unassigned')` |
| `deal-context` | `deal_owner` | String | `coalesce(null_if(deal_owner, ''), 'Unassigned')` |
| `deal-context` | `organization` | String | `coalesce(null_if(organization, ''), 'Not recorded')` |
| `deal-context` | `status_type` | String | `coalesce(null_if(status_type, ''), 'Unknown')` |
| `next-task` | `first_task` | Integer | `is_first_row(group_by=reference_docname, order_by=[asc(due_date), asc(name)])` |
| `q-quote` | `person_display_label` | String | `if_else(coalesce(display_name_id_count, 1) > 1, concat(salesperson, ' [ID: ', deal_owner, ']'), salesperson)` |
| `q-quote` | `submitted_order_count` | Integer | `coalesce(submitted_order_count, 0)` |
| `q-quote` | `native_status` | String | `coalesce(null_if(status, ''), 'Unknown')` |
| `q-quote` | `pending_reason` | String | `coalesce(null_if(custom_pending_reason, ''), 'Not recorded')` |
| `q-quote` | `quote_company` | String | `coalesce(null_if(company, ''), 'Not recorded')` |
| `q-quote` | `quote_currency` | String | `coalesce(null_if(currency, ''), 'Not recorded')` |
| `q-quote` | `amendment_parent` | String | `coalesce(null_if(amended_from, ''), 'Not recorded')` |
| `q-quote` | `quote_value` | Decimal | `case((currency == 'INR') & (net_total > 0), net_total)` |
| `q-quote` | `is_current_submitted` | Integer | `if_else((docstatus == 1) & is_not_set(superseded_quote), 1, 0)` |
| `q-quote` | `is_draft` | Integer | `if_else((docstatus == 0) & is_not_set(superseded_quote), 1, 0)` |
| `q-quote` | `is_cancelled` | Integer | `if_else(docstatus == 2, 1, 0)` |
| `q-quote` | `is_superseded` | Integer | `if_else(is_set(superseded_quote), 1, 0)` |
| `q-quote` | `is_amended` | Integer | `if_else(is_set(null_if(amended_from, '')), 1, 0)` |
| `q-quote` | `is_pending` | Integer | `if_else(coalesce((is_current_submitted == 1) & is_in(native_status, 'Open', 'Replied') & (valid_till >= now().cast('date')), False), 1, 0)` |
| `q-quote` | `is_expired` | Integer | `if_else(coalesce((is_current_submitted == 1) & ((native_status == 'Expired') &#124; (is_in(native_status, 'Open', 'Replied') & (valid_till < now().cast('date')))), False), 1, 0)` |
| `q-quote` | `is_unresolved` | Integer | `if_else((is_pending == 1) &#124; (is_expired == 1), 1, 0)` |
| `q-quote` | `is_converted` | Integer | `if_else((is_current_submitted == 1) & (submitted_order_count > 0), 1, 0)` |
| `q-quote` | `is_ordered` | Integer | `if_else((is_current_submitted == 1) & (native_status == 'Ordered'), 1, 0)` |
| `q-quote` | `is_partial` | Integer | `if_else((is_current_submitted == 1) & (native_status == 'Partially Ordered'), 1, 0)` |
| `q-quote` | `is_lost` | Integer | `if_else((is_current_submitted == 1) & (native_status == 'Lost'), 1, 0)` |
| `q-quote` | `unknown_validity` | Integer | `if_else((is_current_submitted == 1) & is_in(native_status, 'Open', 'Replied') & is_not_set(valid_till), 1, 0)` |
| `q-quote` | `invalid_date` | Integer | `if_else(is_not_set(transaction_date) &#124; coalesce(transaction_date > now().cast('date'), False), 1, 0)` |
| `q-quote` | `invalid_value` | Integer | `if_else(is_not_set(quote_value), 1, 0)` |
| `q-quote` | `unknown_status` | Integer | `if_else(is_in(native_status, 'Draft', 'Open', 'Replied', 'Partially Ordered', 'Ordered', 'Lost', 'Cancelled', 'Expired'), 0, 1)` |
| `q-quote` | `closed_deal_unresolved` | Integer | `if_else((is_unresolved == 1) & is_in(status_type, 'Won', 'Lost'), 1, 0)` |
| `q-quote` | `order_status_mismatch` | Integer | `if_else((is_current_submitted == 1) & (((is_in(native_status, 'Ordered', 'Partially Ordered')) & (submitted_order_count == 0)) &#124; ((submitted_order_count > 0) & (is_in(native_status, 'Ordered', 'Partially Ordered') == False))), 1, 0)` |
| `q-quote` | `age_days` | Integer | `case(invalid_date == 0, date_diff(now().cast('date'), transaction_date, 'day'))` |
| `q-quote` | `age_bucket` | String | `case(invalid_date == 1, 'Unknown', age_days <= 7, '0-7', age_days <= 15, '08-15', age_days <= 30, '16-30', '31+')` |
| `q-quote` | `effective_status` | String | `case(is_cancelled == 1, 'Cancelled', is_superseded == 1, 'Superseded', is_draft == 1, 'Draft', is_pending == 1, 'Valid Pending', is_expired == 1, 'Expired Unresolved', unknown_validity == 1, 'Unknown Validity', is_ordered == 1, 'Ordered', is_partial == 1, 'Partially Ordered', is_lost == 1, 'Lost', 'Other / Unknown')` |
| `q-quote` | `version_state` | String | `case(is_superseded == 1, 'Superseded', is_cancelled == 1, 'Cancelled', is_amended == 1, 'Amended', 'Original / Independent')` |
| `q-quote` | `pending_deal_id` | String | `case(is_pending == 1, deal_id)` |
| `q-quote` | `expired_deal_id` | String | `case(is_expired == 1, deal_id)` |
| `q-quote` | `unresolved_deal_id` | String | `case(is_unresolved == 1, deal_id)` |
| `q-quote` | `pending_value` | Decimal | `case(is_pending == 1, quote_value)` |
| `q-quote` | `expired_value` | Decimal | `case(is_expired == 1, quote_value)` |
| `q-quote` | `unresolved_value` | Decimal | `case(is_unresolved == 1, quote_value)` |
| `q-quote` | `submitted_value` | Decimal | `case(is_current_submitted == 1, quote_value)` |
| `q-quote` | `has_exception` | Integer | `if_else(((is_current_submitted == 1) &#124; (is_draft == 1)) & ((unknown_validity == 1) &#124; (invalid_date == 1) &#124; (invalid_value == 1) &#124; (unknown_status == 1) &#124; (closed_deal_unresolved == 1) &#124; (order_status_mismatch == 1) &#124; (missing_owner == 1) &#124; (organization == 'Not recorded') &#124; (status_type == 'Unknown')), 1, 0)` |
| `q-quote` | `exception_details` | String | `concat(if_else(unknown_validity == 1, 'Missing validity; ', ''), if_else(invalid_date == 1, 'Invalid document date; ', ''), if_else(invalid_value == 1, 'Invalid INR amount; ', ''), if_else(unknown_status == 1, 'Unknown native status; ', ''), if_else(closed_deal_unresolved == 1, 'Unresolved on closed deal; ', ''), if_else(order_status_mismatch == 1, 'Order link/status mismatch; ', ''), if_else(missing_owner == 1, 'Missing owner; ', ''), if_else(organization == 'Not recorded', 'Missing organization; ', ''), if_else(status_type == 'Unknown', 'Unknown deal status; ', ''))` |
| `q-action` | `next_task_label` | String | `case(is_not_set(next_task_id), 'Not recorded', concat(next_task_id.cast('string'), ' - ', coalesce(null_if(next_task_title, ''), 'Untitled')))` |
| `q-action` | `next_task_kind` | String | `case(is_not_set(next_task_id), 'Not recorded', next_task_all_day == 1, 'All day', 'Timed')` |
| `q-action` | `next_due_label` | String | `case(is_not_set(next_task_due), 'Not recorded', next_task_all_day == 1, next_task_due.cast('date').cast('string'), next_task_due.cast('string'))` |

## 4. Dashboard filters

Date period default is `last 2 months (include current)`: previous two full calendar months plus current month. This covers the November/December example at the audit date. This default is a design choice for demo coverage, not an SOP-mandated horizon. Clear or change the period as required. Future document dates do not count. All other filters default unset. No territory/industry filters.

| Filter | Native type | Target column | Linked charts |
|---|---|---|---:|
| Quotation Document Period | Date | `transaction_date` | 5 |
| Salesperson | String | `person_display_label` | 15 |
| Company | String | `quote_company` | 15 |
| Native Status | String | `native_status` | 15 |
| Pending Reason | String | `pending_reason` | 15 |
| Currency | String | `quote_currency` | 15 |
| Age Bucket | String | `age_bucket` | 15 |

Document period links **only** to the selected-period section (cohort metrics, native outcome metrics, monthly cohort, native-status chart, salesperson conversion summary). Snapshot, quality and revision history are all dates. Other filters apply to every chart using its actual local query, including Q_ACTION. Selecting Native Status = Open includes valid and expired Open quotes; do not equate native Open with valid pending. The Age Bucket filter uses the documented document-age groups. Native filters narrow visible data, not permissions.

## 5. Widget contract (from generated JSON)

### Submitted Quotation Cohort
`yob-quotation-tracking-cohort-metrics` | Number | `yob-quotation-tracking-q-quote` | selected document period
Distinct linked current submitted quotation IDs in selected document dates.
Chart filters: `is_current_submitted` = 1; `invalid_date` = 0.
- **Submitted Quotations:** `coalesce(sum(is_current_submitted), 0)`. Distinct linked current submitted quotation IDs in selected document dates.
- **Submitted Quote Value:** `if_else(coalesce(sum(is_current_submitted), 0) == 0, 0, sum(submitted_value))`. Positive INR net total of eligible submitted offers; not orders or revenue.
- **Converted Quotations:** `coalesce(sum(is_converted), 0)`. Eligible quotes with at least one submitted Sales Order parent.
- **Conversion Rate:** `sum(is_converted) / null_if(sum(is_current_submitted), 0)`. Converted quote IDs / eligible submitted quote IDs. Zero denominator means N/A.
Sort: None; display limit 100.

### Native Quotation Outcomes
`yob-quotation-tracking-outcome-metrics` | Number | `yob-quotation-tracking-q-quote` | selected document period
Native Ordered, selected document dates.
Chart filters: `invalid_date` = 0; `(is_current_submitted == 1) | (is_draft == 1)`.
- **Fully Ordered:** `coalesce(sum(is_ordered), 0)`. Native Ordered, selected document dates.
- **Partially Ordered:** `coalesce(sum(is_partial), 0)`. Native Partially Ordered, selected document dates.
- **Lost Quotations:** `coalesce(sum(is_lost), 0)`. Native Lost status, selected document dates.
- **Draft Quotations:** `coalesce(sum(is_draft), 0)`. Current Draft documents in selected document dates; excluded from denominator.
Sort: None; display limit 100.

### Submitted vs Converted by Quotation Month
`yob-quotation-tracking-monthly-cohort` | Bar | `yob-quotation-tracking-q-quote` | selected document period
Grouped by quotation document month, not order month. Converted is a subset, not additive.
Chart filters: `is_current_submitted` = 1; `invalid_date` = 0.
Dimension: Month (`transaction_date`).
- **Submitted:** `coalesce(sum(is_current_submitted), 0)`; series `#2563EB`.
- **Converted:** `coalesce(sum(is_converted), 0)`; series `#0891B2`.
Sort: Month asc; display limit 100.

### Native Quotation Status in Selected Period
`yob-quotation-tracking-native-outcomes` | Row | `yob-quotation-tracking-q-quote` | selected document period
Actual persisted ERPNext statuses; an Open quote may already be expired by validity. See all-date snapshot for effective expiry.
Chart filters: `invalid_date` = 0; `(is_current_submitted == 1) | (is_draft == 1)`.
Dimension: Native Status (`native_status`).
- **Quotations:** `count_distinct(quotation_id)`; series `#2563EB`.
Sort: Quotations desc; display limit 100.

### Quotation Conversion by Salesperson
`yob-quotation-tracking-cohort-owner-summary` | Table | `yob-quotation-tracking-q-quote` | selected document period
Current CRM Deal owner; counts are quotation IDs, not unique deals. Conversion uses submitted parent links.
Chart filters: `is_current_submitted` = 1; `invalid_date` = 0.
Rows: Salesperson (`person_display_label`).
- **Submitted:** `coalesce(sum(is_current_submitted), 0)`.
- **Offered Value:** `if_else(coalesce(sum(is_current_submitted), 0) == 0, 0, sum(submitted_value))`.
- **Full:** `coalesce(sum(is_ordered), 0)`.
- **Partial:** `coalesce(sum(is_partial), 0)`.
- **Lost:** `coalesce(sum(is_lost), 0)`.
- **Converted:** `coalesce(sum(is_converted), 0)`.
- **Conversion Rate:** `sum(is_converted) / null_if(sum(is_current_submitted), 0)`.
Sort: Submitted desc, Salesperson asc; display limit 100.
No row/column totals. Numeric detail values are full precision display (INR rounded to whole rupees); native table rendering may display null amount/age as zero. The exception table is authoritative for invalid inputs. A display limit is not a total record count.

### Current Valid Pending
`yob-quotation-tracking-snapshot-pending` | Number | `yob-quotation-tracking-q-quote` | all-date current or history
Current submitted Open/Replied offers with valid_till on or after today.
Chart filters: `is_pending` = 1.
- **Pending Quotations:** `coalesce(sum(is_pending), 0)`. Current submitted Open/Replied offers with valid_till on or after today.
- **Pending Value:** `if_else(coalesce(sum(is_pending), 0) == 0, 0, sum(pending_value))`. Positive INR pre-tax offered value of valid pending quotes.
- **Deals with Pending Quotes:** `count_distinct(pending_deal_id)`. Distinct CRM deals with at least one valid pending quote.
Sort: None; display limit 100.

### Current Expired Unresolved
`yob-quotation-tracking-snapshot-expired` | Number | `yob-quotation-tracking-q-quote` | all-date current or history
Current submitted native Expired or Open/Replied past validity.
Chart filters: `is_expired` = 1.
- **Expired Quotations:** `coalesce(sum(is_expired), 0)`. Current submitted native Expired or Open/Replied past validity.
- **Expired Value:** `if_else(coalesce(sum(is_expired), 0) == 0, 0, sum(expired_value))`. Positive INR pre-tax value of expired unresolved quotes.
- **Deals with Expired Quotes:** `count_distinct(expired_deal_id)`. Distinct CRM deals with at least one expired unresolved quote.
Sort: None; display limit 100.

### All Unresolved Quotations
`yob-quotation-tracking-snapshot-unresolved` | Number | `yob-quotation-tracking-q-quote` | all-date current or history
Valid pending plus expired unresolved; excludes partial orders.
Chart filters: `is_unresolved` = 1.
- **Unresolved Quotations:** `coalesce(sum(is_unresolved), 0)`. Valid pending plus expired unresolved; excludes partial orders.
- **Unresolved Value:** `if_else(coalesce(sum(is_unresolved), 0) == 0, 0, sum(unresolved_value))`. Gross offered value only; not deal pipeline or remaining order balance.
- **Unresolved Deals:** `count_distinct(unresolved_deal_id)`. Distinct linked deals with unresolved offers.
Sort: None; display limit 100.

### Unresolved Quotation Ageing
`yob-quotation-tracking-ageing` | Bar | `yob-quotation-tracking-q-quote` | all-date current or history
Calendar-day age from transaction_date; unknown dates separate. Never actual send age.
Chart filters: `is_unresolved` = 1.
Dimension: Document Age (days) (`age_bucket`).
- **Valid Pending:** `coalesce(sum(is_pending), 0)`; series `#2563EB`.
- **Expired Unresolved:** `coalesce(sum(is_expired), 0)`; series `#D97706`.
Sort: Document Age (days) asc; display limit 100.

### Unresolved Quotations by Pending Reason
`yob-quotation-tracking-pending-reasons` | Row | `yob-quotation-tracking-q-quote` | all-date current or history
Recorded optional reason; blank is Not recorded. Counts exclude partial orders.
Chart filters: `is_unresolved` = 1.
Dimension: Pending Reason (`pending_reason`).
- **Valid Pending:** `coalesce(sum(is_pending), 0)`; series `#2563EB`.
- **Expired Unresolved:** `coalesce(sum(is_expired), 0)`; series `#D97706`.
- Tooltip **Unresolved Value:** `if_else(coalesce(sum(is_unresolved), 0) == 0, 0, sum(unresolved_value))`.
Sort: Valid Pending desc; display limit 100.

### Unresolved Exposure by Salesperson
`yob-quotation-tracking-unresolved-owner-summary` | Table | `yob-quotation-tracking-q-quote` | all-date current or history
Current all-date unresolved offered amounts, separated by validity; not remaining order balance.
Chart filters: `is_unresolved` = 1.
Rows: Salesperson (`person_display_label`).
- **Pending:** `coalesce(sum(is_pending), 0)`.
- **Pending Value:** `if_else(coalesce(sum(is_pending), 0) == 0, 0, sum(pending_value))`.
- **Expired:** `coalesce(sum(is_expired), 0)`.
- **Expired Value:** `if_else(coalesce(sum(is_expired), 0) == 0, 0, sum(expired_value))`.
- **Distinct Deals:** `count_distinct(unresolved_deal_id)`.
- **Unresolved Value:** `if_else(coalesce(sum(is_unresolved), 0) == 0, 0, sum(unresolved_value))`.
Sort: Unresolved Value desc, Salesperson asc; display limit 100.
No row/column totals. Numeric detail values are full precision display (INR rounded to whole rupees); native table rendering may display null amount/age as zero. The exception table is authoritative for invalid inputs. A display limit is not a total record count.

### Pending & Expired Quotation Action Queue
`yob-quotation-tracking-action-queue` | Table | `yob-quotation-tracking-q-action` | all-date current or history
One quote per row. Next open dated task by due datetime then numeric task ID; no task = Not recorded.
Chart filters: `is_unresolved` = 1.
Rows: Quotation (`quotation_id`), Deal (`deal_id`), Organization (`organization`), Company (`quote_company`), Salesperson (`person_display_label`), Document Date (`transaction_date`), Valid Till (`valid_till`), Outcome (`effective_status`), Native Status (`native_status`), Pending Reason (`pending_reason`), Currency (`quote_currency`), Next Task (`next_task_label`), Next Due (`next_due_label`), Due Type (`next_task_kind`).
- **Offered Value:** `max(quote_value)`.
- **Age Days:** `max(age_days)`.
Sort: Outcome asc, Age Days desc, Quotation asc; display limit 200.
No row/column totals. Numeric detail values are full precision display (INR rounded to whole rupees); native table rendering may display null amount/age as zero. The exception table is authoritative for invalid inputs. A display limit is not a total record count.

### Current Quote Data Quality
`yob-quotation-tracking-exception-count` | Number | `yob-quotation-tracking-q-quote` | all-date current or history
Current submitted/draft quotes with one or more input, lifecycle or order-link exceptions.
Chart filters: `has_exception` = 1.
- **Quotation Exceptions:** `coalesce(sum(has_exception), 0)`. Current submitted/draft quotes with one or more input, lifecycle or order-link exceptions.
Sort: None; display limit 100.

### Quotation Input & Lifecycle Exceptions
`yob-quotation-tracking-exceptions` | Table | `yob-quotation-tracking-q-quote` | all-date current or history
Includes unresolved quotes on Won/Lost deals, missing dates/amounts/owners, and order status/link mismatch.
Chart filters: `has_exception` = 1.
Rows: Quotation (`quotation_id`), Deal (`deal_id`), Salesperson (`person_display_label`), Native Status (`native_status`), Deal Status Type (`status_type`), Currency (`quote_currency`), Document Date (`transaction_date`), Valid Till (`valid_till`), Exception Details (`exception_details`).
- **Submitted Orders:** `max(submitted_order_count)`.
Sort: Quotation asc; display limit 200.
No row/column totals. Numeric detail values are full precision display (INR rounded to whole rupees); native table rendering may display null amount/age as zero. The exception table is authoritative for invalid inputs. A display limit is not a total record count.

### Quotation Revision & Cancellation History
`yob-quotation-tracking-revision-history` | Table | `yob-quotation-tracking-q-quote` | all-date current or history
Cancelled originals and amended successors, including unrelated cancelled offers; never add these rows to current metrics.
Chart filters: `(is_cancelled == 1) | (is_amended == 1) | (is_superseded == 1)`.
Rows: Quotation (`quotation_id`), Amended From (`amendment_parent`), Version State (`version_state`), Native Status (`native_status`), Deal (`deal_id`), Salesperson (`person_display_label`), Document Date (`transaction_date`), Currency (`quote_currency`).
- **Offered Value:** `max(quote_value)`.
- **Submitted Orders:** `max(submitted_order_count)`.
Sort: Document Date desc, Quotation asc; display limit 200.
No row/column totals. Numeric detail values are full precision display (INR rounded to whole rupees); native table rendering may display null amount/age as zero. The exception table is authoritative for invalid inputs. A display limit is not a total record count.

## 6. Layout and design rules

20-column grid, native compact Number cards (height 4, 4 across selected period / 3 across snapshot; two per small-screen row). No arbitrary red/green KPI thresholds. Native neutral value styling and default progress color; conversion card progress only, no target. Blue identifies submitted/pending, teal identifies converted, amber identifies expired; no performance assertion. Quote table expiry uses an amber status cell only. Tables full-width; height 18-24, horizontal scroll and wrapped long labels, sticky first key. Compact visual charts height 15. Both desktop and `sm` layout have no static rectangle overlaps. Browser renderer and horizontal scroll must still be checked.

## 7. Install and verify (owner / Codex handoff)
App root `/home/frappe/frappe-bench/apps/yob_crm_dashboard`. Confirm current branch and that target is the authorized `crm-demo.localhost` demo. Place only these two deliverables at:

- `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_quotation_tracking/yob_quotation_tracking.json`
- `docs/dashboards/06-quotation-tracking-dashboard-reference.md`

Check existing D01-D05 paths and standard workbook loader convention locally. Do not overwrite unrelated files or an existing customized D06 without review. Owner runs normal backup as appropriate and manually executes `bench --site crm-demo.localhost migrate` from the bench root. Inspect manager settings before migrating: DM01, if installed and enabled, can run pending demo seed steps on migration; owner must review its actual configuration and decide whether automation should be disabled for this workbook-only import. Do not change flags or run importers implicitly. Never run migration against production. No builds or role changes are required by this artifact.

Open Insights workbook Quotation Tracking. Refresh the live queries/charts. If the standard export is not restored, check installed Insights `standard.py`/workbook restore behavior and modified timestamps first; do not bypass loader or edit core. Refresh registered column metadata via supported Insights behavior only if a real missing-column problem appears; do not change roles or enable unrestricted queries.

### Required live checks

1. Confirm pending reason in fresh metadata and physical table. Validate every query in dependency order, especially Q_ORDER_LINK and next-task helper. Verify one row per quote in Q_QUOTE and Q_ACTION with no fanout; use native read-only counts and reconcile independently.
2. Reconcile site totals with actual post-D06-S03 demo records. Historical 11 Dec audit: 30 quotes, 24 current submitted, 18 valid pending (INR 42,169,750), 6 expired unresolved (INR 16,709,500), 3 drafts, 3 cancelled, zero SOs. These are historical, date-sensitive observations. Proposed additional fixture: 9 documents (8 current submitted + 1 cancelled ancestor), 2 submitted orders, 1 Lost, 4 valid pending including amended successor, 1 expired unresolved. If all proposed cases actually applied and original baseline is unchanged, total 39 documents, 32 current submitted, 2 converted = 6.25% overall (provided all in the chosen period). Proposed additive cohort alone 2/8 = 25%. These are conditional expected results, not live measurements. Report actual dates/counts/amounts; do not fabricate or modify data to fit expectations.
3. Controlled SOP fixture: Q1 expired INR 200,000, Q2 valid Open INR 300,000, Q4 draft, Q6 Ordered with submitted SO, Q7 Lost. Current submitted 4, converted 1 (25%), pending 1 / INR 300,000, expired 1 / INR 200,000, unresolved 2 / INR 500,000. Cancelled ancestor excluded. Verify two SO lines for Q6 still count one converted quotation/order, draft/cancelled-only SO links do not convert Q1/Q2; independent multiple quotes on D2 count as multiple offers and one distinct deal. Do not seed these synthetic cases into the real demo just for tests; use a controlled/isolated test or reconcile equivalent existing fixtures.
4. Compare full/partial order statuses with actual submitted parent IDs and line links, confirm current amended successor is included once and cancelled ancestor in history only. Confirm native Expired and effective expired Open cases, missing validity handling, blank reason, ageing boundaries, invalid INR values, and unresolved quotes on closed deals. Confirm next task on an all-day and a timed task, no task, tie-break by ID, and read access. No status or data writes during review.
5. Change period; all-date snapshot counts and action queue stay unchanged. Try owner/company/native-status/reason/currency/age filters and reset. Verify chart filters match displayed labels and counts. Test zero-submitted cohort and null/all-invalid amount behavior; correct misleading UI rendering if needed within scope, report actual behavior. Check empty exception/history states.
6. Administrator/manager vs representative Sales Users: verify permitted linked-deal restriction, quote rows, parent SO permissions, task read access and aggregate correctness. D06-S01 sampled readers could read physical columns, but new order data and workbook execution have not been verified; check no data from inaccessible deals/order parents/tasks leaks via chart rows/export. If roles hide a submitted parent, conversion is permission-scoped and may differ from Admin; do not bypass to force agreement. Report restrictions and stop on security regression.
7. Open full dashboard desktop and small screen, check KPI sizes, table height and scroll, long labels, units, color rules, every chart load, filters, no overlaps, and D01-D05 unchanged. Record query errors and real timings, screenshots or evidence. Do not optimize unrelated workbooks.
8. Verify scoped Git diff, no unexpected files, and owner Git policy before staging. Do not push. If authorized and accepted, commit only task-owned D06 JSON/reference MD with `feat: add quotation tracking dashboard`. Existing untracked/staged dashboards or owner changes must remain untouched. Report actual migration and validation results (not simulated), unresolved blockers, any remaining session-owned processes and current state. Return report before starting D07.

## 8. Verification performed for this artifact

- JSON parsed successfully. Query dependency order, all projected source/selected/join/grouped column names, expression syntax and identifier references, chart dimensions/measures/order/format aliases, dashboard filter links, reading references, stable IDs, desktop and small-screen layout bounds and overlaps checked with offline Python validation against supplied schema. All passed.
- Independent synthetic Python model of the SOP fixture passed 4 submitted, 1 converted (25%), 1 pending INR 300,000, 1 expired INR 200,000, INR 500,000 unresolved; duplicate order lines, non-submitted parents, cancelled amendment ancestor and distinct deal count checked. This is a model of the intended business contract, not actual Insights/Ibis SQL execution or live test.
- Current ChatGPT container has no Frappe/Insights site, Ibis or MariaDB connection. Workbook generated from previously accepted native builder exports and official source definitions; no live import, database operation, browser visual test, permission test, DM01 verification or Git commit performed. Native runtime validation remains required.

## 9. Source references

- User-provided SOP, D06-S01 audit, D06-S02 revised decision, D06-S03 task and preflight, D01 Business Owner / D03 Follow-up / D04 Sales Performance / D05 Sales Forecast exports and reference files.
- ERPNext installed-version quotation controller and metadata: https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/selling/doctype/quotation/quotation.py ; https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/selling/doctype/quotation/quotation.json
- CRM same-site integration: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/erpnext_crm_settings/erpnext_crm_settings.py
- Insights 3.51.2 pinned expression implementation (case, date_diff, first-row, null semantics): https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis/functions.py
- Builder joins, selection, aggregation and filter implementation: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py
- Date span parser: https://github.com/frappe/insights/blob/5e46a016/insights/insights/query_builders/sql_functions.py ; workbook filter shape: https://github.com/frappe/insights/blob/5e46a016/frontend/src2/types/workbook.types.ts
