"""Reproducible solar performance analytics using exclusively synthetic data."""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42
START = date(2025, 1, 1)
DAYS = 365
TRAIN_DAYS = 255
CAL_DAYS = 55
SITES = (
    ("PV-01", "Cedar", 12.0, 0.7),
    ("PV-02", "Meadow", 25.0, 2.1),
    ("PV-03", "Summit", 48.0, 4.3),
    ("PV-04", "Horizon", 75.0, 1.2),
)
FIELDS = ("date", "site_id", "site_name", "capacity_kwp", "age_years", "sun_hours", "temperature_c", "actual_kwh", "synthetic_fault", "split")
FEATURE_NAMES = ("sun_hours", "heat_interaction", "age_interaction")


def split_for(day: int) -> str:
    if day < TRAIN_DAYS:
        return "train"
    if day < TRAIN_DAYS + CAL_DAYS:
        return "calibration"
    return "test"


def generate(seed: int = SEED) -> list[dict]:
    """Simulate daily PV readings. Faults exist only in the untouched test period."""
    rng = random.Random(seed)
    result = []
    for day in range(DAYS):
        phase = 2 * math.pi * (day - 80) / DAYS
        season = math.sin(phase)
        for site_id, site_name, capacity, age in SITES:
            sun = round(max(0.7, min(8.4, 4.8 + 2.0 * season + rng.gauss(0, 0.65))), 3)
            temp = round(23 + 13 * season + rng.gauss(0, 2.5), 2)
            # Simplified physical simulation. Independent noise represents unmodelled variability.
            ratio = 0.83 - 0.0038 * max(temp - 25, 0) - 0.009 * age
            expected = capacity * sun * ratio
            fault = split_for(day) == "test" and rng.random() < 0.065
            actual = expected * (1 + rng.gauss(0, 0.035))
            if fault:
                actual *= rng.uniform(0.48, 0.79)
            result.append(dict(date=(START+timedelta(days=day)).isoformat(), site_id=site_id,
                               site_name=site_name, capacity_kwp=capacity, age_years=age,
                               sun_hours=sun, temperature_c=temp, actual_kwh=round(max(0, actual), 3),
                               synthetic_fault=int(fault), split=split_for(day)))
    validate(result)
    return result


def validate(rows: list[dict]) -> None:
    """Reject duplicate and non-physical/out-of-contract daily readings."""
    if not rows:
        raise ValueError("Dataset is empty")
    seen = set()
    for row in rows:
        try:
            stamp = date.fromisoformat(row["date"])
            key = (stamp, row["site_id"])
            values = [float(row[f]) for f in ("capacity_kwp", "age_years", "sun_hours", "temperature_c", "actual_kwh")]
            cap, age, sun, temp, actual = values
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Missing or invalid reading") from exc
        if key in seen:
            raise ValueError(f"Duplicate reading: {key}")
        if not all(math.isfinite(v) for v in values) or not (cap > 0 and age >= 0 and 0 <= sun <= 24 and -60 <= temp <= 70 and actual >= 0):
            raise ValueError(f"Invalid physical values: {key}")
        if row.get("split") not in {"train", "calibration", "test"} or row.get("synthetic_fault") not in {0, 1}:
            raise ValueError(f"Invalid label or split: {key}")
        seen.add(key)


def features(sun_hours: float, temperature_c: float, age_years: float) -> list[float]:
    return [sun_hours, sun_hours * max(temperature_c - 25, 0), sun_hours * age_years]


def feature_matrix(rows: list[dict]) -> np.ndarray:
    return np.array([features(r["sun_hours"], r["temperature_c"], r["age_years"]) for r in rows])


def predict(row: dict, model: dict) -> float:
    """Predict expected daily generation (kWh), clamped to physical non-negativity."""
    if row["sun_hours"] == 0:
        return 0.0
    x = features(row["sun_hours"], row["temperature_c"], row["age_years"])
    normalized = model["intercept"] + sum(a*b for a, b in zip(x, model["coefficients"]))
    return max(0, row["capacity_kwp"] * normalized)


def baseline(row: dict) -> float:
    return row["capacity_kwp"] * row["sun_hours"] * 0.78


def shortfall(actual: float, expected: float) -> float:
    return max(0.0, (expected - actual) / expected) if expected > 1e-6 else 0.0


def measure(actual: list[float], expected: list[float]) -> dict:
    return dict(mae_kwh=float(mean_absolute_error(actual, expected)),
                rmse_kwh=float(math.sqrt(mean_squared_error(actual, expected))),
                r2=float(r2_score(actual, expected)))


