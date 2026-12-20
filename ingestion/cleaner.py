import pandas as pd

REQUIRED_COLUMNS = [
    "Record_ID",
    "Timestamp",
    "City",
    "Temperature_C",
    "Humidity_Pct",
    "Pressure_hPa",
    "Wind_Speed_kmh",
    "Precipitation_mm",
    "AQI",
    "Condition",
]

NUMERIC_RANGES = {
    "Temperature_C": (-30.0, 60.0),
    "Humidity_Pct": (0.0, 100.0),
    "Pressure_hPa": (800.0, 1100.0),
    "Wind_Speed_kmh": (0.0, 200.0),
    # Per-reading (hourly) rainfall: above 150 mm in one hour is not
    # physically realistic for these stations, so clip there. Monthly
    # totals are calibrated separately (ingestion/calibration.py) so
    # summing hourly readings cannot produce thousands of mm per year.
    "Precipitation_mm": (0.0, 150.0),
    "AQI": (0.0, 1000.0),
}

CONDITION_MAP = {
    "clear": "Clear",
    "partly cloudy": "Partly Cloudy",
    "cloudy": "Cloudy",
    "rain": "Rain",
    "haze": "Haze",
    "thunderstorm": "Thunderstorm",
    "fog": "Fog",
}


def validate_schema(columns):
    col_set = set(columns)
    missing = [c for c in REQUIRED_COLUMNS if c not in col_set]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))


def clean_dataframe(df):
    validate_schema(df.columns)
    rows_in = int(len(df))
    work = df[REQUIRED_COLUMNS].copy()

    work = work.dropna(subset=["Timestamp", "City"])
    work["City"] = work["City"].astype(str).str.strip()
    work = work[work["City"] != ""]
    work["City"] = work["City"].str.title()

    work["Timestamp"] = pd.to_datetime(work["Timestamp"], errors="coerce")
    work = work.dropna(subset=["Timestamp"])

    cond = work["Condition"].fillna("Clear").astype(str).str.strip().str.lower()
    work["Condition"] = cond.map(lambda v: CONDITION_MAP.get(v, v.title() if v else "Clear"))

    before_dedup = len(work)
    work = work.drop_duplicates(subset=["City", "Timestamp"], keep="first")
    duplicates_removed = int(before_dedup - len(work))

    work = work.sort_values(["City", "Timestamp"]).reset_index(drop=True)

    values_filled = {}
    values_clipped = {}

    for col_name, (low, high) in NUMERIC_RANGES.items():
        series = pd.to_numeric(work[col_name], errors="coerce")
        out_of_range = (series < low) | (series > high)
        clipped_count = int(out_of_range.sum())
        if clipped_count > 0:
            series = series.clip(lower=low, upper=high)
        values_clipped[col_name] = clipped_count

        missing_count = int(series.isna().sum())
        values_filled[col_name] = missing_count
        if missing_count > 0:
            work[col_name] = series
            work[col_name] = work.groupby("City")[col_name].transform(
                lambda s: s.interpolate(method="linear", limit_direction="both")
            )
            if work[col_name].isna().any():
                work[col_name] = work[col_name].fillna(work.groupby("City")[col_name].transform("median"))
            if work[col_name].isna().any():
                work[col_name] = work[col_name].fillna(work[col_name].median())
        else:
            work[col_name] = series

    work["Record_ID"] = pd.to_numeric(work["Record_ID"], errors="coerce").fillna(0).astype(int)
    work["AQI"] = work["AQI"].round().astype(int)

    report = {
        "rows_in": rows_in,
        "rows_out": int(len(work)),
        "duplicates_removed": duplicates_removed,
        "values_filled": values_filled,
        "values_clipped": values_clipped,
    }
    return work, report
