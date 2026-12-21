# EarthScape Climate Analytics

A climate data monitoring and analysis platform for 10 Pakistani cities
(Karachi, Lahore, Islamabad, Rawalpindi, Faisalabad, Multan, Hyderabad,
Peshawar, Quetta and Sialkot), built by **Jawad Ul Bahar**.

It ingests historical and simulated live climate data, stores it in
MongoDB, processes it with MapReduce jobs (locally or on a real Hadoop
cluster), runs machine learning analysis (anomaly detection, trend
forecast and correlation), and presents everything in a web dashboard
with threshold alerts and a support system.

![Overview dashboard](docs/screenshots/01-overview.png)

| Data table with calibrated annual rainfall | Rainfall forecast |
|---|---|
| ![Data table](docs/screenshots/02-explorer-rainfall.png) | ![Rainfall forecast](docs/screenshots/04-forecast-rainfall.png) |

## Features

- Login and registration with admin and analyst roles, CSRF protection,
  login attempt limiting and encrypted alert email addresses
- Data ingestion from CSV, JSON and NetCDF files, with schema
  validation, deduplication, range clipping and missing-value filling
- Satellite image ingestion (TIFF/PNG/JPG) with band statistics
- Partitioned processed data (year / month folders), optional HDFS storage
- MapReduce jobs: city averages, extreme events and correlation,
  runnable locally or on Hadoop through Hadoop Streaming
- Machine learning: Isolation Forest anomaly detection, per-city trend
  forecast for **temperature, AQI and annual rainfall** (Linear
  Regression vs Random Forest, chosen by 3-year holdout MAE), and
  Pearson correlation analysis
- Dashboard pages: Overview, Data table (filter, sort, CSV export),
  Extreme events, Live feed (Server-Sent Events with polling fallback),
  Relationships, Trend forecast
- Threshold based alerts with optional email notification
- Support tickets with admin replies
- Admin pages for user management and system monitoring
- Scheduled daily backup and weekly ML retraining
- Database backup and restore scripts
- Optional HTTPS, and Docker Compose with Nginx load balancing

## Built to a requirements specification

EarthScape was built against a detailed software requirements
specification for a climate agency monitoring system, and delivered as
a complete, working product. Requirement coverage:

| Requirement | How it is covered |
|---|---|
| User authentication and authorization | Registration, login, admin/analyst roles, CSRF protection, login attempt limiting |
| Data ingestion | CSV, JSON, NetCDF and satellite image ingestion with cleaning, validation and deduplication |
| Scalable data storage | MongoDB with year/month partitioned processed data and optional HDFS storage |
| Big data processing | Three MapReduce jobs (city averages, extreme events, correlation), local mode and Hadoop Streaming mode |
| Real-time streaming | Live feed over Server-Sent Events with polling fallback, plus a stream simulator |
| Machine learning | Isolation Forest anomaly detection, temperature/AQI/rainfall trend forecasting, Pearson correlation |
| Interactive dashboards | Overview, data explorer with CSV export, extreme events, relationships and forecast pages |
| Notifications and alerts | Configurable threshold alert rules with optional email notification |
| Feedback and support | Support tickets with admin replies |
| Reliability and operations | Scheduled backups, ML retraining, admin monitoring, optional HTTPS and Docker/Nginx deployment |

## About the demo data

The bundled dataset is **synthetic demo data** (2,000,000 generated
readings, 2000-2019), included so the dashboard works immediately after
setup. It is not measured station data.

Synthetic precipitation was calibrated to each city's approximate
long-term annual rainfall normal (for example Karachi ~250 mm/year,
Lahore ~600 mm/year, Islamabad ~1,100 mm/year) with a monsoon seasonal
profile, because summing raw per-reading values produced an unrealistic
~4,210 mm per city per year. The calibration logic and the normals used
are documented in `ingestion/calibration.py`, and the same calibration
runs automatically in the data loaders, so re-ingesting the raw dataset
cannot reintroduce the inflated totals. AQI and temperature peaks were
compressed into realistic ranges the same way.

## How to run (Windows)

Requirements: **Python 3.13** and **MongoDB** (Community Server, running
as a service).

1. Double-click **setup.bat** once. It installs all packages into a
   local `.venv`, creates the `.env` file with generated secret keys,
   creates the database and admin user, and loads the demo data.
   Press Enter at the prompts to accept the demo admin login:
   `admin@earthscape.org` / `admin12345`.
2. Double-click **run.bat**. The browser opens http://127.0.0.1:5000.
3. Sign in with the admin email and password from step 1.

After the first setup, only `run.bat` is needed. `sim.bat` starts the
live data simulator and `stop.bat` stops the application processes.

## How to run (manual, any platform)

1. Install Python 3.13 and MongoDB, and start the MongoDB service.
2. Copy `.env.example` to `.env` and set your own values
   (`SECRET_KEY`, `ENCRYPTION_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`).
3. Install packages:

   ```
   uv sync
   ```

   or

   ```
   pip install -r requirements.txt
   ```

