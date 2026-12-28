import tempfile
import unittest
from pathlib import Path
import pandas as pd

import db
from shelf_life import trend_estimate, _degree_hours, _prepare_readings


class FixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.tmp.name) / "t.db"
        db.init_db()
        self.batch = dict(batch_code="A", variety="Starking", harvest_at="2026-01-01T00:00:00",
                          orchard="", maturity_index=None, initial_firmness=None,
                          initial_weight_g=None, packaging="", notes="")
        db.add_batch(self.batch)

    def tearDown(self):
        self.tmp.cleanup()

    def test_degree_hours_with_database_strings(self):
        r = _prepare_readings(pd.DataFrame({"recorded_at": ["2026-01-01T00:00:00", "2026-01-02T00:00:00"],
                                            "temperature_c": [4, 4]}))
        self.assertAlmostEqual(_degree_hours(r), 96.0)

    def test_trend_date(self):
        q = pd.DataFrame({"checked_at": ["2026-01-01", "2026-01-11"], "decay_pct": [0, 2]})
        status, when = trend_estimate(q, 5)
        self.assertEqual(status, "ok")
        self.assertEqual(when.round("h"), pd.Timestamp("2026-01-26"))
        self.assertEqual(trend_estimate(q.head(1), 5)[0], "few")
        self.assertEqual(trend_estimate(q, 2)[0], "crossed")

    def test_bulk_is_all_or_nothing_and_delete_cascades(self):
        row = dict(batch_id=1, recorded_at="2026-01-02 10:00", temperature_c=3,
                   relative_humidity_pct=None, stage="D", location="", source="csv_import", sensor_id="")
        with self.assertRaises(ValueError):
            db.add_readings_bulk([row, {**row, "temperature_c": float("nan")}])
        self.assertEqual(len(db.readings_df()), 0)
        db.add_readings_bulk([row])
        db.delete_record("batches", 1)
        self.assertEqual(len(db.readings_df()), 0)

    def test_duplicate_code_message(self):
        with self.assertRaisesRegex(ValueError, "zaten"):
            db.add_batch(self.batch)


if __name__ == "__main__":
    unittest.main()
