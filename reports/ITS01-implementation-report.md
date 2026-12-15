# ITS01 implementation report

## Baseline and inventory

- Branch: `main`; baseline commit: `15bc6c77c7c3c38d8f5755e040e923cf5db0c25e`.
- The supplied `docs/tasks/ITS01-multi-profile-support.md` was untracked at inspection. It was included in the implementation commit by the commit runner despite an immediately preceding index check showing it untracked; its contents were not edited. Its `:Zone.Identifier` companion was left alone.
- Manufacturing has 11 JSON files: `masters`, `users`, `organizations`, `products`, `leads`, `deals`, `tasks`, `activities`, `quotations`, `quotation_tracking`, `sales_targets`. There is no separate sales activity JSON; the backfill reads tasks. There are 14 shipped Insights workbook JSONs.
- The runner calls native setup, then masters, users, hierarchy, organizations, products, leads, deals, tasks, activities, quotations, quotation/order cases, task activity backfill and sales targets. Individual Bench wrappers call the same importers through `run_dataset`.
- Fixed manufacturing paths occurred in all fixture readers; fixed counts occurred in deals, tasks, activities, quotations and quotation cases; `MFG-TARGET-` was fixed in target recovery; `MFG-L-` was derived from legacy quotation case autonames. The site lock name remains `yob_manufacturing_…` intentionally so old and new code cannot race during an upgrade.

## Implementation and contract

- `profiles.py` registers `manufacturing` and `it_services` with company, abbreviation, identity prefixes and stage definitions. A scoped context selects a profile for existing helper calls and resets after each run. All readers share a validated fixture path. `seed.run(dry_run=True, hsn_codes=None, profile="manufacturing")` preserves the old positional arguments. Direct importer wrappers preserve their existing arguments and add `profile` at the end. `run_dataset` retains `profile`, `limit` and dry-run behavior.
- Both profiles require `masters.json`, `users.json`, `organizations.json`, `products.json`, `leads.json`, `deals.json`, `tasks.json`, `activities.json`, `quotations.json`, `quotation_tracking.json` and `sales_targets.json`. The existing manufacturing schemas remain unchanged: JSON object with `profile`, optional version/currency where already present, and collection named for the file; `users.json` is a list and `masters.json` is an object of source, industry, territory and loss-reason lists. The common preflight checks required files, profile/version/INR metadata, unique identities, cross-fixture references, status membership, target months and quotation case shape before setup or business writes.
- IT fixture identities are `ITS-` for leads, tasks, calls and notes; `YOB-DEMO-ITS-` for Item codes; `yob.its.*@example.com` for users; and `ITS-TARGET-YYYY-MM-<user>` for monthly targets. `it_services` has no shipped fixtures yet. Both preview and apply reject it with a pending ITS02 error. Test fixtures live only in temporary directories.
- IT stages are Qualification/Open/10, Requirement Analysis/Ongoing/25, Demo / Technical Discussion/Ongoing/40, Proposal / Quotation/Ongoing/60, Negotiation/Ongoing/75, Ready to Close/Ongoing/90, On Hold/On Hold/25, Won/Won/100 and Lost/Lost/0. Existing compatible stages are reused. The installed CRM defaults Negotiation to 70; a clean workflow can move that native default to 75 through the CRM Status document controller. Any other probability conflict, or an established CRM Deal workflow, is reported rather than overwritten. Manufacturing keeps the native stage values and existing type checks.
- IT quotation cases use `lead_id` (stable fixture Lead ID) plus the existing case fields. Each Lead ID must map to one fixture Deal; native Lead and Deal names are resolved by verified email and linked Deal. Multiple cases may have the same kind, with unique Lead IDs. The shipped manufacturing case file retains its legacy `CRM-LEAD-…` and `CRM-DEAL-…` mapping through a narrow adapter. Existing full/partial order, pending, expired, lost and amendment validation remains.
- Native setup now runs only during explicit apply, after complete fixture and cohort checks. Install continues to sync customizations, dashboards and the owner role, and prints profile commands. A fresh preview explains that native company setup is deferred. The existing site-wide lock, transaction boundary, ownership fingerprints, backup and cleanup confirmation remain. Mixed cohorts block import and tracked cleanup; cleanup still deletes only tracked records.
- Changed files: `README.md`, `demo_data/profiles.py`, `seed.py`, `bootstrap.py`, `safety.py`, `loader.py`, `deals.py`, `tasks.py`, `activities.py`, `quotations.py`, `quotation_tracking.py`, `sales_targets.py`, `cleanup.py`, `test_profiles.py` and this report. The supplied task document was also included by the commit runner. No fixture, workbook, query, access policy or core app file changed.

## CLI and verification

```bash
bench --site manufacturing.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"dry_run": False}'
bench --site manufacturing.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "manufacturing", "dry_run": False}'
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services"}'
bench --site it-services.localhost execute yob_crm_dashboard.demo_data.seed.run --kwargs '{"profile": "it_services", "dry_run": False}'
```

Bench's installed parser accepts Python boolean `False` in `--kwargs`. The IT commands are documented as unavailable until ITS02 ships all required files.

The 11 manufacturing fixture hashes are unchanged as a set: SHA-256 manifest digest before/after `74dc009e10c94e1e879c1b8aeb49da8c3d91e712233189fc3728f840ccb1ee52`. The 14 workbook hashes are unchanged as a set: before/after `54cc4cd0cfd346adc903b9adf9da43d1199a1974113980e8848a64ad3ab5e21d`. Each manifest digest hashes sorted path names and each file's SHA-256 digest.

The workbook audit found a real IT incompatibility in `yob_sales_conversion.json`: two expressions enumerate the five manufacturing stage names, and its text describes manufacturing stage pairs. This workbook was left unchanged under the frozen workbook contract. ITS03 should review the IT conversion view before claiming all dashboards work for IT.

Local evidence: the existing 31 Python unit tests and seven added profile tests pass; isolated IT fixtures test selection, stable case references, variable row counts, missing files, malformed references, path rejection, retained-user cohort conflict and mixed-cohort cleanup blocking. `compileall` and `git diff --check` pass. Black was run on changed Python, then leading indentation was normalized to the repository's configured tab style; this produces a Black-versus-Ruff formatter conflict. Ruff is not installed as a bench Python module, but the repository pre-commit cache provided it. The commit hook passed its import sorter, linter and formatter after formatting task-owned Python files; no dependencies were installed. No site was installed, migrated, seeded or cleaned. Actual fresh-site setup, IT transactions and all dashboard behavior remain unverified for ITS03. No services or temporary fixtures remain.

Local implementation commit: `007b6ef` (`refactor: support industry-specific demo profiles`). This report correction follows in a separate commit; its hash is reported in the final handoff.
