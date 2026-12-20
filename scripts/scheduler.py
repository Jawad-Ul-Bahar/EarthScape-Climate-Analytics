"""Simple scheduler for backup and ML retraining.

Runs the database backup once a day and ML retraining once a week.
Intervals can be changed with command line options or environment
variables (BACKUP_INTERVAL_HOURS, RETRAIN_INTERVAL_HOURS).

Examples:
    python scripts/scheduler.py
    python scripts/scheduler.py --backup-hours 24 --retrain-hours 168
    python scripts/scheduler.py --once backup
"""

import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.monitor import get_logger


def due_jobs(now, last_backup, last_retrain, backup_hours=24, retrain_hours=168):
    """Return which jobs should run now. Kept separate for testing."""
    jobs = []
    if last_backup is None or now - last_backup >= timedelta(hours=backup_hours):
        jobs.append("backup")
    if last_retrain is None or now - last_retrain >= timedelta(hours=retrain_hours):
        jobs.append("retrain")
    return jobs


def run_job(name):
    logger = get_logger()
    if name == "backup":
        from scripts.backup import run_backup
        target, saved = run_backup()
        logger.info("Scheduled backup done: %s (%d collections)", target, len(saved))
        print("Backup done:", target)
    elif name == "retrain":
        from ml.retrain import retrain_all
        retrain_all(since=True)
        logger.info("Scheduled ML retraining done")
        print("ML retraining done")
    else:
        raise ValueError("Unknown job: %s" % name)


def main():
    parser = argparse.ArgumentParser(description="EarthScape backup and retraining scheduler.")
    parser.add_argument("--backup-hours", type=float,
                        default=float(os.getenv("BACKUP_INTERVAL_HOURS", 24)))
    parser.add_argument("--retrain-hours", type=float,
                        default=float(os.getenv("RETRAIN_INTERVAL_HOURS", 168)))
    parser.add_argument("--once", choices=["backup", "retrain"],
                        help="Run one job now and exit")
    parser.add_argument("--check-seconds", type=int, default=300,
                        help="How often to check for due jobs")
    args = parser.parse_args()

    if args.once:
        run_job(args.once)
        return

    print("Scheduler started. Backup every %g h, retrain every %g h. Ctrl+C to stop."
          % (args.backup_hours, args.retrain_hours))
    last_backup = None
    last_retrain = None
    while True:
        now = datetime.now(timezone.utc)
        for job in due_jobs(now, last_backup, last_retrain,
                            args.backup_hours, args.retrain_hours):
            try:
                run_job(job)
            except Exception as exc:
                get_logger().exception("Scheduled job %s failed: %s", job, exc)
                print("Job %s failed: %s" % (job, exc))
            if job == "backup":
                last_backup = now
            else:
                last_retrain = now
        time.sleep(args.check_seconds)


if __name__ == "__main__":
    main()
