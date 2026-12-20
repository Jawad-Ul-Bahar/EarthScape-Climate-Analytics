import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from pymongo import ASCENDING, DESCENDING
from config import Config
from app.db import col, get_db
from app.security import hash_password


def ensure_capped_collection(db, name, max_docs, size_bytes):
    if name not in db.list_collection_names():
        db.create_collection(name, capped=True, size=size_bytes, max=max_docs)


def setup_database():
    db = get_db()

    ensure_capped_collection(db, "perf_log", max_docs=5000, size_bytes=4 * 1024 * 1024)
    ensure_capped_collection(db, "live_readings", max_docs=2000, size_bytes=2 * 1024 * 1024)

    col("users").create_index([("email", ASCENDING)], unique=True)
    col("login_attempts").create_index([("email", ASCENDING)], unique=True)
    col("climate_monthly").create_index([("city", ASCENDING), ("year", ASCENDING), ("month", ASCENDING)], unique=True)
    col("climate_monthly").create_index([("year", ASCENDING), ("month", ASCENDING)])
    col("extreme_events").create_index([("type", ASCENDING), ("city", ASCENDING), ("timestamp", DESCENDING)])
    col("ml_anomalies").create_index([("city", ASCENDING), ("score", ASCENDING)])
    col("ml_forecast").create_index([("city", ASCENDING), ("metric", ASCENDING), ("year", ASCENDING)])
    col("alert_rules").create_index([("user_id", ASCENDING), ("enabled", ASCENDING)])
    col("alert_events").create_index([("rule_id", ASCENDING), ("created_at", DESCENDING)])
    col("support_tickets").create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

    admin_email = (Config.ADMIN_EMAIL or "").strip().lower()
    admin_password = Config.ADMIN_PASSWORD or ""
    if not admin_email or not admin_password:
        raise RuntimeError("ADMIN_EMAIL and ADMIN_PASSWORD must be set in .env")

    existing = col("users").find_one({"email": admin_email})
    if not existing:
        now = datetime.now(timezone.utc)
        col("users").insert_one({
            "name": "EarthScape Admin",
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "active": True,
            "created_at": now,
            "last_active": now,
        })
        print(f"Created admin user: {admin_email}")
    else:
        print(f"Admin user already exists: {admin_email}")

    print("Database indexes and capped collections verified.")


if __name__ == "__main__":
    setup_database()
