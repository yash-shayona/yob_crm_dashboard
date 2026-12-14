# 13 - Lead Source Dashboard

## Delivery and installation

- App: `yob_crm_dashboard`; module `YOB CRM Dashboard`; site `crm-demo.localhost`.
- Independent standard workbook `yob-lead-source`, dashboard `yob-lead-source-lead-source`. No dependency on the first twelve workbooks or the pilot.
- Native visual Query Builder with live Site DB; no SQL/script queries, custom fields, new DocTypes, data imports, public sharing, core changes or role changes. Existing dashboard visibility convention (`Desk User`) retained; verify reader access under the site's actual permissions.
- D12 is owner-confirmed complete. This delivery reuses the supplied D09 export (library version 2) for lead/closure logic and D12 export for compact, disambiguated user labels. Prior references record CRM 16.8.0 / Insights 3.51.2 source commits; the exact current site's versions are not independently available here. Official source schema checks used CRM `b625726a5` and Insights `5e46a016`.
- Original manufacturing deal seed inspected: 120 distinct lead-email references across 120 deals (36 Won, 24 Lost, 60 other statuses); the supplied `deals.py` links native `CRM Lead` and validates native conversion. D09 reference records 240 distinct fixture lead emails, 120 distinct converted references. These are original fixture observations, not current site counts. Current lead source distribution, direct deals, mismatch examples and live query permissions are not independently verified. No extra seed needed on the available evidence. A legitimate empty direct-deal section is not a defect; do not invent records to fill charts.

