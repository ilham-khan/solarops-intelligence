# Dataset and assumptions

Source: deterministic synthetic simulator in `solarops/pipeline.py`. No PV hardware, customer records, company system or proprietary data were accessed. Date labels represent a fictional 2025 simulation.

## data/synthetic_daily.csv

| Column | Type / unit | Meaning |
|---|---|---|
| date | ISO YYYY-MM-DD | Synthetic daily timestamp |
| site_id | string | Fictional site identifier |
| site_name | string | Fictional descriptive site name |
| capacity_kwp | kWp | PV installed peak capacity |
| age_years | years | Constant simulated system age |
| sun_hours | hours | Equivalent peak-sun-hours input, simplified irradiation proxy |
| temperature_c | °C | Ambient temperature input |
| actual_kwh | kWh | Simulated daily energy after noise and any injected fault |
| synthetic_fault | integer 0/1 | Label for deliberately injected shortfall; evaluation only |
| split | train/calibration/test | Chronological assignment |

## reports/test_predictions.csv

Includes the raw holdout fields plus expected_kwh, baseline_kwh, shortfall_pct and alert (0/1) derived by the pipeline.

## reports/site_summary.csv

Aggregates test output by site; capacity is kWp, generation is kWh, alert_count counts flagged site-days.

## reports/evaluation.json

Contains split counts/date boundaries, the ridge and baseline metrics on normal rows, confusion matrix and precision/recall across all test rows, raw regression coefficients and calibrated threshold.

## Equations

- Simulated normal production: capacity × sun_hours × (0.83 − 0.0038 × max(temperature − 25, 0) − 0.009 × age), multiplied by seeded Gaussian noise (standard deviation 3.5%); test faults further multiply output by a factor from 0.48 to 0.79.
- Target: actual_kwh / capacity_kwp
- Features: sun_hours; sun_hours × max(temperature_c − 25, 0); sun_hours × age_years
- Ridge expected energy = max(0, capacity × (intercept + weighted features))
- Baseline = capacity × sun_hours × 0.78
- Shortfall = max(0, (expected − actual) / expected); if expected is near zero, the score is zero.
- Alert: expected > 0 and shortfall exceeds the threshold calibrated on the separate normal calibration set.

All assumptions are illustrative, not engineering or safety guidance. The design intentionally makes labels and features accessible for learning; a similar real-world dataset could behave very differently.
