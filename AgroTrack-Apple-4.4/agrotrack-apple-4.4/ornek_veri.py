"""Tamamen uydurma örnek veri ekler (gerçek ölçüm değildir). Yalnız boş veritabanında çalışır."""
from datetime import datetime, timedelta

import db

def yukle():
    db.init_db()
    if not db.batches_df().empty:
        return False

    start = datetime(2026, 9, 20, 9, 0)
    for n in (1, 2):
        harvest = start + timedelta(days=5 * (n - 1))
        db.add_batch(dict(batch_code=f"ORNEK-{n:03d}", variety="Starking", harvest_at=harvest.isoformat(),
                          orchard="Örnek bahçe", maturity_index=None, initial_firmness=8.0,
                          initial_weight_g=200.0, packaging="Kasa", notes="UYDURMA ÖRNEK VERİ"))
        for day in range(1, 61):
            db.add_reading(dict(batch_id=n, recorded_at=(harvest + timedelta(days=day)).isoformat(),
                                stage="Soğuk hava deposu", temperature_c=1.0 + 0.5 * (day % 3),
                                relative_humidity_pct=90, location="Örnek depo", source="manual", sensor_id=""))
        for i, day in enumerate((1, 30, 60)):
            db.add_quality(dict(batch_id=n, checked_at=(harvest + timedelta(days=day)).isoformat(),
                                firmness=8.0 - 0.6 * i, firmness_unit="kg/cm²", weight_g=200 - 3 * i,
                                tss_brix=12 + 0.5 * i, starch_index=4 + i, starch_scale="Örnek skala",
                                streif_index=(8.0 - 0.6 * i) / ((12 + 0.5 * i) * (4 + i)),
                                color_score=5, decay_pct=0.7 * n * i, visual_score=5 - 0.5 * i, notes="UYDURMA"))
    return True


if __name__ == "__main__":
    if yukle():
        print("Örnek veri eklendi. Çalıştırın: streamlit run app.py")
    else:
        print("Veritabanında kayıt var; gerçek verilerle karışmaması için örnek eklenmedi.")
