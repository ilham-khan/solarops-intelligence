import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from solarops.pipeline import DAYS, SITES, baseline, features, fit, generate, predict, run, shortfall, summarize, validate


class TestSolarOps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = generate()
        cls.model, cls.metrics, cls.scored = fit(cls.rows)

    def test_dataset_shape_and_reproducibility(self):
        self.assertEqual(len(self.rows), DAYS * len(SITES))
        self.assertEqual(self.rows, generate())
        self.assertNotEqual(self.rows, generate(43))

    def test_chronological_split(self):
        splits = self.metrics["splits"]
        self.assertLess(splits["train"]["end"], splits["calibration"]["start"])
        self.assertLess(splits["calibration"]["end"], splits["test"]["start"])
        self.assertEqual(sum(s["rows"] for s in splits.values()), len(self.rows))

    def test_faults_in_holdout_only(self):
        self.assertTrue(any(r["synthetic_fault"] for r in self.rows))
        self.assertTrue(all(r["split"] == "test" for r in self.rows if r["synthetic_fault"]))

    def test_duplicates_invalid(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate([self.rows[0], self.rows[0]])

    def test_nonfinite_and_unphysical_invalid(self):
        for field, value in (("capacity_kwp", -1), ("sun_hours", 25), ("actual_kwh", float("nan")), ("age_years", -0.1), ("temperature_c", 100)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate([{**self.rows[0], field: value}])

    def test_features_interactions(self):
        self.assertEqual(features(5, 20, 2), [5, 0, 10])
        self.assertEqual(features(5, 30, 2), [5, 25, 10])

    def test_expected_is_nonnegative_and_scales_with_capacity(self):
        r = self.rows[0]
        self.assertGreaterEqual(predict(r, self.model), 0)
        self.assertAlmostEqual(predict({**r, "capacity_kwp": 2*r["capacity_kwp"]}, self.model), 2*predict(r,self.model))
        self.assertEqual(predict({**r, "sun_hours": 0}, self.model), 0)

    def test_baseline_and_shortfall(self):
        self.assertEqual(baseline({"capacity_kwp": 10, "sun_hours": 5}), 39)
        self.assertAlmostEqual(shortfall(80, 100), .2)
        self.assertEqual(shortfall(110, 100), 0)
        self.assertEqual(shortfall(0, 0), 0)

    def test_holdout_fits_only_training_and_calibration(self):
        changed = [{**r, "actual_kwh": r["actual_kwh"] * .5} if r["split"] == "test" else r for r in self.rows]
        altered_model, _, _ = fit(changed)
        self.assertEqual(altered_model, self.model)

    def test_metrics_and_alert_confusion_matrix(self):
        e, d = self.metrics["evaluation"], self.metrics["detection"]
        self.assertLess(e["ridge"]["mae_kwh"], e["baseline"]["mae_kwh"])
        self.assertTrue(all(math.isfinite(v) for v in e["ridge"].values()))
        self.assertEqual(d["tp"] + d["fp"] + d["fn"] + d["tn"], len(self.scored))
        self.assertEqual(d["tp"] + d["fn"], sum(r["synthetic_fault"] for r in self.scored))
        self.assertAlmostEqual(d["precision"], d["tp"]/(d["tp"]+d["fp"]))
        self.assertAlmostEqual(d["recall"], d["tp"]/(d["tp"]+d["fn"]))

    def test_site_summary_matches_scored_rows(self):
        sites = summarize(self.scored)
        self.assertEqual(len(sites), len(SITES))
        self.assertAlmostEqual(sum(s["actual_kwh"] for s in sites), sum(r["actual_kwh"] for r in self.scored), places=2)
        self.assertEqual(sum(s["alert_count"] for s in sites), sum(r["alert"] for r in self.scored))

    def test_export_artifacts_and_relations(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            report = run(folder)
            with sqlite3.connect(folder/"data"/"solarops.sqlite3") as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sites").fetchone()[0], 4)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM daily_readings").fetchone()[0], len(self.rows))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM test_predictions").fetchone()[0], len(self.scored))
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            saved = json.loads((folder/"reports"/"evaluation.json").read_text())
            self.assertEqual(saved, report)
            payload = (folder/"docs"/"data.js").read_text().split("window.SOLAR_DATA = ")[1].strip().rstrip(";")
            self.assertEqual(json.loads(payload)["metrics"], report)


if __name__ == "__main__":
    unittest.main()
