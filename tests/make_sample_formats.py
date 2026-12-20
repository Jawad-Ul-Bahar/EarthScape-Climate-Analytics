import json
import os
import netCDF4
import numpy as np


def create_samples(out_dir=None):
    out_dir = out_dir or os.path.join(os.path.dirname(__file__), "fixtures")
    os.makedirs(out_dir, exist_ok=True)

    rows = [
        {
            "Record_ID": 1,
            "Timestamp": "2018-01-01 00:00:00",
            "City": "Lahore",
            "Temperature_C": 12.5,
            "Humidity_Pct": 68.0,
            "Pressure_hPa": 1016.2,
            "Wind_Speed_kmh": 8.4,
            "Precipitation_mm": 0.0,
            "AQI": 210,
            "Condition": "Fog",
        },
        {
            "Record_ID": 2,
            "Timestamp": "2018-01-01 00:05:00",
            "City": "Lahore",
            "Temperature_C": None,
            "Humidity_Pct": 69.0,
            "Pressure_hPa": 1016.0,
            "Wind_Speed_kmh": 9.0,
            "Precipitation_mm": 0.0,
            "AQI": 215,
            "Condition": "Fog",
        },
        {
            "Record_ID": 3,
            "Timestamp": "2018-01-01 00:10:00",
            "City": "Karachi",
            "Temperature_C": 21.3,
            "Humidity_Pct": 62.0,
            "Pressure_hPa": 1014.5,
            "Wind_Speed_kmh": 14.2,
            "Precipitation_mm": 0.0,
            "AQI": 110,
            "Condition": "Clear",
        },
    ]

    json_path = os.path.join(out_dir, "sample_climate.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    nc_path = os.path.join(out_dir, "sample_climate.nc")
    ds = netCDF4.Dataset(nc_path, "w", format="NETCDF4")
    try:
        ds.createDimension("record", len(rows))
        ds.createVariable("Record_ID", "i4", ("record",))[:] = [r["Record_ID"] for r in rows]
        ds.createVariable("Temperature_C", "f4", ("record",))[:] = [r["Temperature_C"] if r["Temperature_C"] is not None else np.nan for r in rows]
        ds.createVariable("Humidity_Pct", "f4", ("record",))[:] = [r["Humidity_Pct"] for r in rows]
        ds.createVariable("Pressure_hPa", "f4", ("record",))[:] = [r["Pressure_hPa"] for r in rows]
        ds.createVariable("Wind_Speed_kmh", "f4", ("record",))[:] = [r["Wind_Speed_kmh"] for r in rows]
        ds.createVariable("Precipitation_mm", "f4", ("record",))[:] = [r["Precipitation_mm"] for r in rows]
        ds.createVariable("AQI", "i4", ("record",))[:] = [r["AQI"] for r in rows]

        ts_var = ds.createVariable("Timestamp", str, ("record",))
        ts_var[:] = np.array([r["Timestamp"] for r in rows], dtype=object)

        city_var = ds.createVariable("City", str, ("record",))
        city_var[:] = np.array([r["City"] for r in rows], dtype=object)

        cond_var = ds.createVariable("Condition", str, ("record",))
        cond_var[:] = np.array([r["Condition"] for r in rows], dtype=object)
    finally:
        ds.close()

    return json_path, nc_path


if __name__ == "__main__":
    jp, np_ = create_samples()
    print(f"Created {jp} and {np_}")
