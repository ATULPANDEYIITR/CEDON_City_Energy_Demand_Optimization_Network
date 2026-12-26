# Browser user guide

## Run a scenario

1. Open the CEDON dashboard at the URL provided by the deployment administrator.
2. Enter the API access token when the deployment requires one. In local development mode the token may be left blank.
3. Select a UTF-8 CSV file that follows the input data contract. The browser currently accepts files up to 5 MiB.
4. Set the interval duration and dispatch quantiles. The charge quantile must be lower than the discharge quantile. Efficiency must be greater than zero and no greater than one.
5. Select **Run dispatch scenario**.
6. Review the baseline/dispatch cost, city peak values, battery capacity, aggregated grid-import profile, and interval preview.
7. Select **Download dispatch CSV** to export the full interval-level output.

## Understand the dashboard

- **Estimated cost savings** is the difference between modeled baseline and heuristic dispatch cost as a percentage of baseline cost. It is not a guaranteed financial saving.
- **Baseline city peak** and **Dispatch city peak** are city-wide grid import values aggregated across zones at each timestamp.
- **Grid import profile** compares the city-wide baseline grid import with the heuristic dispatch output over the supplied horizon.
- **Interval results** is a preview of the first 12 rows. The downloaded CSV contains all result rows.

## API

- GET /api/v1/health: public liveness and application version.
- POST /api/v1/dispatch: submits one raw CSV body with Content-Type text/csv. Dispatch settings are query parameters: interval_hours, charge_quantile, discharge_quantile, peak_quantile, and efficiency.
- POST /api/v1/dispatch requires Authorization: Bearer TOKEN when a token is configured. Production mode always requires a token.
- Interactive OpenAPI documentation is available at /docs only in development/test mode.

## Data handling

Submitted CSV files are processed in a temporary directory that is removed after each dispatch. The service does not store uploaded data or generated results. The browser does not save your token to local storage; it remains in the page's current memory. Only submit data to an environment approved for that dataset.
