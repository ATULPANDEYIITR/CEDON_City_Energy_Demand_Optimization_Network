from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from cedon.engine import CEDONError, EnergyInterval, load_intervals, optimize_city

HEADER = [
    "timestamp", "zone", "demand_kw", "renewable_kw", "price_per_kwh",
    "battery_capacity_kwh", "battery_initial_soc_kwh",
    "battery_max_charge_kw", "battery_max_discharge_kw",
]


def interval(hour: int, demand: float, price: float, *, renewable: float = 0,
             capacity: float = 10, initial: float = 0, charge: float = 5,
             discharge: float = 5, zone: str = "A") -> EnergyInterval:
    return EnergyInterval(
        timestamp=f"2026-01-01T{hour:02d}:00:00Z", zone=zone,
        demand_kw=demand, renewable_kw=renewable, price_per_kwh=price,
        battery_capacity_kwh=capacity, battery_initial_soc_kwh=initial,
        battery_max_charge_kw=charge, battery_max_discharge_kw=discharge,
    )


class InputValidationTests(unittest.TestCase):
    def write_csv(self, rows: list[dict[str, str]]) -> Path:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="", delete=False
        ) as temp:
            path = Path(temp.name)
            self.addCleanup(path.unlink, missing_ok=True)
            writer = csv.DictWriter(temp, fieldnames=HEADER)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def row(self, **changes: str) -> dict[str, str]:
        values = dict(zip(HEADER, [
            "2026-01-01T00:00:00Z", "A", "10", "0", "2",
            "10", "0", "5", "5",
        ]))
        values.update(changes)
        return values

    def test_loads_valid_csv(self) -> None:
        rows = load_intervals(self.write_csv([self.row()]))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].zone, "A")
        self.assertEqual(rows[0].demand_kw, 10.0)

    def test_missing_column_rejected(self) -> None:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
            handle.write("timestamp,zone\n2026-01-01T00:00:00Z,A\n")
        path = Path(handle.name)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(CEDONError, "missing required columns"):
            load_intervals(path)


    def test_csv_row_limit_is_enforced(self) -> None:
        path = self.write_csv([
            self.row(timestamp="2026-01-01T00:00:00Z"),
            self.row(timestamp="2026-01-01T01:00:00Z"),
        ])
        with self.assertRaisesRegex(CEDONError, "maximum of 1 data rows"):
            load_intervals(path, max_rows=1)

    def test_csv_row_limit_must_be_positive_integer(self) -> None:
        path = self.write_csv([self.row()])
        for invalid in (0, -1, True, 1.5):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(
                CEDONError, "max_rows must be a positive integer"
            ):
                load_intervals(path, max_rows=invalid)

    def test_csv_rows_with_wrong_field_counts_are_rejected(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        for filename in ("invalid_extra_fields.csv", "invalid_missing_fields.csv"):
            with self.subTest(filename=filename), self.assertRaisesRegex(
                CEDONError, "CSV field count does not match the header"
            ):
                load_intervals(examples / filename)

    def test_accepts_utf8_bom_and_whitespace_in_headers(self) -> None:
        sample = Path(__file__).resolve().parents[1] / "examples" / "city_bom_headers.csv"
        loaded = load_intervals(sample)
        self.assertEqual(len(loaded), 2)
        self.assertEqual({row.zone for row in loaded}, {"BOM Zone"})

    def test_equivalent_timestamp_offsets_are_duplicate_instants(self) -> None:
        with self.assertRaisesRegex(CEDONError, "duplicate timestamp"):
            load_intervals(self.write_csv([
                self.row(timestamp="2026-01-01T00:00:00Z"),
                self.row(timestamp="2026-01-01T00:00:00+00:00"),
            ]))

    def test_negative_measurement_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "cannot be negative"):
            load_intervals(self.write_csv([self.row(demand_kw="-1")]))

    def test_non_finite_measurement_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "finite"):
            load_intervals(self.write_csv([self.row(price_per_kwh="nan")]))

    def test_invalid_timestamp_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "ISO 8601"):
            load_intervals(self.write_csv([self.row(timestamp="not-a-date")]))

    def test_initial_soc_cannot_exceed_capacity(self) -> None:
        with self.assertRaisesRegex(CEDONError, "exceeds battery capacity"):
            load_intervals(self.write_csv([self.row(battery_initial_soc_kwh="11")]))

    def test_battery_configuration_must_be_constant_per_zone(self) -> None:
        row1 = self.row()
        row2 = self.row(timestamp="2026-01-01T01:00:00Z", battery_capacity_kwh="12")
        with self.assertRaisesRegex(CEDONError, "configuration.*changes"):
            load_intervals(self.write_csv([row1, row2]))

    def test_duplicate_timestamp_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "duplicate timestamp"):
            load_intervals(self.write_csv([self.row(), self.row()]))

    def test_mixed_timezone_modes_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "consistent timezone offset"):
            load_intervals(self.write_csv([
                self.row(), self.row(timestamp="2026-01-01T01:00:00")
            ]))

    def test_mixed_timezone_offsets_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "consistent timezone offset"):
            load_intervals(self.write_csv([
                self.row(timestamp="2026-01-01T00:00:00Z"),
                self.row(timestamp="2026-01-01T01:00:00+05:30"),
            ]))

    def test_empty_data_rejected(self) -> None:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
            writer = csv.writer(handle)
            writer.writerow(HEADER)
        path = Path(handle.name)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(CEDONError, "no data rows"):
            load_intervals(path)

    def test_zones_must_have_aligned_timestamps(self) -> None:
        with self.assertRaisesRegex(CEDONError, "aligned intervals"):
            load_intervals(self.write_csv([
                self.row(zone="A"),
                self.row(zone="B", timestamp="2026-01-01T01:00:00Z"),
            ]))


