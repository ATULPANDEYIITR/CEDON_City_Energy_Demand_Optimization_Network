# Architecture

## Overview

CEDON has one validated energy-dispatch engine and three delivery surfaces:

- **Python core/CLI:** the reference implementation and zero-dependency local workflow.
- **C++17 CLI:** a dependency-free native implementation for batch execution.
- **Optional web application:** a FastAPI adapter and static browser dashboard over the existing Python engine.

The web layer adds no alternative dispatch algorithm. All scenarios use the same CSV validation and optimize_city implementation.

~~~text
                    +--------------------+
                    | Browser dashboard  |
                    +---------+----------+
                              |
                              v
                    +--------------------+
                    | FastAPI / REST API |
                    | bearer auth, limits|
                    +---------+----------+
                              |
                              v
+-----------+       +--------------------+       +------------------+
| Interval  +------>| Validated Python    +------>| Dispatch CSV     |
| CSV       |       | engine / optimizer  |       | Summary + chart  |
+-----------+       +--------------------+       +------------------+
                              ^
                              |
                    +---------+----------+
                    | Python CLI         |
                    +--------------------+

          C++17 CLI remains an equivalent native batch implementation.
~~~

## Processing stages

1. **Read and validate.** Confirm required columns, exact row widths, finite non-negative values, ISO 8601 timestamps, timezone consistency, duplicate instants, fixed per-zone battery configuration, and aligned city intervals.
2. **Establish baseline.** Compute each zone's net grid demand as the non-negative difference between demand and local renewable generation. Aggregate by timestamp to obtain the city baseline peak.
3. **Derive thresholds.** For each zone, compute low/high price quantiles and a peak net-load quantile from the supplied horizon.
4. **Dispatch storage.** Charge from renewable surplus first. Consider grid charging in lower-price intervals only where tariff quantiles are distinct. Allocate remaining city-wide peak headroom pro rata. Discharge on a distinct high-price or peak-load signal, bounded by demand and battery limits.
5. **Aggregate and export.** Calculate grid import/export, state of charge, interval cost, aggregate final stored energy and equivalent full cycles. Python writes files atomically.

## Web request lifecycle

- The browser submits the selected CSV as a raw text/csv request body and supplies dispatch settings as validated query parameters.
- The API checks the bearer token, content type, declared and streamed request size, and application concurrency limit.
- The CSV is written to a temporary directory, validated by load_intervals, dispatched by optimize_city, and exported with the same CSV writer used by the CLI.
- The temporary directory is removed after the response is prepared. No uploaded input or generated output is stored in a database or persistent volume.
- The response includes aggregate metrics, a time-series profile, a bounded row preview, and the full dispatch CSV for download.

The comparison endpoint POST /api/v1/compare accepts one bounded JSON request containing a CSV text payload and two to five named dispatch configurations. It validates every configuration, loads the CSV once, and evaluates configurations sequentially against the same immutable interval set. Only compact summaries are returned; full interval CSV output remains available through POST /api/v1/dispatch for a selected configuration. The comparison request uses the same authentication, per-worker concurrency reservation, row ceiling and temporary-storage policy as dispatch.

The liveness endpoint GET /api/v1/health is unauthenticated for container orchestration. The dispatch endpoint is bearer-token protected whenever CEDON_API_TOKEN is configured; production mode refuses to start without a token of at least 32 characters and a non-wildcard host allowlist. The browser stores the token only in the current page's memory.

## Deployment boundary

The Docker image uses Python 3.12, installs the optional web extra, runs as a non-root user, and binds the ASGI server to the container interface. The Compose profile binds the host port to loopback, uses a read-only root filesystem, provides a bounded temporary filesystem, drops Linux capabilities, and enables health checks. A public deployment must supply TLS termination, a trusted host allowlist, a strong token, resource limits, and network access policy at the platform or reverse-proxy layer.

## State and efficiency

For interval duration Δt hours and one-way efficiency η, charging input P_c changes stored energy by P_c × Δt × η. Discharging output P_d removes P_d × Δt / η from the battery. The implementation clamps state of charge to its configured usable capacity and never intentionally discharges beyond available energy or net demand.

## Constraints and limitations

The dispatch policy is a deterministic heuristic. It does not solve a global optimization problem and does not model inter-zone power transfer, network topology, voltage/frequency constraints, demand charges, export remuneration, battery degradation, minimum reserve, ramp rates, uncertainty or forecasts. Tariff thresholds are computed from the input horizon, so the model is offline scenario analysis rather than a rolling-horizon controller.

The application is not designed to communicate with SCADA, AMI, inverter, battery management or market systems. Any use in operational planning requires independent validation, domain review, and controls appropriate to the applicable utility and jurisdiction.
