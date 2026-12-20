from datetime import datetime, timedelta, timezone
import json
import os
import time
from bson import ObjectId
import psutil
from flask import Blueprint, Response, jsonify, request, session, stream_with_context
from config import Config
from app.auth import login_required, require_csrf, role_required
from app.db import col, get_db

api = Blueprint("api", __name__, url_prefix="/api")


def _get_meta():
    meta = col("data_meta").find_one({"_id": "dataset_meta"})
    if not meta:
        return None
    meta.pop("_id", None)
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    live_today = col("live_readings").count_documents({"timestamp": {"$regex": f"^{today_prefix}"}})
    meta["live_today"] = live_today
    return meta


def _build_yearly():
    pipeline = [
        {
            "$group": {
                "_id": {"city": "$city", "year": "$year"},
                "records": {"$sum": "$records"},
                "temp_sum": {"$sum": {"$multiply": ["$temp_mean", "$records"]}},
                "hum_sum": {"$sum": {"$multiply": ["$humidity_mean", "$records"]}},
                "pres_sum": {"$sum": {"$multiply": ["$pressure_mean", "$records"]}},
                "wind_sum": {"$sum": {"$multiply": ["$wind_mean", "$records"]}},
                "aqi_sum": {"$sum": {"$multiply": ["$aqi_mean", "$records"]}},
                "max_wind": {"$max": "$wind_max"},
                "total_precip": {"$sum": "$precip_total"},
                "cond_list": {"$push": "$conditions"},
            }
        },
        {"$sort": {"_id.city": 1, "_id.year": 1}},
    ]
    rows = []
    for doc in col("climate_monthly").aggregate(pipeline):
        n = doc["records"] or 1
        cond_totals = {}
        for c_dict in doc.get("cond_list", []):
            if isinstance(c_dict, dict):
                for k, v in c_dict.items():
                    cond_totals[k] = cond_totals.get(k, 0) + int(v)
        rows.append({
            "city": doc["_id"]["city"],
            "year": doc["_id"]["year"],
            "records": doc["records"],
            "mean_temp": round(doc["temp_sum"] / n, 2),
            "mean_humidity": round(doc["hum_sum"] / n, 1),
            "mean_pressure": round(doc["pres_sum"] / n, 1),
            "mean_wind": round(doc["wind_sum"] / n, 1),
            "mean_aqi": round(doc["aqi_sum"] / n, 1),
            "max_wind": round(doc["max_wind"], 1),
            "total_precip": round(doc["total_precip"], 1),
            "conditions": cond_totals,
        })
    return rows


@api.route("/dataset")
@login_required
def get_dataset():
    meta = _get_meta()
    yearly = _build_yearly()
    if not meta or not yearly:
        return jsonify({"empty": True, "message": "No data loaded. Run: uv run python scripts/load_summary.py"})

    extremes = list(col("extreme_events").find({}, {"_id": 0}).sort("timestamp", -1).limit(300))
    ml_anom = list(col("ml_anomalies").find({}, {"_id": 0}).sort("score", 1).limit(300))
    ml_fc = list(col("ml_forecast").find({}, {"_id": 0}))
    corr = list(col("ml_correlation").find({}, {"_id": 0}))
    if not corr:
        corr = list(col("correlation_matrix").find({}, {"_id": 0}))

    return jsonify({
        "empty": False,
        "meta": meta,
        "yearly": yearly,
        "extremes": extremes,
        "ml_anomalies": ml_anom,
        "ml_forecast": ml_fc,
        "correlation": corr,
    })


@api.route("/overview")
@login_required
def get_overview():
    meta = _get_meta()
    yearly = _build_yearly()
    if not meta or not yearly:
        return jsonify({"empty": True})
    return jsonify({"empty": False, "meta": meta, "yearly": yearly})


@api.route("/monthly")
@login_required
def get_monthly():
    city = request.args.get("city", "all")
    y_from = int(request.args.get("year_from", 2000))
    y_to = int(request.args.get("year_to", 2018))
    query = {"year": {"$gte": y_from, "$lte": y_to}}
    if city != "all":
        query["city"] = city
    docs = list(col("climate_monthly").find(query, {"_id": 0}).sort([("year", 1), ("month", 1)]))
    return jsonify({"rows": docs})


