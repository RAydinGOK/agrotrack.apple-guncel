"""Regression tests for AgroTrack Apple core validation and calculations."""
import math
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import db
from maturity import firmness_to_kg_cm2
from shelf_life import _time_weighted_mean


class CoreRegressionTests(unittest.TestCase):
    def test_future_harvest_is_rejected(self):
        old_path = db.DB_PATH
        with tempfile.TemporaryDirectory() as tmp:
            db.DB_PATH = Path(tmp) / "test.sqlite3"
            try:
                db.init_db()
                with self.assertRaisesRegex(ValueError, "gelecekte"):
                    db.add_batch({"batch_code": "FUTURE-1", "variety": "Starking",
                                  "harvest_at": "2099-01-01T10:00:00", "orchard": "",
                                  "maturity_index": None, "initial_firmness": None,
                                  "initial_weight_g": None, "packaging": "", "notes": ""})
            finally:
                db.DB_PATH = old_path

    def test_newton_requires_probe_area(self):
        with self.assertRaisesRegex(ValueError, "prob alanı"):
            firmness_to_kg_cm2(9.80665, "N")

    def test_newton_conversion_uses_probe_area(self):
        self.assertAlmostEqual(firmness_to_kg_cm2(9.80665, "N", 1.0), 1.0)
        self.assertAlmostEqual(firmness_to_kg_cm2(9.80665, "N", 2.0), 0.5)

    def test_long_gaps_are_not_averaged_as_time_coverage(self):
        readings = pd.DataFrame({
            "recorded_at": pd.to_datetime(["2026-01-01", "2026-01-20"], utc=True),
            "temperature_c": [1.0, 3.0],
        })
        self.assertTrue(math.isnan(_time_weighted_mean(readings)))


if __name__ == "__main__":
    unittest.main()
