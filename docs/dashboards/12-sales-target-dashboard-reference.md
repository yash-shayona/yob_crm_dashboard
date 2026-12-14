# 12 - Sales Target Dashboard

## 1. Delivery and installation

- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`; demo site: `crm-demo.localhost`.
- Standard workbook name: `yob-sales-target`; dashboard name: `yob-sales-target-sales-target`.
- One independent workbook, 11 visual Query Builder queries, 10 chart definitions, 23 dashboard items (11 KPI readings, 3 visual charts, 4 detail/summary tables, 2 filters and 3 section headings). Site DB, live queries. No native SQL/script queries, no upstream modifications, no new data writes, no new fields or changes to D01-D11/pilot. Optional forecast outlook omitted.
- D12-S01 target master and demo data preparation are owner-confirmed complete. The exact live schema, importer report, target data values and current installed versions were not independently retrieved. The expected master contract is taken from `D12-S01.md` and the SOP. The pinned Insights commit was not accessible via public source retrieval; use the current installed source as final authority. Existing D04 and corrected D11 standard-workbook JSONs are the format references. The official Insights query/operation/expression documentation supports the builder operations and expression functions used. Actual Insights/Ibis compilation and import are still a live acceptance gate, including `format_date`, calendar computations, decimal casts and UNION execution.

Install only the delivered JSON at the following app-relative path, from the Git root:

```text
yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_target/yob_sales_target.json
```

```bash
mkdir -p yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_target
# Place the delivered JSON in the new directory with the exact filename above.
bench --site crm-demo.localhost migrate
```

Check the existing Demo Data Manager opt-in/configuration before migration; do not reset/reseed. This workbook change needs no build or hook changes. Do not remove or replace prior workbook files. If reimporting a modified standard workbook, ensure the root `modified` timestamp is newer than its installed record. D11's chart description import failure is explicitly guarded against: all top-level Data/Link-like member strings tested against 140 characters, chart description maximum 119 characters. If import is not visible, inspect Error Log before changing hooks or forcing import. `Insights` standard import may record member validation exceptions without making migration fail.

## 2. Source schema and contract

| Table | Fields |
| --- | --- |
| CRM Sales Target | `name`, `salesperson`, `period_start`, `period_end`, `revenue_target`, `deal_count_target`, `currency` |
| CRM Deal | `name`, `organization`, `creation`, `status`, `deal_owner`, `currency`, `closed_date`, `deal_value` |
| CRM Deal Status | `name`, `type` |
| User | `name`, `full_name` |

Target grain: one salesperson and one calendar month. Required: a linked User, first and last dates of the same month, positive revenue, INR, and optional nonnegative integer count goal. Gregorian month lengths account for leap years, including century years. Blank or zero count goal is allowed, but cannot be used as a count-achievement denominator. Zero revenue or invalid target rows do not constitute a valid revenue target. Duplicate groups exclude all members rather than arbitrarily choosing one, even when only one duplicate row would otherwise pass validation. An invalid interval spanning months is itself excluded and flagged; valid rows for other months are not automatically discarded because of that invalid row. No persisted data changes or automatic target repair.

Actual: current `CRM Deal Status.type == Won`; not stage display-name comparison. Valid closure date is nonempty, not earlier than creation calendar date and not after current site date; creation must not be in the future. Same rule as D04. Confirmed business = positive `deal_value` in INR only, pre-tax agreed business. Valid Won rows with unusable amounts are counted as Won deals, contribute zero monetary amount, and appear in QA. Won with invalid date is excluded from time-based totals and included in all-date QA. No expected value, quotation, order, invoice, payment or loss amount is substituted. Attribution uses current owner, not historical actor. A target for a user without Won deals remains with zero actual; Won without valid target (missing, invalid or duplicate) is not silently included in team achievement. Missing owner shown as Unassigned; missing linked User retains its original ID. Users sharing a full name get an ID suffix.

## 3. Native query architecture

All keys have prefix `yob-sales-target-`. Each dependency is within this workbook.

| Query suffix | Grain | Purpose |
| --- | --- | --- |
| `name-counts` | user display name | Count User IDs per full name |
| `user-labels` | User | Unique user labels and existence marker |
| `target-rows` | target document | Normalize month, validate owner, exact calendar bounds, amount, currency and count goal; assign owner-month key |
| `target-months` | owner-month | Aggregate target row/valid counts and candidate amounts; retain invalid rows until group duplicate detection |
| `won-rows` | current Won deal | Validate closure date, amount, owner; derive month and monetary value |
| `won-months` | owner-month | Aggregate valid-date Won deals before target combination; distinct deal count and amount exceptions |
| `owner-month` | owner-month | Native UNION ALL of aligned monthly summaries, summarize again; detect valid target, calculate gap, state, coverage and remaining days |
| `valid-targets` | valid targeted owner-month | Team KPIs and owner comparisons |
| `uncovered` | non-targeted owner-month with Won | Won without valid target, including unassigned and invalid/duplicate groups |
| `target-quality` | target record | Join one target group count per owner-month key; identify invalid and duplicate rows, all dates |
| `won-quality` | Won record | Invalid closure/amount/owner exceptions, all dates |

Month normalization uses native `format_date(date, '%Y-%m-01').cast('date')`. Source target and Won queries aggregate separately; only those summaries are combined. Explicit matching numeric casts on the two UNION inputs (decimal(38,9) amounts and int64 counts) avoid depending on implicit schema coercion. One row per owner-month is produced after UNION + summarize, not a join between one target and multiple deals. The target validation expression derives month length using `month`, `year`, `day`, `floor`, and Gregorian leap-year rules. Native expression forms (`literal`, `case`, `coalesce`, `null_if`, `concat`, `.cast`) follow established builder operations. All base tables use Site DB.

## 4. Calculations and presentation

| Metric | Calculation |
| --- | --- |
| Revenue Target | Sum valid revenue goals in selected period and salesperson scope |
| Achieved Business | Sum valid INR Won amounts of valid target owner-months |
| Achievement Rate | SUM(achieved) / NULLIF(SUM(target),0); native percent formatter, not capped |
| Remaining Team Target | MAX(SUM(target) - SUM(achieved), 0); N/A if no valid target |
| Daily Required (Current) | Positive current-month team gap / calendar days remaining including today. Only current-month rows contribute; N/A if no current-month valid target. |
| Deal Count Target | Sum positive count goals; zero or blank is N/A if no eligible goal |
| Won Deals | Distinct qualifying Won deals for valid revenue target owner-months, independent of monetary validity |
| Deal Count Achievement | Won count only for owner-months with positive count goal / sum positive count goals |
| Overdue Owner Gaps | Sum individual positive gaps in ended months; a manager's unfinished individual goals |
| Won Business Without Target | Sum valid INR Won amounts for owner-months without valid target |
| Won Deals Without Target | Distinct valid-date Won deals for owner-months without valid target |

The summary table has one owner/month row with individual target, achieved, uncapped %, gap, count target/actual/achievement, status, remaining days and daily requirement. The **team gap** allows one person's overachievement to offset another person's shortfall; it is not necessarily equal to sum of individual gaps. The Overdue Owner Gaps KPI deliberately uses the latter on ended months. Future period daily requirement is N/A (chosen policy, not specified by SOP); no future-date Won achievement is included. Past periods with positive gap are marked Overdue gap; daily requirement N/A. Current month count is inclusive today. Colors encode semantic status (achieved / overdue) rather than labeling every value good/bad without a threshold. Money is prefixed INR symbol via native number formats, not percent formatting. QA raw monetary values retain their original currency context.

## 5. Dashboard components and filters

| Section | Components |
| --- | --- |
| Target performance | 5 revenue KPI readings; 4 count/overdue readings; Revenue Target vs Achieved by Salesperson; Deal Count Target vs Won by Salesperson; Monthly Target vs Achieved; Salesperson Monthly Target Summary |
| Uncovered Won | 2 KPI readings; Won Owners Without Valid Target table |
| Data quality | Target Data Quality Exceptions - All Dates; Won Deal Data Quality Exceptions - All Dates |

- Month: native Date filter, operator `within`, default `current month`, linked to month_start in performance and uncovered charts. Select one calendar month for usual target reporting. Wider date ranges show total sums across selected owner-months and enable monthly comparison, not average rates. A range matches month-start dates, not arbitrary partial-month day counts; select whole calendar months. Daily Required (Current) remains explicitly current-month-only, even when multiple months are selected. The historical/future owner table leaves daily requirement blank/N/A.
- Salesperson: String filter linked to `person_display_label` in every chart/table, including QA. Same display key across target and Won data. Default all.
- QA tables intentionally ignore Month; missing dates cannot otherwise be exposed. Labels explicitly say All Dates.
- Default standard workbook visibility uses `Desk User` as in D11, not a new sales-role access matrix. Dashboard security/permissions are deferred; do not expose publicly. Chart/query permission behavior must still be checked on actual site.
- Charts use compact KPI cards and separate chart/table heights, native mobile layouts, readable labels, column widths and sticky names. Native renderer limits result rows (200); this is suitable for the small demo but verify if data grows. KPI aggregates are not meant to be a sum of only displayed table rows.

## 6. Offline verification

- JSON parsed/round-tripped. All same-workbook dependencies exist and are acyclic. Native-only flags verified. Query operation input/output column references, expression variable references, aligned ordered UNION columns, chart dimensions/measures and output ordering/format/conditional references, unique widget IDs, reading IDs and filter links validated.
- Root/member scalar name/title/module/description/workbook/query/owner/modified_by strings checked <= 140 characters; longest chart description is 119 characters. This addresses D11's actual import failure. Full deployed DocType validation, all schema limits and renderer behavior remain unverified.
- Desktop/mobile rectangles checked for grid bounds and overlap. Actual viewport rendering/auto-compaction not exercised.
- A local scalar relational fixture simulator executed the generated query operations and number-chart expressions (Python interpretation of selected native operation/SQL-null semantics, NOT a real Insights/Ibis/MySQL query execution). 21 checks passed: see `verification.txt` in bundle. This confirms mathematical/grain behavior on controlled data only, not backend SQL compilation. For example, the SOP's Amit case: 500,000 target, 250,000 achieved, 50%, 250,000 gap; as of Dec 7, 25 days left => 10,000/day. Another owner with no valid target excluded from team KPI and shown separately. Duplicates, missing/zero/invalid targets, leap month bounds, current/past/future dates, non-INR/missing or invalid amounts, no-Won target owners, namesakes, uncapped overachievement, count goals, ratio-of-sums and empty cohorts tested. The simulator uses the supplied fixture, not any actual live demo records.

## 7. Required live acceptance

1. Before migration, confirm `CRM Sales Target` metadata matches the six fields and that demo rows exist; inspect actual owner/month counts, currency and dates. Check current site/version. Do not use a production connection.
2. After migration, open Insights > Sales Target. Verify workbook and its members exist. Example read-only checks in bench console:

```python
frappe.db.exists('Insights Workbook', 'yob-sales-target')
frappe.db.count('Insights Query v3', {'workbook': 'yob-sales-target'})
frappe.db.count('Insights Chart v3', {'workbook': 'yob-sales-target'})
frappe.db.exists('Insights Dashboard v3', 'yob-sales-target-sales-target')
```

Check expected 11 query and 10 chart documents, one dashboard. Verify the exact DocType names against installed metadata if the console command reports a missing DocType. Check recent Error Logs if workbook is absent. Do not add importable_doctypes hooks or manually call delete_unshipped.
3. Run queries in dependency order: name counts, labels, target rows, target months, Won rows, Won months, owner-month, valid targets, uncovered, target quality and Won quality. First confirm `format_date`/cast expressions, monthly date types, integer/decimal cast expressions and UNION execute in the deployed Insights engine. No unsupported column, function or incompatible schema errors. Compare a specific owner/month to read-only CRM/target records. Verify no duplicate owner-month result, including zero-Won owners and uncovered owners.
4. Open dashboard, ensure all readings/charts/tables render and default Month = current month; compare current and historical month figures to independently computed totals. Test salesperson filter, past month daily N/A, zero target, overachievement, uncovered and blank QA dates. Verify actual `N/A` display (renderer may represent null as blank), color rules, column clipping/scroll and mobile view. Verify no date filter hides all-date QA. If runtime fails, send the traceback and query/chart title rather than changing core or switching to SQL/script queries.
5. Return owner confirmation and any actual counts/error details. Do not claim full live verification from offline simulation. Once D12 is accepted, proceed to D13 Lead Source independently; D14 and consolidation remain separate.

## Sources

- User-provided `Frappe_CRM_14_Dashboard_Developer_Guide_v2.docx`, Foundation / 04, Dashboard 12; `D12-S01.md`; prior D04 Sales Performance and corrected D11 Sales Activity workbook JSONs; D11 import traceback supplied Dec 12.
- Official Insights documentation: https://docs.frappe.io/insights/querying/overview ; https://docs.frappe.io/insights/querying/operations ; https://docs.frappe.io/insights/querying/expressions ; https://docs.frappe.io/insights/creating-your-first-dashboard . Exact pinned source fetch was unsuccessful; this is explicitly not deployed-version execution evidence.
