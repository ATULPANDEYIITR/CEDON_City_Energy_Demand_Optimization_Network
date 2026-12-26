# CEDON: City Energy Demand Optimization Network

CEDON is a lightweight city-scale energy dispatch toolkit. It reads interval-level electricity demand, renewable generation, tariff and battery data for multiple city zones. It produces a transparent battery-dispatch schedule and a machine-readable summary so planners can compare a baseline against a heuristic operating scenario.

**Status:** 1.1.1 with an unreleased browser/API milestone  
**Languages:** Python 3.10+, C++17, optional FastAPI web application  
**Runtime dependencies:** The CLI/core uses only the Python standard library. The optional browser application uses FastAPI and Uvicorn; the native executable requires C++17 and CMake 3.20+.

> The included dataset is synthetic. CEDON is a planning and educational tool, not a utility control system, forecasting product, certified optimizer, or substitute for engineering review. Do not connect it directly to operational grid equipment.

## Capabilities

- Validates interval CSV row widths, BOM/header formatting, timestamps and duplicate instants, units, finite numeric inputs, and per-zone battery settings in both command-line and direct Python API use.
- Models several zones against one city-wide interval timeline.
- Uses renewable surplus to charge batteries and dispatches storage during selected high-price or high-net-load intervals.
- Uses a transparent price-quantile heuristic for low-price grid charging, with city-wide charging headroom so modeled charging does not raise the city peak above its baseline.
- Enforces battery capacity, charge/discharge power, and energy accounting through a configurable one-way efficiency.
- Exports interval-level dispatch results as CSV and city-level metrics as JSON.
- Provides equivalent Python and C++17 command-line implementations.
- Includes an optional responsive browser dashboard and versioned REST API using the same Python engine.
- Runs uploaded CSV scenarios in temporary storage, protects dispatch requests with bearer-token authentication in production, bounds upload size, CSV rows and concurrent requests, and exports interval results.
- Provides stateless comparison of two to five dispatch configurations over one validated dataset, with ranked summary metrics and a downloadable comparison report.
- Provides a non-root Docker image, hardened Docker Compose deployment profile, health endpoint, and container smoke tests.
- Includes Python engine/API tests, native build, CTest, cross-language parity, lint, and container checks in GitHub Actions.

## Quick start: Python

Python 3.10 or later is required. The application uses only the Python standard library.

From the repository root:

~~~bash
python -m pip install .
python -m cedon --input examples/city_load.csv --output build/dispatch-results.csv --report build/summary.json
~~~

The same command is available through the source launcher:

~~~bash
python main.py --input examples/city_load.csv --output build/dispatch-results.csv --report build/summary.json
~~~

On Windows PowerShell, use py when python is not on PATH:

~~~powershell
py -m pip install .
py -m cedon --input examples/city_load.csv --output build/dispatch-results.csv --report build/summary.json
~~~

The command prints a JSON summary to standard output. The dispatch CSV contains one row per input zone and interval, with baseline and optimized grid import, export, battery charge/discharge, state of charge, and interval cost.

## Browser application (optional)

The web interface is an optional layer over the existing Python engine. It does not change the CLI or C++ implementation. Python 3.10+ is supported by the optional dependency compatibility range.

Install and start locally:

~~~bash
python -m pip install '.[web]'
python -m uvicorn cedon.web:app --host 127.0.0.1 --port 8000
~~~

Open http://127.0.0.1:8000, choose a CSV, adjust the dispatch settings, and run the scenario. The dashboard shows cost and peak metrics, an aggregated grid-import profile, an interval preview, and a CSV download. **Compare three dispatch settings** evaluates the current form values plus two named presets against the same dataset and produces a ranked summary CSV. Local development permits unauthenticated requests unless CEDON_API_TOKEN is configured. Production mode requires a strong token and an explicit host allowlist.

The API includes `POST /api/v1/compare` for bounded comparison requests containing two to five named configurations and one CSV dataset. The result ranks configurations by modeled optimized cost and returns summary metrics without persisting uploads. The API is documented at /docs in development mode. Production mode disables interactive API documentation. See the browser [user guide](docs/user-guide.md) and [deployment guide](docs/deployment.md).

## Native C++17 build

Requirements: CMake 3.20+ and a compiler with C++17 support.

~~~bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
~~~

Run the native program:

~~~bash
./build/cedon_cpp --input examples/city_load.csv --output build/cpp-dispatch-results.csv
~~~

On Windows, the executable is normally build\\Release\\cedon_cpp.exe with a multi-configuration generator, or build\\cedon_cpp.exe with a single-configuration generator.

## Input data

Input is UTF-8 CSV with one row per zone and timestamp. The header must contain these columns:

| Column | Unit | Meaning |
|---|---:|---|
| timestamp | ISO 8601 | Interval start. Keep one consistent timezone convention across the file. |
| zone | text | Stable city-zone identifier. |
| demand_kw | kW | Zone electricity demand during the interval. |
| renewable_kw | kW | Renewable generation available in the zone. |
| price_per_kwh | tariff units/kWh | Import tariff for the interval. Use one consistent currency/tariff unit. |
| battery_capacity_kwh | kWh | Installed usable battery energy capacity. |
| battery_initial_soc_kwh | kWh | Battery state of charge at the start of the horizon. |
| battery_max_charge_kw | kW | Maximum battery charging power. |
| battery_max_discharge_kw | kW | Maximum battery discharging power. |

Every zone must contain the same set of timestamps. A zone's battery configuration must remain constant across its rows. Numeric inputs must be finite and non-negative, and initial state of charge cannot exceed capacity. Use UTC timestamps ending in Z where possible. See the [data contract](docs/data-contract.md) for examples and validation details.

