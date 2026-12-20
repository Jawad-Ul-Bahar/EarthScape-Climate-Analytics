"""Load the included backup only when the database has no climate data.

This protects an existing Atlas database from being overwritten during setup.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import get_db
from config import Config
from scripts.restore import restore_backup


def main():
    db = get_db()
    existing = db["climate_monthly"].count_documents({})
    if existing:
        print("Existing data found (%s climate records). Backup load skipped." % existing)
        return
    backup = os.path.join(os.path.dirname(__file__), "..", "backups", "20261205_073946")
    # Keep the admin account created by setup_db.py. Restoring the backup
    # users would replace it with the old account, and the email/password
    # chosen during setup would no longer work at login.
    restore_backup(
        os.path.abspath(backup),
        Config.MONGO_DB_NAME,
        force=True,
        skip_collections=("users", "login_attempts"),
    )
    print("Project data loaded from backup.")


if __name__ == "__main__":
    main()
