# Quick pandas loader so the dashboard has data before MapReduce runs; mapreduce/load_results.py replaces it.
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
from pymongo import UpdateOne
from config import Config
from app.db import col
from ingestion.calibration import calibrate_monthly_docs


def load_summary_from_csv(csv_path=None):
    csv_path = csv_path or os.path.join(Config.RAW_DATA_DIR, "climate_data_20_lac.csv")
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    agg_map = {}
    cities = set()
    total_records = 0
    min_ts = None
    max_ts = None

    for chunk in pd.read_csv(csv_path, chunksize=250000):
        chunk["Timestamp_dt"] = pd.to_datetime(chunk["Timestamp"])
        chunk["year"] = chunk["Timestamp_dt"].dt.year
        chunk["month"] = chunk["Timestamp_dt"].dt.month

        c_min = chunk["Timestamp"].min()
        c_max = chunk["Timestamp"].max()
        min_ts = c_min if min_ts is None or c_min < min_ts else min_ts
        max_ts = c_max if max_ts is None or c_max > max_ts else max_ts

        for (city, yr, mo), grp in chunk.groupby(["City", "year", "month"]):
            key = (city, int(yr), int(mo))
            cities.add(city)
            n = int(len(grp))
            total_records += n
            conds = grp["Condition"].value_counts().to_dict()

            if key not in agg_map:
                agg_map[key] = {
                    "n": 0,
                    "t_sum": 0.0, "t_min": float("inf"), "t_max": float("-inf"),
                    "h_sum": 0.0, "p_sum": 0.0, "w_sum": 0.0, "w_max": float("-inf"),
                    "pr_sum": 0.0, "a_sum": 0.0, "a_max": float("-inf"),
                    "conds": {},
                }
            acc = agg_map[key]
            acc["n"] += n
            acc["t_sum"] += float(grp["Temperature_C"].sum())
            acc["t_min"] = min(acc["t_min"], float(grp["Temperature_C"].min()))
            acc["t_max"] = max(acc["t_max"], float(grp["Temperature_C"].max()))
            acc["h_sum"] += float(grp["Humidity_Pct"].sum())
            acc["p_sum"] += float(grp["Pressure_hPa"].sum())
            acc["w_sum"] += float(grp["Wind_Speed_kmh"].sum())
            acc["w_max"] = max(acc["w_max"], float(grp["Wind_Speed_kmh"].max()))
            acc["pr_sum"] += float(grp["Precipitation_mm"].sum())
            acc["a_sum"] += float(grp["AQI"].sum())
            acc["a_max"] = max(acc["a_max"], float(grp["AQI"].max()))
            for k, v in conds.items():
                acc["conds"][k] = acc["conds"].get(k, 0) + int(v)

    # Calibrate synthetic precipitation to realistic city rainfall
    # normals before writing (see ingestion/calibration.py). Without
    # this, summing hourly readings gives ~4,210 mm per city per year.
    monthly_docs = [
        {"city": city, "year": yr, "month": mo, "precip_total": acc["pr_sum"]}
        for (city, yr, mo), acc in agg_map.items()
    ]
    calibrate_monthly_docs(monthly_docs)
    calibrated_precip = {(d["city"], d["year"], d["month"]): d["precip_total"] for d in monthly_docs}

    ops = []
    for (city, yr, mo), acc in agg_map.items():
        n = acc["n"]
        ops.append(UpdateOne(
            {"city": city, "year": yr, "month": mo},
            {"$set": {
                "city": city, "year": yr, "month": mo, "records": n,
                "temp_mean": round(acc["t_sum"] / n, 4),
                "temp_min": round(acc["t_min"], 4),
                "temp_max": round(acc["t_max"], 4),
                "humidity_mean": round(acc["h_sum"] / n, 4),
                "pressure_mean": round(acc["p_sum"] / n, 4),
                "wind_mean": round(acc["w_sum"] / n, 4),
                "wind_max": round(acc["w_max"], 4),
                "precip_total": round(calibrated_precip.get((city, yr, mo), acc["pr_sum"]), 4),
                "aqi_mean": round(acc["a_sum"] / n, 4),
                "aqi_max": round(acc["a_max"], 4),
                "conditions": acc["conds"],
            }},
            upsert=True,
        ))

    col("climate_monthly").delete_many({})
    if ops:
        col("climate_monthly").bulk_write(ops, ordered=False)

    meta_doc = {
        "_id": "dataset_meta",
        "total_records": total_records,
        "date_start": str(min_ts)[:10] if min_ts else "2000-01-01",
        "date_end": str(max_ts)[:10] if max_ts else "2019-01-05",
        "cities": sorted(cities),
        "conditions": ["Clear", "Partly Cloudy", "Cloudy", "Rain", "Haze", "Thunderstorm", "Fog"],
        "loaded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "pandas_summary",
    }
    col("data_meta").replace_one({"_id": "dataset_meta"}, meta_doc, upsert=True)
    print(f"Loaded summary: {total_records} records, {len(ops)} monthly docs.")


if __name__ == "__main__":
    load_summary_from_csv()