4. Create the database indexes and admin user:

   ```
   python scripts/setup_db.py
   ```

5. Load the bundled demo data:

   ```
   python scripts/load_data_if_empty.py
   ```

   This loads the calibrated seed backup only when the database has no
   climate data yet, so existing data is never overwritten. To restore
   the seed backup explicitly instead:

   ```
   python scripts/restore.py backups/20261205_073946 --db earthscape_db --force
   ```

   Or ingest your own dataset file:

   ```
   python -m ingestion.ingest --help
   ```

6. Start the application:

   ```
   python run.py
   ```

   Then open http://127.0.0.1:5000 and sign in with the admin email
   and password set in `.env`.

## Email alerts (optional)

Alert rules and events work inside the app without email. To also send
email when a rule fires, set these values in `.env`:

```
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=you@gmail.com
MAIL_PASSWORD=your-smtp-app-password
MAIL_DEFAULT_SENDER=you@gmail.com
```

For Gmail, enable 2-step verification and create an **App Password**;
use that as `MAIL_PASSWORD`, not your account password. Never commit a
real password to git. Until real SMTP values are set, the app reports
"email not sent: not configured" instead of failing.

## Project structure

- `app/` - Flask application, templates and static files
- `ingestion/` - data ingestion, cleaning, calibration, satellite
  images and the live stream simulator
- `mapreduce/` - MapReduce mapper/reducer jobs and job runner
- `ml/` - anomaly detection, trend forecast and correlation models
- `storage/` - HDFS helper functions
- `scripts/` - database setup, seed loading, backup, restore,
  scheduler and Tableau export
- `analysis/` - R analysis script, `sql/` - Impala queries
- `tests/` - automated tests and sample test data
- `backups/20261205_073946/` - calibrated demo seed data (JSON)
- `docs/` - data dictionary and screenshots

## Tests

```
pytest
```

The API and authentication tests need a running MongoDB instance.

## Hadoop and HDFS

The same MapReduce jobs can run on a real Hadoop cluster through
Hadoop Streaming. On Windows the cluster runs in WSL2:

1. Start Hadoop with `hadoop_start.bat`.
2. Set these values in `.env` (change the jar path and version to
   match your Hadoop install):

   ```
   HDFS_RAW_PATH=/earthscape/raw
   HDFS_PROCESSED_PATH=/earthscape/processed
   HADOOP_STREAMING_JAR=/home/hduser/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar
   ```

3. Run the jobs on Hadoop (input partitions are uploaded to HDFS,
   results are downloaded and loaded into MongoDB):

   ```
   python -m mapreduce.run_jobs --hadoop
   ```

   Use `--local` instead to run the same jobs without a cluster.
   HDFS helper functions are in `storage/hdfs.py`.

## Satellite images

```
python -m ingestion.satellite path/to/image.tif --city Karachi --satellite Sentinel-2
```

TIFF, PNG and JPG images are supported. An optional `.json` or `.csv`
file with the same name can hold metadata (city, satellite,
captured_at, cloud_cover_pct). Band statistics are saved in the
`satellite_images` collection and as a summary JSON file.

## Live stream

The Live feed page receives new readings through Server-Sent Events
(`GET /api/live/stream`). Start the simulator with `sim.bat` or:

```
python -m ingestion.stream_sim --interval 2 --cities all
```

If the event stream cannot open, the page falls back to polling
`/api/live` every five seconds.

## Scheduled backup and retraining

```
python scripts/scheduler.py
```

This backs up the database daily and retrains the ML models weekly.
Intervals can be changed with `--backup-hours` and `--retrain-hours`,
or run one job immediately with `--once backup` / `--once retrain`.
On Windows, run `schedule.bat` once as Administrator to register both
jobs in Task Scheduler instead.

## HTTPS

```
python serve.py --cert cert.pem --key key.pem
```

or set `SSL_CERT` and `SSL_KEY` in `.env`. Without a certificate the
server runs on plain HTTP as before. For a public deployment, Nginx
can terminate TLS in front of the app (see `nginx.conf`).

## Docker and load balancing

```
docker compose up --build
```

This starts MongoDB, two web instances and Nginx load balancing
between them at http://localhost:8080. Set `SECRET_KEY`,
`ENCRYPTION_KEY`, `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` first,
then create the admin user and load the demo data inside one web
container:

```
docker compose exec web1 python scripts/setup_db.py
docker compose exec web1 python scripts/load_data_if_empty.py
```

## Tableau, RStudio and Impala

Export CSV extracts for Tableau:

```
python scripts/export_tableau.py
```

Files are written to `exports/tableau/`. The R script
`analysis/climate_analysis.R` reads the same extracts and produces
summaries, correlations and plots. Impala table definitions and
analytical queries over the HDFS partitioned data are in
`sql/impala_queries.sql`.

## Data dictionary

Collections, fields, units, retention and security notes are in
`docs/data-dictionary.md`.
