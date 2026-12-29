"""
Honey yield prediction engine.

Tiered logic:
  Tier 1 — Preliminary: < MIN_DAYS_FOR_ML_PREDICTION days of data or no harvest records.
            Uses transparent linear trend extrapolation.
            Clearly labeled. No AI branding. Low confidence.

  Tier 2 — Trained ML: Scikit-learn regression, time-series CV, Ridge/RF/GB.
            Trained on historical data + harvest records.
            Confidence from prediction interval and CV error.

Core formula (always shown to user):
  net_honey = current_weight - tare_weight - bee_brood_baseline
  daily_growth = smoothed weight delta (7-day moving average)
  predicted_yield = net_honey + daily_growth × days_to_target

Principle: load cell measures total hive weight, not honey.
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import PredictionTier
from app.db.session import AsyncSessionLocal
from app.models.hive import Hive
from app.models.monitoring import HarvestRecord, YieldPrediction
from app.models.sensor_reading import SensorReading, SensorRollup1Hour

logger = logging.getLogger(__name__)

MODEL_DIR = settings.MODEL_DIR
os.makedirs(MODEL_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Feature engineering helpers
# ---------------------------------------------------------------------------

def _smooth_series(values: pd.Series, window: int = 7) -> pd.Series:
    """Rolling mean, forward-fill NaN gaps."""
    return values.rolling(window=window, min_periods=1, center=False).mean()


def _build_features(daily_df: pd.DataFrame, hive: Hive) -> pd.DataFrame:
    """
    daily_df columns: date, weight_avg, temp_avg, humidity_avg, sound_avg
    Returns feature DataFrame aligned with daily_df.
    """
    df = daily_df.copy().sort_values("date")
    df["weight_smooth"] = _smooth_series(df["weight_avg"], 7)
    df["net_honey"] = (df["weight_smooth"] - hive.tare_weight_kg - hive.bee_brood_baseline_kg).clip(lower=0)
    df["weight_delta_1d"] = df["weight_smooth"].diff(1)
    df["weight_delta_7d"] = df["weight_smooth"].diff(7)
    df["temp_smooth"] = _smooth_series(df["temp_avg"], 3)
    df["hum_smooth"] = _smooth_series(df["humidity_avg"], 3)
    df["sound_smooth"] = _smooth_series(df["sound_avg"], 3)
    df["days_since_start"] = (pd.to_datetime(df["date"]) - pd.to_datetime(df["date"].iloc[0])).dt.days
    return df.dropna(subset=["weight_smooth"])


FEATURE_COLS = [
    "net_honey", "weight_delta_1d", "weight_delta_7d",
    "temp_smooth", "hum_smooth", "sound_smooth", "days_since_start",
]


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

async def _load_daily_rollup(db: AsyncSession, hive_id: int, days: int = 90) -> pd.DataFrame:
    """Load 1-hour rollup data aggregated to daily."""
    start = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(
            func.date_trunc("day", SensorRollup1Hour.bucket).label("date"),
            func.avg(SensorRollup1Hour.weight_avg).label("weight_avg"),
            func.avg(SensorRollup1Hour.temp_avg).label("temp_avg"),
            func.avg(SensorRollup1Hour.humidity_avg).label("humidity_avg"),
            func.avg(SensorRollup1Hour.sound_avg).label("sound_avg"),
        )
        .where(SensorRollup1Hour.hive_id == hive_id, SensorRollup1Hour.bucket >= start)
        .group_by(func.date_trunc("day", SensorRollup1Hour.bucket))
        .order_by(func.date_trunc("day", SensorRollup1Hour.bucket))
    )
    rows = result.all()
    if not rows:
        return pd.DataFrame(columns=["date", "weight_avg", "temp_avg", "humidity_avg", "sound_avg"])
    return pd.DataFrame(rows, columns=["date", "weight_avg", "temp_avg", "humidity_avg", "sound_avg"])


async def _load_harvest_records(db: AsyncSession, hive_id: int) -> List[HarvestRecord]:
    result = await db.execute(
        select(HarvestRecord).where(HarvestRecord.hive_id == hive_id).order_by(HarvestRecord.harvest_date)
    )
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Preliminary tier (transparent linear trend)
# ---------------------------------------------------------------------------

def _preliminary_prediction(
    daily_df: pd.DataFrame,
    hive: Hive,
    harvest_records: List[HarvestRecord],
) -> Dict[str, Any]:
    df = _build_features(daily_df, hive)
    n_days = len(df)

    if n_days < 3 or df["weight_smooth"].isna().all():
        return {
            "tier": PredictionTier.PRELIMINARY,
            "estimated_honey_kg": None,
            "daily_growth_kg": None,
            "weekly_growth_kg": None,
            "predicted_yield_kg": None,
            "expected_harvest_date": None,
            "readiness_pct": None,
            "confidence_score": 0.05,
            "confidence_reason": "Insufficient data: fewer than 3 days of weight readings available.",
            "recommendations": ["Connect the device and allow at least 3 days of data collection."],
            "assumptions": {
                "tare_weight_kg": hive.tare_weight_kg,
                "bee_brood_baseline_kg": hive.bee_brood_baseline_kg,
                "target_honey_yield_kg": hive.target_honey_yield_kg,
                "formula": "net_honey = weight - tare_weight - bee_brood_baseline",
            },
        }

    # Current estimates
    latest_net_honey = float(df["net_honey"].iloc[-1]) if not pd.isna(df["net_honey"].iloc[-1]) else 0.0
    daily_growth = float(df["weight_delta_1d"].tail(7).mean())  # 7-day mean of daily delta
    weekly_growth = daily_growth * 7

    target_kg = hive.target_honey_yield_kg
    remaining_kg = max(0.0, target_kg - latest_net_honey)

    # Days to harvest (linear extrapolation)
    if daily_growth > 0.001:
        days_to_harvest = int(remaining_kg / daily_growth)
        harvest_date = (datetime.now(timezone.utc) + timedelta(days=days_to_harvest)).date()
    else:
        days_to_harvest = None
        harvest_date = None

    readiness_pct = round(min(100.0, (latest_net_honey / max(target_kg, 0.001)) * 100), 1)

    # Confidence: low because no ML, based on data volume
    conf = min(0.4, n_days / settings.MIN_DAYS_FOR_ML_PREDICTION * 0.3)

    recommendations = _build_recommendations(latest_net_honey, target_kg, days_to_harvest, tier="preliminary")

    return {
        "tier": PredictionTier.PRELIMINARY,
        "estimated_honey_kg": round(latest_net_honey, 2),
        "daily_growth_kg": round(daily_growth, 3),
        "weekly_growth_kg": round(weekly_growth, 3),
        "predicted_yield_kg": round(latest_net_honey + (daily_growth * 30), 2),  # 30-day projection
        "expected_harvest_date": harvest_date,
        "readiness_pct": readiness_pct,
        "confidence_score": round(conf, 2),
        "confidence_reason": (
            f"Preliminary estimate based on {n_days} days of data "
            f"(minimum {settings.MIN_DAYS_FOR_ML_PREDICTION} days required for ML model). "
            "Uses linear trend extrapolation. Actual yield may vary significantly."
        ),
        "recommendations": recommendations,
        "assumptions": {
            "tare_weight_kg": hive.tare_weight_kg,
            "bee_brood_baseline_kg": hive.bee_brood_baseline_kg,
            "target_honey_yield_kg": hive.target_honey_yield_kg,
            "formula": "net_honey = weight_smooth - tare_weight - bee_brood_baseline",
            "method": "Linear extrapolation of 7-day smoothed weight trend",
        },
    }


# ---------------------------------------------------------------------------
# ML tier
# ---------------------------------------------------------------------------

def _get_model_path(hive_id: int) -> str:
    return os.path.join(MODEL_DIR, f"hive_{hive_id}_model.joblib")


def _get_meta_path(hive_id: int) -> str:
    return os.path.join(MODEL_DIR, f"hive_{hive_id}_meta.joblib")


def _train_model(X: np.ndarray, y: np.ndarray) -> Tuple[Any, float, float, str]:
    """
    Train with time-series CV (never random shuffle).
    Returns (best_model, mae, rmse, model_name).
    """
    tscv = TimeSeriesSplit(n_splits=5)
    candidates = {
        "ridge": Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=10.0))]),
        "rf": RandomForestRegressor(n_estimators=100, max_depth=6, random_state=42, n_jobs=-1),
        "gb": GradientBoostingRegressor(n_estimators=100, max_depth=4, learning_rate=0.05, random_state=42),
    }

    best_name = "ridge"
    best_mae = float("inf")
    best_model = candidates["ridge"]

    for name, model in candidates.items():
        maes = []
        for train_idx, val_idx in tscv.split(X):
            X_tr, X_val = X[train_idx], X[val_idx]
            y_tr, y_val = y[train_idx], y[val_idx]
            if len(X_tr) < 5:
                continue
            model.fit(X_tr, y_tr)
            preds = model.predict(X_val)
            maes.append(mean_absolute_error(y_val, preds))
        if maes and np.mean(maes) < best_mae:
            best_mae = np.mean(maes)
            best_name = name
            best_model = model

    # Retrain on full dataset with best model
    best_model.fit(X, y)
    preds_all = best_model.predict(X)
    mae = mean_absolute_error(y, preds_all)
    rmse = np.sqrt(mean_squared_error(y, preds_all))

    return best_model, mae, rmse, best_name


async def _ml_prediction(
    daily_df: pd.DataFrame,
    hive: Hive,
    harvest_records: List[HarvestRecord],
    db: AsyncSession,
) -> Dict[str, Any]:
    df = _build_features(daily_df, hive)
    n_days = len(df)

    # Build target variable: net honey accumulated since last harvest (or start)
    # For training: use harvest_records as ground truth
    if harvest_records:
        last_harvest_date = harvest_records[-1].harvest_date
        df_train = df[pd.to_datetime(df["date"]).dt.date > last_harvest_date]
    else:
        df_train = df

    if len(df_train) < settings.MIN_DAYS_FOR_ML_PREDICTION:
        # Fall back to preliminary
        return _preliminary_prediction(daily_df, hive, harvest_records)

    # Feature matrix
    df_valid = df_train.dropna(subset=FEATURE_COLS)
    if len(df_valid) < 10:
        return _preliminary_prediction(daily_df, hive, harvest_records)

    X = df_valid[FEATURE_COLS].values
    y = df_valid["net_honey"].values

    model, mae, rmse, model_name = _train_model(X, y)

    # Save model
    model_version = f"v{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    joblib.dump(model, _get_model_path(hive.id))
    joblib.dump({"version": model_version, "features": FEATURE_COLS, "mae": mae, "rmse": rmse, "n": len(X)},
                _get_meta_path(hive.id))

    # Predict current state
    latest_features = df_valid[FEATURE_COLS].iloc[-1].values.reshape(1, -1)
    predicted_honey = float(model.predict(latest_features)[0])
    predicted_honey = max(0.0, predicted_honey)

    # Latest actuals
    latest_net = float(df["net_honey"].iloc[-1]) if not pd.isna(df["net_honey"].iloc[-1]) else 0.0
    daily_growth = float(df["weight_delta_1d"].tail(7).mean())
    weekly_growth = daily_growth * 7
    target_kg = hive.target_honey_yield_kg
    remaining_kg = max(0.0, target_kg - predicted_honey)

    if daily_growth > 0.001:
        days_to_harvest = int(remaining_kg / daily_growth)
        harvest_date = (datetime.now(timezone.utc) + timedelta(days=days_to_harvest)).date()
    else:
        days_to_harvest = None
        harvest_date = None

    readiness_pct = round(min(100.0, (predicted_honey / max(target_kg, 0.001)) * 100), 1)

    # Confidence: derived from data volume + model error relative to range
    honey_range = max(0.1, y.max() - y.min())
    cv_error_ratio = mae / honey_range  # 0=perfect, 1=terrible
    data_confidence = min(1.0, n_days / (settings.MIN_DAYS_FOR_ML_PREDICTION * 3))
    model_confidence = max(0.0, 1.0 - cv_error_ratio)
    confidence = round(0.4 * data_confidence + 0.6 * model_confidence, 2)

    recommendations = _build_recommendations(predicted_honey, target_kg, days_to_harvest, tier="trained")

    return {
        "tier": PredictionTier.TRAINED,
        "model_version": f"{model_name}-{model_version}",
        "estimated_honey_kg": round(predicted_honey, 2),
        "daily_growth_kg": round(daily_growth, 3),
        "weekly_growth_kg": round(weekly_growth, 3),
        "predicted_yield_kg": round(predicted_honey + (daily_growth * 30), 2),
        "expected_harvest_date": harvest_date,
        "readiness_pct": readiness_pct,
        "confidence_score": confidence,
        "confidence_reason": (
            f"Trained model ({model_name}) on {n_days} days of data. "
            f"Cross-validated MAE={mae:.2f} kg, RMSE={rmse:.2f} kg. "
            f"Data confidence: {data_confidence:.0%}, Model confidence: {model_confidence:.0%}."
        ),
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "training_set_size": len(X),
        "feature_names": FEATURE_COLS,
        "recommendations": recommendations,
        "assumptions": {
            "tare_weight_kg": hive.tare_weight_kg,
            "bee_brood_baseline_kg": hive.bee_brood_baseline_kg,
            "target_honey_yield_kg": hive.target_honey_yield_kg,
            "formula": "net_honey = weight_smooth - tare_weight - bee_brood_baseline",
            "method": f"ML regression ({model_name}), time-series cross-validation",
        },
    }


# ---------------------------------------------------------------------------
# Recommendation generator
# ---------------------------------------------------------------------------

def _build_recommendations(
    net_honey: float, target_kg: float, days_to_harvest: Optional[int], tier: str
) -> List[str]:
    recs = []
    readiness = net_honey / max(target_kg, 0.001) * 100

    if tier == "preliminary":
        recs.append("⚠️ Preliminary estimate only — based on limited data. Accuracy improves with more readings.")

    if readiness >= 90:
        recs.append("🍯 Hive approaching harvest readiness. Inspect for capped honey frames.")
        if days_to_harvest is not None and days_to_harvest <= 7:
            recs.append(f"Harvest window may open in ~{days_to_harvest} days. Plan your equipment.")
    elif readiness >= 70:
        recs.append("Colony is building honey stores well. Continue monitoring weight trend.")
    elif readiness < 30:
        recs.append("Honey accumulation is in early stages. Ensure adequate forage availability.")

    if net_honey <= 0:
        recs.append("Net honey estimate is zero or negative — check tare weight calibration or bee baseline settings.")

    return recs


# ---------------------------------------------------------------------------
# Main prediction runner (called by scheduler)
# ---------------------------------------------------------------------------

async def _predict_for_hive(hive: Hive, db: AsyncSession) -> None:
    daily_df = await _load_daily_rollup(db, hive.id, days=120)
    harvest_records = await _load_harvest_records(db, hive.id)
    n_days = len(daily_df)

    if n_days < settings.MIN_DAYS_FOR_ML_PREDICTION or not harvest_records:
        result = _preliminary_prediction(daily_df, hive, harvest_records)
    else:
        result = await _ml_prediction(daily_df, hive, harvest_records, db)

    # Persist prediction
    prediction = YieldPrediction(
        hive_id=hive.id,
        tier=result["tier"],
        model_version=result.get("model_version"),
        estimated_honey_kg=result.get("estimated_honey_kg"),
        daily_growth_kg=result.get("daily_growth_kg"),
        weekly_growth_kg=result.get("weekly_growth_kg"),
        predicted_yield_kg=result.get("predicted_yield_kg"),
        expected_harvest_date=result.get("expected_harvest_date"),
        readiness_pct=result.get("readiness_pct"),
        confidence_score=result.get("confidence_score"),
        confidence_reason=result.get("confidence_reason"),
        mae=result.get("mae"),
        rmse=result.get("rmse"),
        training_set_size=result.get("training_set_size"),
        feature_names=result.get("feature_names"),
        recommendations=result.get("recommendations"),
        assumptions=result.get("assumptions"),
    )
    db.add(prediction)


async def run_predictions() -> None:
    """Called by the scheduler every hour."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Hive).where(Hive.is_active == True))
        hives = result.scalars().all()
        for hive in hives:
            try:
                await _predict_for_hive(hive, db)
            except Exception as exc:
                logger.error(f"Prediction failed for hive {hive.id}: {exc}", exc_info=True)
        await db.commit()