@api.route("/explorer")
@login_required
def get_explorer():
    city = request.args.get("city", "all")
    y_from = int(request.args.get("year_from", 2000))
    y_to = int(request.args.get("year_to", 2018))
    rows = [
        r for r in _build_yearly()
        if (city == "all" or r["city"] == city) and y_from <= r["year"] <= y_to
    ]
    return jsonify({"rows": rows})


@api.route("/analysis")
@login_required
def get_analysis():
    corr = list(col("ml_correlation").find({}, {"_id": 0}))
    if not corr:
        corr = list(col("correlation_matrix").find({}, {"_id": 0}))
    return jsonify({"correlation": corr})


@api.route("/extremes")
@login_required
def get_extremes():
    city = request.args.get("city", "all")
    ev_type = request.args.get("type", "all")
    query = {}
    if city != "all":
        query["city"] = city
    if ev_type != "all":
        query["type"] = ev_type
    rules_rows = list(col("extreme_events").find(query, {"_id": 0}).sort("timestamp", -1).limit(300))
    ml_query = {"city": city} if city != "all" else {}
    ml_rows = list(col("ml_anomalies").find(ml_query, {"_id": 0}).sort("score", 1).limit(300))
    return jsonify({"extremes": rules_rows, "ml_anomalies": ml_rows})


@api.route("/forecast")
@login_required
def get_forecast():
    city = request.args.get("city")
    query = {"city": city} if city else {}
    docs = list(col("ml_forecast").find(query, {"_id": 0}).sort("year", 1))
    return jsonify({"forecast": docs})


@api.route("/live")
@login_required
def get_live():
    city = request.args.get("city", "Lahore")
    latest_pipeline = [
        {"$sort": {"_id": -1}},
        {"$group": {"_id": "$City", "doc": {"$first": "$$ROOT"}}},
        {"$replaceRoot": {"newRoot": "$doc"}},
        {"$project": {"_id": 0}},
        {"$sort": {"City": 1}},
    ]
    latest = list(col("live_readings").aggregate(latest_pipeline))
    history = list(
        col("live_readings")
        .find({"City": city}, {"_id": 0})
        .sort("_id", -1)
        .limit(60)
    )
    history.reverse()
    return jsonify({"latest": latest, "history": history})


@api.route("/live/stream")
@login_required
def stream_live():
    """Server-Sent Events stream of new live readings.

    The browser keeps this connection open and receives each new
    reading as it is inserted by the stream simulator.
    """
    city = request.args.get("city", "all")

    def events():
        last_id = None
        # Send the newest reading first so the page updates at once.
        query = {} if city == "all" else {"City": city}
        latest = col("live_readings").find_one(query, sort=[("_id", -1)])
        if latest:
            last_id = latest["_id"]
            doc = {k: v for k, v in latest.items() if k != "_id"}
            yield "event: reading\ndata: " + json.dumps(doc, default=str) + "\n\n"
        idle = 0
        while True:
            time.sleep(2)
            query = {} if city == "all" else {"City": city}
            if last_id is not None:
                query["_id"] = {"$gt": last_id}
            new_docs = list(col("live_readings").find(query).sort("_id", 1).limit(50))
            if new_docs:
                idle = 0
                for doc in new_docs:
                    last_id = doc["_id"]
                    clean = {k: v for k, v in doc.items() if k != "_id"}
                    yield "event: reading\ndata: " + json.dumps(clean, default=str) + "\n\n"
            else:
                idle += 1
                if idle >= 8:  # heartbeat about every 16 seconds
                    idle = 0
                    yield ": heartbeat\n\n"

    response = Response(stream_with_context(events()), mimetype="text/event-stream")
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    return response

@api.route("/ml")
@login_required
def get_ml_summary():
    runs = list(col("ml_runs").find({}, {"_id": 0}).sort("timestamp", -1).limit(5))
    return jsonify({"runs": runs})


@api.route("/admin/users", methods=["GET"])
@role_required("admin")
def admin_list_users():
    docs = list(col("users").find({}, {"password_hash": 0}).sort("created_at", 1))
    out = []
    for d in docs:
        out.append({
            "id": str(d["_id"]),
            "name": d.get("name", ""),
            "email": d.get("email", ""),
            "role": d.get("role", "analyst"),
            "active": d.get("active", True),
            "last_active": d["last_active"].strftime("%Y-%m-%d %H:%M") if d.get("last_active") else "-",
        })
    return jsonify({"users": out, "current_user_id": session.get("user_id")})


