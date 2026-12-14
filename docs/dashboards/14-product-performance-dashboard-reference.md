# 14 — Product Performance Dashboard

## Delivery and scope

- Workbook: `yob-product-performance`, dashboard `yob-product-performance-product-performance`, title Product Performance.
- App/module: `yob_crm_dashboard` / `YOB CRM Dashboard`. Authorized destination: `crm-demo.localhost` only.
- Independent standard Insights workbook; 17 native visual Builder queries, 23 chart definitions (6 Number, 7 visual charts, 10 tables), 19 individual KPI readings, 50 dashboard items. Uses same-site Site DB with live connection. No SQL/script queries, new custom fields, new DocTypes, demo data mutations, upstream changes, settings/permission changes, or consolidation of D01–D13/pilot.
- Existing sources: D13 owner-label, status and closure query patterns; D06 submitted amendment and pending offer rules; D14/Foundation in `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`; supplied manufacturing catalogue/deals/quotations JSON and importers `deals.py`, `quotations.py`.
- Reference source revisions: CRM `b625726a5`, ERPNext `316a03a7b6`, Insights `5e46a016` (previous dashboard baselines). Exact installed source and actual current live metadata remain authoritative. The original demo seed was inspected, not the updated database. Owner confirmed D13 complete.

## Install and verify

