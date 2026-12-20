import json
import os
from datetime import datetime, timezone
from pymongo import UpdateOne
from config import Config
from app.db import col
from app.monitor import get_logger
from ingestion.calibration import calibrate_monthly_docs

METRICS = [
    "Temperature_C",
    "Humidity_Pct",
    "Pressure_hPa",
    "Wind_Speed_kmh",
    "Precipitation_mm",
    "AQI",
]


def load_tsv_results(results_dir=None):
    results_dir = results_dir or os.path.join(Config.PROCESSED_DATA_DIR, "results")
    avg_path = os.path.join(results_dir, "avg.tsv")
    ext_path = os.path.join(results_dir, "extreme.tsv")
    corr_path = os.path.join(results_dir, "corr.tsv")

    if not os.path.exists(avg_path):
        raise FileNotFoundError(f"Missing MapReduce output: {avg_path}")

    monthly_ops = []
    cities_set = set()
    total_records = 0
    min_ym = None
    max_ym = None

    with open(avg_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            city, year_s, month_s = parts[0].split(",")
            year = int(year_s)
            month = int(month_s)
            records = int(parts[1])
            conds = json.loads(parts[12])

            doc = {
                "city": city,
                "year": year,
                "month": month,
                "records": records,
                "temp_mean": float(parts[2]),
                "temp_min": float(parts[3]),
                "temp_max": float(parts[4]),
                "humidity_mean": float(parts[5]),
                "pressure_mean": float(parts[6]),
                "wind_mean": float(parts[7]),
                "wind_max": float(parts[8]),
                "precip_total": float(parts[9]),
                "aqi_mean": float(parts[10]),
                "aqi_max": float(parts[11]),
                "conditions": conds,
            }
            monthly_ops.append(doc)
            cities_set.add(city)
            total_records += records
            ym = f"{year}-{month:02d}"
            if min_ym is None or ym < min_ym:
                min_ym = ym
            if max_ym is None or ym > max_ym:
                max_ym = ym

    # Same precipitation calibration as the pandas loader, so MapReduce
    # results cannot reintroduce ~4,210 mm/year synthetic rainfall.
    calibrate_monthly_docs(monthly_ops)
    col("climate_monthly").delete_many({})
    if monthly_ops:
        col("climate_monthly").bulk_write(
            [UpdateOne({"city": d["city"], "year": d["year"], "month": d["month"]},
                       {"$set": d}, upsert=True) for d in monthly_ops],
            ordered=False,
        )

    col("extreme_events").delete_many({})
    ext_docs = []
    if os.path.exists(ext_path):
        with open(ext_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                ev_type, city, ts, val_s, unit, thr = line.split("\t")
                val = float(val_s)
                sev = "danger" if (
                    (ev_type == "Heatwave" and val >= 47.0) or
                    (ev_type == "High AQI" and val >= 350) or
                    (ev_type == "Heavy Rain" and val >= 80) or
                    (ev_type == "High Wind" and val >= 55)
                ) else "warn"
                ext_docs.append({
                    "type": ev_type,
                    "city": city,
                    "timestamp": ts,
                    "value": val,
                    "unit": unit,
                    "threshold": thr,
                    "severity": sev,
                })
    if ext_docs:
        col("extreme_events").insert_many(ext_docs, ordered=False)

    col("correlation_matrix").delete_many({})
    corr_docs = []
    if os.path.exists(corr_path):
        scopes = {}
        with open(corr_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                scope, mx, my, r_s, n_s = line.split("\t")
                if scope not in scopes:
                    scopes[scope] = {"scope": scope, "n": int(n_s), "pairs": {}}
                scopes[scope]["pairs"][f"{mx}|{my}"] = round(float(r_s), 4)
        corr_docs = list(scopes.values())
    if corr_docs:
        col("correlation_matrix").insert_many(corr_docs)

    meta_doc = {
        "_id": "dataset_meta",
        "total_records": total_records,
        "date_start": f"{min_ym}-01" if min_ym else "2000-01-01",
        "date_end": f"{max_ym}-05" if max_ym else "2019-01-05",
        "cities": sorted(cities_set),
        "conditions": ["Clear", "Partly Cloudy", "Cloudy", "Rain", "Haze", "Thunderstorm", "Fog"],
        "loaded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "mapreduce",
    }
    col("data_meta").replace_one({"_id": "dataset_meta"}, meta_doc, upsert=True)
    get_logger().info("Loaded MapReduce results into MongoDB (%d records, %d monthly docs)", total_records, len(monthly_ops))
    return meta_doc


if __name__ == "__main__":
    meta = load_tsv_results()
    print(f"Loaded MapReduce results: {meta['total_records']} records across {len(meta['cities'])} cities.")
