# DM03 implementation report

## Result

Frappe's `after_sync` hook prepares the manufacturing prerequisites. The
installer prints one explicit Bench command for the full fixture import.
Installation on a compatible clean site requires no Demo Data Manager or
app-specific site configuration. Ordinary migrations do not seed data.

The app no longer ships the Demo Data Manager Desk page, JS, whitelisted
endpoints and queue handlers, version registry, completion logging, or the
delete and revert workflow. The removed DocTypes are `Demo Data Log` and
`Demo Lifecycle Entry`. Active code no longer reads `yob_demo_auto_import`,
`yob_demo_profile`, or `yob_demo_item_group`. The task preserves `CRM Sales
Target` and the shipped `CRM Deal`, `CRM Deal Status`, `CRM Lead`, `CRM Task`,
and `Quotation` customizations. Insights retains ownership of workbook
installation. All 14 dashboards and the pilot are byte-identical.

## Setup and import

The checked-out stack was Python 3.14.3, Frappe 16.65.0 at `314dec450f`,
ERPNext 16.63.0 at `316a03a7b6`, CRM 16.8.0 at `b625726a5`, Insights 3.52.1
at `bae35a92`, and MariaDB 10.11.14. Frappe installs the declared ERPNext,
CRM, and Insights dependencies before the app. Its installer runs
`after_sync` after app schema, fixtures and customizations have synced.
Insights' own `after_app_install` loads the standard workbooks.

Setup uses ERPNext's company setup API for a new INR company, including
the native chart of accounts, fiscal year, masters and defaults. It checks the
INR selling Price List and product UOM, and prepares or reuses the leaf Item
Group. Native settings saves enable forecasting, same-site CRM integration
and ERPNext CRM synchronization, and disable automatic expected value
updates and automatic customer creation. Native Item-to-CRM mapping works
with bidirectional product sync disabled. Setup validates the shipped
customizations, uses CRM's standard lead and deal stages, adds On Hold at
position 6 with probability 25, and checks Won and Lost at 100 and 0.
It also prepares the CRM source, industry, territory and lost reason masters
and the native Quotation Lost Reason. The apply command checks for
incompatible company, currency, integration, stock, fixture, and configured
document-trigger conflicts.

The CLI uses the existing importers in this order.

1. Masters and users
2. Organizations and contacts
3. ERPNext Items, prices, and mapped CRM Products
4. Leads and converted Deals
5. Tasks and activities
6. Original quotations, then quotation and sales-order cases
7. Task activity fields and sales targets

The native settings controllers can create custom fields using DDL. Setup
therefore finishes before the separate business-data transaction. The CLI
uses a MariaDB connection lock, rolls back failed fixture writes, and
reports completion after commit. The default CLI mode previews available
preflights in a read-only transaction. Checks needing fixture rows defer until
those rows exist. Sales target reruns recover the month window from the
existing fixture names, including older installations. Existing compatible
document identities and links drive reuse.

The installer printed the following on the isolated test site.

```text
yob_crm_dashboard on dm03-manufacturing.localhost: native manufacturing setup ready. Demo import pending.
bench --site dm03-manufacturing.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"dry_run": False}'
Open /insights on dm03-manufacturing.localhost and select a YOB CRM dashboard after seeding.
```

## Live evidence from isolated sites

