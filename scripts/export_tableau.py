"""Export CSV extracts for Tableau (and for the R analysis script).

Reads from MongoDB when data is available. If the database is empty
or unreachable, it falls back to the JSON backup files so the export
can still be tested on a fresh machine.
"""

import argparse
import csv
import glob
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from config import Config

EXPORTS = {
    "climate_monthly": "climate_monthly.csv",
    "extreme_events": "extreme_events.csv",
    "ml_forecast": "ml_forecast.csv",
}


def _clean(doc):
    return {k: v for k, v in doc.items() if k != "_id"}


def _from_backup(collection):
    folders = sorted(glob.glob(os.path.join(Config.BASE_DIR, "backups", "*")), reverse=True)
    for folder in folders:
        path = os.path.join(folder, collection + ".json")
        if os.path.exists(path):
            from bson import json_util
            with open(path, encoding="utf-8") as f:
                return [_clean(d) for d in json_util.loads(f.read())]
    return []


def _load(collection):
    try:
        from pymongo import MongoClient
        client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=2000)
        docs = [_clean(d) for d in client[Config.MONGO_DB_NAME][collection].find({})]
        client.close()
        if docs:
            return docs, "mongodb"
    except Exception:
        pass
    return _from_backup(collection), "backup"


def write_csv(rows, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if not rows:
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            f.write("")
        return 0
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                             for k, v in row.items()})
    return len(rows)


def export_all(out_dir=None):
    out_dir = out_dir or os.path.join(Config.BASE_DIR, "exports", "tableau")
    os.makedirs(out_dir, exist_ok=True)
    results = {}
    for collection, filename in EXPORTS.items():
        rows, source = _load(collection)
        count = write_csv(rows, os.path.join(out_dir, filename))
        results[collection] = count
        print("%s: %d rows (%s) -> %s" % (collection, count, source, filename))
    return results


def main():
    parser = argparse.ArgumentParser(description="Export CSV files for Tableau/R.")
    parser.add_argument("--out", default=None, help="Output folder (default exports/tableau)")
    args = parser.parse_args()
    export_all(args.out)


if __name__ == "__main__":
    main()
