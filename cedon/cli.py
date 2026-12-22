"""Command-line interface for CEDON."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path
from collections.abc import Sequence

from . import __version__
from .engine import REQUIRED_COLUMNS, CEDONError, load_intervals, optimize_city

OUTPUT_COLUMNS = (
    "baseline_grid_import_kw", "grid_import_kw", "grid_export_kw",
    "battery_charge_kw", "battery_discharge_kw", "state_of_charge_kwh",
    "baseline_cost", "optimized_cost",
)


def _atomic_write(path: Path, writer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as handle:
            temporary_name = handle.name
            writer(handle)
        os.replace(temporary_name, path)
    except OSError:
        if temporary_name:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise


def write_dispatch_csv(path: str | Path, results) -> None:
    destination = Path(path)
    def write(handle) -> None:
        output = csv.DictWriter(handle, fieldnames=list(REQUIRED_COLUMNS) + list(OUTPUT_COLUMNS), lineterminator="\n")
        output.writeheader()
        for result in results:
            row = result.interval
            output.writerow({
                "timestamp": row.timestamp, "zone": row.zone,
                "demand_kw": row.demand_kw, "renewable_kw": row.renewable_kw,
                "price_per_kwh": row.price_per_kwh,
                "battery_capacity_kwh": row.battery_capacity_kwh,
                "battery_initial_soc_kwh": row.battery_initial_soc_kwh,
                "battery_max_charge_kw": row.battery_max_charge_kw,
                "battery_max_discharge_kw": row.battery_max_discharge_kw,
                "baseline_grid_import_kw": result.baseline_grid_import_kw,
                "grid_import_kw": result.grid_import_kw,
                "grid_export_kw": result.grid_export_kw,
                "battery_charge_kw": result.battery_charge_kw,
                "battery_discharge_kw": result.battery_discharge_kw,
                "state_of_charge_kwh": result.state_of_charge_kwh,
                "baseline_cost": result.baseline_cost,
                "optimized_cost": result.optimized_cost,
            })
    _atomic_write(destination, write)


def write_summary_json(path: str | Path, summary: dict) -> None:
    def write(handle) -> None:
        json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    _atomic_write(Path(path), write)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cedon",
        description="Optimize city energy dispatch from interval-level demand, renewable and tariff data.",
    )
    parser.add_argument("--input", required=True, help="Path to the input CSV file")
    parser.add_argument("--output", required=True, help="Path for the dispatch results CSV")
    parser.add_argument("--report", help="Optional path for the JSON summary report")
    parser.add_argument("--interval-hours", type=float, default=1.0, help="Duration represented by each row (default: 1)")
    parser.add_argument("--charge-quantile", type=float, default=0.35, help="Low-price quantile for grid charging (default: 0.35)")
    parser.add_argument("--discharge-quantile", type=float, default=0.65, help="High-price quantile for battery discharge (default: 0.65)")
    parser.add_argument("--peak-quantile", type=float, default=0.75, help="Net-load quantile that triggers peak discharge (default: 0.75)")
    parser.add_argument("--efficiency", type=float, default=0.95, help="One-way battery efficiency in (0, 1] (default: 0.95)")
    parser.add_argument("--version", action="version", version=f"CEDON {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    input_path, output_path = Path(args.input), Path(args.output)
    if input_path.resolve() == output_path.resolve():
        parser.error("--output must not overwrite --input")
    if args.report and input_path.resolve() == Path(args.report).resolve():
        parser.error("--report must not overwrite --input")
    if args.report and output_path.resolve() == Path(args.report).resolve():
        parser.error("--report and --output must use different paths")
    try:
        intervals = load_intervals(input_path)
        results, summary = optimize_city(
            intervals, interval_hours=args.interval_hours,
            charge_quantile=args.charge_quantile, discharge_quantile=args.discharge_quantile,
            peak_quantile=args.peak_quantile, efficiency=args.efficiency,
        )
        write_dispatch_csv(output_path, results)
        if args.report:
            write_summary_json(args.report, summary)
    except (CEDONError, OSError, csv.Error, TypeError, UnicodeError) as exc:
        print(f"cedon: error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))
    return 0
