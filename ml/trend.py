import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from config import Config
from app.db import col

LATEST_TREND_FILE = "trend_models_latest.joblib"


def _load_yearly_series():
    docs = list(col("climate_monthly").find({}, {"_id": 0, "city": 1, "year": 1, "month": 1, "temp_mean": 1, "aqi_mean": 1, "precip_total": 1}))
    if docs:
        df = pd.DataFrame(docs)
        yearly = df.groupby(["city", "year"], as_index=False).agg(
            temp_mean=("temp_mean", "mean"),
            aqi_mean=("aqi_mean", "mean"),
            # Annual rainfall is the sum of calibrated monthly totals.
            precip_total=("precip_total", "sum"),
            months=("month", "count"),
        )
        # A partial year (fewer than 12 monthly docs) has no meaningful
        # annual rainfall total, so exclude it from the precip series.
        yearly.loc[yearly["months"] < 12, "precip_total"] = np.nan
        return yearly.drop(columns=["months"])

    csv_path = os.path.join(Config.RAW_DATA_DIR, "climate_data_20_lac.csv")
    if not os.path.exists(csv_path):
        return pd.DataFrame(columns=["city", "year", "temp_mean", "aqi_mean", "precip_total"])

    acc = {}
    for chunk in pd.read_csv(csv_path, usecols=["Timestamp", "City", "Temperature_C", "AQI"], chunksize=250000):
        chunk["year"] = chunk["Timestamp"].str.slice(0, 4).astype(int)
        for (city, yr), grp in chunk.groupby(["City", "year"]):
            k = (city, int(yr))
            if k not in acc:
                acc[k] = [0, 0.0, 0.0]
            acc[k][0] += len(grp)
            acc[k][1] += float(grp["Temperature_C"].sum())
            acc[k][2] += float(grp["AQI"].sum())
    rows = [{"city": c, "year": y, "temp_mean": v[1] / v[0], "aqi_mean": v[2] / v[0]} for (c, y), v in acc.items()]
    return pd.DataFrame(rows)


def train_and_forecast(yearly_df=None, version_tag=None, write_db=True):
    if yearly_df is None:
        yearly_df = _load_yearly_series()
    if yearly_df.empty:
        raise RuntimeError("No yearly climate data available for trend training.")

    os.makedirs(Config.MODEL_DIR, exist_ok=True)
    saved_models = {}
    forecast_docs = []
    mae_summary = []

    for city, grp in yearly_df.groupby("city"):
        grp = grp.sort_values("year")
        years = grp["year"].to_numpy(dtype=float).reshape(-1, 1)
        last_year = int(years.max())
        future_years = np.arange(last_year + 1, last_year + 6, dtype=float).reshape(-1, 1)

        metric_specs = [("temp_mean", "temperature"), ("aqi_mean", "aqi")]
        if "precip_total" in grp.columns and grp["precip_total"].notna().any():
            metric_specs.append(("precip_total", "precipitation"))
        for metric_col, metric_name in metric_specs:
            metric_grp = grp.dropna(subset=[metric_col])
            years = metric_grp["year"].to_numpy(dtype=float).reshape(-1, 1)
            last_year = int(years.max())
            future_years = np.arange(last_year + 1, last_year + 6, dtype=float).reshape(-1, 1)
            y = metric_grp[metric_col].to_numpy(dtype=float)

            # Hold-out last 3 years if enough history exists
            if len(y) >= 6:
                X_tr, y_tr = years[:-3], y[:-3]
                X_va, y_va = years[-3:], y[-3:]
            else:
                X_tr, y_tr = years, y
                X_va, y_va = years, y

            lr = LinearRegression().fit(X_tr, y_tr)
            rf = RandomForestRegressor(n_estimators=100, random_state=42).fit(X_tr, y_tr)

            mae_lr = float(mean_absolute_error(y_va, lr.predict(X_va)))
            mae_rf = float(mean_absolute_error(y_va, rf.predict(X_va)))

            if mae_lr <= mae_rf:
                best_name = "LinearRegression"
                best_mae = mae_lr
                best_model = LinearRegression().fit(years, y)
            else:
                best_name = "RandomForestRegressor"
                best_mae = mae_rf
                best_model = RandomForestRegressor(n_estimators=100, random_state=42).fit(years, y)

            full_lr = LinearRegression().fit(years, y)
            slope_decade = round(float(full_lr.coef_[0]) * 10.0, 3)

            saved_models[f"{city}|{metric_name}"] = best_model
            mae_summary.append({"city": city, "metric": metric_name, "model": best_name, "mae": round(best_mae, 3)})

            all_years = np.vstack([years, future_years])
            preds = best_model.predict(all_years)
            obs_lookup = {int(yr): float(val) for yr, val in zip(years.ravel(), y)}

            for yr_f, pred_val in zip(all_years.ravel(), preds):
                if metric_name == "precipitation":
                    pred_val = max(0.0, float(pred_val))  # rainfall cannot be negative
                yr_i = int(yr_f)
                forecast_docs.append({
                    "city": city,
                    "metric": metric_name,
                    "year": yr_i,
                    "observed": round(obs_lookup[yr_i], 3) if yr_i in obs_lookup else None,
                    "value": round(float(pred_val), 3),
                    "model_name": best_name,
                    "mae": round(best_mae, 3),
                    "slope_per_decade": slope_decade,
                    "is_forecast": yr_i > last_year,
                })

    latest_path = os.path.join(Config.MODEL_DIR, LATEST_TREND_FILE)
    joblib.dump(saved_models, latest_path)
    if version_tag:
        joblib.dump(saved_models, os.path.join(Config.MODEL_DIR, f"trend_models_{version_tag}.joblib"))

    if write_db:
        col("ml_forecast").delete_many({})
        if forecast_docs:
            col("ml_forecast").insert_many(forecast_docs, ordered=False)

    avg_temp_mae = np.mean([m["mae"] for m in mae_summary if m["metric"] == "temperature"])
    return {
        "models_saved": len(saved_models),
        "forecast_rows": len(forecast_docs),
        "avg_temp_mae": round(float(avg_temp_mae), 3),
    }
