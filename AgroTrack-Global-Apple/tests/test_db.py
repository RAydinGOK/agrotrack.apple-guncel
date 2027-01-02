import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta

import db


class DatabaseValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.temp_dir.name) / "test.db"
        db.init_db()
        db.add_batch({
            "batch_code": "TEST-001", "variety": "Starking",
            "harvest_at": "2026-01-01T08:00:00", "orchard": "Deneme",
            "maturity_index": None, "initial_firmness": None,
            "initial_weight_g": None, "packaging": "Kasa", "notes": ""
        })

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_foreign_keys_enabled_on_every_connection(self):
        conn = db.connect()
        try:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        finally:
            conn.close()

    def test_reject_reading_before_harvest(self):
        with self.assertRaisesRegex(ValueError, "hasat tarihinden önce"):
            db.add_reading({
                "batch_id": 1, "recorded_at": "2025-12-31T23:59:00",
                "stage": "Depo", "temperature_c": 3,
                "relative_humidity_pct": 90, "location": "", "source": "manual", "sensor_id": ""
            })

    def test_reject_non_finite_temperature(self):
        with self.assertRaisesRegex(ValueError, "Sıcaklık"):
            db.add_reading({
                "batch_id": 1, "recorded_at": "2026-01-01T09:00:00",
                "stage": "Depo", "temperature_c": float("nan"),
                "relative_humidity_pct": 90, "location": "", "source": "manual", "sensor_id": ""
            })

    def test_reject_invalid_humidity(self):
        with self.assertRaisesRegex(ValueError, "Bağıl nem"):
            db.add_reading({
                "batch_id": 1, "recorded_at": "2026-01-01T09:00:00",
                "stage": "Depo", "temperature_c": 3,
                "relative_humidity_pct": 120, "location": "", "source": "manual", "sensor_id": ""
            })

    def test_reject_quality_check_before_harvest(self):
        with self.assertRaisesRegex(ValueError, "hasat tarihinden önce"):
            db.add_quality({
                "batch_id": 1, "checked_at": "2025-12-31T23:00:00",
                "firmness": 5, "weight_g": 100, "color_score": None,
                "decay_pct": 0, "visual_score": None, "notes": ""
            })

    def test_valid_records_are_saved(self):
        db.add_reading({
            "batch_id": 1, "recorded_at": "2026-01-01T09:00:00",
            "stage": "Depo", "temperature_c": 3,
            "relative_humidity_pct": 90, "location": "", "source": "manual", "sensor_id": ""
        })
        self.assertEqual(len(db.readings_df(1)), 1)


    def test_zero_measurement_is_preserved(self):
        db.add_quality({
            "batch_id": 1, "checked_at": "2026-01-01T09:00:00+03:00",
            "firmness": 0, "weight_g": 0, "color_score": 0,
            "decay_pct": 0, "visual_score": 0, "notes": ""
        })
        row = db.quality_df(1).iloc[0]
        self.assertEqual(float(row.firmness), 0.0)
        self.assertEqual(float(row.decay_pct), 0.0)

    def test_naive_local_time_is_stored_as_utc(self):
        db.add_reading({
            "batch_id": 1, "recorded_at": "2026-01-01T09:00:00",
            "stage": "Depo", "temperature_c": 3,
            "relative_humidity_pct": 90, "location": "", "source": "manual", "sensor_id": ""
        })
        stored = db.readings_df(1).iloc[0].recorded_at
        self.assertTrue(stored.endswith("Z") or stored.endswith("+00:00"))
        self.assertIn("06:00:00", stored)

    def test_reject_future_reading(self):
        future = (datetime.now() + timedelta(days=2)).isoformat()
        with self.assertRaisesRegex(ValueError, "gelecekte olamaz"):
            db.add_reading({
                "batch_id": 1, "recorded_at": future, "stage": "Depo",
                "temperature_c": 3, "relative_humidity_pct": 90,
                "location": "", "source": "manual", "sensor_id": ""
            })


if __name__ == "__main__":
    unittest.main()
