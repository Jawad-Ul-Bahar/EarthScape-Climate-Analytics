import json
import sys


def _emit(key, acc):
    n = acc["n"]
    if n == 0:
        return
    fields = [
        str(n),
        f"{acc['temp_sum'] / n:.4f}",
        f"{acc['temp_min']:.4f}",
        f"{acc['temp_max']:.4f}",
        f"{acc['hum_sum'] / n:.4f}",
        f"{acc['pres_sum'] / n:.4f}",
        f"{acc['wind_sum'] / n:.4f}",
        f"{acc['wind_max']:.4f}",
        f"{acc['precip_sum']:.4f}",
        f"{acc['aqi_sum'] / n:.4f}",
        f"{acc['aqi_max']:.4f}",
        json.dumps(acc["conds"], separators=(",", ":")),
    ]
    sys.stdout.write(key + "\t" + "\t".join(fields) + "\n")


def _new_acc():
    return {
        "n": 0,
        "temp_sum": 0.0,
        "temp_min": float("inf"),
        "temp_max": float("-inf"),
        "hum_sum": 0.0,
        "pres_sum": 0.0,
        "wind_sum": 0.0,
        "wind_max": float("-inf"),
        "precip_sum": 0.0,
        "aqi_sum": 0.0,
        "aqi_max": float("-inf"),
        "conds": {},
    }


def main():
    current_key = None
    acc = _new_acc()

    for line in sys.stdin:
        line = line.rstrip("\r\n")
        if not line or "\t" not in line:
            continue
        key, val = line.split("\t", 1)
        parts = val.split(",")
        if len(parts) < 7:
            continue
        try:
            temp = float(parts[0])
            hum = float(parts[1])
            pres = float(parts[2])
            wind = float(parts[3])
            precip = float(parts[4])
            aqi = float(parts[5])
            cond = parts[6]
        except ValueError:
            continue

        if current_key is not None and key != current_key:
            _emit(current_key, acc)
            acc = _new_acc()

        current_key = key
        acc["n"] += 1
        acc["temp_sum"] += temp
        if temp < acc["temp_min"]:
            acc["temp_min"] = temp
        if temp > acc["temp_max"]:
            acc["temp_max"] = temp
        acc["hum_sum"] += hum
        acc["pres_sum"] += pres
        acc["wind_sum"] += wind
        if wind > acc["wind_max"]:
            acc["wind_max"] = wind
        acc["precip_sum"] += precip
        acc["aqi_sum"] += aqi
        if aqi > acc["aqi_max"]:
            acc["aqi_max"] = aqi
        acc["conds"][cond] = acc["conds"].get(cond, 0) + 1

    if current_key is not None:
        _emit(current_key, acc)


if __name__ == "__main__":
    main()
