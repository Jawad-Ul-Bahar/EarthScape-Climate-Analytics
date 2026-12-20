import argparse
import random
import time
from datetime import datetime, timezone
import pandas as pd
from app.alerts import evaluate_reading
from app.db import col
from app.monitor import get_logger
from ingestion.cleaner import clean_dataframe
from ml.anomaly import load_models, score_reading

DEFAULT_BASELINES = {
    "Lahore": {"temp": 24.8, "hum": 56.0, "pres": 1011.0, "wind": 10.0, "precip": 0.4, "aqi": 168},
    "Faisalabad": {"temp": 24.4, "hum": 52.0, "pres": 1011.0, "wind": 9.5, "precip": 0.2, "aqi": 138},
    "Multan": {"temp": 26.7, "hum": 46.0, "pres": 1010.0, "wind": 11.0, "precip": 0.1, "aqi": 132},
    "Islamabad": {"temp": 21.5, "hum": 58.0, "pres": 1013.0, "wind": 10.5, "precip": 0.8, "aqi": 86},
    "Quetta": {"temp": 16.2, "hum": 37.0, "pres": 1015.0, "wind": 14.0, "precip": 0.2, "aqi": 94},
    "Peshawar": {"temp": 22.8, "hum": 53.0, "pres": 1012.0, "wind": 10.0, "precip": 0.3, "aqi": 142},
    "Sialkot": {"temp": 23.6, "hum": 61.0, "pres": 1012.0, "wind": 9.0, "precip": 0.6, "aqi": 124},
    "Hyderabad": {"temp": 27.6, "hum": 55.0, "pres": 1010.0, "wind": 15.0, "precip": 0.1, "aqi": 102},
    "Karachi": {"temp": 26.2, "hum": 68.0, "pres": 1011.0, "wind": 17.0, "precip": 0.1, "aqi": 118},
    "Rawalpindi": {"temp": 21.9, "hum": 57.0, "pres": 1013.0, "wind": 10.0, "precip": 0.7, "aqi": 98},
}


def _load_city_baselines():
    baselines = dict(DEFAULT_BASELINES)
    pipeline = [
        {"$sort": {"year": -1, "month": -1}},
        {
            "$group": {
                "_id": "$city",
                "temp": {"$first": "$temp_mean"},
                "hum": {"$first": "$humidity_mean"},
                "pres": {"$first": "$pressure_mean"},
                "wind": {"$first": "$wind_mean"},
                "aqi": {"$first": "$aqi_mean"},
            }
        },
    ]
    for doc in col("climate_monthly").aggregate(pipeline):
        c = doc["_id"]
        baselines[c] = {
            "temp": float(doc.get("temp", 24.0)),
            "hum": float(doc.get("hum", 55.0)),
            "pres": float(doc.get("pres", 1012.0)),
            "wind": float(doc.get("wind", 10.0)),
            "precip": 0.3,
            "aqi": float(doc.get("aqi", 120.0)),
        }
    return baselines


def _pick_condition(temp, precip, aqi, hum):
    if precip >= 8.0:
        return "Thunderstorm" if random.random() < 0.35 else "Rain"
    if aqi >= 220:
        return "Haze"
    if hum >= 82 and temp <= 14:
        return "Fog"
    return random.choice(["Clear", "Partly Cloudy", "Cloudy"])


def generate_batch(cities, baselines, seq_start):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for i, city in enumerate(cities):
        b = baselines[city]
        spike = random.random() < 0.06
        temp = b["temp"] + random.gauss(0, 2.2) + (random.uniform(10, 22) if spike else 0)
        hum = max(5.0, min(100.0, b["hum"] + random.gauss(0, 6.0)))
        pres = b["pres"] + random.gauss(0, 3.0)
        wind = max(0.0, b["wind"] + random.gauss(0, 4.0) + (random.uniform(20, 40) if spike else 0))
        precip = max(0.0, random.expovariate(1.5) if random.random() < 0.15 else 0.0)
        if spike and random.random() < 0.4:
            precip += random.uniform(25, 45)
        aqi = max(10, int(round(b["aqi"] + random.gauss(0, 22) + (random.uniform(140, 220) if spike else 0))))
        cond = _pick_condition(temp, precip, aqi, hum)

        rows.append({
            "Record_ID": seq_start + i,
            "Timestamp": now_str,
            "City": city,
            "Temperature_C": round(temp, 2),
            "Humidity_Pct": round(hum, 1),
            "Pressure_hPa": round(pres, 1),
            "Wind_Speed_kmh": round(wind, 1),
            "Precipitation_mm": round(precip, 2),
            "AQI": aqi,
            "Condition": cond,
        })
    return pd.DataFrame(rows)


def run_stream(interval=2.0, cities_arg="all", max_ticks=None):
    baselines = _load_city_baselines()
    if cities_arg.lower() == "all":
        cities = sorted(baselines.keys())
    else:
        cities = [c.strip().title() for c in cities_arg.split(",") if c.strip() in baselines or c.strip().title() in baselines]
        if not cities:
            raise ValueError(f"No valid cities in: {cities_arg}")

    models = load_models()
    logger = get_logger()
    logger.info("Stream simulator started for %d cities (interval=%.1fs)", len(cities), interval)
    print(f"Streaming {len(cities)} cities every {interval}s. Press Ctrl+C to stop.")

    seq = int(time.time())
    ticks = 0
    try:
        while max_ticks is None or ticks < max_ticks:
            raw_df = generate_batch(cities, baselines, seq)
            seq += len(cities)
            cleaned_df, _ = clean_dataframe(raw_df)
            cleaned_df["Timestamp"] = cleaned_df["Timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")

            docs = []
            for rec in cleaned_df.to_dict(orient="records"):
                anom = score_reading(rec, models=models)
                doc = {
                    "Record_ID": rec["Record_ID"],
                    "timestamp": rec["Timestamp"],
                    "City": rec["City"],
                    "Temperature_C": rec["Temperature_C"],
                    "Humidity_Pct": rec["Humidity_Pct"],
                    "Pressure_hPa": rec["Pressure_hPa"],
                    "Wind_Speed_kmh": rec["Wind_Speed_kmh"],
                    "Precipitation_mm": rec["Precipitation_mm"],
                    "AQI": rec["AQI"],
                    "Condition": rec["Condition"],
                    "is_anomaly": anom["is_anomaly"],
                    "anomaly_score": anom["score"],
                }
                docs.append(doc)
                evaluate_reading(doc)

            if docs:
                col("live_readings").insert_many(docs)

            ticks += 1
            print(f"Tick {ticks}: wrote {len(docs)} readings at {docs[0]['timestamp']}")
            if max_ticks is None or ticks < max_ticks:
                time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStream simulator stopped cleanly.")
        logger.info("Stream simulator stopped after %d ticks.", ticks)


def main():
    parser = argparse.ArgumentParser(description="Simulate real-time climate sensor readings.")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between readings")
    parser.add_argument("--cities", default="all", help="Comma-separated city names or 'all'")
    parser.add_argument("--ticks", type=int, default=None, help="Optional max iterations (for testing)")
    args = parser.parse_args()
    run_stream(interval=args.interval, cities_arg=args.cities, max_ticks=args.ticks)


if __name__ == "__main__":
    main()
