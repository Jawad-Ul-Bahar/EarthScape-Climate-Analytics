import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from ml.anomaly import FEATURES, score_reading
from ml.trend import train_and_forecast


def test_anomaly_score_synthetic():
    rng = np.random.default_rng(0)
    X = rng.normal(loc=[25, 55, 1012, 10, 0.5, 120], scale=[2, 5, 2, 3, 0.5, 15], size=(50, len(FEATURES)))
    clf = IsolationForest(random_state=42).fit(X)
    models = {"Lahore": clf}
    res = score_reading(
        {
            "City": "Lahore",
            "Temperature_C": 25.0,
            "Humidity_Pct": 55.0,
            "Pressure_hPa": 1012.0,
            "Wind_Speed_kmh": 10.0,
            "Precipitation_mm": 0.5,
            "AQI": 120,
        },
        models=models,
    )
    assert "is_anomaly" in res and isinstance(res["score"], float)


def test_trend_on_synthetic_yearly(tmp_path, monkeypatch):
    monkeypatch.setattr("config.Config.MODEL_DIR", str(tmp_path))
    rows = [
        {"city": "Lahore", "year": y, "temp_mean": 24.0 + (y - 2010) * 0.1,
         "aqi_mean": 150.0 + (y - 2010) * 2.0, "precip_total": 600.0 + (y - 2010) * 5.0}
        for y in range(2010, 2019)
    ]
    res = train_and_forecast(yearly_df=pd.DataFrame(rows), write_db=False)
    assert res["models_saved"] == 3
    assert res["forecast_rows"] == 42  # 14 years * 3 metrics (temp, AQI, rainfall)
