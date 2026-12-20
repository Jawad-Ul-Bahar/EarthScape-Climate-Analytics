import argparse
import json
import os
import shutil
import time
from datetime import datetime, timezone
import pandas as pd
from config import Config
from app.db import col
from app.monitor import get_logger
from ingestion.cleaner import NUMERIC_RANGES, REQUIRED_COLUMNS, clean_dataframe, validate_schema


def _write_partitions(df, out_root):
    if df.empty:
        return
    years = df["Timestamp"].dt.year
    months = df["Timestamp"].dt.month
    df = df.copy()
    df["Timestamp"] = df["Timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")

    for (yr, mo), group in df.groupby([years, months], sort=False):
        part_dir = os.path.join(out_root, f"year={int(yr)}", f"month={int(mo):02d}")
        os.makedirs(part_dir, exist_ok=True)
        part_path = os.path.join(part_dir, "part.csv")
        write_header = not os.path.exists(part_path)
        group.to_csv(part_path, mode="a", header=write_header, index=False)


def _merge_report(total, chunk_rep):
    total["rows_in"] += chunk_rep["rows_in"]
    total["rows_out"] += chunk_rep["rows_out"]
    total["duplicates_removed"] += chunk_rep["duplicates_removed"]
    for k in NUMERIC_RANGES:
        total["values_filled"][k] += chunk_rep["values_filled"].get(k, 0)
        total["values_clipped"][k] += chunk_rep["values_clipped"].get(k, 0)


def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
    if text.startswith("["):
        return pd.DataFrame(json.loads(text))
    records = [json.loads(line) for line in text.splitlines() if line.strip()]
    return pd.DataFrame(records)


def _read_netcdf(path):
    # Imported lazily so CSV/JSON ingestion works even if the optional
    # netCDF4 package is not installed.
    import netCDF4
    ds = netCDF4.Dataset(path, "r")
    try:
        validate_schema(ds.variables.keys())
        data = {}
        for name in REQUIRED_COLUMNS:
            raw = ds.variables[name][:]
            if raw.dtype.kind in ("S", "U"):
                if raw.ndim == 2:
                    data[name] = [b"".join(row).decode("utf-8", errors="ignore").strip() for row in raw]
                else:
                    data[name] = [v.decode("utf-8", errors="ignore").strip() if isinstance(v, (bytes, bytearray)) else str(v) for v in raw]
            else:
                data[name] = raw.tolist()
        return pd.DataFrame(data)
    finally:
        ds.close()


def ingest_file(file_path, fmt, out_root=None, reset_partitions=True, log_to_db=True):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Input file not found: {file_path}")

    out_root = out_root or Config.PROCESSED_DATA_DIR
    if reset_partitions and os.path.exists(out_root):
        for entry in os.listdir(out_root):
            if entry.startswith("year="):
                shutil.rmtree(os.path.join(out_root, entry))
    os.makedirs(out_root, exist_ok=True)

    start = time.perf_counter()
    report = {
        "rows_in": 0,
        "rows_out": 0,
        "duplicates_removed": 0,
        "values_filled": {k: 0 for k in NUMERIC_RANGES},
        "values_clipped": {k: 0 for k in NUMERIC_RANGES},
    }

    fmt_lower = fmt.lower()
    if fmt_lower == "csv":
        for chunk in pd.read_csv(file_path, chunksize=200000):
            cleaned, chunk_rep = clean_dataframe(chunk)
            _write_partitions(cleaned, out_root)
            _merge_report(report, chunk_rep)
    elif fmt_lower == "json":
        df = _read_json(file_path)
        cleaned, chunk_rep = clean_dataframe(df)
        _write_partitions(cleaned, out_root)
        _merge_report(report, chunk_rep)
    elif fmt_lower == "netcdf":
        df = _read_netcdf(file_path)
        cleaned, chunk_rep = clean_dataframe(df)
        _write_partitions(cleaned, out_root)
        _merge_report(report, chunk_rep)
    else:
        raise ValueError(f"Unsupported format: {fmt}")

    duration = round(time.perf_counter() - start, 2)
    doc = {
        "file_name": os.path.basename(file_path),
        "format": fmt_lower,
        "rows_in": report["rows_in"],
        "rows_out": report["rows_out"],
        "duplicates_removed": report["duplicates_removed"],
        "values_filled": report["values_filled"],
        "values_clipped": report["values_clipped"],
        "duration_sec": duration,
        "timestamp": datetime.now(timezone.utc),
    }

    if log_to_db:
        col("ingest_log").insert_one(dict(doc))

    get_logger().info(
        "Ingested %s (%s): %d -> %d rows in %.2fs",
        doc["file_name"], fmt_lower, doc["rows_in"], doc["rows_out"], duration
    )
    return doc


def main():
    parser = argparse.ArgumentParser(description="Ingest and clean climate data into year/month partitions.")
    parser.add_argument("--file", required=True, help="Path to input file")
    parser.add_argument("--format", required=True, choices=["csv", "json", "netcdf"], help="Input file format")
    parser.add_argument("--append", action="store_true", help="Append instead of resetting existing year= partitions")
    args = parser.parse_args()

    doc = ingest_file(args.file, args.format, reset_partitions=not args.append)
    print(f"Ingested {doc['file_name']} ({doc['format']}): {doc['rows_in']} in -> {doc['rows_out']} out in {doc['duration_sec']}s")


if __name__ == "__main__":
    main()