| Check | Result |
| --- | --- |
| `bench --site dm03-manufacturing.localhost install-app yob_crm_dashboard` | Passed on the isolated clean site with no retired settings. An initial hook attempt encountered the stock ERPNext fiscal-year notification. Setup now recognizes that exact standard alert, which only fires for scheduler-created fiscal years. |
| `bench --site dm03-manufacturing.localhost execute yob_crm_dashboard.demo_data.seed.run` | Read-only preview showed 7 users, 160 organization or contact records, and 20 products ready. Preflights needing those rows were deferred. |
| Printed apply command | Completed with 7 fixture users, 60 organizations, 240 leads, 120 deals, 360 tasks, 240 call logs, 180 notes, 20 Items, 20 Item Prices, 20 mapped CRM Products, 39 quotations, 2 Sales Orders, 2 Customers, and 20 targets. |
| Link checks | Verified 120 converted Lead-to-Deal links, 360 task parent links, 420 activity parent links, 39 quotations linked to Deals, four order lines linked to quotation items, and all 20 bidirectional Item and CRM Product document references. Email Queue remained empty. |
| Same apply command a second time | Every dataset reported zero creations or updates. |
| `bench --site dm03-manufacturing.localhost migrate` | Passed. Fingerprints of record names and modification timestamps matched across 14 fixture tables before the rerun and after migration. |
| Dashboard and query smoke | Found all 15 standard workbooks. Business Owner queried 120 Deal rows, Sales Activity returned its 200-row requested page, Quotation Tracking returned 39 rows, and Sales Target returned 20. These were server-side Insights checks. Browser rendering was outside the checks run. |
| Failure and rollback | The first apply attempt stopped at Deals and left zero leads, deals, items and targets. After fixing the preflight, a retry succeeded. On the isolated copy, an altered target and an incompatible forecasting setting each produced actionable errors. Both synthetic test overrides were restored and the record fingerprints matched. |
| `bench --site dm03-upgrade.localhost migrate` | Passed on a copy of the seeded database with the original manager Page and DocType definitions loaded from Git and synthetic rows in both manager tables. The old auto-import flag was enabled and the other two legacy settings had invalid values during this run. Migration took a native database backup before removing all three metadata records. Both physical manager tables and their synthetic markers remained. The 14 fixture table fingerprints matched. |
| `bench --site dm03-upgrade.localhost execute yob_crm_dashboard.patches.remove_demo_manager.execute` | A second cleanup completed without attempting another removal. The first cleanup backup passed `gzip -t`. |

The migration patch targets only the app's standard manager metadata and checks
for external schema references before deleting it. Frappe's native metadata
deletion retains the physical tables, including historical manager rows.
The live tests used synthetic data on a private MariaDB socket.

## Source checks and handoff

- Ran `PYTHONDONTWRITEBYTECODE=1 /home/frappe/frappe-bench/env/bin/python -m unittest yob_crm_dashboard.demo_data.test_sales_activity yob_crm_dashboard.demo_data.test_sales_targets`. All 8 passed.
- Ran Black's `--check` on each of the 15 changed Python files and `git diff --check`. The task paths passed the staged whitespace check. The full staged check still reports pre-existing whitespace in unrelated dashboard references.
- Compared all 15 workbook SHA-256 hashes with the initial checkout. All matched.
- Changes are in `README.md`, the old manager guide and historical task notices, the demo-data importer and test modules, `hooks.py`, `patches.txt`, the manager metadata cleanup patch, and the removed manager Page and DocType source folders.
- The checkout was on `main` at `e0244804e5be1a99f30dcbfd6ef3ae598b4b8ce5`. A task-only local commit is blocked because the staged prerequisite importers, functional schema, fixture data and workbooks are absent from HEAD. A commit excluding those staged changes would ship a broken app. The existing staged work remains available for the owner to land in order.
- Model and effort for owner follow-up if needed: `gpt-6.3-astra`, high reasoning, for review of the install lifecycle and data-preservation evidence. The active model and effort were not exposed.

## Test resource cleanup

The DM03 sites `dm03-manufacturing.localhost` and `dm03-upgrade.localhost`,
the failed provisioning folder `dm03-fresh.localhost`, their synthetic
backups and temporary validation files, and the private MariaDB instance
and both test databases were removed after verification. The bench has no
active DM02 or DM03 sites.

When DM02 cleanup ran, `dm02-acceptance.localhost` was already absent.
The remaining `dm02-lifecycle.localhost` folder was moved to the Bench
archive. Its database login was rejected and local administrative database
access required a password. The existence and removal of any remaining DM02
database or database user could not be verified.