def fit(rows: list[dict]) -> tuple[dict, dict, list[dict]]:
    validate(rows)
    by_split = {split: [r for r in rows if r["split"] == split] for split in ("train", "calibration", "test")}
    train, cal, test = (by_split[s] for s in ("train", "calibration", "test"))
    if not all(by_split.values()) or not (max(r["date"] for r in train) < min(r["date"] for r in cal) and max(r["date"] for r in cal) < min(r["date"] for r in test)):
        raise ValueError("Train, calibration and test must be non-empty and strictly chronological")
    # Train on specific yield (kWh/kWp) rather than absolute site generation.
    y = np.array([r["actual_kwh"]/r["capacity_kwp"] for r in train])
    pipeline = make_pipeline(StandardScaler(), Ridge(alpha=0.5))
    pipeline.fit(feature_matrix(train), y)
    scaler, estimator = pipeline.steps[0][1], pipeline.steps[1][1]
    # Convert standardized coefficients into raw engineering units for browser inference.
    coef = estimator.coef_ / scaler.scale_
    intercept = estimator.intercept_ - float(np.dot(coef, scaler.mean_))
    model = dict(name="Ridge regression", features=list(FEATURE_NAMES), coefficients=coef.tolist(), intercept=float(intercept), alpha=0.5)
    model["training_bounds"] = {key: [min(r[key] for r in train), max(r[key] for r in train)] for key in ("capacity_kwp", "sun_hours", "temperature_c", "age_years")}
    calibration_scores = [shortfall(r["actual_kwh"], predict(r, model)) for r in cal]
    model["alert_threshold"] = float(np.quantile(calibration_scores, 0.99))
    scored = []
    for r in test:
        expected = predict(r, model)
        score = shortfall(r["actual_kwh"], expected)
        scored.append({**r, "expected_kwh": round(expected, 3), "baseline_kwh": round(baseline(r), 3),
                       "shortfall_pct": round(100*score, 4), "alert": int(expected > 1e-6 and score > model["alert_threshold"])})
    normal = [r for r in test if not r["synthetic_fault"]]
    actual = [r["actual_kwh"] for r in normal]
    tp = sum(r["alert"] and r["synthetic_fault"] for r in scored)
    fp = sum(r["alert"] and not r["synthetic_fault"] for r in scored)
    fn = sum(not r["alert"] and r["synthetic_fault"] for r in scored)
    tn = len(scored) - tp - fp - fn
    metrics = dict(seed=SEED, data_source="Deterministic synthetic data; no real installations or customer records",
                   splits={k: dict(rows=len(v), start=min(r["date"] for r in v), end=max(r["date"] for r in v)) for k,v in by_split.items()},
                   evaluation=dict(population="Normal synthetic holdout readings", rows=len(normal),
                                   ridge=measure(actual, [predict(r, model) for r in normal]),
                                   baseline=measure(actual, [baseline(r) for r in normal])),
                   detection=dict(population="All holdout readings", rows=len(scored), tp=tp, fp=fp, fn=fn, tn=tn,
                                  precision=tp/(tp+fp) if tp+fp else 0, recall=tp/(tp+fn) if tp+fn else 0),
                   model=model)
    return model, metrics, scored


def write_csv(path: Path, rows: list[dict], columns=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns or list(rows[0]), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summarize(scored: list[dict]) -> list[dict]:
    grouped = defaultdict(list)
    for r in scored:
        grouped[r["site_id"]].append(r)
    result = []
    for key, rows in sorted(grouped.items()):
        actual = sum(r["actual_kwh"] for r in rows)
        expected = sum(r["expected_kwh"] for r in rows)
        result.append(dict(site_id=key, site_name=rows[0]["site_name"], capacity_kwp=rows[0]["capacity_kwp"],
                           actual_kwh=round(actual, 3), expected_kwh=round(expected, 3), alert_count=sum(r["alert"] for r in rows)))
    return result


def export_database(path: Path, rows: list[dict], scored: list[dict]) -> None:
    """Store site descriptors separately from daily readings and test predictions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        DROP TABLE IF EXISTS test_predictions;
        DROP TABLE IF EXISTS daily_readings;
        DROP TABLE IF EXISTS sites;
        CREATE TABLE sites(site_id TEXT PRIMARY KEY, site_name TEXT NOT NULL, capacity_kwp REAL NOT NULL CHECK(capacity_kwp>0), age_years REAL NOT NULL CHECK(age_years>=0));
        CREATE TABLE daily_readings(date TEXT NOT NULL, site_id TEXT NOT NULL REFERENCES sites(site_id), sun_hours REAL NOT NULL, temperature_c REAL NOT NULL, actual_kwh REAL NOT NULL CHECK(actual_kwh>=0), synthetic_fault INTEGER NOT NULL CHECK(synthetic_fault IN (0,1)), split TEXT NOT NULL CHECK(split IN ('train','calibration','test')), PRIMARY KEY(date,site_id));
        CREATE TABLE test_predictions(date TEXT NOT NULL, site_id TEXT NOT NULL, expected_kwh REAL NOT NULL, shortfall_pct REAL NOT NULL, alert INTEGER NOT NULL CHECK(alert IN (0,1)), PRIMARY KEY(date,site_id), FOREIGN KEY(date,site_id) REFERENCES daily_readings(date,site_id));
        """)
        db.executemany("INSERT INTO sites VALUES(?,?,?,?)", SITES)
        db.executemany("INSERT INTO daily_readings VALUES(?,?,?,?,?,?,?)", [(r["date"],r["site_id"],r["sun_hours"],r["temperature_c"],r["actual_kwh"],r["synthetic_fault"],r["split"]) for r in rows])
        db.executemany("INSERT INTO test_predictions VALUES(?,?,?,?,?)", [(r["date"],r["site_id"],r["expected_kwh"],r["shortfall_pct"],r["alert"]) for r in scored])


def run(root: Path) -> dict:
    rows = generate()
    model, metrics, scored = fit(rows)
    summary = summarize(scored)
    write_csv(root/"data"/"synthetic_daily.csv", rows, FIELDS)
    write_csv(root/"reports"/"test_predictions.csv", scored)
    write_csv(root/"reports"/"site_summary.csv", summary)
    export_database(root/"data"/"solarops.sqlite3", rows, scored)
    (root/"reports"/"evaluation.json").write_text(json.dumps(metrics, indent=2)+"\n", encoding="utf-8")
    (root/"docs").mkdir(parents=True, exist_ok=True)
    payload = dict(metrics=metrics, sites=summary, readings=scored)
    (root/"docs"/"data.js").write_text("/* Generated by solarops.pipeline. Do not hand edit. */\nwindow.SOLAR_DATA = "+json.dumps(payload, separators=(",", ":"))+";\n", encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
