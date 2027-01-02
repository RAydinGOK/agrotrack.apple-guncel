"""SQLite persistence and input validation for AgroTrack Apple."""
from pathlib import Path
import sqlite3
import math
import re
from contextlib import contextmanager
import pandas as pd

DB_PATH = Path(__file__).with_name("agrotrack.db")


def _timestamp(value, field_name):
    try:
        parsed = pd.to_datetime(value, errors="raise", utc=True)
    except Exception as exc:
        raise ValueError(f"{field_name} geçerli bir tarih/saat olmalıdır.") from exc
    if pd.isna(parsed):
        raise ValueError(f"{field_name} boş olamaz.")
    return parsed


def _reading_time(value):
    """Parse ISO or Turkish day-first text into Istanbul wall-clock time."""
    text = str(value).strip()
    try:
        if re.match(r"\d{1,2}\.\d{1,2}\.\d{4}", text):
            t = pd.to_datetime(text, format="%d.%m.%Y %H:%M")
        elif re.match(r"\d{4}-\d{2}-\d{2}", text):
            t = pd.Timestamp(text)
        else:
            raise ValueError
    except ValueError as exc:
        raise ValueError("Tarih 2026-10-05 14:30 veya 05.10.2026 14:30 biçiminde olmalı.") from exc
    if t.tzinfo is not None:
        t = t.tz_convert("Europe/Istanbul").tz_localize(None)
    if t > pd.Timestamp.now(tz="Europe/Istanbul").tz_localize(None):
        raise ValueError("Ölçüm tarihi gelecekte olamaz.")
    return t


MAX_FIRMNESS_KG_CM2 = 15  # plausibility limit; catches N entered as kg/cm²


def _not_future(parsed, field_name):
    """Records hold Turkey wall-clock time, labelled UTC for comparison."""
    now = pd.Timestamp.now(tz="Europe/Istanbul").tz_localize(None).tz_localize("UTC")
    if parsed > now:
        raise ValueError(f"{field_name} gelecekte olamaz.")


def _non_negative(value, field_name, allow_none=False):
    if value is None and allow_none:
        return
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} sayısal olmalıdır.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field_name} geçerli ve sonlu bir sayı olmalıdır.")
    if number < 0:
        raise ValueError(f"{field_name} negatif olamaz.")