@api.route("/admin/users/<user_id>/role", methods=["POST"])
@role_required("admin")
def admin_set_role(user_id):
    require_csrf()
    if user_id == session.get("user_id"):
        return jsonify({"error": "Cannot change your own role."}), 400
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    if role not in ("admin", "analyst"):
        return jsonify({"error": "Invalid role."}), 400
    col("users").update_one({"_id": ObjectId(user_id)}, {"$set": {"role": role}})
    return jsonify({"role": role})


@api.route("/admin/users/<user_id>/toggle", methods=["POST"])
@role_required("admin")
def admin_toggle_user(user_id):
    require_csrf()
    if user_id == session.get("user_id"):
        return jsonify({"error": "Cannot deactivate yourself."}), 400
    user = col("users").find_one({"_id": ObjectId(user_id)})
    if not user:
        return jsonify({"error": "User not found."}), 404
    new_active = not user.get("active", True)
    col("users").update_one({"_id": user["_id"]}, {"$set": {"active": new_active}})
    return jsonify({"active": new_active})


@api.route("/admin/users/<user_id>", methods=["DELETE"])
@role_required("admin")
def admin_delete_user(user_id):
    require_csrf()
    if user_id == session.get("user_id"):
        return jsonify({"error": "Cannot delete yourself."}), 400
    res = col("users").delete_one({"_id": ObjectId(user_id)})
    if res.deleted_count == 0:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"deleted": True})


@api.route("/admin/system", methods=["GET"])
@role_required("admin")
def admin_system_info():
    db = get_db()
    col_counts = {}
    for name in sorted(db.list_collection_names()):
        col_counts[name] = db[name].count_documents({})

    meta = col("data_meta").find_one({"_id": "dataset_meta"}, {"_id": 0}) or {}

    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    perf_agg = list(col("perf_log").aggregate([
        {"$match": {"timestamp": {"$gte": cutoff}}},
        {"$group": {
            "_id": None,
            "avg_ms": {"$avg": "$duration_ms"},
            "max_ms": {"$max": "$duration_ms"},
            "count": {"$sum": 1},
        }},
    ]))
    perf = perf_agg[0] if perf_agg else {"avg_ms": 0.0, "max_ms": 0.0, "count": 0}
    perf.pop("_id", None)

    jobs = list(col("job_log").find({}, {"_id": 0}).sort("timestamp", -1).limit(5))
    ingests = list(col("ingest_log").find({}, {"_id": 0}).sort("timestamp", -1).limit(5))
    ml_runs = list(col("ml_runs").find({}, {"_id": 0}).sort("timestamp", -1).limit(5))
    for lst in (jobs, ingests, ml_runs):
        for item in lst:
            if item.get("timestamp"):
                item["timestamp"] = item["timestamp"].strftime("%Y-%m-%d %H:%M UTC")

    log_lines = []
    log_path = os.path.join(Config.LOG_DIR, "app.log")
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            log_lines = [ln.rstrip("\r\n") for ln in f.readlines()[-20:]]

    notice = col("system_settings").find_one({"_id": "maintenance"}, {"_id": 0}) or {"text": "", "date": ""}

    return jsonify({
        "collections": col_counts,
        "data_meta": meta,
        "perf": {
            "avg_ms": round(float(perf.get("avg_ms") or 0), 2),
            "max_ms": round(float(perf.get("max_ms") or 0), 2),
            "count": int(perf.get("count") or 0),
        },
        "resources": {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
        },
        "jobs": jobs,
        "ingests": ingests,
        "ml_runs": ml_runs,
        "log_lines": log_lines,
        "maintenance": notice,
    })


@api.route("/admin/maintenance", methods=["POST"])
@role_required("admin")
def admin_set_maintenance():
    require_csrf()
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    date_str = (data.get("date") or "").strip()
    col("system_settings").replace_one(
        {"_id": "maintenance"},
        {"_id": "maintenance", "text": text, "date": date_str},
        upsert=True,
    )
    return jsonify({"saved": True, "text": text, "date": date_str})
