import sys

METRICS = [
    "Temperature_C",
    "Humidity_Pct",
    "Pressure_hPa",
    "Wind_Speed_kmh",
    "Precipitation_mm",
    "AQI",
]
NUM_M = len(METRICS)


def _new_stats():
    return {
        "n": 0,
        "s": [0.0] * NUM_M,
        "s2": [0.0] * NUM_M,
        "xy": [[0.0] * NUM_M for _ in range(NUM_M)],
    }


def _update(st, vals):
    st["n"] += 1
    s = st["s"]
    s2 = st["s2"]
    xy = st["xy"]
    for i in range(NUM_M):
        vi = vals[i]
        s[i] += vi
        s2[i] += vi * vi
        for j in range(i + 1, NUM_M):
            xy[i][j] += vi * vals[j]


def main():
    scopes = {"ALL": _new_stats()}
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
            city = parts[2].strip()
            if not city:
                skipped += 1
                continue
            vals = [
                float(parts[3]),
                float(parts[4]),
                float(parts[5]),
                float(parts[6]),
                float(parts[7]),
                float(parts[8]),
            ]
        except (ValueError, IndexError):
            skipped += 1
            continue

        _update(scopes["ALL"], vals)
        if city not in scopes:
            scopes[city] = _new_stats()
        _update(scopes[city], vals)

    for scope, st in scopes.items():
        n = st["n"]
        if n == 0:
            continue
        for i in range(NUM_M):
            for j in range(i + 1, NUM_M):
                key = f"{scope}|{METRICS[i]}|{METRICS[j]}"
                val = f"{n},{st['s'][i]},{st['s'][j]},{st['xy'][i][j]},{st['s2'][i]},{st['s2'][j]}"
                sys.stdout.write(f"{key}\t{val}\n")

    if skipped:
        sys.stderr.write(f"corr_mapper skipped={skipped}\n")


if __name__ == "__main__":
    main()
