import math
import sys


def _emit(key, acc):
    n = acc["n"]
    if n < 2:
        r = 0.0
    else:
        num = n * acc["sxy"] - acc["sx"] * acc["sy"]
        den_x = n * acc["sx2"] - acc["sx"] * acc["sx"]
        den_y = n * acc["sy2"] - acc["sy"] * acc["sy"]
        den = math.sqrt(max(0.0, den_x * den_y))
        r = num / den if den > 0 else 0.0
    scope, mx, my = key.split("|")
    sys.stdout.write(f"{scope}\t{mx}\t{my}\t{r:.6f}\t{n}\n")


def main():
    current_key = None
    acc = {"n": 0, "sx": 0.0, "sy": 0.0, "sxy": 0.0, "sx2": 0.0, "sy2": 0.0}

    for line in sys.stdin:
        line = line.rstrip("\r\n")
        if not line or "\t" not in line:
            continue
        key, val = line.split("\t", 1)
        parts = val.split(",")
        if len(parts) < 6:
            continue
        try:
            n = int(parts[0])
            sx = float(parts[1])
            sy = float(parts[2])
            sxy = float(parts[3])
            sx2 = float(parts[4])
            sy2 = float(parts[5])
        except ValueError:
            continue

        if current_key is not None and key != current_key:
            _emit(current_key, acc)
            acc = {"n": 0, "sx": 0.0, "sy": 0.0, "sxy": 0.0, "sx2": 0.0, "sy2": 0.0}

        current_key = key
        acc["n"] += n
        acc["sx"] += sx
        acc["sy"] += sy
        acc["sxy"] += sxy
        acc["sx2"] += sx2
        acc["sy2"] += sy2

    if current_key is not None:
        _emit(current_key, acc)


if __name__ == "__main__":
    main()
