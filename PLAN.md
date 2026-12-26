# CEDON implementation plan

## Purpose

Deliver a dependable, auditable command-line planning tool for city-scale electricity demand and battery dispatch. The repository name is interpreted as a multi-zone energy demand optimization project. The implementation remains a local/offline planning application and does not add unrelated web, database, forecasting, or grid-control features.

## Definition of done

- [x] Define a documented interval-level CSV input contract.
- [x] Validate required fields, numeric bounds, timestamps, timezone consistency, aligned zone intervals, and fixed per-zone battery configuration.
- [x] Apply equivalent timestamp, timezone and duplicate-instant validation to direct Python API callers.
- [x] Accept UTF-8 BOM and padded header names consistently in Python and C++.
- [x] Protect the C++ CLI from input/output path aliases and test the guard.
- [x] Reject arithmetic overflow from extreme but individually finite inputs.
- [x] Reject overflow in the derived cost-savings percentage.
- [x] Compare Python and C++ rejection behavior on invalid duplicate-instant and overflow fixtures.
- [x] Implement multi-zone renewable and battery dispatch with battery capacity, power and efficiency constraints.
- [x] Prevent low-price grid charging from increasing the modeled city peak above its baseline.
- [x] Allocate shared city charging headroom pro rata across eligible zones.
- [x] Report aggregate battery capacity, initial/final state of charge and equivalent full cycles.
- [x] Produce dispatch-level CSV and city-summary JSON outputs.
- [x] Provide both Python and C++17 command-line implementations.
- [x] Add unit, CLI and native CTest coverage for core behavior and invalid inputs.
- [x] Compare Python and C++ summary metrics and dispatch rows on the sample and fairness scenarios.
- [x] Add CI for supported Python versions, C++ build/tests and lint.
- [x] Document installation, configuration, use, architecture, limitations, security and troubleshooting.
- [x] Keep generated reports, build outputs, local environments and secrets out of version control.
- [x] Verify a fresh GitHub-hosted Actions checkout against the README workflow: the runner checked out the branch, installed the Python package, ran the installed CLI, executed tests and the sample scenario, and built/tested C++17. A direct clone from the local execution container was unavailable because its DNS could not resolve GitHub.
- [x] Confirm the GitHub Actions workflow passes on the pushed default branch, including package installation, CLI smoke test, the Python 3.10–3.13 matrix, Ruff, C++ build and CTest.
- [x] Create backup-before-agent tag at the untouched original commit.
- [x] Create v1.1.0 tag at the CI-tested release commit and publish the GitHub Release.
- [x] Verify the post-CI release workflow and final v1.1.0 release metadata.
- [x] Publish and verify the v1.1.1 patch release after the release commit CI checks pass.

## Prioritized milestones

### M1 — Safe baseline and repository assessment
Preserve the initial commit, inspect all source and repository metadata, and record the starting limitations.

### M2 — Core energy dispatch
Implement input validation, a deterministic dispatch model, battery accounting, multi-zone city aggregation and outputs in Python and C++17.

### M3 — Verification and automation
Add repeatable Python and CTest suites, cross-language sample comparison, packaging metadata, secure ignore rules and GitHub Actions checks.

### M4 — Operator documentation
Document the data contract, algorithm, assumptions, limitations, local setup, troubleshooting and project status.

### M5 — Final repository verification
Re-read the pushed tree, inspect workflow results, and resolve any failures. Fresh network cloning and Git tags remain dependent on unavailable environment or connector capabilities.

## Design decisions

- **Offline first:** no API keys, external data services, cloud services or runtime dependencies are needed.
- **Synthetic sample:** a small deterministic fixture demonstrates the workflow without implying access to real utility data.
- **Transparent heuristic:** explainable quantile-based rules are appropriate for an initial planning engine. The documentation avoids claiming a mathematical optimum.
- **Aligned intervals:** city peak calculations require the same interval set in every zone.
- **Conservative charging:** city-wide headroom caps grid charging to avoid increasing the baseline peak.
- **No deployment invention:** this repository is a CLI application with no existing hosted service configuration; no paid or unrelated platform was added.


## M6 — Scenario comparison workflow

- [x] Add a bounded, authenticated comparison API accepting two to five named dispatch configurations against one validated CSV dataset.
- [x] Reuse the existing dispatch engine and validate request schema, numeric ranges, unique scenario names, dataset bytes, row ceiling and concurrency.
- [x] Return ranked scenario summaries without persisting input data or duplicating interval CSV exports.
- [x] Add browser presets for current, conservative and wider-price-spread settings, plus a downloadable comparison summary.
- [x] Add API regression tests, production container smoke coverage, and operator documentation.
- [ ] Verify the full Python, Ruff, JavaScript, C++ parity and Docker CI matrix on the new commit.
