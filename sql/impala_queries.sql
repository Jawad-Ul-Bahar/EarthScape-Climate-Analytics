-- EarthScape Impala queries
-- Run in impala-shell after the partitioned CSV data is on HDFS
-- (see: python -m mapreduce.run_jobs --hadoop).
-- Adjust the HDFS paths if HDFS_RAW_PATH / HDFS_PROCESSED_PATH differ.

CREATE DATABASE IF NOT EXISTS earthscape;
USE earthscape;

-- Raw climate records, partitioned by year and month on HDFS.
-- Folder layout: /earthscape/processed/year=2018/month=05/part.csv
CREATE EXTERNAL TABLE IF NOT EXISTS climate_records (
    record_date   STRING,
    city          STRING,
    temperature_c DOUBLE,
    humidity_pct  DOUBLE,
    pressure_hpa  DOUBLE,
    wind_speed_kmh DOUBLE,
    precipitation_mm DOUBLE,
    aqi           INT,
    condition     STRING
)
PARTITIONED BY (year INT, month INT)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/earthscape/processed';

-- Refresh partition metadata after new data is uploaded.
MSCK REPAIR TABLE climate_records;

-- 1. Average temperature and AQI for each city and year.
SELECT city, year,
       COUNT(*) AS records,
       ROUND(AVG(temperature_c), 2) AS mean_temp_c,
       ROUND(AVG(aqi), 1) AS mean_aqi,
       ROUND(SUM(precipitation_mm), 1) AS total_precip_mm
FROM climate_records
GROUP BY city, year
ORDER BY city, year;

-- 2. Hottest months in the dataset.
SELECT city, year, month, ROUND(AVG(temperature_c), 2) AS mean_temp_c
FROM climate_records
GROUP BY city, year, month
ORDER BY mean_temp_c DESC
LIMIT 20;

-- 3. Extreme days: heatwave, high AQI and heavy rain counts.
SELECT city,
       SUM(CASE WHEN temperature_c >= 45 THEN 1 ELSE 0 END) AS heatwave_days,
       SUM(CASE WHEN aqi >= 300 THEN 1 ELSE 0 END) AS high_aqi_days,
       SUM(CASE WHEN precipitation_mm >= 50 THEN 1 ELSE 0 END) AS heavy_rain_days
FROM climate_records
GROUP BY city
ORDER BY heatwave_days DESC;

-- 4. Monthly summary used by the dashboard (same idea as the
--    MapReduce average job, written in SQL).
SELECT city, year, month,
       COUNT(*) AS records,
       ROUND(AVG(temperature_c), 2) AS temp_mean,
       ROUND(MIN(temperature_c), 2) AS temp_min,
       ROUND(MAX(temperature_c), 2) AS temp_max,
       ROUND(AVG(humidity_pct), 1) AS humidity_mean,
       ROUND(AVG(aqi), 1) AS aqi_mean
FROM climate_records
GROUP BY city, year, month
ORDER BY city, year, month;
