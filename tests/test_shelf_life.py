import unittest
import numpy as np
import pandas as pd

from shelf_life import _degree_hours, _features_at_time, build_landmark_dataset, train_model, FEATURES


class ShelfLifeTests(unittest.TestCase):
    def test_degree_hours_ignores_gaps_longer_than_seven_days(self):
        frame = pd.DataFrame({
            "recorded_at": pd.to_datetime(["2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z", "2026-02-01T00:00:00Z"]),
            "temperature_c": [4.0, 4.0, 4.0],
        })
        self.assertAlmostEqual(_degree_hours(frame), 96.0)

    def test_features_exclude_future_readings(self):
        batch = pd.Series({"harvest_at": "2026-01-01T00:00:00Z", "initial_firmness": 7.0,
                           "initial_weight_g": 150.0, "maturity_index": 3.0})
        readings = pd.DataFrame({
            "recorded_at": ["2026-01-01T01:00:00Z", "2026-01-10T01:00:00Z"],
            "temperature_c": [2.0, 20.0], "relative_humidity_pct": [90.0, 50.0]
        })
        features = _features_at_time(batch, readings, "2026-01-02T00:00:00Z")
        self.assertEqual(features["max_temp_c"], 2.0)

    def test_model_trains_with_eight_independent_batches(self):
        rows = []
        for batch_id in range(8):
            for point in range(2):
                row = {name: float(batch_id + point) for name in FEATURES}
                row.update(batch_id=batch_id, target_days=float(20 - batch_id - point))
                rows.append(row)
        model, metrics, count = train_model(pd.DataFrame(rows))
        self.assertIsNotNone(model)
        self.assertEqual(count, 8)
        self.assertEqual(metrics["independent_batches"], 8)
        self.assertIn("batch_mae_days", metrics)

    def test_landmark_rows_stop_before_first_threshold_crossing(self):
        batches = pd.DataFrame([{"id": 1, "batch_code": "A", "harvest_at": "2026-01-01T00:00:00Z",
                                 "initial_firmness": 7, "initial_weight_g": 150, "maturity_index": 3}])
        readings = pd.DataFrame([{"batch_id": 1, "recorded_at": f"2026-01-0{d}T00:00:00Z",
                                  "temperature_c": 3, "relative_humidity_pct": 90} for d in (1, 2, 3, 4)])
        quality = pd.DataFrame([{"batch_id": 1, "checked_at": f"2026-01-0{d}T00:00:00Z", "decay_pct": decay}
                                for d, decay in ((2, 1), (3, 6), (4, 10))])
        result = build_landmark_dataset(batches, readings, quality, 5)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["target_days"], 1.0)


if __name__ == "__main__":
    unittest.main()
