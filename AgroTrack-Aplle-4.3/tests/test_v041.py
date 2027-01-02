import tempfile
import unittest
from pathlib import Path

import db


class QualityRuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.tmp.name) / "t.db"
        db.init_db()
        db.add_batch(dict(batch_code="A", variety="Starking", harvest_at="2026-01-01T00:00:00",
                          orchard="", maturity_index=None, initial_firmness=None,
                          initial_weight_g=None, packaging="", notes=""))
        self.row = dict(batch_id=1, checked_at="2026-02-01T00:00:00", firmness=8.0,
                        firmness_unit="kg/cm²", weight_g=None, tss_brix=None, starch_index=None,
                        starch_scale="", streif_index=None, color_score=None, decay_pct=None,
                        visual_score=None, notes="")

    def tearDown(self):
        self.tmp.cleanup()

    def test_rejections(self):
        for change in ({"checked_at": "2030-01-01T00:00:00"}, {"firmness": None}, {"firmness": 80}):
            with self.assertRaises(ValueError):
                db.add_quality({**self.row, **change})
        self.assertEqual(len(db.quality_df()), 0)

    def test_text_fields_are_clean_and_old_values_migrate(self):
        db.add_quality(self.row)
        with db.transaction() as c:
            c.execute("UPDATE quality_checks SET firmness_unit='kg/cm2', "
                      "starch_scale='Kullanılan iyot skalasını belirtin'")
        db.init_db()
        saved = db.quality_df().iloc[0]
        self.assertEqual(saved.firmness_unit, "kg/cm²")
        self.assertTrue(saved.starch_scale is None or saved.starch_scale != saved.starch_scale)


if __name__ == "__main__":
    unittest.main()