## Configuration

The CLI is configured through command-line options and does not require credentials, a database, or external services. The optional web application uses environment variables for its token, host allowlist, upload limit, and concurrency limit; see the [deployment guide](docs/deployment.md).

| Option | Default | Description |
|---|---:|---|
| --input | required | Input interval CSV. |
| --output | required | Dispatch results CSV. It must not overwrite the input. |
| --report | none | Optional city summary JSON path. It must differ from input and output. |
| --interval-hours | 1.0 | Duration represented by each input row, in hours. |
| --charge-quantile | 0.35 | Low-price quantile that enables grid charging. |
| --discharge-quantile | 0.65 | High-price quantile that enables tariff-driven discharge. |
| --peak-quantile | 0.75 | Per-zone net-load quantile that triggers peak discharge. |
| --efficiency | 0.95 | One-way charging/discharging efficiency, from above zero through one. |

The charge quantile must be lower than the discharge quantile. Quantiles must be between zero and one. Intervals with a flat/overlapping tariff signal are not grid-charged on price alone. Renewable-surplus charging can still occur. A battery may discharge on a peak-load signal independently of tariff.

## Optimization method and interpretation

CEDON applies a deterministic, rule-based dispatch heuristic independently to each zone while tracking city-wide grid import by timestamp. It is not a mathematical proof of a global or cost-optimal dispatch solution.

For each zone, CEDON derives low and high tariff thresholds and a net-load peak threshold from the supplied horizon. Renewable surplus is used to charge storage first. On a low-price interval, grid charging is considered only when the tariff signals are distinct. City-wide headroom is allocated pro rata across eligible zones, removing alphabetical zone priority and ensuring the resulting city import does not exceed the baseline city peak for that interval. The summary also reports aggregate battery capacity, initial/final stored energy and equivalent full cycles (discharged energy divided by total installed battery energy capacity). At a high-price or high-load interval, stored energy may be discharged subject to battery state, power and efficiency limits.

The baseline comparison assumes renewable generation offsets demand within the same zone and interval, without battery dispatch. Exported energy is reported but is not credited financially. The tariff is treated as a simple import price; demand charges, time-varying export compensation, taxes, network constraints, battery degradation, degradation costs, reserve requirements and forecast uncertainty are not modeled.

## Outputs

The dispatch CSV retains the input fields and adds:
- baseline_grid_import_kw, grid_import_kw, and grid_export_kw.
- battery_charge_kw, battery_discharge_kw, and state_of_charge_kwh.
- baseline_cost and optimized_cost for the interval.

The optional JSON report includes zone and interval counts, baseline and optimized grid energy, renewable generation, battery energy flow, baseline and optimized cost, estimated savings, baseline and optimized city peak grid demand, total installed battery energy capacity, initial and final battery state of charge, and equivalent full cycles (total discharged energy divided by total installed capacity).

Results are written atomically by the Python CLI so a failed write does not leave a partially written output file. The C++ executable reports an error and returns a non-zero exit code for invalid input or file failures.

## Architecture

- cedon/engine.py: data models, CSV contract validation, dispatch heuristic and city summary.
- cedon/cli.py: command-line parsing and CSV/JSON output.
- main.py and cedon/__main__.py: application entry points.
- main.cpp: dependency-free C++17 implementation.
- examples/: synthetic sample and invalid-input fixtures.
- tests/: Python engine and CLI tests.
- CMakeLists.txt: native build and CTest configuration.
- .github/workflows/ci.yml: Python version matrix, native build/tests, and lint.

See [architecture notes](docs/architecture.md) for the data flow and algorithm boundaries. The web layer is an adapter over the same validated Python engine; it does not duplicate optimization logic.

## Testing and continuous integration

Run the Python test suite:

~~~bash
python -m unittest discover -s tests -v
~~~

Run the C++ checks using the native build steps above. GitHub Actions runs Python engine/API tests on Python 3.10, 3.11, 3.12 and 3.13, builds the C++17 executable, runs CTest, checks Python/C++ parity, runs Ruff, builds the Docker image, and performs a container HTTP smoke test.

## Deployment and operations

CEDON can be used as a zero-dependency CLI or deployed as a stateless browser/API container. Dockerfile and compose.yaml provide a non-root runtime, read-only container filesystem, bounded temporary storage, restricted host binding, health checks, and production bearer-token enforcement. Compose binds to loopback by default; put a TLS-terminating reverse proxy in front before allowing remote access. No database or persistent data volume is required. See the [deployment guide](docs/deployment.md) for local Docker, production settings, operational checks, and recovery guidance.

The web interface is a planning application, not an operational grid control service. Do not expose it publicly without TLS, a strong secret, a correct host allowlist, and network access controls. Do not send sensitive utility data unless the deployment and data-handling controls have been independently approved.

## Troubleshooting

- Missing required column: use the exact header names listed in the input data table.
- Timestamp validation error: use valid ISO 8601 date-times and keep timezone awareness and offsets consistent.
- Zones are not aligned: provide every zone with the same interval timestamps; the city peak comparison requires aligned intervals.
- Battery configuration changes: provide fixed capacity, initial state of charge and charge/discharge power limits for each zone throughout one run.
- No grid charging appears: check that low and high tariff quantiles are distinct and that city-wide peak headroom and remaining battery capacity are available.
- No savings appear: the heuristic may not find a beneficial schedule for a flat tariff, low storage capacity, or the selected threshold settings. Results are not a guarantee of savings.
- Cannot write output: choose a writable destination and ensure the output path is not the input path.

## Project governance

See [CHANGELOG.md](CHANGELOG.md), [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [SECURITY.md](SECURITY.md). No license was added or changed by this project update.
