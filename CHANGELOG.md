# Changelog

All notable changes to CEDON are recorded here.

## [Unreleased]

### Added
- Add a stateless multi-scenario comparison API and dashboard flow with ranked summaries for two to five dispatch configurations and downloadable comparison CSV.
- Add an optional responsive FastAPI dashboard and versioned dispatch API backed by the existing Python engine.
- Add bounded CSV uploads, temporary-file cleanup, bearer-token production authentication, host validation, security headers, and concurrent-dispatch limits.
- Add a non-root Docker image, hardened Compose profile, health endpoint, deployment and user guides, and container smoke tests.
- Extend CI to test the optional web layer across the supported Python matrix and build/smoke-test the container; update GitHub Actions to current Node 24 releases.

### Fixed
- Reject CSV records with surplus or missing cells consistently in the Python and C++ readers.
- Validate direct Python API object and numeric input types before running the dispatch model, returning domain-specific errors instead of leaking low-level type exceptions.

### Added
- Regression tests for malformed CSV row widths, Python API runtime types and CLI input/output path collisions.
- Cross-language rejection parity and native CTest coverage for malformed CSV row widths.

## [1.1.1] - 2026-12-22

### Fixed
- Enforced ISO 8601 timestamp and timezone consistency for direct Python API callers, not only CSV loading.
- Normalized CSV header whitespace consistently across Python and C++ and added UTF-8 BOM support to the C++ reader.
- Rejected equivalent duplicate timestamp instants even when written with different UTC notation.
- Used weak canonical path comparison in C++ to reject output paths that alias the input through symbolic links or normalized path segments.
- Detected arithmetic overflow in interval energy, battery state, grid demand, cost and summary calculations rather than emitting invalid numeric output.

### Added
- Regression coverage for BOM/padded headers, duplicate timestamp instants, direct API validation, C++ input/output collision and arithmetic overflow.
- Cross-language rejection parity checks for duplicate-instant and overflow inputs.

### Notes
- The dispatch remains a deterministic heuristic, not a globally optimal solver.
- Bundled city data remains synthetic.

## [1.1.0] - 2026-12-22

### Added
- Pro-rata allocation of city-wide off-peak charging headroom across eligible zones, removing zone-name ordering bias.
- Aggregate battery capacity, initial/final stored energy and equivalent full-cycle metrics in the city summary.
- A dedicated multi-zone charging fairness scenario.
- Automated Python/C++ parity checks for interval dispatch rows and summary metrics across sample and fairness scenarios.
- A post-CI release workflow that preserves the original state with a backup tag and publishes a versioned GitHub release.

### Improved
- City interval processing is performed as a batch so all eligible zones share the available headroom fairly.
- CI now checks the native/Python implementations agree on representative scenarios.

### Notes
- The dispatch remains a deterministic planning heuristic, not a globally optimal solver.
- Sample data remains synthetic and does not represent a real city or utility.

## [1.0.0] - 2026-12-22

### Added
- Python package and command-line interface for multi-zone city energy dispatch.
- C++17 command-line implementation with CMake build and CTest checks.
- Validated interval CSV contract, battery state and power limits, tariff quantiles, renewable-surplus charging, peak-load discharge, and city-wide charging headroom.
- Dispatch CSV and JSON city-summary outputs.
- Synthetic two-zone example data and invalid-input fixtures.
- Unit and command-line test suites and GitHub Actions CI for Python 3.10–3.13, C++17, CTest and Ruff.
- Architecture, input-contract, operations, security and project progress documentation.

### Notes
- The dispatch strategy is a deterministic heuristic, not a globally optimal solver.
- The included sample data is synthetic and does not represent a real city or utility.
- No hosted deployment target, production integration, license change or external runtime service was introduced.
