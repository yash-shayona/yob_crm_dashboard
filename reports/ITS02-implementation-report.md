# ITS02 implementation report

## Baseline and scope

Branch `main`, starting HEAD `babbabc7622866145b02df198ba9861ad7ed339f` (ITS01 report correction), following ITS01 implementation `007b6ef20a483ebf5016e9c4b18426a42a12b5e6`.
Initially no tracked changes; task document, its Zone.Identifier companion, supplied bundle directory and destination `it_services/` were untracked. The destination already held exactly the 11 supplied JSONs. Each SHA-256 matched `validation-summary.json` before implementation, so no copy, overwrite or regeneration was necessary. The task document is included unchanged; bundle support files were used for verification and excluded from the commit. The Zone.Identifier companion is excluded.

Installed bench source versions: Frappe 16.65.0, ERPNext 16.63.0, CRM 16.8.0, Insights 3.52.1, India Compliance 16.12.0, this app 0.0.1. Versions were read from local package sources; no site configuration or installed-site records were queried.

## Changes and exact files

- `README.md`: IT fixture availability, expected counts, preview/apply commands and explicit ITS03 limitations.
- `docs/tasks/ITS02-integrate-existing-data.md`: supplied implementation instructions, unchanged.
- `yob_crm_dashboard/demo_data/profiles.py`: profile-specific proposal label and eligible open/ongoing quotation stages.
- `yob_crm_dashboard/demo_data/quotations.py`: profile-aware ordinary quotation eligibility and proposal history.
- `yob_crm_dashboard/demo_data/quotation_tracking.py`: profile-aware history and dynamic plan counts (IT 38 cases / 40 quotations / 30 orders; manufacturing 8 / 9 / 2).
- `yob_crm_dashboard/demo_data/bootstrap.py`: installation message reflects required IT fixture file availability.
- `yob_crm_dashboard/demo_data/test_quotation_profiles.py`: six read-only regressions covering both profiles, eligible/ineligible stages, missing/wrong-label/undated/future history, expired quotation boundaries, tracking date validation, fixture counts, exact fixture hashes and installation messaging.
- The 11 fixture paths listed below, under `yob_crm_dashboard/demo_data/it_services/`.
- `reports/ITS02-implementation-report.md`: this report.

Reviewed supplied `importer-compatibility.patch`; `git apply --check` passed against starting HEAD and the patch was applied. Final differences from the supplied patch are formatter-only. No import transaction, validation, ownership, cleanup, UI, DocType, site configuration, dashboard or manufacturing data behavior was changed beyond the requested profile compatibility. Full imports retain their unlimited activity path; the legacy limited preview cap remains untouched.

## Verification

Commands executed from the app root:

```bash
git apply --check yob_crm_dashboard/demo_data/ITS02-it-services-demo/importer-compatibility.patch
PYTHONDONTWRITEBYTECODE=1 /home/frappe/frappe-bench/env/bin/python -m unittest discover -s yob_crm_dashboard/demo_data -t . -p 'test_*.py'
/home/frappe/.cache/pre-commit/repoymllhsk1/py_env-python3.14/bin/ruff check yob_crm_dashboard/demo_data/{profiles,quotations,quotation_tracking,bootstrap,test_quotation_profiles}.py
/home/frappe/.cache/pre-commit/repoymllhsk1/py_env-python3.14/bin/ruff format --check yob_crm_dashboard/demo_data/{profiles,quotations,quotation_tracking,bootstrap,test_quotation_profiles}.py
git diff --check
```

Results: all 38 existing tests passed after the patch; all 44 tests passed after adding six regressions and final formatting. Ruff lint/import and formatting checks passed for all five touched Python files. `git diff --check` passed.

Actual native source loader validation was also executed directly with the bench Python: `from yob_crm_dashboard.demo_data import profiles; profiles.validate('it_services')`. It passed without initializing or connecting a site. The permanent regression repeats validation with a database mock that has no supported attributes, guarding against accidental database access.

The supplied offline validator was run with Python 3 in a task-owned TemporaryDirectory containing byte-for-byte fixture copies and the original validator (its relative layout expects an adjacent `it_services/`). It passed 6,745 checks; its complete parsed output equaled the supplied `validation-summary.json`. Temporary validator files were automatically removed. This supplements native source tests; it does not prove a successful native document import.

