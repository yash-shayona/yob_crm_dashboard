### YOB CRM Dashboard

	Industry-specific CRM demo data and business analytics

### Installation

Use a Frappe v16 MariaDB site. Make ERPNext v16, Frappe CRM
v16, and Insights v3 available on the bench before installing the app. Keep
the app versions compatible with the bench's Frappe version. Run from the
bench directory after getting the app with Bench.

```bash
bench --site manufacturing-demo.localhost install-app yob_crm_dashboard
```

Replace `manufacturing-demo.localhost` with your site name. Frappe installs
the required apps in ERPNext, CRM, Insights order from the bench. Installation
syncs the app's native customizations and dashboards, including the Business
Owner role. It does not create a profile company or import business fixtures.
The explicit apply command prepares the selected profile's native INR company,
selling defaults, CRM forecasting, same-site integration, statuses and masters
before importing business fixtures. Existing compatible INR companies are reused.

Use the command below to apply the full manufacturing fixture set. On an
existing site it requires compatible shared settings, including an INR company
and selling price list. An explicit import can initialize compatible CRM settings
for an unused CRM workflow even when ERPNext already has Items. The native
integration adds its fields and may grant Item access to Sales roles.
Bidirectional product synchronization remains disabled, so setup does not
reconcile the existing catalogue. Conflicting settings for an established
workflow appear as an import error for review.

```bash
bench --site manufacturing-demo.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"dry_run": False}'
```

Use Bench's Python boolean `False` to apply. Omit `--kwargs` for a read-only
preview. Checks that need upstream fixture records are deferred until those
records exist. Repeat the apply command to verify and reuse existing fixture
records. Review any reported identity, configuration, or partial-data
conflict before retrying. Activities can seed on legacy CRM without
`last_outbound_at`. The seed only verifies the native timestamp on Lead or Deal
tables that have that column. Workbooks that query native interaction fields
still require a CRM release with those fields and a migrated site. Open
`/insights` on the site and choose a YOB CRM workbook.

The default profile is `manufacturing`; an explicit selection is equivalent:

```bash
bench --site manufacturing-demo.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "manufacturing", "dry_run": False}'
```

`it_services` ships all 11 fixtures: 250 leads, 150 deals, 25 service products,
450 tasks, 60 ordinary quotations, 38 tracking cases and 24 sales targets.
Tracking expands to 40 quotations and 30 orders; together with ordinary
quotations, the expected total is 100 physical Quotation documents. These are
fixture expectations, not observed live counts. On an owner-authorized, dedicated
IT demo site with the compatible apps installed, preview first, then explicitly
apply:

```bash
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services"}'
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services", "dry_run": False}'
```

The command arguments are verified against the installed seed signature and
Bench parser; neither command was executed against a site during ITS02. A fresh
preview can defer native checks until apply creates the company and preceding
fixtures. Native import, repeat-apply behavior, permissions and all 14 dashboards
require ITS03 verification. D09 still contains manufacturing-specific stage logic.

Use one profile per demo site. The importer checks retained demo users,
fixture identities and tracked ownership before native setup. It refuses
conflicting profiles and never falls back to another dataset. A fresh site
needs no manual setup flag; apply is the only business seed path. Migration
does not replay an import.

For sites that previously used Demo Data Manager, run the ordinary app
migration. Its upgrade patch takes a database backup before removing the
manager's Desk and DocType metadata. The native migration retains the old
manager tables on disk. Migrations do not import manufacturing data.

After upgrading and migrating legacy CRM to v16, rerun the same seed command
to fill newly available all-day flags and missing outbound timestamps from
tracked demo tasks and completed outgoing calls. Other task fields and existing
outbound timestamps keep their values.

### Dashboard visibility

The app creates the `CRM Business Owner` role before Insights imports its
workbooks on install. A normal migration ensures the role exists before Insights
resynchronizes the dashboards. The seed also repairs affected shipped workbooks
on earlier installations. Assign the role through the site's normal user
administration to grant Business Owner dashboard access. Repeat seed preserves
extra roles on existing demo users whose required fixture roles are present.

### Demo sales hierarchy

Where native CRM Sales Hierarchy is available, seeding adds reporting lines for
the seven manufacturing users. Rajesh heads the tree. Vikram manages Amit and
Rahul, and Neha manages Priya and Karan. The seed reuses matching reporting
lines and reports conflicts in an existing hierarchy. The site's Sales
Hierarchy Permissions setting is administered separately. CRM versions without
the native DocType skip this dataset. The normal seed command also adds
the reporting lines if the demo users already exist.

### India Compliance sites

Store approved HSN/SAC classifications as optional `gst_hsn_code` strings in
`demo_data/manufacturing/products.json`. Sites with India Compliance validate
these values against their **GST HSN Code** master. Sites without India
Compliance ignore the optional fixture field. The shipping catalogue includes
HSN/SAC codes for all 20 fictional Items. Use the `hsn_codes` argument if a demo
site needs different values for new Items. Preview lists any Items still
missing a required code. Existing Items use their stored codes, and site GST
settings and shared HSN master records are preserved.

The demo treats the hydraulic press as dedicated concrete-forming equipment,
the batching plant as mixer-led, the silo package as a continuous screw feeder,
and the conveyor as belt-driven. The hydraulic power pack is gear-pump driven,
the panel is rated at or below 1,000 V, the vibration motor is a three-phase
squirrel-cage unit above 750 W and at most 75 kW, and the spare kit contains
dedicated block-machine wear parts. Installation, training and maintenance are
separately sold services. These assumptions describe the fictional catalogue.
[Indian goods tariff schedule](https://www.commerce.gov.in/wp-content/uploads/2025/07/02A-a-India-Schedule-of-Commitment-for-Goods.pdf) ·
[CBIC service classification](https://cbic-gst.gov.in/hindi/pdf/central-tax-rate/Notification11-CGST-Annexure.pdf)

For an override, put the approved mapping in a JSON file as an object of Item code to HSN/SAC
string. From the bench directory, pass it as follows:

```bash
bench --site YOUR_SITE execute yob_crm_dashboard.demo_data.seed.run --kwargs "{'hsn_codes': $(cat ./approved-hsn.json)}"
bench --site YOUR_SITE execute yob_crm_dashboard.demo_data.seed.run --kwargs "{'dry_run': False, 'hsn_codes': $(cat ./approved-hsn.json)}"
```

### Remove tracked demo data

Upgrade existing app installations with the normal site migration to sync the
ownership DocType before using the new import or cleanup commands.

```bash
bench --site manufacturing-demo.localhost execute yob_crm_dashboard.demo_data.cleanup.preview
bench --site manufacturing-demo.localhost execute yob_crm_dashboard.demo_data.cleanup.apply --kwargs '{"confirmation": "<value from preview>"}'
```

Preview shows record counts, retained counts, up to 10 conflicts and the
confirmation when cleanup is safe. Apply checks the exact tracked plan and
confirmation for the same site and administrator, validates the plan again and
verifies a fresh database backup before deleting. It uses native cancellation
and deletion in dependency order. An external reference or edit blocks the
operation, and a native error rolls back cleanup. Fixture users, their account
infrastructure, and setup masters stay available for re-import. Earlier seed
records without ownership evidence require individual review.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/yob_crm_dashboard
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit
