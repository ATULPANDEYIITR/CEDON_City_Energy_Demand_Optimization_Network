# CEDON v1.1.0

Released: 2026-12-22

## Highlights

- Multi-zone off-peak battery charging headroom is shared pro rata across eligible city zones. The result no longer favors zones because of alphabetical identifiers.
- City summaries report total installed battery energy capacity, initial/final stored energy and equivalent full cycles.
- A two-zone fairness fixture protects the shared-headroom behavior.
- CI compares Python and C++ dispatch outputs and summary metrics on both the bundled city sample and the fairness scenario.
- The CI pipeline installs the Python package and validates the installed command on Python 3.10–3.13, runs Ruff, builds C++17 and executes CTest.

## Verification

The release candidate passed GitHub Actions on commit dcd75317a8ce866f3dab84e5c7ff822a98e091d5:
- Python test matrix and package/CLI checks.
- Ruff lint.
- C++17 native build.
- Five CTest scenarios.
- Python/C++ parity for sample and city fairness cases.

## Scope and limitations

CEDON remains an offline command-line planning and education tool. The dispatch algorithm is a deterministic heuristic, not a globally optimal solver. The bundled data is synthetic. It is not a forecasting product, utility control system, or certified operational tool.
