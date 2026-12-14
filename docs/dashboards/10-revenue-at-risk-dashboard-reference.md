# 10 — Revenue at Risk Dashboard

## 1. Scope and installation

D01–D09 are owner-confirmed complete. This is a new standard native Insights Query Builder workbook, not a change to any existing dashboard or demo importer. Source: `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 10 and Foundation. Existing D01 risk contract and D08 reliable stage/interaction rules are reused.

- Workbook name `yob-revenue-at-risk`; module `YOB CRM Dashboard`; standard; Site DB live connection.
- 13 queries, 26 KPI readings across 6 Number chart definitions, 2 charts, 5 tables.
- Place JSON at `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_revenue_at_risk/yob_revenue_at_risk.json` relative to app Git root. Store reference as `docs/dashboards/10-revenue-at-risk-dashboard-reference.md`.
- Owner runs `bench --site crm-demo.localhost migrate` after review. Check Demo Data Manager automation flags first. No build, reseed, core code, permissions or custom field changes are needed. No live writes were performed.

## 2. Calculation contract

Current active means current native status master type Open or Ongoing. Native On Hold and unknown status are not scored; Won/Lost excluded. A future Hold Until on an otherwise active deal is a quality conflict, not evidence of approval: there is no configured approval policy, so preserve D01/D08 behavior. If approval is later configured, implement it consistently across D01/D08/D10. Future and due hold dates are shown separately.

| Rule | Points | Predicate on active deals |
|---|---:|---|
| R1 Overdue follow-up | 25 | `overdue_followups > 0` |
| R2 Inactive | 20 | `is_set(inactivity_days) & (inactivity_days > max_inactive_days)` |
| R3 Stalled stage | 25 | `is_set(stage_days) & (stage_days > max_stage_days)` |
| R4 Closure overdue | 20 | `(missing_closure_date == 0) & (invalid_closure_date == 0) & (expected_closure_date < now().cast('date'))` |
| R5 No dated follow-up | 10 | `dated_followups == 0` |

Risk score is the sum of the five rule weights (0–100). High ≥60; Medium 30–59; Low 1–29; None detected 0. Unknown input is not a true rule. Not a loss probability. Positive INR expected_deal_value only; weighted = E × valid probability / 100. Unique deal grain; only sum E once per flagged deal, never add rule amounts. Missing/invalid values do not remove deal counts; 0 in aggregate monetary cards means no known qualifying value, not proof of zero exposure. R4 requires non-missing date no earlier than deal creation (invalid dates flagged rather than scoring; D01 originally tests a past date without this validity guard). D08 strict current interval validation also may differ from D01 on malformed history. No changes to D01/D08 in this delivery.

Current stage: latest history row by idx, from_date, history_id, only exactly one open interval with matching stage/type, valid time and no exit values. No modified timestamp fallback. Contact: latest inbound, outbound or manual timestamp; calendar days since creation when none recorded, explicitly labelled. Invalid times produce unknown ages. Thresholds positive configured DS values or 14/7 days. All dates site timezone Asia/Kolkata.

Tasks: Backlog/Todo/In Progress, typed Follow-up/Call/Meeting/Demo/Email, dated; all-day overdue only before today, timed overdue before now. Done/Canceled excluded. R1 and R5 mutually exclusive: an overdue dated task is still a dated task. Quotation/Other are valid types but not qualifying follow-ups. Untyped/invalid and undated open tasks counted separately. Earliest Dated Follow-up displays stored due datetime, including overdue; midnight may represent all-day. Quotes: current submitted linked offers, exclude superseded originals, native Expired or Open/Replied past validity. Unknown validity flagged. Quote alerts add no score or value.

## 3. Filters and visibility

| Filter | Scope |
|---|---|
| Salesperson | All current charts; disambiguates duplicate display names by ID |
| Stage | All current charts |
| Severity | Active risk views only; no default |
| Risk Rule (contains R1–R5) | Active risk views only; enter R1, R2, R3, R4 or R5 with Contains. Other co-triggered rules on matched deals remain visible. |
| Expected Value | Active risk views only; native Number range in INR, no default. Invalid value rows excluded when amount range applied. |

No territory/industry filter (existing project decision). No date/closure cohort filter: current snapshot. Held and quality views ignore severity/rule/value filters so exclusions stay visible. Native Desk User dashboard visibility and reader permissions; no run-as-owner. Verify actual role access and data on the demo site.

## 4. Query inventory

| Query | Grain/purpose | Operations |
|---|---|---:|
| `yob-revenue-at-risk-deal-context` | Deal Context - Status, Owner, Risk Inputs | 24 |
| `yob-revenue-at-risk-owner-name-counts` | Owner Display Name Counts | 4 |
| `yob-revenue-at-risk-deal-view` | Deal Context - Interaction and Expected Value | 16 |
| `yob-revenue-at-risk-q-stage` | Q_STAGE - Deal Status History | 9 |
| `yob-revenue-at-risk-history-counts` | History and Open Interval Counts | 3 |
| `yob-revenue-at-risk-current-stage` | Latest Reliable Current Interval | 7 |
| `yob-revenue-at-risk-q-deals` | Q_DEALS - One Deal Risk Inputs | 18 |
| `yob-revenue-at-risk-q-tasks` | Q_TASKS - Deal Follow-up and Quality Flags | 14 |
| `yob-revenue-at-risk-task-summary` | Deal Follow-up Summary - One Deal | 3 |
| `yob-revenue-at-risk-submitted-amendments` | Submitted Amendment Parents | 6 |
| `yob-revenue-at-risk-q-quote` | Q_QUOTE - Current Quotation Alerts | 10 |
| `yob-revenue-at-risk-quote-summary` | Current Quotation Alerts - One Deal | 3 |
| `yob-revenue-at-risk-q-risk` | Q_RISK - Current Deal Rules and Exclusions | 40 |

The JSON is the exact executable definition. Dependencies remain inside this workbook; no dependency on another workbook’s query or permission. Task and quotation summaries are grouped before joining to Q_RISK.

## 5. Chart inventory and formulas

| Chart | Type | Key readings / measures |
|---|---|---|
| Current Revenue at Risk | Number | Active Deals; Deals at Risk; Revenue at Risk; Weighted At-risk Value |
| Risk Severity Counts | Number | High Risk; Medium Risk; Low Risk; No Detected Risk |
| Rule-wise Deal Counts | Number | Overdue follow-up Deals; Inactive Deals; Stalled stage Deals; Closure overdue Deals; No dated follow-up Deals |
| Rule-wise Opportunity Values | Number | Overdue follow-up Value; Inactive Value; Stalled stage Value; Closure overdue Value; No dated follow-up Value |
| Active Deal Alerts | Number | Deals with Expired Quotes; Unknown Stage Age; Unknown Interaction Age; No Recorded Interaction |
| Held and Data Quality | Number | On Hold Deals; Unknown Status Deals; Deals with Data Issues; Active with Future Hold Date |
| Risk Severity by Stage | Row | High; Medium; Low |
| At-risk Value by Salesperson | Row | At-risk Value |
| Salesperson Risk Summary | Table | Active Deals; At-risk Deals; At-risk Value; High; Medium; Low; None Detected; Expired Quote Alerts |
| Risk Rule Counts by Stage | Table | Active Deals; At-risk Deals; R1 Overdue follow-up; R2 Inactive; R3 Stalled stage; R4 Closure overdue; R5 No dated follow-up |
| Risk Action Queue | Table | Severity Order; Score; Expected Value; Weighted Value; Overdue Follow-ups; Dated Follow-ups; Expired Quotes |
| Held Opportunities - Review Queue | Table | Expected Value; Review Due Flag; Expired Quotes |
| Risk Input Quality and Exclusions | Table | Expected Value; Untyped Open Tasks; Undated Open Tasks; Unknown Quote Validity |

Risk reason KPI counts and amounts intentionally overlap. Severity stacked counts are exclusive. Tables show full INR amounts, charts/cards compact where appropriate; severity colors semantic, no arbitrary percentage target. Action queue sorted severity order descending, E descending, deal ID; held list review due first.

## 6. Static checks and controlled acceptance

- Source contracts inspected: original seed 120 deals including 54 active, 6 held; 240 deal-linked task specifications. This is historical seed coverage, not current live counts. Existing dataset sufficient to demonstrate risk; no seed changes.
- Passed JSON round trip, native operation graph, disjoint chart/query IDs (including the D09 collision class), reference/column/measure/filter mappings, reading IDs, chart configuration references, desktop and small grid bounds and rectangle overlap.
- Independent Python calculation model, not native Insights execution: D1 70 (overdue+inactive+stalled), D3 75 (inactive+stalled+closure overdue+no dated follow-up), D2/D4 0, D5 held excluded, total two flagged deals ₹300,000, summed rule exposures exceed deduplicated total. Equal thresholds do not trigger; unknown ages do not trigger; overdue dated task triggers only R1 among follow-up rules.
- Live Frappe/Insights/MariaDB execution, actual filter UI, rendering, role permissions and counts are **pending owner verification**. No access to local WSL site in this turn.

Owner verification: migrate, load every chart including all rule cards and tables; compare the current active eligible dataset against D01 and D08. Reconcile differences on invalid closure dates, ambiguous logs or hold-date conflicts using the documented rules; no forced match by changing data. Test severity and Contains R1 filter, numeric range, owner/stage filtering, and empty results. Confirm overdue timed/all-day and Done task behavior, expired quotation link and amendment exclusions, no doubled values from multiple tasks or quotes, score bands and separate held/unknown queues. Confirm no 417/circular query errors and test intended readers. Stop if any chart fails; report the exact chart/error rather than modifying native apps.

## 7. Official native references

- [CRM Deal metadata](https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.json) and [CRM status history](https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.py).
- [Insights builder and filters](https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py), [dashboard filter editor](https://github.com/frappe/insights/blob/5e46a016/frontend/src2/dashboard/DashboardFilterEditor.vue), [chart temporary-query identity](https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_chart_v3/insights_chart_v3.py#L528-L555).
- Prior accepted workbook JSONs and references for D01, D06, D08.

