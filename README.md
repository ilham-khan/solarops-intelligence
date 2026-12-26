# SolarOps Intelligence

**An applied computer science portfolio project for Ilham Khan, focused on monitoring solar photovoltaic performance using reproducible analytics and machine learning.**

SolarOps estimates expected daily electricity generation, identifies unusually low output, and presents results in an interactive dashboard. The project connects renewable-energy operations with data engineering, SQL, regression modelling and frontend development.

> **Data and authorship:** This is a guided educational portfolio scaffold prepared with external assistance for Ilham Khan; it is not a claim of independent authorship. Every installation, weather reading and fault in the dataset is simulated. It is not an employer system or client deployment. Ilham should complete the implementation exercises below, verify the outputs, and document his own contributions. Any disclosures required by a university must be made accurately.

![Measured synthetic holdout results: energy trend and MAE comparison](docs/assets/holdout_evaluation.png)

## Quick start

[Open the live SolarOps dashboard](https://ilham-khan.github.io/solarops-intelligence/).

The dashboard works offline: open [docs/index.html](docs/index.html) in a modern browser. Alternatively, from the project root:

```bash
python -m http.server 8000 --directory docs
```

Visit http://localhost:8000. Select a site or period, inspect the alert list, try the daily yield estimator, or export the filtered readings as CSV.

To regenerate all data, model outputs, reports and the SQLite database using Python 3.12:

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead:
# .\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
python -m solarops.pipeline
python -m unittest discover -s tests -v
# With Node.js installed:
node --test tests/frontend.test.js
```

Optional: regenerate the evaluation illustration with `python -m pip install matplotlib==3.10.8` and `python scripts/plot_evaluation.py`.

The dashboard data is precomputed and bundled for use without a Python backend. Regenerating the pipeline updates the corresponding data file automatically.

## Problem statement

Solar installation teams need a reliable way to compare actual energy generation with an expectation that accounts for installed capacity, available solar irradiation and environmental conditions. A fixed performance-ratio estimate can overlook the effects of heat and system age.

**Research question:** On a controlled synthetic dataset, can a capacity-normalized regression model improve daily-generation estimates over a fixed-ratio baseline and help flag abnormal underproduction?

## Methodology

1. **Data simulation:** generate 365 days of PV readings for four fictional sites (1,460 site-days), with seeded weather patterns and random noise. Inject labelled underperformance events only into the holdout period.
2. **Validation:** reject duplicates, non-finite values, invalid date/split fields and out-of-range physical inputs.
3. **Temporal partition:** use strictly chronological train, calibration and test windows; no holdout targets are used to fit the model or alert threshold.
4. **Modelling:** fit standardized ridge regression to daily specific yield (kWh/kWp) using peak sun hours, a heat interaction and an age interaction; convert fitted coefficients back to raw units for browser inference.
5. **Baseline:** expected output = capacity (kWp) × peak sun hours × 0.78.
6. **Anomaly score:** max(0, (expected − actual) / expected); calibrate the alert threshold at the 99th percentile of calibration shortfalls.
7. **Evaluation:** compare MAE, RMSE and R² on normal holdout rows and assess anomaly detection against injected synthetic fault labels over the full holdout.

The pipeline is deterministic for the default seed 42. The chronological split is:

| Split | Days | Rows | Purpose |
|---|---:|---:|---|
| Jan 1–Sep 12, 2025 | 255 | 1,020 | Fit ridge model and scaler |
| Sep 13–Nov 6, 2025 | 55 | 220 | Calibrate residual threshold |
| Nov 7–Dec 31, 2025 | 55 | 220 | Final evaluation |

## Results (simulated holdout)

| Metric | Fixed ratio baseline | Ridge regression |
|---|---:|---:|
| MAE (kWh) | 4.68 | **2.63** |
| RMSE (kWh) | 7.21 | **3.99** |
| R² | 0.9875 | **0.9962** |

The evaluation excludes the 13 deliberately injected fault rows from regression accuracy calculations (207 normal rows); the MAE is approximately 43.8% lower than the baseline.

| Alert evaluation on all 220 test site-days | Result |
|---|---:|
| True positives | 13 |
| False positives | 5 |
| False negatives | 0 |
| True negatives | 202 |
| Precision | 72.2% |
| Recall | 100% |
| Calibration threshold | 7.31% shortfall |

These figures are **not real-world performance claims**. The synthetic simulator uses known capacity, age and heat relationships resembling the model's input features, so high agreement is expected. The injected faults are comparatively large. The alerts indicate a deviation, not a confirmed diagnosis.

## Architecture

```
Seeded simulator
    -> validated daily PV dataset
    -> time-based split
       ├─ train: StandardScaler + Ridge
       ├─ calibration: residual threshold
       └─ test: predicted energy + alert classification
    -> CSV, SQLite, JSON reports, static dashboard payload
    -> browser dashboard and scenario yield estimator
```

### Repository structure

```
solarops-intelligence/
├── solarops/                  Python data pipeline and model
│   └── pipeline.py
├── data/                      Synthetic CSV; generated database is ignored
├── reports/                   Evaluation metrics and holdout/site reports
├── sql/analysis.sql            Database reporting queries
├── docs/                      Static GitHub Pages dashboard
├── tests/                     Python pipeline and JavaScript calculation tests
├── scripts/plot_evaluation.py  Optional static evaluation chart
├── .github/workflows/ci.yml    Continuous integration
├── LEARNING_GUIDE.md           Hands-on extension and interview preparation
├── DATA_DICTIONARY.md          Dataset fields, assumptions, limitations
├── requirements.txt
└── LICENSE
```

### SQL analysis

After the Python pipeline creates `data/solarops.sqlite3`, run queries in any SQLite client, or use Python:

```python
import sqlite3

with sqlite3.connect("data/solarops.sqlite3") as db:
    queries = open("sql/analysis.sql", encoding="utf-8").read()
    for stmt in queries.split(";"):
        if stmt.strip():
            cursor = db.execute(stmt)
            if cursor.description:
                print([column[0] for column in cursor.description])
                print(*cursor.fetchall(), sep="\n")
```

## Publish as a GitHub Pages project

1. Create a GitHub repository named `solarops-intelligence`.
2. Upload the **contents** of this repository (not an outer archive or parent folder). Use Git for the full directory, including hidden workflow files:
   ```bash
   git init
   git add .
   git commit -m "Initial guided SolarOps portfolio scaffold"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/solarops-intelligence.git
   git push -u origin main
   ```
3. Under repository Settings → Pages, choose **Deploy from a branch**, branch `main`, folder `/docs`.
4. After Pages deploys, open the website URL shown by GitHub and test the filters, alerts and estimator.
5. Complete and commit the exercises in [LEARNING_GUIDE.md](LEARNING_GUIDE.md). Add your own implementation notes and actual results.

## Limitations and next steps

- No real operational or meteorological data, inverter readings or manufacturer-specific calibration are used.
- Static simulated system age, simplified thermal losses, no detailed irradiance geometry or maintenance histories.
- Expected generation is a conditional estimate, not a future weather forecast.
- Validation covers generated data, not site safety, financial or engineering decisions.
- For further research, gather permissioned real data, implement leakage-safe rolling validation, assess performance by site and season, quantify uncertainty, and validate alerts with domain experts.

The dashboard does not collect user information or require a third-party service.

## Local verification

All 12 Python tests and six Node.js tests passed on re-verification. The GitHub Actions reproducibility workflow and GitHub Pages deployment completed successfully. The published dashboard was opened and its rendered data checked; mobile rendering has not been comprehensively verified.

## License

MIT — see [LICENSE](LICENSE).
