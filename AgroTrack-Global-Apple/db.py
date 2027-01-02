"""SQLite persistence and input validation for AgroTrack Apple."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import sqlite3
import math
from contextlib import contextmanager
import pandas as pd

DB_PATH = Path(__file__).with_name("agrotrack.db")
LOCAL_TIMEZONE = ZoneInfo("Europe/Istanbul")
MAX_CLOCK_SKEW = timedelta(minutes=10)


def _timestamp(value, field_name):
    """Normalize timestamps to UTC; naive user-entered values mean Europe/Istanbul."""
    try:
        parsed = pd.Timestamp(value)
    except Exception as exc:
        raise ValueError(f"{field_name} geçerli bir tarih/saat olmalıdır.") from exc
    if pd.isna(parsed):
        raise ValueError(f"{field_name} boş olamaz.")
    if parsed.tzinfo is None:
        parsed = parsed.tz_localize(LOCAL_TIMEZONE)
    return parsed.tz_convert("UTC")


def _utc_iso(value, field_name):
    return _timestamp(value, field_name).isoformat()


def _reject_future(value, field_name):
    if value > pd.Timestamp.now(tz="UTC") + MAX_CLOCK_SKEW:
        raise ValueError(f"{field_name} gelecekte olamaz (en fazla 10 dakika saat farkına izin verilir).")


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
    _reject_future(_timestamp(data.get("harvest_at"), "Hasat tarihi"), "Hasat tarihi")
    for key, label in (("maturity_index", "Olgunluk indeksi"),
                       ("initial_firmness", "Başlangıç sertliği"),
                       ("initial_weight_g", "Başlangıç ağırlığı")):
        _non_negative(data.get(key), label, allow_none=True)
    values = dict(data)
    values["batch_code"] = code
    values["harvest_at"] = _utc_iso(data.get("harvest_at"), "Hasat tarihi")
    with transaction() as c:
        c.execute("""INSERT INTO batches
        (batch_code,variety,harvest_at,orchard,maturity_index,initial_firmness,
         initial_weight_g,packaging,notes)
        VALUES (:batch_code,:variety,:harvest_at,:orchard,:maturity_index,
         :initial_firmness,:initial_weight_g,:packaging,:notes)""", values)


def add_reading(data):
    recorded = _timestamp(data.get("recorded_at"), "Ölçüm tarihi")
    _reject_future(recorded, "Ölçüm tarihi")
    try:
        temperature = float(data.get("temperature_c"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Sıcaklık sayısal olmalıdır.") from exc
    if not math.isfinite(temperature) or not -30 <= temperature <= 60:
        raise ValueError("Sıcaklık sonlu bir değer olmalı ve -30 ile 60 °C arasında bulunmalıdır.")
    rh = data.get("relative_humidity_pct")
    if rh is not None and (not math.isfinite(float(rh)) or not 0 <= float(rh) <= 100):
        raise ValueError("Bağıl nem sonlu bir değer olmalı ve 0–100 arasında bulunmalıdır.")
    values = dict(data)
    values["recorded_at"] = recorded.isoformat()
    with transaction() as c:
        harvest = _batch_harvest_at(c, data.get("batch_id"))
        if recorded < harvest:
            raise ValueError("Ölçüm tarihi hasat tarihinden önce olamaz.")
        c.execute("""INSERT INTO readings
        (batch_id,recorded_at,stage,temperature_c,relative_humidity_pct,
         location,source,sensor_id)
        VALUES (:batch_id,:recorded_at,:stage,:temperature_c,:relative_humidity_pct,
         :location,:source,:sensor_id)""", values)


def add_quality(data):
    checked = _timestamp(data.get("checked_at"), "Kalite kontrol tarihi")
    _reject_future(checked, "Kalite kontrol tarihi")
    for key, label in (("firmness", "Sertlik"), ("weight_g", "Ağırlık"),
                       ("color_score", "Renk skoru"), ("visual_score", "Görsel kalite skoru")):
        _non_negative(data.get(key), label, allow_none=True)
    decay = data.get("decay_pct")
    if decay is not None and (not math.isfinite(float(decay)) or not 0 <= float(decay) <= 100):
        raise ValueError("Çürüme oranı sonlu bir değer olmalı ve 0–100 arasında bulunmalıdır.")
    values = dict(data)
    values["checked_at"] = checked.isoformat()
    with transaction() as c:
        harvest = _batch_harvest_at(c, data.get("batch_id"))
        if checked < harvest:
            raise ValueError("Kalite kontrol tarihi hasat tarihinden önce olamaz.")
        c.execute("""INSERT INTO quality_checks
        (batch_id,checked_at,firmness,weight_g,color_score,decay_pct,visual_score,notes)
        VALUES (:batch_id,:checked_at,:firmness,:weight_g,:color_score,:decay_pct,
         :visual_score,:notes)""", values)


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
