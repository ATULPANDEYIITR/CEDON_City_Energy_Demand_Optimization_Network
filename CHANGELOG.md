# Changelog

All notable changes to CEDON are recorded here.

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