Place `yob_lead_source.json` at this app-relative path:

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lead_source/yob_lead_source.json
```

From the bench directory (or the app root if bench works there):

```bash
mkdir -p apps/yob_crm_dashboard/yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lead_source
# Copy the JSON into the directory above, preserving the exact filename.
bench --site crm-demo.localhost migrate
```

The mkdir command above is relative to the **bench root** (`~/frappe-bench`). If running from the app Git root, instead use `mkdir -p yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lead_source`. Check Demo Data Manager configuration before migration; do not reset or replay unrelated data. No bench build is needed for workbook-only changes. For edited reimports use a root `modified` timestamp newer than the existing stored workbook timestamp. Never delete unrelated standard files. Insights' standard migration importer may log an error without failing the whole migration (observed during D11); explicitly confirm workbook and dashboard existence and check Error Log after migration.

## 1. Source schema and business definitions

| Table | Required columns |
| --- | --- |
| CRM Lead | `name`, `organization`, `creation`, `lead_owner`, `source`, `industry`, `converted` |
| CRM Deal | `name`, `lead`, `organization`, `creation`, `status`, `deal_owner`, `source`, `industry`, `currency`, `closed_date`, `expected_deal_value`, `deal_value` |
| CRM Deal Status | `name`, `type` |
| CRM Status Change Log | `name`, `parent`, `parenttype`, `parentfield`, `idx`, `from`, `from_type`, `from_date`, `to`, `to_type`, `to_date` |
| User | `name`, `full_name` |

Native source field is Link to CRM Lead Source. Use source record IDs/names already stored on Lead and Deal, not manually invented source categories, contact count, or organization count. No marketing costs are available, so no ROI/CAC/CPL. Native deal source is not overwritten by the dashboard. Current owner and current source are used; historical attribution snapshots are not implied.

**Lead creation cohort**: one lead row; `creation` must be present and not in the future. `source` null or empty => `Unknown`. Conversion is native `converted=1` OR at least one visible linked CRM Deal, as in D09. A lead producing multiple opportunities is still one converted lead. Aggregate distinct linked deal IDs by `CRM Deal.lead` before joining to leads. Linked opportunities belong to the lead's source and the selected lead creation period, regardless of deal creation/closure period; direct deals do not contribute. Flag-only and link-only differences are reconciliation signals, not data corrections. Lead Owner filter uses current `lead_owner`.

**Closure cohort**: one deal row. Current `CRM Deal Status.type` determines Won/Lost, not label strings. Current Won uses valid `closed_date` on/after creation date and on/before today. Current Lost uses the latest history row for the deal, ordered by descending `idx`, `from_date`, `history_id`; correct `parenttype` and `parentfield`; current Lost stage and `from_type=Lost`; open interval (no to_date or target status), from_date between deal creation and now. Unknown outcome dates are excluded from dated totals and shown separately. Reopened/current non-Won/non-Lost deals are excluded. Deal Owner uses current `deal_owner`, not the status log actor. Dates use site calendar/timezone (Asia/Kolkata for this demo).

**Source precedence** for the closure cohort and all-date deal views:

1. Nonempty source of the matched visible linked lead.
2. Nonempty native deal source.
3. `Unknown`.

Both raw values remain visible in details. If both are nonempty and unequal, flag source mismatch without changing either record. Blank lead reference means direct deal; nonblank but unmatched/permission-hidden lead is an unverified link, not direct. Missing linked-lead source falls back to deal source, even if lead cohort groups that lead as Unknown; this is intentional per SOP. Source strings are compared as stored, without whitespace trimming or alias normalization. Literal `Unknown` is included in the Unknown lead bucket; on the deal attribution side a literal nonblank `Unknown` counts as a recorded source. The lead quality label `Source not recorded` also covers the explicit Unknown bucket. Source mismatch can be legitimate. Unverified link can result from data visibility. No writeback.

**Amounts**: Won confirmed business is positive INR `deal_value` (pre-tax CRM confirmed business, not an invoice or receipt); non-INR, nonpositive and missing values excluded from amount sums only, never from eligible Won deal counts. Empty monetary aggregate may be null/blank depending on native renderer. Lost dates and counts follow D09. No attempt to convert FX. All rates stored as fractions and displayed as percentages; `null_if` protects denominator zero (N/A, not a manufactured 0%).

## 2. Query inventory

All IDs begin with `yob-lead-source-`. No cross-workbook references. Each query uses native operation arrays and live connection.

| Suffix | Grain / role |
| --- | --- |
| `name-counts` | User full-name group, distinct user IDs |
| `user-labels` | One user; readable full name, append ID only for duplicate full names, ID fallback |
| `deal-context` | One deal, native status type and owner; preserves raw source |
| `lead-links` | One linked lead ID; distinct deal count and earliest visible deal creation |
| `q-leads` | One lead; conversion flags, linked count, creation validity, owner label and lead-quality label |
| `q-stage` | Correct native CRM Deal history rows joined to deal context |
| `current-lost-interval` | At most one current reliable Lost interval per deal |
| `q-deals` | One deal; validated closure date/outcome IDs and amounts |
| `lead-source-map` | One native lead ID with raw source |
| `attributed-deals` | One deal; source precedence, origin, direct/exception IDs and data-quality flags |

`q-leads` and `attributed-deals` are the only dashboard chart source queries. User labels use native IDs when names are absent, and Unassigned for empty owner. Namesakes are distinct. Lead map joins one native lead by ID, not a many-to-many relation. No joins to contact, product, task or quotation child tables.

## 3. Dashboard components and formulas

### Lead creation period (default last 3 months including current)

| KPI | Native measure |
| --- | --- |
| Total Leads | `count_distinct(lead_id)` where valid creation |
| Converted Leads | distinct `converted_id` |
| Unconverted Leads | distinct `unconverted_id` |
| Conversion Rate | `count(converted_id) / null_if(count(lead_id), 0)` |
| Lead-Sourced Opportunities | `sum(linked_deals)` after preaggregation |

Lead charts: Leads and Converted by Source, Lead-Sourced Opportunities, Lead Source Conversion Summary (by source), Lead Source Detail. Bar groups are nonstacked where converted is a subset of total leads, avoiding an inflated stacked total.

### Closure period (default current month)

| KPI | Native measure |
| --- | --- |
| Closed Deals | distinct `closed_id` |
| Won Deals | distinct `won_id` |
| Lost Deals | distinct `lost_id` |
| Win Rate | `sum(valid_won) / null_if(sum(valid_won) + sum(valid_lost), 0)` |
| Confirmed Business | `sum(won_amount)` |
| Direct Closed Deals | distinct `direct_closed_id` |
| Direct Confirmed Business | `sum(direct_won_amount)` |

Closure charts: Confirmed Business by Attributed Source, Won and Lost by Attributed Source, Source-wise Closed Outcomes and Value (also direct closed count and direct confirmed value), Attributed Closed Deal Detail. Direct closure readings are subsets of overall closure metrics, not incremental totals. Counts use validated outcome dates; lead creation is independent. The two source summary tables intentionally replace the SOP's single cross-period summary table so each date filter operates natively and independently. No combined ratio across different cohorts. No third period filter.

### All-date attribution and quality

Five KPI readings: Direct Deals (All Dates), Unverified Lead Links, Source Mismatches, Unknown Closure Dates, Invalid Won Values. Data quality tables: Lead Source Data Quality - All Dates and Deal Attribution Exceptions - All Dates. Exception table flags may overlap; counts must not be added. Lead quality precedence: invalid creation, flag/link mismatch, unknown source. Deal quality includes missing or conflicting source, unverified link, invalid dates or amounts, unknown status. The all-date direct count includes all statuses, even if no valid outcome date. All-date views retain corresponding owner/source filters; neither period filter applies.

## 4. Filters

| Filter | Linked charts and columns |
| --- | --- |
| Lead Creation Period | Lead KPIs, lead bar charts, lead summary and lead detail only; `q-leads.lead_created_at` |
| Closure Period | Closure KPIs, closure bars, source summary, direct closure KPIs, closed detail only; `attributed-deals.outcome_date` |
| Source | All lead views: `q-leads.source`; all deal views: `attributed-deals.attributed_source` |
| Lead Owner | All lead views only (including lead quality): `q-leads.owner_label` |
| Deal Owner | All deal views only (including deal quality): `attributed-deals.owner_label` |

Separate owner filters make attribution explicit. No Industry or Territory filters by established project decision (though the source SOP lists them); no new restrictions or visibility expansion. Default date tokens copied from prior accepted workbook exports. Native filter dropdown behavior, especially a source present in only one cohort, needs actual runtime verification.

## 5. UI and verification

10 native queries; 14 chart definitions: 4 Number charts with 17 separate readings, 4 Row charts, 6 Tables. 37 dashboard items including filters and section text. Native 20-column desktop grid with small-screen layouts; tables have generous heights, label widths, wrap, sticky first column. Analysis before detail tables; no unconditional success/failure colors. Native chart/detail limits (100 source groups, 500 detail rows) are for presentation, not a claim of complete drilldown for arbitrary large production datasets. Runtime null rendering, number formatting and actual UI readability not independently tested.

See `D13-verification.md`: all 14 chart aggregations executed using an offline SQLite translation of the generated operations; 23 assertions passed. Static lineage, expression identifiers, reference links, metadata lengths (max 86 characters, all <=140), native flags, JSON and layout rectangle checks passed. This is a limited relational fixture test, not actual Frappe/Insights/Ibis/MariaDB execution. Exact native function behavior beyond existing D09/D12 conventions has not been reproduced in the live runtime. No demo-site writes performed.

Required live acceptance:

1. After migration, confirm `yob-lead-source` exists and has 10 queries, 14 charts, and 1 dashboard. Inspect latest Error Log if absent. Confirm no other workbook changed. Open all charts in Insights and check the server output for 417 or query errors. A successful migrate command alone is not proof of import.
2. Compare total and converted leads against native CRM Lead and visible linked deals for same lead period/source/owner as D09. A lead with two opportunities counts once for conversion; the opportunities sum counts both. Check blank source display, flag-only and link-only reconciliation.
3. Compare closure totals and positive INR Won business with D09/D04 for identical closure period and deal owner, with Source unset (D13 uses linked-source attribution rather than D09's deal-source filtering). Check Won/Lost date rules, closed source breakdown, older lead linked to current closure, direct deals and unmatched links. Confirm direct business is a subset, not a second total.
4. Change Lead Creation Period alone; closure and all-date readings must not change. Change Closure Period alone; lead and all-date readings must not change. Test Source including Unknown and values present only on one side, and each owner filter independently. Test empty selection/rates, name collisions, invalid currency/date and actual chart labels/scrolling. Do not modify existing records just to manufacture examples; use isolated fixtures if necessary.
5. Validate allowed reader visibility, no run-as-owner behavior, and desktop/narrow screen readability. If runtime issue occurs, supply chart/query ID, traceback, installed version. After D13 acceptance proceed to D14 (Product Performance), not workbook consolidation.

## 6. Sources

- User-provided `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Dashboard 13 and Foundation. User-provided `yob_sales_conversion.json` (library version 2), `09-sales-conversion-dashboard-reference.md`, `yob_sales_target.json`, original `manufacturing-deals.json`, `deals.py`.
- Official CRM pinned schemas inspected via GitHub: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_lead/crm_lead.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal/crm_deal.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_deal_status/crm_deal_status.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_status_change_log/crm_status_change_log.json .
- Official Insights pinned member schemas checked via GitHub: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_chart_v3/insights_chart_v3.json (description Data, info Small Text); analogous `insights_query_v3`, `insights_dashboard_v3`, `insights_workbook` JSON paths under the same doctype directory. Existing native operation definitions from prior exports are the compatibility baseline; installed source is final authority.
- Official native query builder and dashboard docs: https://docs.frappe.io/insights/querying/overview ; https://docs.frappe.io/insights/workbooks/dashboards ; https://docs.frappe.io/insights/workbooks/charts .
