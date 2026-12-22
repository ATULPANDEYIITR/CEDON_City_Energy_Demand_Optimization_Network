# CEDON v1.1.1

Released: 2026-12-22

## Highlights

- Direct Python API callers receive the same ISO 8601 and timezone validation as CSV users.
- Python and C++ normalize whitespace-padded CSV headers and accept UTF-8 BOM files.
- Duplicate timestamp instants are detected even when written as equivalent UTC values such as Z and +00:00.
- The C++ CLI protects against output paths that resolve to the input file.
- Arithmetic overflow in energy, battery, cost and city aggregation calculations is rejected with explicit errors.

## Verification

GitHub Actions verifies:
- Python package installation, CLI smoke test and unit tests on Python 3.10, 3.11, 3.12 and 3.13.
- Ruff lint.
- C++17 release build and CTest, including the new validation and collision cases.
- Python/C++ parity for valid sample, fairness and BOM-header scenarios.
- Python/C++ matching rejection behavior for equivalent duplicate timestamps and arithmetic overflow.

## Scope and limitations

CEDON remains an offline command-line planning and education tool. The dispatch algorithm is a deterministic heuristic, not a globally optimal solver. The bundled data is synthetic. It is not a forecasting product, utility control system, or certified operational tool.

Previous release: [CEDON v1.1.0](https://github.com/ATULPANDEYIITR/CEDON_City_Energy_Demand_Optimization_Network/releases/tag/v1.1.0).
