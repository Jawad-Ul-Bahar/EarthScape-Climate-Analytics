import sys

TEMP_THRESHOLD = 45.0
WIND_THRESHOLD = 35.0
PRECIP_THRESHOLD = 30.0
AQI_THRESHOLD = 300.0


def main():
    skipped = 0
    for line in sys.stdin:
        line = line.strip()
        if not line or line.startswith("Record_ID,"):
            continue
        parts = line.split(",")
        if len(parts) < 10:
            skipped += 1
            continue
        try:
            ts = parts[1].strip()
            city = parts[2].strip()
            if not ts or not city:
                skipped += 1
                continue
            temp = float(parts[3])
            wind = float(parts[6])
            precip = float(parts[7])
            aqi = float(parts[8])
        except (ValueError, IndexError):
            skipped += 1
            continue

        if temp >= TEMP_THRESHOLD:
            sys.stdout.write(f"Heatwave\t{temp:.2f}\t{city}\t{ts}\tC\t>= {TEMP_THRESHOLD} C\n")
        if wind >= WIND_THRESHOLD:
            sys.stdout.write(f"High Wind\t{wind:.2f}\t{city}\t{ts}\tkm/h\t>= {WIND_THRESHOLD} km/h\n")
        if precip >= PRECIP_THRESHOLD:
            sys.stdout.write(f"Heavy Rain\t{precip:.2f}\t{city}\t{ts}\tmm\t>= {PRECIP_THRESHOLD} mm\n")
        if aqi >= AQI_THRESHOLD:
            sys.stdout.write(f"High AQI\t{aqi:.0f}\t{city}\t{ts}\tAQI\t>= {int(AQI_THRESHOLD)}\n")

    if skipped:
        sys.stderr.write(f"extreme_mapper skipped={skipped}\n")


if __name__ == "__main__":
    main()
