# EarthScape Data Dictionary

This document describes the data stored by EarthScape Climate Analytics,
where it comes from, and how it is protected and retained.

## Sources

| Source | Format | Used for |
|---|---|---|
| Historical climate dataset | CSV | Monthly summaries, extremes, ML training |
| Weather station / sensor records | JSON, NetCDF | Ingestion testing and additional records |
| Live stream simulator | Generated readings | Live feed, alerts, anomaly scoring |
| Satellite images | TIFF, PNG, JPG + JSON/CSV sidecar | Satellite image records and band statistics |

## MongoDB collections

### users
| Field | Type | Notes |
|---|---|---|
| name | string | Full name |
| email | string | Unique login email |
| password_hash | string | Hashed password, never plain text |
| role | string | `admin` or `analyst` |
| active | boolean | Disabled accounts cannot sign in |
| created_at / last_active | datetime | Account activity |

### climate_monthly
One document per city, year and month, produced by the MapReduce average job.

| Field | Unit | Notes |
|---|---|---|
| city, year, month | - | Station and period |
| records | count | Raw records in the month |
| temp_mean / temp_min / temp_max | degrees C | Temperature summary |
| humidity_mean | % | Mean relative humidity |
| pressure_mean | hPa | Mean pressure |
| wind_mean / wind_max | km/h | Wind speed |
| precip_total | mm | Total precipitation |
| aqi_mean / aqi_max | AQI | Air Quality Index |
| conditions | object | Count per weather condition |

### extreme_events
| Field | Notes |
|---|---|
| type | Heatwave, High AQI, Heavy Rain or High Wind |
| city, timestamp | Where and when it happened |
| value, unit, threshold | Measured value and the limit it crossed |
| severity | `warn` or `danger` |

### live_readings
Simulated sensor readings: `City`, `timestamp`, `Temperature_C`,
`Humidity_Pct`, `Pressure_hPa`, `Wind_Speed_kmh`, `Precipitation_mm`,
`AQI`, `Condition`, `is_anomaly`. Capped collection, oldest readings
are removed automatically.

### ml_anomalies / ml_forecast / ml_correlation / ml_runs
Machine learning outputs: anomaly score per reading, forecast value per
city/metric/year with model name and MAE, correlation pairs, and one
record per retraining run.

### alert_rules / alert_events
User threshold rules (city, metric, operator, threshold, severity,
encrypted notification email) and the events created when a rule fires.

### support_tickets
User support requests with subject, message, status and admin reply.

### satellite_images
One record per ingested satellite image: file name and size, city,
satellite name, capture time, cloud cover, image width/height, mode,
bands, and per-band mean/min/max/standard deviation.

### data_meta / job_log / ingest_log / perf_log / login_attempts / system_settings
Dataset summary, MapReduce and ingestion history, request performance
log (capped), failed-login tracking for account lockout, and the admin
maintenance notice.

## Units

Temperature is always degrees Celsius, humidity percent, pressure hPa,
wind km/h, precipitation mm, and air quality is AQI. Units are shown in
the dashboard next to every chart and table.

## Retention and backup

- `scripts/backup.py` writes a JSON backup of every collection except
  the performance log and keeps the five newest backups.
- `scripts/scheduler.py` (or `schedule.bat`) runs the backup daily and
  ML retraining weekly.
- `scripts/restore.py` restores a backup into a separate database by
  default; overwriting the live database needs the `--force` flag.
- Live readings and performance logs use capped collections, so they
  cannot grow without limit.

## Security notes

- Passwords are stored hashed (Werkzeug), never in plain text.
- Forms are protected with CSRF tokens; repeated failed logins lock the
  account for 10 minutes.
- Alert notification email addresses are encrypted with Fernet
  (`ENCRYPTION_KEY` in `.env`).
- Secrets live only in `.env`, which is excluded from git and Docker
  images. `.env.example` contains placeholder values only.
- HTTPS can be enabled in `serve.py` with `--cert` and `--key`, or by
  terminating TLS in Nginx (see `nginx.conf`). HSTS is sent on secure
  requests.
- Only admins can open the Users and System pages and change roles.