Black was run on all five touched Python files. Its initial multi-process run hit a sandbox worker socket restriction; the approved retry with `--workers 1` succeeded. Black's spaces/line wrapping conflict with repository Ruff tab/110-column formatting. Ruff import sorting and formatting restored the configured repository style; final production source diffs are narrowly scoped. No formatter/dependency was installed or upgraded.

README CLI syntax was verified against `seed.run(dry_run=True, hsn_codes=None, profile="manufacturing")` and installed `frappe/commands/utils.py:execute`, which evaluates `--kwargs` as a Python expression and accepts `False`. Site preview/apply commands were **not executed**.

## Fixture integrity

All 11 JSON bytes match the supplied SHA-256 manifest before and after implementation. Exactly these files are present in the fixture directory:

| File | SHA-256 |
|---|---|
| `activities.json` | `a45687e027e63c0e91a3e55581569cc177c1b1784f7fd8f92a0d516e86aa67c1` |
| `deals.json` | `932a4a7475d80dc57491f4d76a2d393440f81ae3ca658f77dfdbce2970cd9f8a` |
| `leads.json` | `06826770b5d4846cbbea943be437e38a59264102ec9626906053202c6d70f481` |
| `masters.json` | `37283d79051e8f534df5e8745772986004107589abcd1fb3f6c3dae2a7689349` |
| `organizations.json` | `1a8feb12fdeaf058688fca7e9496410db3838faa6da31013296407e6fb101246` |
| `products.json` | `52baaff97484a293798535d659223df85866dc62a29752883667968fe6ba3b2d` |
| `quotation_tracking.json` | `d59d8dacb55349cd084b82e050eaff90a4eb496b6672c7bab2ebe0422ad51e81` |
| `quotations.json` | `56bd357bb7f6e9a9ca7d6471021f6f3e4d689f8259c4df9ff715121d12d69687` |
| `sales_targets.json` | `7f27c4c89e84ed59b8b00cc5ccc2e0554af285a5c96956bcfe8a212108cce34b` |
| `tasks.json` | `1880314d8ece71cba9581eab45ce48cfa1010367cd36aedf528e1c6de5cca804` |
| `users.json` | `82ac2e4d2c4bab9b54c00d4024e15840578d48b833f2f738922b67c5d621e8d3` |

## Preserved manufacturing and dashboards

All 11 manufacturing fixtures and 14 workbook JSONs match the starting checkout **and** ITS01 commit `007b6ef` byte-for-byte. Below are the before/after hashes (identical). Manifest digest algorithm here is SHA-256 over sorted `path:sha256\n` entries, using repo-relative paths:

- Manufacturing: `53c22826c8c20b80cf9fd582c8acbf98faeffe1a8eaf244f50ac8dde3aeef29e`.
- Workbooks: `da73caa7573bc0c9ce87c079cd52ef85ce5e7339a8f1c643539c4640bd50fe78`.

These manifest digests use an explicitly stated serialization and should not be compared with older reports using a different serialization. Individual file hashes follow:

