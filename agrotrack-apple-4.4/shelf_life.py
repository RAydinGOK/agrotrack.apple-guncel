"""Experimental, batch-aware shelf-life modelling.

The endpoint is an observed research-quality threshold, not a food-safety verdict.
Predictions must not be interpreted as a safe-consumption or expiry decision.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer

FEATURES = [
    "mean_temp_c", "max_temp_c", "temp_degree_hours_above_ref",
    "mean_rh_pct", "rh_missing_fraction", "elapsed_days",
    "initial_firmness", "initial_weight_g", "maturity_index"
]
MIN_INDEPENDENT_BATCHES = 8


def now_local():
    """Turkey wall-clock time without tz info, matching how records are stored."""
    return pd.Timestamp.now(tz="Europe/Istanbul").tz_localize(None).floor("min")


def _time_weighted_mean(r):
    """Trapezoidal mean; gaps over 7 days are excluded."""
    t = r["temperature_c"].to_numpy(dtype=float)
    hours = (r["recorded_at"] - r["recorded_at"].iloc[0]).dt.total_seconds().to_numpy() / 3600
    dt = np.diff(hours)
    valid = (dt > 0) & (dt <= 24 * 7)
    if not valid.any():
        # No defensible time coverage: do not disguise sparse points as a mean.
        return float("nan")
    mid = (t[:-1] + t[1:]) / 2
    return float(np.sum(mid[valid] * dt[valid]) / dt[valid].sum())


def trend_estimate(quality, decay_limit):
    """Linear extrapolation of one batch's own decay checks.

    Returns (status, date). status: crossed, ok, few, flat or far.
    """
    q = quality.copy()
    q["checked_at"] = pd.to_datetime(q["checked_at"], errors="coerce", utc=True)
    q["decay_pct"] = pd.to_numeric(q["decay_pct"], errors="coerce")
    q = q.dropna(subset=["checked_at", "decay_pct"]).sort_values("checked_at")
    crossed = q[q.decay_pct >= decay_limit]
    if not crossed.empty:
        return "crossed", crossed.iloc[0].checked_at.tz_localize(None)
    if q.checked_at.nunique() < 2:
        return "few", None
    first = q.checked_at.iloc[0]
    days = (q.checked_at - first).dt.total_seconds().to_numpy() / 86400
    slope, intercept = np.polyfit(days, q.decay_pct.to_numpy(dtype=float), 1)
    if slope <= 1e-9:
        return "flat", None
    target = max((decay_limit - intercept) / slope, days[-1])
    if target - days[-1] > 365:
        return "far", None
    return "ok", (first + pd.Timedelta(days=float(target))).tz_localize(None)


def _prepare_readings(readings):
    r = readings.copy()
    r["recorded_at"] = pd.to_datetime(r["recorded_at"], errors="coerce", utc=True)
    r["temperature_c"] = pd.to_numeric(r["temperature_c"], errors="coerce")
    if "relative_humidity_pct" not in r:
        r["relative_humidity_pct"] = np.nan
    r["relative_humidity_pct"] = pd.to_numeric(r["relative_humidity_pct"], errors="coerce")
    r = r.dropna(subset=["recorded_at", "temperature_c"])
    return r.sort_values("recorded_at")


def _degree_hours(r, reference_c=0.0):
    """Trapezoidal exposure integral; long gaps are not silently bridged."""
    if len(r) < 2:
        return 0.0
    t = r["temperature_c"].to_numpy(dtype=float)
    hours = (r["recorded_at"] - r["recorded_at"].iloc[0]).dt.total_seconds().to_numpy() / 3600
    dt = np.diff(hours)
    valid = (dt > 0) & (dt <= 24 * 7)  # gaps over 7 days are unknown exposure
    avg_excess = np.maximum((t[:-1] + t[1:]) / 2 - reference_c, 0)
    return float(np.sum(avg_excess[valid] * dt[valid]))


def _features_at_time(batch, readings, cutoff):
    r = _prepare_readings(readings)
    cutoff = pd.to_datetime(cutoff, errors="coerce", utc=True)
    harvest = pd.to_datetime(batch.harvest_at, errors="coerce", utc=True)
    if pd.isna(harvest) or pd.isna(cutoff) or cutoff < harvest:
        return None
    r = r[r.recorded_at <= cutoff]
    if r.empty:
        return None
    temps = r.temperature_c
    rhs = r.relative_humidity_pct
    return {
        "mean_temp_c": _time_weighted_mean(r),
        "max_temp_c": float(temps.max()),
        "temp_degree_hours_above_ref": _degree_hours(r),
        "mean_rh_pct": float(rhs.mean()) if rhs.notna().any() else np.nan,
        "rh_missing_fraction": float(rhs.isna().mean()),
        "elapsed_days": max((cutoff - harvest).total_seconds() / 86400, 0.0),
        "initial_firmness": batch.get("initial_firmness", np.nan),
        "initial_weight_g": batch.get("initial_weight_g", np.nan),
        "maturity_index": batch.get("maturity_index", np.nan),
    }


def build_landmark_dataset(batches, readings, quality, decay_limit):
    """Build pre-endpoint landmarks; features never include post-check readings.

    The first recorded check at/above the configured decay threshold defines the
    observed endpoint. This is an interval-observed research label, not the exact
    biological onset time.
    """
    if not 0 < float(decay_limit) <= 100:
        raise ValueError("Çürüme eşiği 0 ile 100 arasında olmalıdır.")
    rows = []
    for _, batch in batches.iterrows():
        q = quality[quality.batch_id == batch.id].copy()
        r = readings[readings.batch_id == batch.id].copy()
        if q.empty or r.empty:
            continue
        q["checked_at"] = pd.to_datetime(q.checked_at, errors="coerce", utc=True)
        q["decay_pct"] = pd.to_numeric(q.decay_pct, errors="coerce")
        harvest = pd.to_datetime(batch.harvest_at, errors="coerce", utc=True)
        q = q.dropna(subset=["checked_at", "decay_pct"])
        q = q[q.checked_at >= harvest].sort_values("checked_at")
        if q.empty:
            continue
        crossed = q[q.decay_pct >= float(decay_limit)]
        if crossed.empty:
            continue
        endpoint = crossed.iloc[0].checked_at
        pre_endpoint = q[q.checked_at < endpoint]
        for _, check in pre_endpoint.iterrows():
            features = _features_at_time(batch, r, check.checked_at)
            if features is None:
                continue
            rows.append({
                "batch_id": int(batch.id), "batch_code": batch.batch_code,
                "check_at": check.checked_at.isoformat(),
                "target_days": max((endpoint - check.checked_at).total_seconds() / 86400, 0.0),
                **features,
            })
    return pd.DataFrame(rows)


def current_batch_features(batch, readings, now=None):
    now = now if now is not None else now_local()
    return _features_at_time(batch, readings, now)


def train_model(feature_df):
    """Grouped CV; report both landmark-weighted and equal-batch MAE."""
    required = {"batch_id", "target_days", *FEATURES}
    missing = required.difference(feature_df.columns)
    if missing:
        raise ValueError("Model verisinde eksik sütunlar: " + ", ".join(sorted(missing)))
    df = feature_df.dropna(subset=["batch_id", "target_days"]).copy()
    df["target_days"] = pd.to_numeric(df.target_days, errors="coerce")
    df = df.dropna(subset=["target_days"])
    batch_count = int(df.batch_id.nunique())
    if batch_count < MIN_INDEPENDENT_BATCHES:
        raise ValueError(
            f"Kalibrasyon için en az {MIN_INDEPENDENT_BATCHES} bağımsız parti gerekir. "
            f"Mevcut parti: {batch_count}."
        )
    X = df[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = df.target_days
    groups = df.batch_id
    n_splits = min(5, batch_count)
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestRegressor(
            n_estimators=300, min_samples_leaf=2, random_state=42,
            max_features=0.8, n_jobs=1
        ),
    )
    cv = GroupKFold(n_splits=n_splits)
    predictions = cross_val_predict(model, X, y, cv=cv, groups=groups)
    landmark_mae = float(mean_absolute_error(y, predictions))
    scored = pd.DataFrame({"batch_id": groups.to_numpy(),
                           "absolute_error": np.abs(y.to_numpy() - predictions)})
    per_batch_mae = scored.groupby("batch_id").absolute_error.mean()
    batch_mae = float(per_batch_mae.mean())
    r2 = float(r2_score(y, predictions)) if len(y) > 2 else float("nan")
    baseline = np.zeros(len(y))
    for train, test in cv.split(X, y, groups):
        baseline[test] = y.iloc[train].mean()
    base_err = pd.DataFrame({"batch_id": groups.to_numpy(), "e": np.abs(y.to_numpy() - baseline)})
    model.fit(X, y)
    metrics = {
        "baseline_mae_days": float(base_err.groupby("batch_id").e.mean().mean()),
        "landmark_mae_days": landmark_mae,
        "batch_mae_days": batch_mae,
        "r2_landmark_weighted": r2,
        "landmarks": int(len(df)),
        "independent_batches": batch_count,
        "cv_splits": n_splits,
    }
    return model, metrics, batch_count


def predict_total_days(model, feature_row):
    x = pd.DataFrame([{key: feature_row.get(key, np.nan) for key in FEATURES}])
    prediction = float(model.predict(x)[0])
    if not np.isfinite(prediction):
        raise ValueError("Model geçerli bir tahmin üretemedi.")
    return max(prediction, 0.0)
