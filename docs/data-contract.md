# CEDON input data contract

## Format

- UTF-8 CSV with a header row. A UTF-8 BOM and surrounding header-name whitespace are accepted.
- One row per zone and interval.
- The nine column names below are required and must be unique after trimming surrounding whitespace. Duplicate instants within one zone are rejected even when the same instant is written with equivalent UTC offset notation.
- Every nonblank data row must contain exactly the same number of fields as the header. Rows with surplus or missing cells are rejected by both the Python and C++ readers.
- Extra named header columns are ignored by the current reader; output contains the documented input fields and dispatch columns. Data rows must still match the complete header width.
- Use a consistent interval duration, configured with --interval-hours.

| Field | Type | Rule |
|---|---|---|
| timestamp | ISO 8601 date-time | Valid calendar date/time; same timezone-awareness mode and UTC offset throughout one file. |
| zone | string | Non-empty, stable zone name. |
| demand_kw | number | Finite and non-negative. |
| renewable_kw | number | Finite and non-negative. |
| price_per_kwh | number | Finite and non-negative tariff units per kWh. |
| battery_capacity_kwh | number | Finite and non-negative. |
| battery_initial_soc_kwh | number | Finite, non-negative and no greater than capacity. |
| battery_max_charge_kw | number | Finite and non-negative. |
| battery_max_discharge_kw | number | Finite and non-negative. |

## Multi-zone rules

Every zone in a file must have exactly the same set of timestamp labels. Do not mix missing readings with zero readings: decide how missing data should be handled before building the input file. The four battery columns must remain constant for every row belonging to a given zone. A zero capacity and zero power limit represent a zone without modeled storage.

## Time handling

Timestamps must use an ISO 8601 date-time value with a T separator. UTC (Z) is recommended. All rows must either be timezone-naive or timezone-aware, and aware timestamps must use the same UTC offset throughout a run. This guard avoids silently combining different local offsets in city aggregation. Use UTC-converted data for periods that cross daylight-saving transitions.

## Unit conventions

Power values are kW, stored/interval energy is kWh, interval duration is hours, and price is tariff units per kWh. CEDON does not infer currency, convert units, apply taxes, or account for demand-charge billing. Ensure all zones use a consistent tariff unit and interval duration.

## Example

The first lines of the bundled example are:

~~~csv
timestamp,zone,demand_kw,renewable_kw,price_per_kwh,battery_capacity_kwh,battery_initial_soc_kwh,battery_max_charge_kw,battery_max_discharge_kw
2026-01-01T00:00:00Z,Downtown,82,0,4.2,160,40,45,45
2026-01-01T01:00:00Z,Downtown,75,0,3.8,160,40,45,45
~~~

The sample values are illustrative only. Replace them with validated data and review the dispatch assumptions before interpreting outputs.
