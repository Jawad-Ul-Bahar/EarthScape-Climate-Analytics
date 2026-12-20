import argparse
import glob
import os
import time
from datetime import datetime, timezone
from config import Config
from app.db import col
from app.monitor import get_logger
from ml.anomaly import train_and_score
from ml.correlation import compute_and_save
from ml.trend import train_and_forecast


def _prune_old_versions(prefix, keep=3):
    pattern = os.path.join(Config.MODEL_DIR, f"{prefix}_*.joblib")
    files = sorted(
        [p for p in glob.glob(pattern) if not p.endswith("_latest.joblib")],
        key=os.path.getmtime,
        reverse=True,
    )
    for old_path in files[keep:]:
        os.remove(old_path)


def retrain_all(since=False):
    if since:
        meta = col("data_meta").find_one({"_id": "dataset_meta"})
        last_run = col("ml_runs").find_one(sort=[("timestamp", -1)])
        if meta and last_run and meta.get("loaded_at") == last_run.get("data_loaded_at"):
            print("Skipping retrain: data has not changed since last ML run.")
            return None

    start = time.perf_counter()
    version_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    anom_res = train_and_score(version_tag=version_tag, write_db=True)
    trend_res = train_and_forecast(version_tag=version_tag, write_db=True)
    corr_res = compute_and_save(write_db=True)

    _prune_old_versions("anomaly_models", keep=3)
    _prune_old_versions("trend_models", keep=3)

    duration = round(time.perf_counter() - start, 2)
    meta = col("data_meta").find_one({"_id": "dataset_meta"}) or {}

    run_doc = {
        "version": version_tag,
        "duration_sec": duration,
        "data_loaded_at": meta.get("loaded_at", ""),
        "anomaly": anom_res,
        "trend": trend_res,
        "correlation": corr_res,
        "timestamp": datetime.now(timezone.utc),
    }
    col("ml_runs").insert_one(dict(run_doc))
    get_logger().info("ML retrain %s completed in %.2fs (avg temp MAE %.3f)", version_tag, duration, trend_res["avg_temp_mae"])

    print(
        f"ML retrain {version_tag} done in {duration}s | "
        f"anomalies: {anom_res['anomalies_saved']} | "
        f"avg temp MAE: {trend_res['avg_temp_mae']} C | "
        f"corr scopes: {corr_res['scopes']}"
    )
    return run_doc


def main():
    parser = argparse.ArgumentParser(description="Retrain anomaly, trend, and correlation models.")
    parser.add_argument("--since", action="store_true", help="Retrain only if data_meta is newer than last run")
    args = parser.parse_args()
    retrain_all(since=args.since)


if __name__ == "__main__":
    main()
