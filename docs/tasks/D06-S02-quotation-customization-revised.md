# D06-S02 (Revised) - Quotation pending reason customization

## Objective and approved requirement change
Add only the optional Pending Reason field to ERPNext Quotation for Dashboard 06. The senior has explicitly declined a separate Sent On field. This revision supersedes the original D06-S02 task and the optional sent-timestamp requirement in the D06 SOP for this project. Use the native `transaction_date` for calendar-day quotation document ageing, as specified in the original SOP; do not claim it proves actual transmission or customer waiting time. Do not create `custom_sent_on`, sent-date coverage metrics, sent-age metrics, or transmission-related fixtures/automation in subsequent D06 work.

## Current state and source of truth
- App repository: `/home/frappe/frappe-bench/apps/yob_crm_dashboard`; module `YOB CRM Dashboard`; demo site `crm-demo.localhost` only. D06-S01 found branch `main`, commit `e024480`, app 0.0.1, Frappe 16.65.0, ERPNext 16.63.0, CRM 16.8.0, Insights 3.51.2. Verify current state instead of assuming it is unchanged.
- D06-S01 confirmed native same-site integration, order linkage and Insights access. At audit time both originally proposed fields were absent, and there was no Quotation customization export. The only existing Quotation custom field was integration-owned `crm_deal`. Native UTM Analytics is unrelated.
- Existing data at audit time: 30 quotes (18 valid pending, 6 expired unresolved, 3 draft, 3 cancelled), zero Sales Orders. Preserve all existing records. D01-D05 are complete; preserve their layouts, colors and business logic.
- Inspect `yob_crm_dashboard/yob_crm_dashboard/custom/crm_task.json` and existing local exports for the app's convention. Native source references: https://github.com/frappe/frappe/blob/314dec4/frappe/modules/utils.py and https://github.com/frappe/erpnext/blob/316a03a7b6/erpnext/selling/doctype/quotation/quotation.json. Verify locally if versions have changed.

## Strict scope and field contract
Only create or adjust the app-owned `yob_crm_dashboard/yob_crm_dashboard/custom/quotation.json` (relative to the app Git root). Use native standard customization JSON, `doctype: "Quotation"`, `sync_on_migrate: 1`, and exactly these two app-owned Custom Field entries:

| Fieldname | Label | Type | Insert after | Required | Allow on Submit |
| --- | --- | --- | --- | --- | --- |
| `custom_analytics` | Analytics | Section Break | `more_info_tab` | No | No (layout only) |
| `custom_pending_reason` | Pending Reason | Select | `custom_analytics` | No | Yes |

Only one business-data field plus a non-data section break. Verify native anchor and collisions in fresh metadata. Use existing local export format, deterministic `Quotation-<fieldname>` identities, app module ownership, `permlevel=0`, editable flags, and no nonblank default. Do not grant permissions or impose conditions that hide the field after submit. Preserve native UTM Analytics and integration-owned `crm_deal`. Keep property setters, custom permissions and links empty as appropriate to the native export shape. Select options must be actual newline-separated strings with a leading blank option:

```text

Awaiting approval
Price
Technical clarification
Budget
Competitor
No response
Other
```

Reason is optional, manually entered, not inferred or backfilled. No duplicate native fields, no additional custom business fields, no new DocType, hooks, fixtures or patches.

## Implementation and checks
1. Confirm repo root, branch, `git status --short`, installed app/module and current effective metadata. Inspect the target export and existing customization conventions. If the earlier D06-S02 export was already created, remove only the task-owned `custom_sent_on` entry from that export after verifying ownership and preserving unrelated content. If `custom_sent_on` was already applied to the site, report that separately; do not delete the live field, drop a column, or discard any data. Omission from an export is not a live-field deletion. If existing target edits conflict or ownership is unclear, stop rather than overwrite user work.
2. Prepare the scoped export without any site writes. Validate JSON parsing, exact field identities, insertion chain, options/default/required/editability flags, native sync compatibility, and absence of `custom_sent_on` in the revised export. Confirm no integration field, unrelated property setter, permission or link is exported. Use read-only checks; do not toggle developer mode or broadly export site customization.
3. Compare scoped Git status and diff before/after; inspect new/untracked content explicitly. Run scoped `git diff --check`. Only the authorized export may change. Preserve D01-D05, existing seed/importer, all unrelated files and native apps. No opportunistic cleanup or SOP-wide document edits. Report any existing unrelated issue rather than fixing it.
4. After successful static checks, make a local commit only for the task-owned export if it can be safely isolated (`feat: add quotation pending reason customization`). Do not commit unrelated staged/untracked files, secrets or owner changes. No blanket staging, branch switching, reset, stash or push. If owner Git policy or conflicts prevent an isolated commit, report the blocker. Verify committed paths.

## Safety and owner verification
No migration, live schema changes, database writes, deletion, backfill, import, email send, Sales Order creation, build, restart, cache clear, role change or production access in this task. Use existing session resources only if necessary; start no unnecessary services, clean task-owned temporary files, reset temporary state, leave unrelated resources alone and report resources still running.

Owner reviews export and manually migrates the confirmed demo site (`bench --site crm-demo.localhost migrate`, after normal backup). After migration verify fresh Quotation metadata, exact Select options and `allow_on_submit`, physical Pending Reason column, native fields and permissions, Insights reader visibility, and preservation of existing records. The section break is non-data. Do not assume that a previously installed Sent On field disappears on migration. If one already exists, report it for a separately authorized cleanup decision. Do not use live write tests on existing quotations. Static checks do not establish live form behavior.

## Acceptance and handoff
Return report in Codex response: branch/version, exact changed path, field definitions, anchor/sync checks, commands/results, proof of scoped changes, local commit hash or blocker, resource status, and whether the previously proposed Sent On field exists in export or live metadata. Mark `EXPORT_READY` after static verification; `LIVE_SCHEMA_READY` only after owner migration and read-only validation. Stop after this customization.

Next: once Pending Reason is available, continue the separately scoped additive demo data and D06 workbook work (Lost, full/partial submitted orders, amendment, varied pending reasons including blank). Do not alter the existing 30 quotes or invent send timestamps. D06 uses native quote document dates, native Sales Order links and CRM Task data. Keep quotation age as document age, and preserve compact KPI cards, readable table heights, meaningful colors, and lightweight native live queries. Do not start D07.
