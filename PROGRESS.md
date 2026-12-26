# CEDON progress

Last updated: 2026-12-26

## Completed

- [x] Verified GitHub repository access; connected account has administrator and push permissions.
- [x] Confirmed main is the default branch and is not protected.
- [x] Preserved original commit f5ce59c9179390dcfb5cacfaa20d3885c0d2fe2a as branch backup-before-agent.
- [x] Inspected the initial README, all five source/configuration files, commit history, issues, pull requests, releases and repository rulesets.
- [x] Recorded the baseline: Python and C++ programs only printed initialization messages; no real optimization model, tests, package metadata or CI existed.
- [x] Implemented Python and C++17 multi-zone energy dispatch.
- [x] Added interval CSV validation, battery constraints, renewable-surplus charging, price-quantile dispatch, peak-load discharge, city peak headroom and report generation.
- [x] Added a synthetic 24-interval, two-zone example and invalid-input fixtures.
- [x] Added 24 Python tests and four CTest checks.
- [x] Added CMake, Python package metadata, GitHub Actions workflow, ignore rules, and a non-secret .env.example.
- [x] Extended CI to install the packaged Python project and exercise the installed console command on every Python version.
- [x] Added README, architecture, input contract, changelog, plan and security documentation.
- [x] Local baseline comparison: Python and C++ sample summaries agree within numerical tolerance.
- [x] Local validation: 24/24 Python tests passed; CTest 4/4 passed; C++ release build passed; Python bytecode compilation passed; package installation and installed CLI smoke check passed.
- [x] Remote CI passed on the final implementation/CI commit: Python 3.10–3.13 package install, CLI smoke, 24 tests and sample run; Ruff; C++17 build and all four CTest checks. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51082981388.
- [x] Follow-up improvement: pro-rata multi-zone grid-charge allocation, aggregate battery lifecycle metrics, a multi-zone fairness fixture, and cross-language output parity checks.
- [x] Follow-up CI verified the improved implementation: 27 Python tests on Python 3.10–3.13, Ruff, five CTest checks, native C++ build and numerical parity across Python and C++ sample/fairness scenarios. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51084725074.
- [x] Published version 1.1.0 with post-CI tag and release automation; both tags and the GitHub Release were read back and verified.
- [x] Local whitespace diff check and basic secret-pattern scan passed.
- [x] Pushed core feature, test/CI, documentation and Ruff remediation commits directly to main.

## Current repository commits

- d8d8b30121279087f6bf4fdd31019df0236bc97b — feat: implement city-scale energy dispatch engine
- abca9e4f14371fb1a110186fd5eaae6324f94dd7 — test: add validation and CI coverage
- a76cffd2e3aaf7857c71ad042471b63dd450decf — docs: document CEDON usage and engineering scope
- 4024d8583b073952496639527a579f0683ce5f7a — style: fix Ruff lint findings
- 0c0f1c1403dcb2289df6a6be175b7021da26c418 — style: correct standard-library import ordering
- ec370d64f97d6714fb99c9d1f31fadefee88edbc — docs: record implementation and CI remediation progress
- 26783684fa49f7e25ac397a957a44dcd3d6b2dbc — ci: verify installed Python package in workflow
- dcd75317a8ce866f3dab84e5c7ff822a98e091d5 — feat: share city charging headroom fairly across zones
- 9c8d9e0404cb3cd1db55fa16759327ff8030537b — chore(release): publish CEDON v1.1.0 and preserve backup tag
- b81ef966e37eeb9bbe4104dcab9bb2445135d23c — docs: record v1.1.0 release and backup tags
- 85cf4311be5cc16558c05615f85f867d2fd34b69 — fix(release): correct v1.1.0 release-note publishing
- 46675fdad3bef79f75baaf5d8aef93ccd2bdae5d — fix: harden timestamp and CSV input validation
- 5ecd63615b65597b7c369cd778ccbf32c7cbc0ca — fix: reject arithmetic overflow in energy dispatch
- bac63a8a7834f55386ad238c3fe2da291a3da862 — test: exercise representable energy-factor underflow
- a21c2e0016955db0b4581cb9940bf8eb5abbed97 — chore(release): prepare CEDON v1.1.1 safety hardening
- 61a105b1cee6d1f220e07ebfd62f596a01882863 — chore(release): publish CEDON v1.1.1 safety hardening

## Sample scenario (synthetic data only)

- 24 intervals across 2 zones.
- Baseline modeled cost: 9,048 tariff units.
- Heuristic dispatch cost: approximately 8,279.20 tariff units.
- Difference: approximately 8.50% lower modeled import cost (8.4969% before rounding).
- Baseline and optimized city peak: 202 kW.

These are reproducible outputs from the bundled example, not measured utility performance or a forecast.

## Pending / blocked

