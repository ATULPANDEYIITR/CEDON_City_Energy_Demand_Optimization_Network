# Architecture

## Overview

CEDON is an offline command-line application with two executable implementations. The Python package is the reference interface for script and CLI use; the C++17 executable provides a native implementation without third-party libraries.

~~~text
Interval CSV
    |
    v
Input validation
    |
    v
Group and order intervals by zone
    |
    v
Compute tariff and net-load thresholds
    |
    v
Battery dispatch with city-wide charging headroom
    |
    +----> Dispatch CSV
    |
    +----> City summary JSON (Python CLI)
~~~

## Processing stages

1. **Read and validate.** Confirm required columns, parse finite non-negative values, validate ISO 8601 timestamp shape and calendar validity, check timezone consistency, reject duplicate zone timestamps, enforce fixed battery configuration, and require aligned interval sets across zones.
2. **Establish baseline.** Compute each zone's net grid demand as the non-negative difference between demand and local renewable generation. Aggregate this by timestamp to obtain the city baseline peak.
3. **Derive thresholds.** For each zone, compute low/high price quantiles and a peak net-load quantile from the supplied horizon.
4. **Dispatch storage.** Charge from renewable surplus first. Consider grid charging in lower-price intervals only where tariff quantiles are distinct. Calculate eligible grid-charge requests for all zones at a timestamp, then allocate the remaining city-wide peak headroom pro rata by requested power. This removes alphabetical zone priority. Discharge on a distinct high-price signal or zone peak-load signal, bounded by demand and battery limits.
5. **Aggregate and export.** Calculate grid import/export, state of charge, interval cost, aggregate final stored energy and equivalent full cycles. Python writes files atomically.

## State and efficiency

For interval duration Δt hours and one-way efficiency η, charging input P_c changes stored energy by P_c × Δt × η. Discharging output P_d removes P_d × Δt / η from the battery. The implementation clamps state of charge to its configured usable capacity and never intentionally discharges beyond available energy or net demand.

## Constraints and limitations

The dispatch policy is a deterministic heuristic. It does not solve a global optimization problem and does not model inter-zone power transfer, network topology, voltage/frequency constraints, demand charges, export remuneration, battery degradation, minimum reserve, ramp rates, uncertainty or forecasts. Tariff thresholds are computed from the input horizon, so the model is an offline scenario analysis rather than a rolling-horizon controller.

The code is not designed to communicate with SCADA, AMI, inverter, battery management or market systems. Any use in operational planning requires independent validation, domain review, and controls appropriate to the applicable utility and jurisdiction.
