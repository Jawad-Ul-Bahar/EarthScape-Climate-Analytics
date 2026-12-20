import sys

# CSV columns: Record_ID,Timestamp,City,Temperature_C,Humidity_Pct,Pressure_hPa,Wind_Speed_kmh,Precipitation_mm,AQI,Condition
def main():
    skipped = 0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if line.startswith("Record_ID,"):
            continue
        parts = line.split(",")
        if len(parts) < 10:
            skipped += 1
            continue
        try:
            ts = parts[1].strip()
            city = parts[2].strip()
            if len(ts) < 7 or not city:
                skipped += 1
                continue
            year = ts[0:4]
            month = ts[5:7]
            if not (year.isdigit() and month.isdigit()):
                skipped += 1
                continue
            temp = float(parts[3])
            hum = float(parts[4])
            pres = float(parts[5])
            wind = float(parts[6])
            precip = float(parts[7])
            aqi = float(parts[8])
            cond = parts[9].strip() or "Clear"
            key = f"{city},{year},{month}"
            sys.stdout.write(f"{key}\t{temp},{hum},{pres},{wind},{precip},{aqi},{cond}\n")
        except (ValueError, IndexError):
            skipped += 1

    if skipped:
        sys.stderr.write(f"avg_mapper skipped={skipped}\n")


if __name__ == "__main__":
    main()
