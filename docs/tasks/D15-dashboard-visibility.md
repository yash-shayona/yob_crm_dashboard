# D15 - Save role-based dashboard visibility

## Objective
Save the agreed dashboard access configuration for the 14 existing independent Insights dashboards in `yob_crm_dashboard`. This is a configuration-only task, not a data-permission or dashboard redesign task.

## Context
- App: `yob_crm_dashboard`; module: `YOB CRM Dashboard`; current demo site: `crm-demo.localhost`. Confirm actual checkout, branch, worktree, site and installed Insights version before making changes.
- The owner has already configured CRM Sales Hierarchy and observed own/team record scope in the demo. Do not change it. Dashboard visibility is a separate permission layer.
- Use the approved Dashboard Placement & Access Control matrix below. Role names are `CRM Business Owner`, `Sales Manager`, `Sales User`. Assume the owner will provision/assign `CRM Business Owner` if not already present; inspect and report missing roles rather than create roles or modify users in this task.
- Existing dashboards are shipped standard Insights workbooks. Inspected examples D13/D14 currently name `Desk User` in `visible_to_roles`.
- Native contract reference (verify against installed source): https://github.com/frappe/insights/blob/5e46a016/insights/insights/doctype/insights_workbook/insights_workbook.py (`standard_dashboard_visibility`, `dashboard_roles`, `restore_workbook_contents`). Native standard import sets role visibility using `visible_to_roles`; empty/missing roles can default to `Desk User`, while nonexistent role names are discarded. UI equivalent: Share Dashboard > Visible To > Anyone with a selected role > Select roles > Save.

## Required configuration
Use these exact allowlists (role membership is additive):

| No. | Dashboard | Allowed roles |
|---|---|---|
| 01 | Business Owner | CRM Business Owner |
| 02 | Sales Pipeline | CRM Business Owner, Sales Manager, Sales User |
| 03 | Follow-up | CRM Business Owner, Sales Manager, Sales User |
| 04 | Sales Performance | CRM Business Owner, Sales Manager, Sales User |
| 05 | Sales Forecast | CRM Business Owner, Sales Manager, Sales User |
| 06 | Quotation Tracking | CRM Business Owner, Sales Manager, Sales User |
| 07 | Lost Opportunity | CRM Business Owner, Sales Manager, Sales User |
| 08 | Sales Ageing | CRM Business Owner, Sales Manager, Sales User |
| 09 | Sales Conversion | CRM Business Owner, Sales Manager, Sales User |
| 10 | Revenue at Risk | CRM Business Owner, Sales Manager, Sales User |
| 11 | Sales Activity | CRM Business Owner, Sales Manager, Sales User |
| 12 | Sales Target | CRM Business Owner, Sales Manager, Sales User |
| 13 | Lead Source | CRM Business Owner, Sales Manager |
| 14 | Product Performance | CRM Business Owner, Sales Manager |

Example D01 shipped dashboard member:

```json
"visible_to_roles": [
  {"role": "CRM Business Owner"}
]
```

## Implementation and boundaries
1. Locate the 14 current independent standard workbook files in the app module's `insights_workbook` directory. Inspect actual dashboard titles/names and current role lists; preserve the latest D14 fix and all unrelated work. Do not replace workbooks with older copies.
2. Persist the exact role allowlists above in the existing dashboard member configuration using the installed native standard-workbook format. For the verified source version, the shipped field is `visible_to_roles`; native import sets `visibility = Roles`. Remove broad `Desk User` access from these allowlists. Do not use Everyone or Public. If a supported native save/export path is used, verify the settings are persisted in the shipped files, not only in site DB. Use native export or a minimal JSON edit; update the workbook modified metadata only if needed for import. No other workbook changes.
3. Inspect the resulting JSON diff. Other than the dashboard role lists and strictly necessary import metadata, all content must remain semantically identical: queries, charts, calculations, filters, titles, IDs, layouts, folders and permissions on other documents. Do not reformat whole files unnecessarily.
4. Preserve the pilot/consolidated workbook; do not consolidate, delete or edit it under this task. If it exposes duplicate dashboards to unauthorized roles, report the exact residual access path separately. Do not silently claim that the whole site's access policy is enforced.
5. No new hooks, DocTypes, scripts, custom permission logic, user/role assignment changes, CRM hierarchy changes, data import/deletion, chart run-as-owner changes, core changes or dashboard placement changes. Do not edit unrelated workbooks or shares. Do not run live migration or change live site settings without owner approval. Read-only verification is allowed. Owner can apply the saved JSON with `bench --site crm-demo.localhost migrate` after confirming roles exist. No build is needed for a JSON-only change.

## Acceptance and verification
- Exactly 14 intended dashboard configurations have the specified nonempty allowlists. All JSON parses, native role field shape is valid, no broad `Desk User` role remains in those lists, no public exposure is introduced.
- Expected role-only grants across those 14 dashboards: business owner 14/14; manager 13/14 (no D01); salesperson 11/14 (no D01/D13/D14). These counts describe the configured allowlists, not a claim of runtime access.
- Compare parsed before/after workbooks with only approved role-list and metadata paths excluded; all other content must be equal.
- Read-only audit, where available: role existence, additional DocShare/workbook/team grants, and administrative bypass (`Administrator`, `System Manager`, Insights admin team). Insights grants are additive; role visibility does not revoke other grants. Report any bypass/conflict, including pilot copies, without changing them.
- After owner migration, validate actual dashboard list and denied direct URLs as ordinary non-admin owner/manager/salesperson accounts. Check direct chart access and exports where relevant; ensure existing own/team/all authorized data scope is unchanged. If no live approval/accounts, mark these checks pending rather than passing them. Do not use Administrator as a salesperson test.

## Git and handoff
Confirm branch/status first. Preserve unrelated staged, tracked and untracked work. After successful scoped verification, create a local commit of only task-owned changes, e.g. `chore: configure CRM dashboard role visibility`. No push, secrets, broad staging, reset or stash. No new services are needed; reuse existing session resources only if required, reset any test overrides, and report retained task/session-owned processes; never stop unrelated resources.

Return a short implementation report in `reports/D15-implementation-report.md` (app root): changed files/dashboard IDs, actual allowlists, semantic diff checks, role availability and other grant conflicts, commands/results, local commit hash, pending runtime checks or blockers. Stop after saving configuration and reporting. Owner reviews, migrates, and verifies the three role accounts; no other task is authorized.
