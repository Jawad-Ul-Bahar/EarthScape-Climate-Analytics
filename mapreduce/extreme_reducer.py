import heapq
import sys

TOP_N_PER_TYPE = 2000


def _flush(ev_type, heap):
    items = sorted(heap, key=lambda x: x[0], reverse=True)
    for val, city, ts, unit, thr in items:
        val_str = f"{val:.0f}" if unit == "AQI" else f"{val:.2f}"
        sys.stdout.write(f"{ev_type}\t{city}\t{ts}\t{val_str}\t{unit}\t{thr}\n")


def main():
    current_type = None
    heap = []

    for line in sys.stdin:
        line = line.rstrip("\r\n")
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) < 6:
            continue
        ev_type = parts[0]
        try:
            val = float(parts[1])
        except ValueError:
            continue
        city, ts, unit, thr = parts[2], parts[3], parts[4], parts[5]

        if current_type is not None and ev_type != current_type:
            _flush(current_type, heap)
            heap = []

        current_type = ev_type
        entry = (val, city, ts, unit, thr)
        if len(heap) < TOP_N_PER_TYPE:
            heapq.heappush(heap, entry)
        elif val > heap[0][0]:
            heapq.heapreplace(heap, entry)

    if current_type is not None:
        _flush(current_type, heap)


if __name__ == "__main__":
    main()