| Preserved path | SHA-256 before / after |
|---|---|
| `yob_crm_dashboard/demo_data/manufacturing/activities.json` | `2adb2bb27df99c0c0320f1d2eee4be92ed4395fe3e8571b916206e511682ca92` |
| `yob_crm_dashboard/demo_data/manufacturing/deals.json` | `e3036f7d2ced044e918af23daca0d7a6c9c3174098b33ac48e3adea05b1af153` |
| `yob_crm_dashboard/demo_data/manufacturing/leads.json` | `d868dbb718ba6bbf2ef71e699c2621d9d220789eb09ccf2d75e4cfc7949c135e` |
| `yob_crm_dashboard/demo_data/manufacturing/masters.json` | `ebc0f11a8a45e1efc900344f1485e9f07a7181938eb0e55ccf90d75ec73f3787` |
| `yob_crm_dashboard/demo_data/manufacturing/organizations.json` | `257a801f9587e32bb216cbb71c27d4d69a4e016ebbabcd08e4f4578008fac625` |
| `yob_crm_dashboard/demo_data/manufacturing/products.json` | `2e077effc03bc372ea9b760e3b1552cb52c5270f6968bd4fe4e3661b8c3e1369` |
| `yob_crm_dashboard/demo_data/manufacturing/quotation_tracking.json` | `fc2ff44daba26a17ec719f8286f7b2584f4409935b052ecce12b9d70000d6ba9` |
| `yob_crm_dashboard/demo_data/manufacturing/quotations.json` | `75ff907c0ef22320723ca58d4f84547141a8ed3d408f97077194428e6859b33d` |
| `yob_crm_dashboard/demo_data/manufacturing/sales_targets.json` | `809debb006dc4858d22403c899a0fe6225a09c98993b9385971fc3d924a23d41` |
| `yob_crm_dashboard/demo_data/manufacturing/tasks.json` | `34ec4f627787c1ddc1a9cb4e0093a08f6e026b04e7b534ee6b0c74c5ea837c2d` |
| `yob_crm_dashboard/demo_data/manufacturing/users.json` | `424255782e111f65432317c77b167f16069714ffebd76c8aaaa6bb7453cf9450` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_business_owner/yob_business_owner.json` | `27e0ef448b3e166f22bc6c90a7a30aa0e9c214f85d9b72b0479a18eabc959637` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_follow_up/yob_follow_up.json` | `2cbdd36ec7a7cf5b2088084543dccff7007a9f3783f85ce050834919e1469280` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lead_source/yob_lead_source.json` | `c9b658eea877042e113c423a4333eefbe663c9dd152817cb5f011e0b1332a651` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_lost_opportunity/yob_lost_opportunity.json` | `3320e45e8a8374b005175531b4632dd7748b59e30133d7903daec083c2cf18b3` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_product_performance/yob_product_performance.json` | `8e975a023552ce3a42b1b7da74c62da28088206c6ffc4f9f1071edf6c1b72982` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_quotation_tracking/yob_quotation_tracking.json` | `9f359d4390c8ba7dee77a98cf37486ee2dd0f117590bcfaf08dabda0d68efeda` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_revenue_at_risk/yob_revenue_at_risk.json` | `5edb211dc4c8238a3d16230101079b62463903c7a975d4b2eaa62dad1c5c9b3d` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_activity/yob_sales_activity.json` | `45297cc9dc07ce9a71845d4ba32838710ce811aae32adaa348b965cc947871be` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_ageing/yob_sales_ageing.json` | `6acda49d260cbeae78f902911926687578658c2af63a954f19f84782da677509` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_conversion/yob_sales_conversion.json` | `56381f82ac28a86e773b68d5a86e74ea3fa5e50d934e434cbae0bbc14629fa98` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_forecast/yob_sales_forecast.json` | `8d5b1af313aadccec79058a6ef36e43669ea0eae5624585d8bb1d9cf1f57cef0` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_performance/yob_sales_performance.json` | `62d507f6f93e7bc66f496d8bd6409480a0e3b510ab0ea5ddff8c1655142d39b2` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_pipeline/yob_sales_pipeline.json` | `039b69043fbb3b17a16c58dd196d7093b0b82172bdafaae7bf5746a3ff51896e` |
| `yob_crm_dashboard/yob_crm_dashboard/insights_workbook/yob_sales_target/yob_sales_target.json` | `d78fe94a9fecbfacffa0e6ea48a91877871e24d4ef14a97894363fe76d98620e` |

## Native-live status, deviations and handoff

Implementation is locally verified, pending reviewer acceptance. No site was created, installed, migrated, seeded, cleaned or configured. No live business data was read or written. No production tests, builds or services were run. No task-owned background processes remain; no user-owned processes were stopped. The supplied support bundle was excluded from the implementation commit. A post-commit workspace check found that untracked bundle and the Zone.Identifier companion were no longer present; no removal command was issued for those supplied paths. The committed regression retains every supplied fixture digest, and this report retains the verified summary results. The temporary pre-change hash manifest is removed after reporting.

No local test blockers remain. The pre-existing fixture destination made copying unnecessary; the validator required a temporary adjacent-directory layout; formatter differences are documented above. D09 conversion still uses manufacturing-specific stage expressions, unchanged by this task. ITS03 requires owner-authorized dedicated fresh IT site import, native graph/count and repeat-apply verification, D09 compatibility review, all 14 dashboard checks and direct-access permission checks for owner, manager and salesperson. Local tests do not establish these live outcomes.

The required local implementation commit uses message `feat: integrate supplied IT services demo fixtures`; its actual hash is returned in the final handoff because a commit cannot include its own hash. No push is authorized or performed.
