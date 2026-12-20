import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bson import json_util
from config import Config
from app.db import get_client


def restore_backup(backup_dir, target_db, force=False, skip_collections=()):
    if not os.path.isdir(backup_dir):
        raise FileNotFoundError(f"Backup directory not found: {backup_dir}")

    if target_db == Config.MONGO_DB_NAME and not force:
        raise RuntimeError(
            f"Refusing to overwrite live database '{target_db}' without --force."
        )

    db = get_client()[target_db]
    for fname in sorted(os.listdir(backup_dir)):
        if not fname.endswith(".json"):
            continue
        col_name = fname[:-5]
        if col_name in skip_collections:
            print(f"Skipped {col_name}: existing records kept")
            continue
        fpath = os.path.join(backup_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            docs = json_util.loads(f.read())
        try:
            options = db[col_name].options()
        except Exception:
            options = {}
        if options.get("capped"):
            # Capped collections do not allow deletes, so recreate the
            # collection with the same limits before loading the backup.
            db[col_name].drop()
            db.create_collection(
                col_name,
                capped=True,
                size=options.get("size", 2 * 1024 * 1024),
                max=options.get("max"),
            )
        else:
            db[col_name].delete_many({})
        if docs:
            db[col_name].insert_many(docs)
        print(f"Restored {col_name}: {len(docs)} docs into {target_db}")


def main():
    parser = argparse.ArgumentParser(description="Restore a MongoDB JSON backup.")
    parser.add_argument("backup_dir", help="Path to backup folder (e.g. backups/20261205_120000)")
    parser.add_argument(
        "--db",
        default=f"{Config.MONGO_DB_NAME}_restored",
        help="Target database name (defaults to a separate restored database)",
    )
    parser.add_argument("--force", action="store_true", help="Allow overwriting the live database")
    args = parser.parse_args()
    restore_backup(args.backup_dir, args.db, force=args.force)


if __name__ == "__main__":
    main()