class OptimizationTests(unittest.TestCase):
    def test_price_arbitrage_reduces_total_cost(self) -> None:
        results, summary = optimize_city([interval(0, 2, 1), interval(1, 10, 10)])
        self.assertLess(summary["optimized_cost"], summary["baseline_cost"])
        self.assertGreater(results[0].battery_charge_kw, 0)
        self.assertGreater(results[1].battery_discharge_kw, 0)

    def test_soc_stays_within_capacity(self) -> None:
        results, _ = optimize_city([
            interval(0, 0, 1, renewable=20), interval(1, 20, 10)
        ])
        for result in results:
            self.assertGreaterEqual(result.state_of_charge_kwh, 0)
            self.assertLessEqual(result.state_of_charge_kwh, 10)

    def test_no_battery_matches_baseline(self) -> None:
        results, summary = optimize_city([
            interval(0, 10, 1, capacity=0, charge=0, discharge=0)
        ])
        self.assertAlmostEqual(results[0].grid_import_kw, 10)
        self.assertAlmostEqual(summary["baseline_cost"], summary["optimized_cost"])

    def test_renewable_surplus_charges_battery(self) -> None:
        results, _ = optimize_city([interval(0, 2, 5, renewable=8)])
        self.assertGreater(results[0].battery_charge_kw, 0)
        self.assertAlmostEqual(results[0].grid_import_kw, 0)


    def test_city_grid_charging_is_shared_pro_rata(self) -> None:
        rows = [
            interval(0, 5, 1, capacity=100, charge=10, discharge=10, zone="A"),
            interval(1, 10, 10, capacity=100, charge=10, discharge=10, zone="A"),
            interval(0, 5, 1, capacity=100, charge=10, discharge=10, zone="B"),
            interval(1, 10, 10, capacity=100, charge=10, discharge=10, zone="B"),
        ]
        results, summary = optimize_city(rows)
        low_price_dispatch = {
            item.interval.zone: item.battery_charge_kw
            for item in results if item.interval.timestamp.endswith("00:00:00Z")
        }
        self.assertAlmostEqual(low_price_dispatch["A"], 5.0)
        self.assertAlmostEqual(low_price_dispatch["B"], 5.0)
        self.assertLessEqual(
            summary["optimized_peak_grid_kw"],
            summary["baseline_peak_grid_kw"] + 1e-9,
        )

    def test_city_grid_charging_is_independent_of_input_row_order(self) -> None:
        rows = [
            interval(0, 5, 1, capacity=100, charge=10, discharge=10, zone="A"),
            interval(1, 10, 10, capacity=100, charge=10, discharge=10, zone="A"),
            interval(0, 5, 1, capacity=100, charge=10, discharge=10, zone="B"),
            interval(1, 10, 10, capacity=100, charge=10, discharge=10, zone="B"),
        ]
        first, first_summary = optimize_city(rows)
        second, second_summary = optimize_city(list(reversed(rows)))
        for left, right in zip(first, second):
            self.assertEqual(left.interval.zone, right.interval.zone)
            self.assertEqual(left.interval.timestamp, right.interval.timestamp)
            self.assertAlmostEqual(left.battery_charge_kw, right.battery_charge_kw)
            self.assertAlmostEqual(left.battery_discharge_kw, right.battery_discharge_kw)
            self.assertAlmostEqual(left.state_of_charge_kwh, right.state_of_charge_kwh)
        self.assertAlmostEqual(first_summary["optimized_cost"], second_summary["optimized_cost"])

    def test_battery_lifecycle_metrics_are_reported(self) -> None:
        _, summary = optimize_city([
            interval(0, 2, 1), interval(1, 10, 10)
        ])
        self.assertEqual(summary["battery_energy_capacity_kwh"], 10)
        self.assertEqual(summary["initial_battery_state_of_charge_kwh"], 0)
        self.assertGreaterEqual(summary["final_battery_state_of_charge_kwh"], 0)
        self.assertGreater(summary["equivalent_full_cycles"], 0)

    def test_city_peak_aggregates_zones(self) -> None:
        rows = [
            interval(0, 10, 5, capacity=0, charge=0, discharge=0, zone="A"),
            interval(0, 20, 5, capacity=0, charge=0, discharge=0, zone="B"),
        ]
        _, summary = optimize_city(rows)
        self.assertEqual(summary["baseline_peak_grid_kw"], 30)

    def test_flat_tariff_does_not_grid_charge(self) -> None:
        results, _ = optimize_city([interval(0, 2, 5), interval(1, 2, 5)])
        self.assertTrue(all(result.battery_charge_kw == 0 for result in results))

    def test_grid_charging_does_not_raise_city_peak(self) -> None:
        sample = Path(__file__).resolve().parents[1] / "examples" / "city_load.csv"
        _, summary = optimize_city(load_intervals(sample))
        self.assertLessEqual(summary["optimized_peak_grid_kw"], summary["baseline_peak_grid_kw"])

    def test_direct_api_rejects_misaligned_zone_timestamps(self) -> None:
        with self.assertRaisesRegex(CEDONError, "aligned intervals"):
            optimize_city([
                interval(0, 10, 2, zone="A"), interval(1, 12, 2, zone="B")
            ])

    def test_direct_api_rejects_non_numeric_measurements(self) -> None:
        invalid = EnergyInterval(
            timestamp="2026-01-01T00:00:00Z", zone="A",
            demand_kw="not-a-number", renewable_kw=0, price_per_kwh=1,
        )
        with self.assertRaisesRegex(CEDONError, "demand_kw must be finite and non-negative"):
            optimize_city([invalid])

    def test_direct_api_rejects_non_numeric_settings(self) -> None:
        with self.assertRaisesRegex(CEDONError, "interval_hours must be a finite positive number"):
            optimize_city([interval(0, 2, 1)], interval_hours="1")

    def test_direct_api_rejects_non_interval_objects(self) -> None:
        with self.assertRaisesRegex(CEDONError, "must be an EnergyInterval"):
            optimize_city([object()])

    def test_direct_api_rejects_invalid_measurements(self) -> None:
        with self.assertRaisesRegex(CEDONError, "finite and non-negative"):
            optimize_city([interval(0, -1, 2)])


    def test_direct_api_rejects_invalid_timestamp(self) -> None:
        invalid = EnergyInterval(
            timestamp="not-a-date", zone="A", demand_kw=1,
            renewable_kw=0, price_per_kwh=1,
        )
        with self.assertRaisesRegex(CEDONError, "ISO 8601"):
            optimize_city([invalid])

    def test_direct_api_rejects_mixed_timezone_offsets(self) -> None:
        rows = [
            interval(0, 2, 1),
            EnergyInterval(
                timestamp="2026-01-01T01:00:00+05:30", zone="A",
                demand_kw=2, renewable_kw=0, price_per_kwh=2,
                battery_capacity_kwh=10, battery_initial_soc_kwh=0,
                battery_max_charge_kw=5, battery_max_discharge_kw=5,
            ),
        ]
        with self.assertRaisesRegex(CEDONError, "consistent timezone offset"):
            optimize_city(rows)

    def test_direct_api_rejects_equivalent_timestamp_duplicates(self) -> None:
        rows = [
            interval(0, 2, 1),
            EnergyInterval(
                timestamp="2026-01-01T00:00:00+00:00", zone="A",
                demand_kw=2, renewable_kw=0, price_per_kwh=2,
                battery_capacity_kwh=10, battery_initial_soc_kwh=0,
                battery_max_charge_kw=5, battery_max_discharge_kw=5,
            ),
        ]
        with self.assertRaisesRegex(CEDONError, "duplicate timestamp"):
            optimize_city(rows)


    def test_extreme_finite_inputs_that_overflow_cost_are_rejected(self) -> None:
        extreme = EnergyInterval(
            timestamp="2026-01-01T00:00:00Z", zone="A",
            demand_kw=1e308, renewable_kw=0, price_per_kwh=1e308,
        )
        with self.assertRaisesRegex(CEDONError, "baseline cost.*finite numeric range"):
            optimize_city([extreme])

    def test_tiny_interval_that_underflows_energy_factor_is_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "too small"):
            optimize_city([interval(0, 1, 1)], interval_hours=5e-324, efficiency=1e-4)

    def test_invalid_settings_rejected(self) -> None:
        with self.assertRaisesRegex(CEDONError, "positive"):
            optimize_city([interval(0, 2, 1)], interval_hours=0)
        with self.assertRaisesRegex(CEDONError, "lower than"):
            optimize_city([interval(0, 2, 1)], charge_quantile=0.8, discharge_quantile=0.2)
        with self.assertRaisesRegex(CEDONError, "efficiency"):
            optimize_city([interval(0, 2, 1)], efficiency=0)


if __name__ == "__main__":
    unittest.main()
