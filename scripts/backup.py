import os
import shutil
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bson import json_util
from config import Config
from app.db import get_db
from app.monitor import get_logger

SKIP_COLLECTIONS = {"perf_log"}
KEEP_BACKUPS = 5


def run_backup(out_base=None):
    out_base = out_base or os.path.join(Config.BASE_DIR, "backups")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target_dir = os.path.join(out_base, stamp)
    os.makedirs(target_dir, exist_ok=True)

    db = get_db()
    saved = {}
    for name in sorted(db.list_collection_names()):
        if name in SKIP_COLLECTIONS or name.startswith("system."):
            continue
        docs = list(db[name].find({}))
        out_path = os.path.join(target_dir, f"{name}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(json_util.dumps(docs, indent=2))
        saved[name] = len(docs)
        print(f"Saved {name}: {len(docs)} docs -> {out_path}")

    all_dirs = sorted(
        [
            os.path.join(out_base, d)
            for d in os.listdir(out_base)
            if os.path.isdir(os.path.join(out_base, d))
        ],
        key=os.path.getmtime,
        reverse=True,
    )
    for old_dir in all_dirs[KEEP_BACKUPS:]:
        shutil.rmtree(old_dir)

    get_logger().info("Backup %s completed (%d collections)", stamp, len(saved))
    return target_dir, saved


if __name__ == "__main__":
    run_backup()