From the app Git root, put the workbook file at:

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_product_performance/yob_product_performance.json
```

```bash
mkdir -p yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_product_performance
# Copy the delivered JSON into this folder before migrating.
bench --site crm-demo.localhost migrate
```

Preserve the other 13 workbooks and pilot. Do not build assets or restart services for this workbook-only delivery. Check existing demo-manager migration behavior before migrating; no reset or reseed is authorized. Insights imports standard workbooks through its own after-migrate hook; no additional `importable_doctypes` hook is required. On reimport, use a newer root `modified` timestamp than the stored workbook when required by the installed importer. If the workbook is absent, check Error Log for `Insights` import failures (D11 exposed a silent import failure), rather than changing hooks. Verify nonempty JSON and exact target path. All chart descriptions and the other inspected Data/Link/Select metadata values fit 140 characters; max chart description is 89 characters.

## Data contract and grain

| Table | Required fields |
| --- | --- |
| CRM Deal | name, lead, organization, creation, status, deal_owner, source, industry, currency, closed_date, expected_deal_value, deal_value |
| CRM Deal Status | name, type |
| CRM Status Change Log | name, parent, parenttype, parentfield, idx, from, from_type, from_date, to, to_type, to_date |
| User | name, full_name |
| CRM Products | name, parent, parenttype, parentfield, product_code, qty, net_amount |
| CRM Product | name, product_name, erpnext_item_code |
| Item | name, item_name, item_group, stock_uom |
| Quotation | name, crm_deal, company, currency, status, docstatus, transaction_date, valid_till, amended_from |
| Quotation Item | name, parent, parenttype, parentfield, item_code, qty, uom, net_amount, is_alternative |

The existing official CRM/ERPNext integration creates `CRM Product.erpnext_item_code` and `Quotation.crm_deal`; do not add custom duplicates. `CRM Products.product_code` links to CRM Product **name** (not its separate business code). Item lookup uses `Item.name`, not matching descriptions. CRM child rows require `parenttype=CRM Deal`, `parentfield=products`; quotation child rows require `parenttype=Quotation`, `parentfield=items`. Both domains join only readable parent CRM Deals. A nonblank but unresolved product remains a CRM-specific identity, or an unresolved quotation item remains an Item-code identity, with an explicit data-quality flag; a blank product/item code is excluded from product metrics but remains in the appropriate QA/detail view. No inner join to Item that silently drops unmapped products.

Canonical mapped identity is `Item: <Item.name>`; the visible label contains the current Item name and code. Unmapped CRM identities are namespaced `CRM: <CRM Product link>`; not merged by a similar display name. Aliases that genuinely map to the same Item collapse to the same product pair. The user filter labels include User IDs where full names collide. No joins by customer names or product descriptions. Item Group is current master classification; no historic category snapshot is claimed.

### Amount and quantity rules

- CRM product monetary value = native line `net_amount` after discount, not whole deal amount, rate times quantity recomputed, weighted expected value, quote value or invoice revenue. Sum the line once. Eligible INR nonnegative line amounts included; null/negative/non-INR line amounts excluded from sums and flagged; a zero line may be a valid free item. Parent status eligibility and counts are independent of whether monetary amount is valid.
- A = current Deal Status master type Open or Ongoing. On Hold, Won, Lost and unknown status excluded from active demand. Current snapshot has no creation/closure filter.
- For valid current Won use native closed_date (within creation/current-date bounds). For current Lost use the latest native reliable open Lost status interval, matching current stage, with no recorded exit and a valid from_date. D13 closure contract reused. Reopened deals not counted as historical closures; invalid/missing current closure date flagged. No use of modified for Lost dates.
- Group CRM lines to **one deal + canonical product** before chart aggregation. Per product active deals and won deals use distinct deal IDs. Overall product-pair rate = sum of valid Won pair flags / (sum of valid Won + valid Lost pair flags). A deal with two products contributes two pairs, not two unique deals. Per-product rate is the fraction of distinct closed deal-product pairs won; rate is N/A without a denominator, not 0%. No summed per-product distinct counts presented as distinct team deals.
- CRM Products has no native UOM field at this baseline. The supplied demo catalogue has UOM, and the prior quotation importer explicitly uses mapped Item.stock_uom with conversion_factor=1 for CRM-prefilled quantities. Show CRM quantity by canonical product and **mapped current stock unit assumption**, not a verified historic UOM. Unknown units remain `Not recorded`, quantities excluded from aggregated CRM quantity; detail preserves recorded raw qty. No total quantity KPI across product groups. Qty must be positive to enter quantity aggregation.
- Quotation quantity uses the actual line UOM. Aggregate only per item + UOM; different units displayed separately. No inferred conversion or raw sum across different UOMs. All-date count of distinct nonblank UOM per eligible quotation item identifies mixed-unit items (not inherently invalid). Quote values may sum across UOM because they are INR amounts, not quantities.
- Quotation line value = native INR nonnegative `net_amount` pre-tax. Do not use grand_total, repeat quote header net_total for every line, or add quoted value to CRM planned/won value. Counts remain eligible independently of currency/quantity amount issues.

### Quotation cohort and version eligibility

`Quotation.crm_deal` joins the permitted CRM Deal. Current submitted = docstatus 1, with no submitted successor whose `amended_from` points to it. The helper aggregates to one row per predecessor. Cancelled and draft headers excluded from submitted metrics; independent offers on the same deal remain separate. Eligible lines additionally require transaction date not missing/future, `is_alternative=0` and nonblank item_code. Alternative lines not included in core metric even if header is submitted. Cancelled, superseded and alternative rows are available in all-date history/QA. Nonblank unresolved Item retained with a separate warning, not reclassified as mapped. Quote totals in D14 can differ from D06 header totals because the grain and alternative/missing-item/invalid-value exclusions differ.

- Submitted section: current eligible submitted quote lines in selected Quotation Period (includes Lost, Ordered, Expired where eligible). Count distinct quote IDs and deal IDs; multiple offers to the same deal do not multiply distinct deal count. Count distinct Item codes, not child rows. No header-level pending reason dependency.
- Current valid pending section: all dates, current submitted Open/Replied, valid_till today or later, valid transaction date, eligible line. Expired, unknown validity, Ordered/Partially Ordered, Lost, drafts, cancelled and superseded excluded. Independent of quotation period. Follows D06 pending rules without adding an order-status inference.
- Item-level quotation-to-order and ordered value are optional SOP extensions and **omitted**: current SO Item.quotation_item linkage is not independently verified. Do not use parent-level SO conversion or Won status as product order evidence.
- Whole-deal reconciliation: aggregate all native deal product rows once by Deal before left-joining Deal. All-date check includes deals with no product lines. Compare total known INR line amount vs active expected_value or current Won confirmed_value only when comparable; tolerance INR 0.01. Invalid line/currency or absent comparison value flagged not comparable; missing lines, unmapped lines, missing closure and amount mismatches shown separately. A difference can be a real business adjustment (not automatically a corrupt deal). Product and Item Group filters intentionally do not apply to whole-deal reconciliation, since filtering lines would manufacture mismatches. No data writeback.

## Query inventory

IDs below are suffixes of `yob-product-performance-`.

| Suffix | Grain / function |
| --- | --- |
| name-counts | one User display-name group, distinct IDs |
| user-labels | one User ID with unambiguous label |
| deal-context | one Deal, current status type, owner label |
| q-stage | native Deal history, correct parent and child field |
| current-lost-interval | latest reliable current Lost history per Deal |
| q-deals | one Deal; current closure flags/dates, active and INR E/B |
| item-map | one Item, display name, group, current stock unit |
| product-map | one CRM Product, optional Item mapping |
| crm-lines | one native CRM child row, parent and mapping context, amounts and QA |
| deal-product | one Deal/canonical product pair, aggregate lines and closure flags |
| deal-line-totals | one Deal total of native CRM lines before join |
| deal-reconciliation | one Deal including no-line records and comparison flags |
| submitted-amendments | one superseded quotation ID with submitted-successor count |
| quote-context | one linked quotation header, eligibility and current pending |
| quote-lines | one quotation item row, actual UOM, eligibility and QA |
| quote-uom-count | one Item code, distinct nonblank units across all eligible quote lines |
| quote-view | one quotation item row with mixed-unit and alternative flags |

## Dashboard chart inventory

Every chart is a native Number, Row, Bar or Table definition. The dashboard references Number readings individually, as in D11–D13. Count and value series use the relevant grain; grouped table totals are disabled to avoid adding overlapping counts/ratios or quantities of unlike UOMs. Product/Item labels include code. Top charts limit to 15 ranked products/groups; summary/detail tables limited to 500 rows per result, use filters for larger data. Full export/pagination depends on installed Insights behavior; no full-history guarantee from displayed tables.

| Section | Chart suffix / definition | Main readings or grouping |
| --- | --- | --- |
| Active demand | active-kpis | Active Deals with Products; Demanded Products; Planned CRM Line Value |
| | active-top | distinct active deals by product |
| | active-group | planned CRM line value by item group |
| | active-summary | product, group, mapped stock unit; active deals, quantity, line value |
| Won / closure | closure-kpis | Won Deals with Products; Won Deal-Product Pairs; Lost Deal-Product Pairs; Product Pair Win Rate; Won CRM Line Value |
| | won-top | top products by won CRM line value |
| | won-group | won line value by Item Group |
| | won-monthly | won line value by closure month; Product filter selects product mix |
| | closure-summary | per-product Won/Lost pair counts, win rate, mapped-unit won quantity, won amount |
| Submitted quotations | quote-kpis | Submitted Quotes with Items; Quoted Deals; Quoted Items; Quoted Net Value |
| | quote-top | top quoted items by eligible line net amount |
| | quote-group | quoted net amount by Item Group |
| | quote-summary | product, group, actual UOM, distinct quote/deal counts, quantity and amount |
| Current pending | pending-kpis | Pending Quotes with Items; Pending Items; Pending Net Value |
| | pending-summary | product, group, actual UOM, distinct quotes, quantity and amount |
| Record details | active-detail | active CRM child lines |
| | closed-detail | valid current Won/Lost CRM child lines; Lost values not won |
| | quote-detail | current eligible submitted quotation child lines |
| Data quality | reconcile-kpis | Deals Without Lines; Deal Value Mismatches |
| | quote-qa-kpis | Alternative Quote Lines; Items with Mixed UOM |
| | reconcile-details | one Deal, whole-deal comparison, no-line and invalid/mapping flags |
| | crm-line-qa | native CRM rows with mapping/unit/value/closure exceptions |
| | quote-qa | quote line history, alternatives, missing item, invalid dates/values, mixed UOM |

## Filter contract

| Filter | Scope / default |
| --- | --- |
| Closure Period | Valid current Won/Lost CRM section + closed detail only. Last 3 months including current. |
| Quotation Period | Submitted quotation section + submitted detail only. Last 3 months including current. |
| Product / Item | All CRM/quotation product/line widgets; uses common mapped labels. Excludes whole-deal reconciliation. |
| Item Group | All product/line widgets; excludes whole-deal reconciliation. |
| Deal Owner | Current deal owner, all sections. |
| Deal Stage | Current CRM Deal stage, including linked quotation context, all sections. |
| Currency | Parent Deal currency for CRM; Quotation currency for quote. Monetary readings only INR even with another currency selected. |
| Quotation Company | Quotation sections only; no Company field assumed on CRM Deal. |

Current active, current pending and all-date QA are not period filtered. Filter combinations may intentionally yield no rows (e.g. select Won stage in active snapshot). Product-specific filters select matching mapped/unmapped labels without combining distinct identity namespaces. Native standard dashboard visibility matches the prior workbook pattern (`Desk User` role); this is not proof of reader-level data permission behavior. No additional roles, public links or permissions were set. Verify existing intended user access.

## Verification and live acceptance

`D14-verification.md` records actual offline results: 170 query operations executed in a local SQLite translation of the native Builder operations, 23 chart aggregation definitions exercised, 32 synthetic fixture assertions, 76 expression references statically resolved; metadata lengths, references and both desktop/mobile rectangle layouts validated. This is not native Ibis execution or live site testing. Original seed evidence: 20 products, 120 deals, 298 deal product lines, 30 original quote specs, no unmatched catalogue codes or expected line-sum mismatches. Source fixture does not prove current quotation items, mapped stock units, or post-D06 seed changes.

1. Migrate on `crm-demo.localhost`; confirm the Product Performance workbook and its dashboard appear and no import error is logged. Open every query/chart and check native execution, not just dashboard presence.
2. Sample one multi-product deal and a repeated product (if present). Confirm the total of product lines matches native net_amount exactly, not duplicated whole-deal expected/confirmed amount. Check current status exclusions, current owner and date handling against D04/D13. Verify product-specific win rate and null denominator. If testing synthetic edge cases, use a separate controlled fixture; do not alter existing records to force metrics.
3. Verify actual CRM Product integration mapping and Item group/unit; reconcile with current native Item and quote rows. Check unknown/mixed UOM behavior. Confirm quote value from child rows, exclude alternatives and cancelled/superseded headers; submitted and pending remain separate. Compare sampled quotes to D06 on same conditions, allowing documented grain/eligibility differences.
4. Change Closure Period and Quotation Period independently. Active demand, pending and QA must remain unaffected by date filters. Select a product and verify whole-deal reconciliation remains whole-deal. Test Owner/Stage/Currency and quotation-only Company filters. Inspect no-data rendering, chart readability and table scrolling on laptop/mobile.
5. If a query fails, return its exact ID and traceback. If metadata differs from supplied sources, reconcile using installed source/actual metadata. No raw SQL workarounds or unrelated code/data changes.

Limitations: this delivered workbook targets the integrated same-site CRM + ERPNext demo. It references ERPNext Item and Quotation tables; do not ship it unchanged to a pure-CRM site without those tables or integration fields. A CRM-only variant would need a separate native product-only mapping/query configuration (no simulated ERPNext fields). This is not a requested deliverable here. Optional order-line metrics omitted. Live data and native execution remain pending owner verification. Existing D01–D13 and pilot are not modified. After owner acceptance, all 14 independent dashboards are delivered; consolidation is a separate deferred decision.

## Official source references

- CRM product and child definitions: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_product/crm_product.json ; https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/crm_products/crm_products.json
- Integration-created mapping/link fields: https://github.com/frappe/crm/blob/b625726a5/crm/fcrm/doctype/erpnext_crm_settings/erpnext_crm_settings.py
- Item and quote child definitions: https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/stock/doctype/item/item.json ; https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/selling/doctype/quotation_item/quotation_item.json
- Builder operation semantics: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_data_source_v3/ibis_utils.py
- Chart title/description field types: https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_chart_v3/insights_chart_v3.json
