"""Validated city-scale energy dispatch using transparent battery heuristics.

CEDON does not claim a globally optimal mixed-integer solution. It applies a
reproducible, per-zone dispatch heuristic that charges from renewable surplus
or low-price periods and discharges during high-price or peak-load periods.
"""

from __future__ import annotations

import csv
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = (
    "timestamp", "zone", "demand_kw", "renewable_kw", "price_per_kwh",
    "battery_capacity_kwh", "battery_initial_soc_kwh",
    "battery_max_charge_kw", "battery_max_discharge_kw",
)

_TIMESTAMP_PATTERN = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
    r"(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:[0-9]{2})?$"
)


def _parse_timestamp(value: str, line: int) -> datetime:
    if not _TIMESTAMP_PATTERN.fullmatch(value):
        raise CEDONError(
            f"line {line}: timestamp must use ISO 8601 date-time format with a T separator"
        )
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CEDONError(
            f"line {line}: timestamp must be a valid ISO 8601 date-time"
        ) from exc




class CEDONError(ValueError):
    """Raised when input data or optimization settings are invalid."""


@dataclass(frozen=True, slots=True)
class EnergyInterval:
    timestamp: str
    zone: str
    demand_kw: float
    renewable_kw: float
    price_per_kwh: float
    battery_capacity_kwh: float = 0.0
    battery_initial_soc_kwh: float = 0.0
    battery_max_charge_kw: float = 0.0
    battery_max_discharge_kw: float = 0.0


@dataclass(frozen=True, slots=True)
class DispatchResult:
    interval: EnergyInterval
    baseline_grid_import_kw: float
    grid_import_kw: float
    grid_export_kw: float
    battery_charge_kw: float
    battery_discharge_kw: float
    state_of_charge_kwh: float
    baseline_cost: float
    optimized_cost: float


def _number(value: str | None, field: str, line: int) -> float:
    if value is None or not value.strip():
        raise CEDONError(f"line {line}: '{field}' is required")
    try:
        result = float(value)
    except ValueError as exc:
        raise CEDONError(f"line {line}: '{field}' must be a number") from exc
    if not math.isfinite(result):
        raise CEDONError(f"line {line}: '{field}' must be finite")
    if result < 0:
        raise CEDONError(f"line {line}: '{field}' cannot be negative")
    return result


def load_intervals(path: str | Path) -> list[EnergyInterval]:
    """Read and validate the documented CSV input contract."""
    source = Path(path)
    try:
        handle = source.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise CEDONError(f"cannot read input '{source}': {exc}") from exc

    intervals: list[EnergyInterval] = []
    timestamps: dict[str, set[datetime]] = {}
    configs: dict[str, tuple[float, float, float, float]] = {}
    timezone_initialized = False
    timezone_mode: bool | None = None
    timezone_offset = None

    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise CEDONError("input CSV is empty or has no header")
        reader.fieldnames = [name.strip() for name in reader.fieldnames]
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise CEDONError("input CSV contains duplicate column names")
        missing = [name for name in REQUIRED_COLUMNS if name not in reader.fieldnames]
        if missing:
            raise CEDONError("missing required columns: " + ", ".join(missing))

        for line, raw in enumerate(reader, start=2):
            zone = (raw.get("zone") or "").strip()
            timestamp = (raw.get("timestamp") or "").strip()
            if not zone:
                raise CEDONError(f"line {line}: 'zone' is required")
            if not timestamp:
                raise CEDONError(f"line {line}: 'timestamp' is required")
            parsed_time = _parse_timestamp(timestamp, line)
            aware = parsed_time.utcoffset() is not None
            current_offset = parsed_time.utcoffset()
            if not timezone_initialized:
                timezone_mode = aware
                timezone_offset = current_offset
                timezone_initialized = True
            elif timezone_mode != aware or timezone_offset != current_offset:
                raise CEDONError("timestamps must use one consistent timezone offset; use UTC timestamps ending in Z where possible")

            values = {name: _number(raw.get(name), name, line) for name in REQUIRED_COLUMNS[2:]}
            if values["battery_initial_soc_kwh"] > values["battery_capacity_kwh"]:
                raise CEDONError(f"line {line}: initial state of charge exceeds battery capacity")
            config = (
                values["battery_capacity_kwh"], values["battery_initial_soc_kwh"],
                values["battery_max_charge_kw"], values["battery_max_discharge_kw"],
            )
            previous = configs.setdefault(zone, config)
            if any(abs(a - b) > 1e-9 for a, b in zip(previous, config)):
                raise CEDONError(f"line {line}: battery configuration for zone '{zone}' changes")
            zone_times = timestamps.setdefault(zone, set())
            if parsed_time in zone_times:
                raise CEDONError(f"line {line}: duplicate timestamp '{timestamp}' for zone '{zone}'")
            zone_times.add(parsed_time)
            intervals.append(EnergyInterval(
                timestamp=timestamp, zone=zone,
                demand_kw=values["demand_kw"], renewable_kw=values["renewable_kw"],
                price_per_kwh=values["price_per_kwh"],
                battery_capacity_kwh=values["battery_capacity_kwh"],
                battery_initial_soc_kwh=values["battery_initial_soc_kwh"],
                battery_max_charge_kw=values["battery_max_charge_kw"],
                battery_max_discharge_kw=values["battery_max_discharge_kw"],
            ))

    if not intervals:
        raise CEDONError("input CSV contains no data rows")
    expected = next(iter(timestamps.values()))
    for zone, zone_times in timestamps.items():
        if zone_times != expected:
            raise CEDONError(f"zone '{zone}' does not contain the same timestamps as the other zones; city metrics require aligned intervals")
    return intervals


