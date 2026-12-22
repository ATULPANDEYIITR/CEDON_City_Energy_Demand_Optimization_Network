# Changelog

All notable changes to CEDON are recorded here.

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
