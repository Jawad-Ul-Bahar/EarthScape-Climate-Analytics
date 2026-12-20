import pandas as pd
import pytest
from ingestion.cleaner import clean_dataframe, validate_schema


def test_schema_rejects_missing_columns():
    with pytest.raises(ValueError, match="AQI"):
        validate_schema(["Record_ID", "Timestamp", "City"])


def test_cleaner_handles_dirty_dataframe():
    df = pd.DataFrame([
        {
            "Record_ID": 1, "Timestamp": "2015-01-01 00:00:00", "City": " lahore ",
            "Temperature_C": 10.0, "Humidity_Pct": 50.0, "Pressure_hPa": 1015.0,
            "Wind_Speed_kmh": 10.0, "Precipitation_mm": 0.0, "AQI": 150, "Condition": "clear",
        },
        {
            "Record_ID": 2, "Timestamp": "2015-01-01 00:00:00", "City": "Lahore",
            "Temperature_C": 10.0, "Humidity_Pct": 50.0, "Pressure_hPa": 1015.0,
            "Wind_Speed_kmh": 10.0, "Precipitation_mm": 0.0, "AQI": 150, "Condition": "Clear",
        },
        {
            "Record_ID": 3, "Timestamp": "2015-01-01 00:05:00", "City": "Lahore",
            "Temperature_C": None, "Humidity_Pct": 120.0, "Pressure_hPa": 1015.0,
            "Wind_Speed_kmh": -5.0, "Precipitation_mm": 0.0, "AQI": 150, "Condition": "partly cloudy",
        },
        {
            "Record_ID": 4, "Timestamp": None, "City": "Lahore",
            "Temperature_C": 12.0, "Humidity_Pct": 50.0, "Pressure_hPa": 1015.0,
            "Wind_Speed_kmh": 10.0, "Precipitation_mm": 0.0, "AQI": 150, "Condition": "Clear",
        },
    ])

    cleaned, rep = clean_dataframe(df)
    assert rep["rows_in"] == 4
    assert rep["rows_out"] == 2
    assert rep["duplicates_removed"] == 1
    assert rep["values_filled"]["Temperature_C"] == 1
    assert rep["values_clipped"]["Humidity_Pct"] == 1
    assert rep["values_clipped"]["Wind_Speed_kmh"] == 1
    assert list(cleaned["City"]) == ["Lahore", "Lahore"]
    assert cleaned.iloc[1]["Humidity_Pct"] == 100.0
    assert cleaned.iloc[1]["Wind_Speed_kmh"] == 0.0
    assert cleaned.iloc[1]["Condition"] == "Partly Cloudy"