- [x] Confirmed the remote GitHub Actions run for commit 26783684fa49f7e25ac397a957a44dcd3d6b2dbc completed successfully across all Python, lint, C++ build and CTest jobs.
- [x] Verified a clean GitHub-hosted Actions checkout, package install, build, test and sample execution. A separate local git clone could not run because GitHub DNS resolution failed in the execution container.
- [x] Created Git tag `backup-before-agent` at the untouched original commit `f5ce59c9179390dcfb5cacfaa20d3885c0d2fe2a`.
- [x] Created Git tag `v1.1.0` at the CI-tested release commit `9c8d9e0404cb3cd1db55fa16759327ff8030537b`.
- [x] Published GitHub Release [CEDON v1.1.0](https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/releases/tag/v1.1.0); post-CI release automation completed successfully: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51085544888.
- [x] Refreshed the GitHub Release description with Markdown line breaks using the post-CI workflow. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51086281443.
- [x] Ruff lint passed in the GitHub Actions runner. A duplicate local Ruff installation was not possible because the local package index DNS was unavailable.
- [x] Final CI passed after the release-workflow corrections: all Python versions, Ruff, C++ build, five CTest checks and cross-language parity. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51086130411.

## Decisions and next steps

- Keep the project offline and CLI-based because the repository had no web service or deployment configuration.
- Do not claim global optimality; the dispatch is a transparent heuristic.
- Do not treat synthetic example performance as a real operational result.
- Keep zone dispatch independent of zone identifier ordering; city charging headroom is shared proportionally.
- The release workflow is gated on successful CI for a specifically named release commit; unrelated pushes do not create or move tags.
- No live deployment URL is applicable to the current command-line application.

## Follow-up hardening in progress

- [x] Normalize Python CSV headers consistently with the C++ reader and accept UTF-8 BOM input in both implementations.
- [x] Validate ISO 8601 timestamps and timezone consistency for direct Python API callers, not only CSV-loaded inputs.
- [x] Reject equivalent duplicate timestamp instants in Python and C++ (for example, the same UTC instant written with Z and +00:00).
- [x] Add C++ path resolution protection against output paths that alias the input through symbolic links.
- [x] Add regression coverage for BOM headers, equivalent timestamp duplicates, direct API timestamp validation and C++ input/output path collisions.
- [x] Run the expanded Python/C++ CI matrix and parity suite: 34 Python tests on Python 3.10–3.13, Ruff, C++17 build, nine CTest cases and valid/invalid cross-language parity. CI: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51088611529.

- [x] Added finite-range guards for interval energy conversions, battery state, costs, and city/summary aggregates in both Python and C++.
- [x] Added regression cases for finite inputs that overflow cost arithmetic and intervals too small for representable energy conversion.
- [x] Verify numerical-overflow hardening across all four Python versions and the C++ test/parity jobs. CI: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51088611529.

## CEDON 1.1.1 release preparation

- [x] Updated Python package, Python CLI, C++ CLI and CMake project versions to 1.1.1.
- [x] Added 1.1.1 changelog and release notes.
- [x] Extended parity checks to compare invalid-input rejection across both implementations.
- [x] Release candidate passed CI on commit a21c2e0016955db0b4581cb9940bf8eb5abbed97: 34 Python tests on Python 3.10–3.13, Ruff, C++17 build, nine CTest cases and valid/invalid Python/C++ parity. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51089014875.
- [x] Created Git tag `v1.1.1` at CI-passed release commit `61a105b1cee6d1f220e07ebfd62f596a01882863`.
- [x] Published GitHub Release [CEDON v1.1.1](https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/releases/tag/v1.1.1); publisher workflow passed: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51089627412.

## Final state

- [x] The `backup-before-agent` tag and branch both still point to the original commit `f5ce59c9179390dcfb5cacfaa20d3885c0d2fe2a`.
- [x] The `v1.1.0` tag remains on its original release commit.
- [x] The `v1.1.1` tag and GitHub Release point to the validated `61a105b1cee6d1f220e07ebfd62f596a01882863` release commit.
- [x] Release CI passed on Python 3.10–3.13, Ruff, C++17, nine CTest scenarios and valid/invalid Python/C++ parity. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51089322183.
- [x] Release publisher completed successfully. Run: https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/actions/runs/51089627412.


## 2026-12-26 — Browser/API scenario comparison increment

- [x] Confirmed the prior browser/API milestone passed Python 3.10–3.13, C++17 build/parity and Docker runtime smoke checks; identified one Ruff failure caused by an unused import in the container smoke test.
- [x] Added an authenticated \`POST /api/v1/compare\` endpoint for two to five named dispatch settings over one CSV dataset.
- [x] Reused the Python dispatch engine, loaded each dataset once, evaluated settings sequentially, and ranked results by modeled optimized import cost.
- [x] Enforced JSON request bounds, CSV byte limits, strict configuration fields, printable unique names, finite numeric bounds, charge/discharge quantile order, row limits, bearer authentication and the existing concurrency semaphore.
- [x] Added dashboard presets (current settings, conservative, wide price spread) and downloadable ranked comparison CSV.
- [x] Added API tests for ranked results, authentication, invalid/duplicate settings, scenario-count limits, row ceilings and busy-service responses.
- [x] Expanded the production container smoke test to exercise the comparison API and removed the unused Ruff import.
- [x] Updated README, architecture, browser guide, changelog and implementation plan.
- [ ] Confirm full CI on the new head before considering the milestone verified.
