# IT Services demo commands

Run these commands from your bench directory after manually creating a dedicated
demo site. Replace `it-services.localhost` with your actual site name in every command.

Prerequisites: Frappe v16 with MariaDB, ERPNext v16, CRM v16 and Insights v3
available on the bench. Use one demo profile per site. Review any reported
conflict before continuing.

## Install the app

Skip this command if the app is already installed on the site.

```bash
bench --site it-services.localhost install-app yob_crm_dashboard
```

## Preview the import

This is read-only. On a fresh site, some checks may be deferred until apply
creates the company and prerequisite records.

```bash
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services"}'
```

## Import the complete dataset

Keep `False` capitalized. Apply prepares the selected profile's native setup
before importing the fixtures.

```bash
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services", "dry_run": False}'
```

After successful import, open `/crm` for records and `/insights` for dashboards.

## Preview removal of tracked demo data

Review the returned record counts, retained counts and conflicts. When cleanup
is safe, the output includes a `confirmation` value.

```bash
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.cleanup.preview
```

## Remove tracked demo data

Replace `<value from preview>` with the exact confirmation returned by the
preview for this site and administrator. If the confirmation is stale or there
are conflicts, review them and run preview again.

```bash
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.cleanup.apply --kwargs '{"confirmation": "<value from preview>"}'
```

Cleanup verifies a fresh database backup, then cancels and deletes tracked demo
business records in dependency order. Fixture users, their account infrastructure
and setup masters remain for re-import. Edited or externally referenced records
can block cleanup. Earlier records without ownership evidence require individual
review. Cleanup is site-wide for tracked demo records and takes no `profile`
argument; retained identities mean cleanup does not make a site ready for a
different profile.

## Verification status

Native IT import and dashboard checks remain pending ITS03 verification.
D09 Sales Conversion still requires IT stage compatibility review.