def connect():
    """Open a connection with integrity settings applied every time."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def transaction():
    """Commit or roll back a unit of work and always close the connection."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with transaction() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_code TEXT NOT NULL UNIQUE,
            variety TEXT NOT NULL DEFAULT 'Starking',
            harvest_at TEXT NOT NULL,
            orchard TEXT,
            maturity_index REAL,
            initial_firmness REAL,
            initial_weight_g REAL,
            packaging TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            recorded_at TEXT NOT NULL,
            stage TEXT NOT NULL,
            temperature_c REAL NOT NULL,
            relative_humidity_pct REAL,
            location TEXT,
            source TEXT DEFAULT 'manual',
            sensor_id TEXT,
            FOREIGN KEY(batch_id) REFERENCES batches(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS quality_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            checked_at TEXT NOT NULL,
            firmness REAL,
            weight_g REAL,
            color_score REAL,
            decay_pct REAL,
            visual_score REAL,
            notes TEXT,
            FOREIGN KEY(batch_id) REFERENCES batches(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS calibrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            model_name TEXT NOT NULL,
            target_definition TEXT NOT NULL,
            training_batches INTEGER NOT NULL,
            mae_days REAL,
            r2 REAL,
            parameters_json TEXT NOT NULL,
            validation_note TEXT
        );
        -- Backward-compatible migration for databases created by earlier versions.
        """)
        columns = {row[1] for row in c.execute("PRAGMA table_info(quality_checks)").fetchall()}
        migrations = {
            "firmness_unit": "TEXT NOT NULL DEFAULT 'kg/cm²'",
            "tss_brix": "REAL",
            "starch_index": "REAL",
            "starch_scale": "TEXT",
            "streif_index": "REAL",
        }
        for column, definition in migrations.items():
            if column not in columns:
                c.execute(f"ALTER TABLE quality_checks ADD COLUMN {column} {definition}")
        c.execute("UPDATE quality_checks SET firmness_unit='kg/cm²' WHERE firmness_unit='kg/cm2'")
        c.execute("UPDATE quality_checks SET starch_scale=NULL "
                  "WHERE starch_scale='Kullanılan iyot skalasını belirtin'")
        c.executescript("""
        CREATE INDEX IF NOT EXISTS idx_readings_batch_time ON readings(batch_id, recorded_at);
        CREATE INDEX IF NOT EXISTS idx_quality_batch_time ON quality_checks(batch_id, checked_at);
        """)


def _batch_harvest_at(c, batch_id):
    row = c.execute("SELECT harvest_at FROM batches WHERE id=?", (int(batch_id),)).fetchone()
    if row is None:
        raise ValueError("Seçilen parti bulunamadı.")
    return _timestamp(row["harvest_at"], "Hasat tarihi")


def add_batch(data):
    code = str(data.get("batch_code", "")).strip()
    if not code:
        raise ValueError("Parti kodu zorunludur.")
    harvest_at = _timestamp(data.get("harvest_at"), "Hasat tarihi")
    _not_future(harvest_at, "Hasat tarihi")
    for key, label in (("maturity_index", "Olgunluk indeksi"),
                       ("initial_firmness", "Başlangıç sertliği"),
                       ("initial_weight_g", "Başlangıç ağırlığı")):
        _non_negative(data.get(key), label, allow_none=True)
    values = dict(data)
    values["batch_code"] = code
    with transaction() as c:
        if c.execute("SELECT 1 FROM batches WHERE batch_code=?", (code,)).fetchone():
            raise ValueError("Bu parti kodu zaten kayıtlı.")
        c.execute("""INSERT INTO batches
        (batch_code,variety,harvest_at,orchard,maturity_index,initial_firmness,
         initial_weight_g,packaging,notes)
        VALUES (:batch_code,:variety,:harvest_at,:orchard,:maturity_index,
         :initial_firmness,:initial_weight_g,:packaging,:notes)""", values)


def add_reading(data):
    recorded = _timestamp(data.get("recorded_at"), "Ölçüm tarihi")
    _not_future(recorded, "Ölçüm tarihi")
    try:
        temperature = float(data.get("temperature_c"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Sıcaklık sayısal olmalıdır.") from exc
    if not math.isfinite(temperature) or not -30 <= temperature <= 60:
        raise ValueError("Sıcaklık sonlu bir değer olmalı ve -30 ile 60 °C arasında bulunmalıdır.")
    rh = data.get("relative_humidity_pct")
    if rh is not None and (not math.isfinite(float(rh)) or not 0 <= float(rh) <= 100):
        raise ValueError("Bağıl nem sonlu bir değer olmalı ve 0–100 arasında bulunmalıdır.")
    with transaction() as c:
        harvest = _batch_harvest_at(c, data.get("batch_id"))
        if recorded < harvest:
            raise ValueError("Ölçüm tarihi hasat tarihinden önce olamaz.")
        c.execute("""INSERT INTO readings
        (batch_id,recorded_at,stage,temperature_c,relative_humidity_pct,
         location,source,sensor_id)
        VALUES (:batch_id,:recorded_at,:stage,:temperature_c,:relative_humidity_pct,
         :location,:source,:sensor_id)""", data)


def add_quality(data):
    checked = _timestamp(data.get("checked_at"), "Kalite kontrol tarihi")
    _not_future(checked, "Kalite kontrol tarihi")
    measured = ("firmness", "weight_g", "tss_brix", "starch_index",
                "color_score", "decay_pct", "visual_score")
    if all(data.get(key) is None for key in measured):
        raise ValueError("En az bir ölçüm değeri girin.")
    data = {**data, "firmness_unit": "kg/cm²",
            "starch_scale": (data.get("starch_scale") or "").strip() or None}
    for key, label in (("firmness", "Sertlik"), ("weight_g", "Ağırlık"),
                       ("tss_brix", "SÇKM"), ("starch_index", "Nişasta indeksi"),
                       ("streif_index", "Streif indeksi"),
                       ("color_score", "Renk skoru"), ("visual_score", "Görsel kalite skoru")):
        _non_negative(data.get(key), label, allow_none=True)
    if data.get("firmness") is not None and not 0 < float(data["firmness"]) <= MAX_FIRMNESS_KG_CM2:
        raise ValueError(f"Sertlik 0'dan büyük, en fazla {MAX_FIRMNESS_KG_CM2} kg/cm² olmalı; birimi kontrol edin.")
    if data.get("tss_brix") is not None and float(data["tss_brix"]) > 40:
        raise ValueError("SÇKM değeri %40 üzerinde olamaz; ölçüm birimini kontrol edin.")
    if data.get("color_score") is not None and not 1 <= float(data["color_score"]) <= 5:
        raise ValueError("Renk skoru 1 ile 5 arasında olmalıdır.")
    if data.get("starch_index") is not None and float(data["starch_index"]) <= 0:
        raise ValueError("Nişasta indeksi sıfırdan büyük olmalıdır.")
    decay = data.get("decay_pct")
    if decay is not None and (not math.isfinite(float(decay)) or not 0 <= float(decay) <= 100):
        raise ValueError("Çürüme oranı sonlu bir değer olmalı ve 0–100 arasında bulunmalıdır.")
    with transaction() as c:
        harvest = _batch_harvest_at(c, data.get("batch_id"))
        if checked < harvest:
            raise ValueError("Kalite kontrol tarihi hasat tarihinden önce olamaz.")
        c.execute("""INSERT INTO quality_checks
        (batch_id,checked_at,firmness,firmness_unit,weight_g,tss_brix,starch_index,
         starch_scale,streif_index,color_score,decay_pct,visual_score,notes)
        VALUES (:batch_id,:checked_at,:firmness,:firmness_unit,:weight_g,:tss_brix,
         :starch_index,:starch_scale,:streif_index,:color_score,:decay_pct,:visual_score,:notes)""", data)


def add_readings_bulk(rows):
    """Insert all rows or none."""
    with transaction() as c:
        for i, data in enumerate(rows, start=2):
            try:
                local = _reading_time(data.get("recorded_at"))
                recorded = local.tz_localize("UTC")
                if c.execute("SELECT 1 FROM readings WHERE batch_id=? AND recorded_at=?",
                             (data["batch_id"], local.isoformat())).fetchone():
                    raise ValueError("Bu parti için aynı saatte ölçüm zaten var.")
                if recorded < _batch_harvest_at(c, data["batch_id"]):
                    raise ValueError("Ölçüm tarihi hasattan önce.")
                temp = float(data["temperature_c"])
                if not -30 <= temp <= 60:
                    raise ValueError("Sıcaklık -30 ile 60 °C arasında olmalı.")
                rh = data.get("relative_humidity_pct")
                if rh is not None and not 0 <= float(rh) <= 100:
                    raise ValueError("Bağıl nem 0–100 arasında olmalı.")
            except (ValueError, TypeError) as exc:
                raise ValueError(f"CSV satır {i}: {exc}") from exc
            c.execute("""INSERT INTO readings
            (batch_id,recorded_at,stage,temperature_c,relative_humidity_pct,location,source,sensor_id)
            VALUES (:batch_id,:recorded_at,:stage,:temperature_c,:relative_humidity_pct,
             :location,:source,:sensor_id)""", {**data, "recorded_at": local.isoformat()})


def delete_record(table, record_id):
    if table not in ("batches", "readings", "quality_checks"):
        raise ValueError("Geçersiz tablo.")
    with transaction() as c:
        c.execute(f"DELETE FROM {table} WHERE id=?", (int(record_id),))


def batches_df():
    with transaction() as c:
        return pd.read_sql_query("SELECT * FROM batches ORDER BY harvest_at DESC", c)


def readings_df(batch_id=None):
    q = "SELECT r.*, b.batch_code FROM readings r JOIN batches b ON b.id=r.batch_id"
    params = ()
    if batch_id is not None:
        q += " WHERE r.batch_id=?"
        params = (int(batch_id),)
    q += " ORDER BY r.recorded_at"
    with transaction() as c:
        return pd.read_sql_query(q, c, params=params)


def quality_df(batch_id=None):
    q = "SELECT q.*, b.batch_code FROM quality_checks q JOIN batches b ON b.id=q.batch_id"
    params = ()
    if batch_id is not None:
        q += " WHERE q.batch_id=?"
        params = (int(batch_id),)
    q += " ORDER BY q.checked_at"
    with transaction() as c:
        return pd.read_sql_query(q, c, params=params)


def save_calibration(model_name, target_definition, n, mae, r2, params, note):
    with transaction() as c:
        c.execute("""INSERT INTO calibrations
        (model_name,target_definition,training_batches,mae_days,r2,parameters_json,validation_note)
        VALUES (?,?,?,?,?,?,?)""", (model_name, target_definition, n, mae, r2, params, note))


def calibrations_df():
    with transaction() as c:
        return pd.read_sql_query("SELECT * FROM calibrations ORDER BY created_at DESC, id DESC", c)
