"""Compare Python and C++ outputs on deterministic CEDON scenarios."""

from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMERIC_FIELDS = {
    "demand_kw", "renewable_kw", "price_per_kwh", "battery_capacity_kwh",
    "battery_initial_soc_kwh", "battery_max_charge_kw", "battery_max_discharge_kw",
    "baseline_grid_import_kw", "grid_import_kw", "grid_export_kw",
    "battery_charge_kw", "battery_discharge_kw", "state_of_charge_kwh",
    "baseline_cost", "optimized_cost",
}


def run(binary: Path, scenario: Path, output_dir: Path, label: str) -> tuple[dict, dict]:
    python_csv = output_dir / f"{label}-python.csv"
    cpp_csv = output_dir / f"{label}-cpp.csv"
    python_run = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--input", str(scenario),
         "--output", str(python_csv)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if python_run.returncode:
        raise AssertionError(f"Python {label} run failed: {python_run.stderr}")
    cpp_run = subprocess.run(
        [str(binary), "--input", str(scenario), "--output", str(cpp_csv)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if cpp_run.returncode:
        raise AssertionError(f"C++ {label} run failed: {cpp_run.stderr}")
    with python_csv.open(encoding="utf-8", newline="") as handle:
        python_rows = list(csv.DictReader(handle))
    with cpp_csv.open(encoding="utf-8", newline="") as handle:
        cpp_rows = list(csv.DictReader(handle))
    return json.loads(python_run.stdout), {
        "cpp_summary": json.loads(cpp_run.stdout),
        "python_rows": python_rows,
        "cpp_rows": cpp_rows,
    }


def compare(scenario: Path, binary: Path, work: Path, label: str) -> None:
    python_summary, output = run(binary, scenario, work, label)
    cpp_summary = output["cpp_summary"]
    python_rows = output["python_rows"]
    cpp_rows = output["cpp_rows"]
    if set(python_summary) != set(cpp_summary):
        raise AssertionError(f"{label}: summary keys differ")
    for key, expected in python_summary.items():
        actual = cpp_summary[key]
        if not math.isclose(float(expected), float(actual), rel_tol=1e-9, abs_tol=1e-8):
            raise AssertionError(f"{label}: summary mismatch for {key}: {expected} != {actual}")
    if len(python_rows) != len(cpp_rows):
        raise AssertionError(f"{label}: dispatch row count differs")
    for index, (python_row, cpp_row) in enumerate(zip(python_rows, cpp_rows)):
        if set(python_row) != set(cpp_row):
            raise AssertionError(f"{label}: row {index} fields differ")
        for key, expected in python_row.items():
            actual = cpp_row[key]
            if key in NUMERIC_FIELDS:
                if not math.isclose(float(expected), float(actual), rel_tol=1e-9, abs_tol=1e-8):
                    raise AssertionError(
                        f"{label}: row {index} field {key} differs: {expected} != {actual}"
                    )
            elif expected != actual:
                raise AssertionError(f"{label}: row {index} field {key} differs")




def compare_rejection(
    scenario: Path, binary: Path, work: Path, label: str, expected_error: str
) -> None:
    python_output = work / f"{label}-python.csv"
    cpp_output = work / f"{label}-cpp.csv"
    python_run = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--input", str(scenario),
         "--output", str(python_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    cpp_run = subprocess.run(
        [str(binary), "--input", str(scenario), "--output", str(cpp_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    if python_run.returncode != 2 or cpp_run.returncode != 2:
        raise AssertionError(
            f"{label}: both implementations must reject input with exit code 2; "
            f"Python={python_run.returncode}, C++={cpp_run.returncode}"
        )
    if expected_error not in python_run.stderr or expected_error not in cpp_run.stderr:
        raise AssertionError(
            f"{label}: error messages differ or omit {expected_error!r}; "
            f"Python={python_run.stderr!r}, C++={cpp_run.stderr!r}"
        )
    if python_output.exists() or cpp_output.exists():
        raise AssertionError(f"{label}: a rejected input must not produce output files")

def main() -> int:
    if len(sys.argv) != 2:
        print("usage: check_cpp_parity.py PATH_TO_CEDON_CPP", file=sys.stderr)
        return 2
    binary = Path(sys.argv[1]).resolve()
    if not binary.is_file():
        print(f"C++ executable not found: {binary}", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="cedon-parity-") as directory:
        work = Path(directory)
        compare(ROOT / "examples" / "city_load.csv", binary, work, "sample")
        compare(ROOT / "examples" / "city_fairness.csv", binary, work, "fairness")
        compare(ROOT / "examples" / "city_bom_headers.csv", binary, work, "bom-headers")
        compare_rejection(
            ROOT / "examples" / "invalid_duplicate_equivalent_timestamp.csv",
            binary, work, "duplicate-instant", "duplicate timestamp",
        )
        compare_rejection(
            ROOT / "examples" / "invalid_extra_fields.csv",
            binary, work, "extra-csv-fields", "CSV field count does not match the header",
        )
        compare_rejection(
            ROOT / "examples" / "invalid_missing_fields.csv",
            binary, work, "missing-csv-fields", "CSV field count does not match the header",
        )
        compare_rejection(
            ROOT / "examples" / "invalid_overflow.csv",
            binary, work, "arithmetic-overflow", "finite numeric range",
        )
    print("Python/C++ parity passed for sample and multi-zone fairness scenarios.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
