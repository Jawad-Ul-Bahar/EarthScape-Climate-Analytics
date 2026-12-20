import os
import pandas as pd
from config import Config
from app.db import col

METRICS = [
    "Temperature_C",
    "Humidity_Pct",
    "Pressure_hPa",
    "Wind_Speed_kmh",
    "Precipitation_mm",
    "AQI",
]


def _compute_from_csv(csv_path):
    samples = []
    for chunk in pd.read_csv(csv_path, usecols=["City"] + METRICS, chunksize=250000):
        samples.append(chunk.sample(n=min(len(chunk), 25000), random_state=42))
    df = pd.concat(samples, ignore_index=True)

    docs = []
    overall = df[METRICS].corr()
    pairs_all = {}
    for i, m1 in enumerate(METRICS):
        for j in range(i + 1, len(METRICS)):
            m2 = METRICS[j]
            pairs_all[f"{m1}|{m2}"] = round(float(overall.loc[m1, m2]), 4)
    docs.append({"scope": "ALL", "n": int(len(df)), "pairs": pairs_all})

    for city, grp in df.groupby("City"):
        c_corr = grp[METRICS].corr()
        pairs = {}
        for i, m1 in enumerate(METRICS):
            for j in range(i + 1, len(METRICS)):
                m2 = METRICS[j]
                pairs[f"{m1}|{m2}"] = round(float(c_corr.loc[m1, m2]), 4)
        docs.append({"scope": city, "n": int(len(grp)), "pairs": pairs})
    return docs


def compute_and_save(csv_path=None, write_db=True):
    docs = list(col("correlation_matrix").find({}, {"_id": 0})) if write_db else []
    if not docs:
        csv_path = csv_path or os.path.join(Config.RAW_DATA_DIR, "climate_data_20_lac.csv")
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"CSV not found: {csv_path}")
        docs = _compute_from_csv(csv_path)

    all_doc = next((d for d in docs if d.get("scope") == "ALL"), docs[0])
    ranked = sorted(all_doc["pairs"].items(), key=lambda kv: abs(kv[1]), reverse=True)[:5]
    top_pairs = [
        f"{pair.replace('|', ' and ')}: r = {val:+.3f}"
        for pair, val in ranked
    ]

    for d in docs:
        d["top_pairs"] = top_pairs

    if write_db:
        col("ml_correlation").delete_many({})
        col("ml_correlation").insert_many([dict(d) for d in docs])

    return {"scopes": len(docs), "top_pairs": top_pairs}