def _quantile(values: Iterable[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * q
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return ordered[lower]
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def optimize_city(
    intervals: Iterable[EnergyInterval],
    *,
    interval_hours: float = 1.0,
    charge_quantile: float = 0.35,
    discharge_quantile: float = 0.65,
    peak_quantile: float = 0.75,
    efficiency: float = 0.95,
) -> tuple[list[DispatchResult], dict[str, float | int]]:
    """Dispatch each zone's battery and return row results plus city metrics."""
    rows = list(intervals)
    if not rows:
        raise CEDONError("at least one energy interval is required")
    if not math.isfinite(interval_hours) or interval_hours <= 0:
        raise CEDONError("interval_hours must be a finite positive number")
    for name, value in (
        ("charge_quantile", charge_quantile),
        ("discharge_quantile", discharge_quantile),
        ("peak_quantile", peak_quantile),
    ):
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise CEDONError(f"{name} must be between 0 and 1")
    if charge_quantile >= discharge_quantile:
        raise CEDONError("charge_quantile must be lower than discharge_quantile")
    if not math.isfinite(efficiency) or not 0 < efficiency <= 1:
        raise CEDONError("efficiency must be greater than 0 and at most 1")

    zones: dict[str, list[EnergyInterval]] = {}
    configs: dict[str, tuple[float, float, float, float]] = {}
    zone_timestamps: dict[str, set[str]] = {}
    zone_instant_timestamps: dict[str, set[datetime]] = {}
    timezone_mode: bool | None = None
    timezone_offset = None
    for row in rows:
        if not row.zone.strip() or not row.timestamp.strip():
            raise CEDONError("each interval must have a non-empty timestamp and zone")
        parsed_time = _parse_timestamp(row.timestamp, len(rows))
        aware = parsed_time.utcoffset() is not None
        current_offset = parsed_time.utcoffset()
        if timezone_mode is None:
            timezone_mode = aware
            timezone_offset = current_offset
        elif timezone_mode != aware or timezone_offset != current_offset:
            raise CEDONError(
                "timestamps must use one consistent timezone offset; use UTC timestamps ending in Z where possible"
            )
        values = (
            ("demand_kw", row.demand_kw), ("renewable_kw", row.renewable_kw),
            ("price_per_kwh", row.price_per_kwh), ("battery_capacity_kwh", row.battery_capacity_kwh),
            ("battery_initial_soc_kwh", row.battery_initial_soc_kwh),
            ("battery_max_charge_kw", row.battery_max_charge_kw),
            ("battery_max_discharge_kw", row.battery_max_discharge_kw),
        )
        for name, value in values:
            if not math.isfinite(value) or value < 0:
                raise CEDONError(f"{name} must be finite and non-negative")
        if row.battery_initial_soc_kwh > row.battery_capacity_kwh:
            raise CEDONError("initial state of charge exceeds battery capacity")
        config = (
            row.battery_capacity_kwh, row.battery_initial_soc_kwh,
            row.battery_max_charge_kw, row.battery_max_discharge_kw,
        )
        previous = configs.setdefault(row.zone, config)
        if any(abs(a - b) > 1e-9 for a, b in zip(previous, config)):
            raise CEDONError(f"battery configuration for zone '{row.zone}' changes")
        seen = zone_timestamps.setdefault(row.zone, set())
        if row.timestamp in seen:
            raise CEDONError(f"duplicate timestamp '{row.timestamp}' for zone '{row.zone}'")
        seen.add(row.timestamp)
        instant_seen = zone_instant_timestamps.setdefault(row.zone, set())
        if parsed_time in instant_seen:
            raise CEDONError(
                f"duplicate timestamp instant '{row.timestamp}' for zone '{row.zone}'"
            )
        instant_seen.add(parsed_time)
        zones.setdefault(row.zone, []).append(row)
    expected = next(iter(zone_timestamps.values()))
    for zone, times in zone_timestamps.items():
        if times != expected:
            raise CEDONError(f"zone '{zone}' does not contain the same timestamps as the other zones; city metrics require aligned intervals")

    results: list[DispatchResult] = []
    baseline_cost = optimized_cost = 0.0
    baseline_energy = optimized_energy = renewable_energy = 0.0
    charged_energy = discharged_energy = 0.0
    city_baseline: dict[str, float] = {}
    city_optimized: dict[str, float] = {}
    for row in rows:
        city_baseline[row.timestamp] = city_baseline.get(row.timestamp, 0.0) + max(
            0.0, row.demand_kw - row.renewable_kw
        )
    baseline_city_peak = max(city_baseline.values(), default=0.0)

    ordered_zones = {
        zone: sorted(zone_rows, key=lambda item: item.timestamp)
        for zone, zone_rows in zones.items()
    }
    zone_thresholds: dict[str, tuple[float, float, float]] = {}
    states: dict[str, float] = {}
    total_battery_capacity = 0.0
    initial_battery_soc = 0.0
    rows_by_timestamp: dict[str, dict[str, EnergyInterval]] = {}
    for zone, ordered in ordered_zones.items():
        low_price = _quantile((r.price_per_kwh for r in ordered), charge_quantile)
        high_price = _quantile((r.price_per_kwh for r in ordered), discharge_quantile)
        peak_load = _quantile(
            (max(0.0, r.demand_kw - r.renewable_kw) for r in ordered),
            peak_quantile,
        )
        zone_thresholds[zone] = (low_price, high_price, peak_load)
        states[zone] = ordered[0].battery_initial_soc_kwh
        total_battery_capacity += ordered[0].battery_capacity_kwh
        initial_battery_soc += ordered[0].battery_initial_soc_kwh
        for row in ordered:
            rows_by_timestamp.setdefault(row.timestamp, {})[zone] = row

    # Process each city interval as a batch. Grid-charging headroom is shared
    # pro rata across all eligible zones, avoiding alphabetical-zone priority.
    for timestamp in sorted(city_baseline):
        actions: dict[str, tuple[EnergyInterval, float, float, float, float]] = {}
        total_grid_charge_request = 0.0
        for zone in sorted(ordered_zones):
            row = rows_by_timestamp[timestamp][zone]
            net = max(0.0, row.demand_kw - row.renewable_kw)
            surplus = max(0.0, row.renewable_kw - row.demand_kw)
            state = states[zone]
            charge = min(
                surplus,
                row.battery_max_charge_kw,
                max(0.0, row.battery_capacity_kwh - state)
                / (interval_hours * efficiency),
            )
            state_after_action = state + charge * interval_hours * efficiency
            discharge = 0.0
            grid_charge_request = 0.0
            low_price, high_price, peak_load = zone_thresholds[zone]
            low_signal = row.price_per_kwh <= low_price + 1e-12
            high_signal = row.price_per_kwh >= high_price - 1e-12
            peak_signal = net > 0 and net >= peak_load - 1e-12

            if charge <= 1e-12 and ((high_signal and not low_signal) or peak_signal):
                discharge = min(
                    row.battery_max_discharge_kw,
                    net,
                    state * efficiency / interval_hours,
                )
                state_after_action = state - discharge * interval_hours / efficiency
            elif charge <= 1e-12 and low_signal and not high_signal:
                grid_charge_request = min(
                    row.battery_max_charge_kw,
                    max(0.0, row.battery_capacity_kwh - state)
                    / (interval_hours * efficiency),
                )
                total_grid_charge_request += grid_charge_request

            actions[zone] = (
                row, charge, discharge, state_after_action, grid_charge_request
            )

        city_headroom = max(0.0, baseline_city_peak - city_baseline[timestamp])
        allocation_ratio = (
            min(1.0, city_headroom / total_grid_charge_request)
            if total_grid_charge_request > 0.0
            else 0.0
        )

        for zone in sorted(actions):
            row, charge, discharge, state, request = actions[zone]
            grid_charge = request * allocation_ratio
            charge += grid_charge
            state += grid_charge * interval_hours * efficiency
            state = min(row.battery_capacity_kwh, max(0.0, state))
            states[zone] = state

            net = max(0.0, row.demand_kw - row.renewable_kw)
            grid_import = max(
                0.0, row.demand_kw + charge - row.renewable_kw - discharge
            )
            grid_export = max(
                0.0, row.renewable_kw - row.demand_kw - charge
            )
            base_cost = net * interval_hours * row.price_per_kwh
            opt_cost = grid_import * interval_hours * row.price_per_kwh
            results.append(
                DispatchResult(
                    row, net, grid_import, grid_export, charge, discharge,
                    state, base_cost, opt_cost,
                )
            )
            baseline_cost += base_cost
            optimized_cost += opt_cost
            baseline_energy += net * interval_hours
            optimized_energy += grid_import * interval_hours
            renewable_energy += row.renewable_kw * interval_hours
            charged_energy += charge * interval_hours
            discharged_energy += discharge * interval_hours
            city_optimized[timestamp] = (
                city_optimized.get(timestamp, 0.0) + grid_import
            )

    results.sort(key=lambda item: (item.interval.timestamp, item.interval.zone))
    savings = baseline_cost - optimized_cost
    final_battery_soc = math.fsum(states.values())
    summary: dict[str, float | int] = {
        "intervals": len(results), "zones": len(zones), "interval_hours": interval_hours,
        "baseline_grid_energy_kwh": baseline_energy, "optimized_grid_energy_kwh": optimized_energy,
        "renewable_generation_kwh": renewable_energy, "battery_charge_input_kwh": charged_energy,
        "battery_discharge_output_kwh": discharged_energy, "baseline_cost": baseline_cost,
        "optimized_cost": optimized_cost, "cost_savings": savings,
        "cost_savings_percent": (savings / baseline_cost * 100.0) if baseline_cost else 0.0,
        "baseline_peak_grid_kw": baseline_city_peak,
        "optimized_peak_grid_kw": max(city_optimized.values(), default=0.0),
        "battery_energy_capacity_kwh": total_battery_capacity,
        "initial_battery_state_of_charge_kwh": initial_battery_soc,
        "final_battery_state_of_charge_kwh": final_battery_soc,
        "equivalent_full_cycles": (
            discharged_energy / total_battery_capacity
            if total_battery_capacity > 0.0 else 0.0
        ),
    }
    return results, summary
