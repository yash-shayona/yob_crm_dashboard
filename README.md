### YOB CRM Dashboard

	Industry-specific CRM demo data and business analytics

### Installation

Use a dedicated Frappe v16 MariaDB demo site. Make ERPNext v16, Frappe CRM
v16, and Insights v3 available on the bench before installing the app. Keep
the app versions compatible with the bench's Frappe version. Run from the
bench directory after getting the app with Bench.

```bash
bench --site manufacturing-demo.localhost install-app yob_crm_dashboard
```

Replace `manufacturing-demo.localhost` with your site name. Frappe installs
the required apps in ERPNext, CRM, Insights order from the bench. Dashboard
installation prepares the native INR company, selling defaults, CRM
forecasting, same-site integration, statuses and fixture masters. Insights
loads the shipped workbooks through its own app-install hook.

The installer prints the site-specific command to apply the full manufacturing
fixture set. The command also verifies or prepares the native prerequisites
on a compatible site where this app was installed previously.

```bash
bench --site manufacturing-demo.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"dry_run": False}'
```

Use Bench's Python boolean `False` to apply. Omit `--kwargs` for a read-only
preview. Checks that need upstream fixture records are deferred until those
records exist. Repeat the apply command to verify and reuse existing fixture
records. Review any reported identity, configuration, or partial-data
conflict before retrying. Open `/insights` on the site and choose a YOB CRM
workbook.

For sites that previously used Demo Data Manager, run the ordinary app
migration. Its upgrade patch takes a database backup before removing the
manager's Desk and DocType metadata. The native migration retains the old
manager tables on disk. Migrations do not import manufacturing data.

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
