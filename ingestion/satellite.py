"""Satellite image ingestion.

Reads a TIFF/PNG/JPG image (plus an optional .json or .csv sidecar with
metadata like city, captured_at and satellite name), calculates simple
band statistics and saves one record in the satellite_images collection.
A summary JSON file is also written next to the processed data so the
result can be checked without opening MongoDB.
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
from PIL import Image

from config import Config

SUPPORTED = {".tif", ".tiff", ".png", ".jpg", ".jpeg"}


def _read_sidecar(image_path):
    base, _ = os.path.splitext(image_path)
    json_path = base + ".json"
    csv_path = base + ".csv"
    if os.path.exists(json_path):
        with open(json_path, encoding="utf-8") as f:
            return json.load(f)
    if os.path.exists(csv_path):
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            return rows[0] if rows else {}
    return {}


def image_statistics(image_path):
    with Image.open(image_path) as img:
        mode = img.mode
        width, height = img.size
        bands = img.getbands()
        arr = np.asarray(img, dtype=np.float64)

    if arr.ndim == 2:
        arr = arr[:, :, None]

    band_stats = []
    for i, band in enumerate(bands[: arr.shape[2]]):
        values = arr[:, :, i]
        band_stats.append({
            "band": band,
            "mean": round(float(values.mean()), 3),
            "min": round(float(values.min()), 3),
            "max": round(float(values.max()), 3),
            "std": round(float(values.std()), 3),
        })

    return {
        "width": width,
        "height": height,
        "mode": mode,
        "bands": list(bands),
        "band_statistics": band_stats,
    }


def ingest_satellite_image(image_path, metadata=None, save_db=True, summary_dir=None):
    ext = os.path.splitext(image_path)[1].lower()
    if ext not in SUPPORTED:
        raise ValueError("Unsupported satellite image type: %s" % ext)
    if not os.path.exists(image_path):
        raise FileNotFoundError("Satellite image not found: %s" % image_path)

    meta = _read_sidecar(image_path)
    if metadata:
        meta.update(metadata)

    record = {
        "file_name": os.path.basename(image_path),
        "file_size_bytes": os.path.getsize(image_path),
        "city": meta.get("city", ""),
        "satellite": meta.get("satellite", ""),
        "captured_at": meta.get("captured_at", ""),
        "cloud_cover_pct": meta.get("cloud_cover_pct"),
        "ingested_at": datetime.now(timezone.utc),
    }
    record.update(image_statistics(image_path))

    if save_db:
        from app.db import col
        col("satellite_images").insert_one(dict(record))

    summary_dir = summary_dir or os.path.join(Config.PROCESSED_DATA_DIR, "satellite")
    os.makedirs(summary_dir, exist_ok=True)
    summary_path = os.path.join(
        summary_dir, os.path.splitext(record["file_name"])[0] + "_summary.json"
    )
    summary = dict(record)
    summary["ingested_at"] = record["ingested_at"].isoformat()
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    record["summary_file"] = summary_path
    return record


def main():
    parser = argparse.ArgumentParser(description="Ingest one satellite image.")
    parser.add_argument("image", help="Path to TIFF/PNG/JPG satellite image")
    parser.add_argument("--city", default="")
    parser.add_argument("--satellite", default="")
    parser.add_argument("--captured-at", default="")
    parser.add_argument("--no-db", action="store_true", help="Only write the summary JSON")
    args = parser.parse_args()

    record = ingest_satellite_image(
        args.image,
        metadata={"city": args.city, "satellite": args.satellite, "captured_at": args.captured_at},
        save_db=not args.no_db,
    )
    print("Saved satellite image record: %s (%dx%d, bands %s)" % (
        record["file_name"], record["width"], record["height"], ",".join(record["bands"])))
    print("Summary file:", record["summary_file"])


if __name__ == "__main__":
    main()
