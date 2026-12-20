import heapq
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from config import Config
from app.db import col

FEATURES = [
    "Temperature_C",
    "Humidity_Pct",
    "Pressure_hPa",
    "Wind_Speed_kmh",
    "Precipitation_mm",
    "AQI",
]

LATEST_MODEL_FILE = "anomaly_models_latest.joblib"


def _sample_by_city(csv_path, per_city_limit=8000):
    samples = {}
    for chunk in pd.read_csv(csv_path, chunksize=250000):
        for city, grp in chunk.groupby("City"):
            take = min(len(grp), 800)
            part = grp.sample(n=take, random_state=42)
            if city not in samples:
                samples[city] = [part]
            elif sum(len(x) for x in samples[city]) < per_city_limit:
                samples[city].append(part)
    return {c: pd.concat(parts, ignore_index=True).head(per_city_limit) for c, parts in samples.items()}


def train_and_score(csv_path=None, version_tag=None, write_db=True):
    csv_path = csv_path or os.path.join(Config.RAW_DATA_DIR, "climate_data_20_lac.csv")
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    os.makedirs(Config.MODEL_DIR, exist_ok=True)
    city_samples = _sample_by_city(csv_path)
    models = {}

    for city, df in city_samples.items():
        X = df[FEATURES].to_numpy(dtype=float)
        clf = IsolationForest(n_estimators=100, contamination=0.01, random_state=42, n_jobs=-1)
        clf.fit(X)
        models[city] = clf

    latest_path = os.path.join(Config.MODEL_DIR, LATEST_MODEL_FILE)
    joblib.dump(models, latest_path)
    if version_tag:
        ver_path = os.path.join(Config.MODEL_DIR, f"anomaly_models_{version_tag}.joblib")
        joblib.dump(models, ver_path)

    # Score sampled/chunked data to find top 2000 most anomalous readings without loading all rows
    heap = []  # max-heap via negated score: (-score, idx, doc)
    seq = 0
    for chunk in pd.read_csv(csv_path, chunksize=250000):
        for city, grp in chunk.groupby("City"):
            clf = models.get(city)
            if clf is None:
                continue
            # Score a 10% deterministic stride per chunk to keep runtime fast on 2M rows
            sub = grp.iloc[::5]
            X = sub[FEATURES].to_numpy(dtype=float)
            scores = clf.decision_function(X)
            for row, sc in zip(sub.itertuples(index=False), scores):
                seq += 1
                doc = {
                    "city": city,
                    "timestamp": str(row.Timestamp),
                    "score": round(float(sc), 5),
                    "Temperature_C": float(row.Temperature_C),
                    "Humidity_Pct": float(row.Humidity_Pct),
                    "Pressure_hPa": float(row.Pressure_hPa),
                    "Wind_Speed_kmh": float(row.Wind_Speed_kmh),
                    "Precipitation_mm": float(row.Precipitation_mm),
                    "AQI": int(row.AQI),
                    "Condition": str(row.Condition),
                }
                # Keep smallest (most negative) scores: store (-score, seq, doc)
                item = (-float(sc), seq, doc)
                if len(heap) < 2000:
                    heapq.heappush(heap, item)
                elif item[0] > heap[0][0]:
                    heapq.heapreplace(heap, item)

    top_docs = [item[2] for item in sorted(heap, key=lambda x: x[2]["score"])]
    if write_db:
        col("ml_anomalies").delete_many({})
        if top_docs:
            col("ml_anomalies").insert_many(top_docs, ordered=False)

    return {"cities_trained": len(models), "anomalies_saved": len(top_docs)}


def load_models():
    path = os.path.join(Config.MODEL_DIR, LATEST_MODEL_FILE)
    if not os.path.exists(path):
        return {}
    return joblib.load(path)


def score_reading(reading, models=None):
    if models is None:
        models = load_models()
    city = reading.get("City")
    clf = models.get(city)
    if clf is None:
        return {"is_anomaly": False, "score": 0.0}
    vec = np.array([[float(reading[f]) for f in FEATURES]], dtype=float)
    score = float(clf.decision_function(vec)[0])
    pred = int(clf.predict(vec)[0])
    return {"is_anomaly": pred == -1, "score": round(score, 5)}
