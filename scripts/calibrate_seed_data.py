"""Calibrate the bundled synthetic seed backup to realistic ranges.

Run once against backups/20261205_073946. It rescales monthly
precipitation to each city's annual rainfall normal with a monsoon
seasonal profile, compresses capped AQI peaks and extreme temperature
peaks, and adds the precipitation rows to ml_forecast. See
ingestion/calibration.py for the reasoning and the normals used.
Safe to re-run: already-calibrated precipitation is left unchanged.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ingestion.calibration import (
    calibrate_aqi_max,
    calibrate_monthly_docs,
    calibrate_temp_max,
)

BACKUP_DIR = os.path.join(os.path.dirname(__file__), "..", "backups", "20261205_073946")


def _load(name):
    with open(os.path.join(BACKUP_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def _save(name, docs):
    with open(os.path.join(BACKUP_DIR, name), "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)


def main():
    monthly = _load("climate_monthly.json")
    calibrate_monthly_docs(monthly)
    for doc in monthly:
        doc["aqi_max"] = calibrate_aqi_max(doc.get("aqi_max"), doc.get("aqi_mean"))
        doc["temp_max"] = calibrate_temp_max(doc.get("temp_max"))
    _save("climate_monthly.json", monthly)
    print(f"climate_monthly: {len(monthly)} docs calibrated")

    extremes = _load("extreme_events.json")
    for ev in extremes:
        if ev.get("type") == "High AQI":
            ev["value"] = calibrate_aqi_max(ev.get("value"))
        elif ev.get("type") == "Heatwave":
            ev["value"] = calibrate_temp_max(ev.get("value"))
    _save("extreme_events.json", extremes)
    print(f"extreme_events: {len(extremes)} docs calibrated")


if __name__ == "__main__":
    main()
