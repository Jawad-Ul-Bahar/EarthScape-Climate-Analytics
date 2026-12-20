import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from bson import ObjectId
from flask import Blueprint, jsonify, request, session
from config import Config
from app.auth import login_required, require_csrf
from app.db import col
from app.monitor import get_logger
from app.security import decrypt_text, encrypt_text

alerts_bp = Blueprint("alerts_bp", __name__, url_prefix="/api/alerts")

METRIC_TO_MONTHLY = {
    "mean_temp": "temp_mean",
    "mean_humidity": "humidity_mean",
    "mean_aqi": "aqi_mean",
    "max_wind": "wind_max",
    "total_precip": "precip_total",
}

METRIC_TO_LIVE = {
    "mean_temp": "Temperature_C",
    "mean_humidity": "Humidity_Pct",
    "mean_aqi": "AQI",
    "max_wind": "Wind_Speed_kmh",
    "total_precip": "Precipitation_mm",
}


def _matches(val, op, thr):
    if op == ">":
        return val > thr
    if op == ">=":
        return val >= thr
    if op == "<":
        return val < thr
    if op == "<=":
        return val <= thr
    return False


def _send_alert_email(to_addr, subject, body):
    if not to_addr:
        return "no email set"
    server = (Config.MAIL_SERVER or "").strip()
    if not server or server == "smtp.example.com" or not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        return "email not sent: not configured"
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME
        msg["To"] = to_addr
        msg.set_content(body)
        with smtplib.SMTP(server, Config.MAIL_PORT, timeout=10) as smtp:
            if Config.MAIL_USE_TLS:
                smtp.starttls()
            smtp.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            smtp.send_message(msg)
        return "sent"
    except Exception as exc:
        get_logger().warning("Alert email failed: %s", type(exc).__name__)
        return "email not sent: smtp error"


def _recent_duplicate(rule_id, city):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)
    return col("alert_events").find_one({
        "rule_id": rule_id,
        "city": city,
        "created_at": {"$gte": cutoff},
    }) is not None


def _record_event(rule, city, period_label, actual_val):
    rule_id = str(rule["_id"])
    if _recent_duplicate(rule_id, city):
        return None
    to_addr = ""
    if rule.get("email_enc"):
        try:
            to_addr = decrypt_text(rule["email_enc"])
        except Exception:
            to_addr = ""
    email_status = _send_alert_email(
        to_addr,
        f"EarthScape Alert: {rule['metric']} in {city}",
        f"Rule triggered for {city} ({period_label}): observed {actual_val} ({rule['op']} {rule['threshold']}).",
    )
    now = datetime.now(timezone.utc)
    doc = {
        "rule_id": rule_id,
        "user_id": rule["user_id"],
        "city": city,
        "period": period_label,
        "metric": rule["metric"],
        "actual": round(float(actual_val), 2),
        "op": rule["op"],
        "threshold": rule["threshold"],
        "severity": rule["severity"],
        "email_status": email_status,
        "checked_at": now.strftime("%Y-%m-%d %H:%M UTC"),
        "created_at": now,
    }
    col("alert_events").insert_one(doc)
    doc.pop("_id", None)
    doc.pop("created_at", None)
    return doc


def evaluate_reading(reading):
    city = reading.get("City")
    ts = reading.get("timestamp", "")
    rules = list(col("alert_rules").find({"enabled": True}))
    created = []
    for rule in rules:
        if rule["city"] != "all" and rule["city"] != city:
            continue
        field = METRIC_TO_LIVE.get(rule["metric"])
        if not field or field not in reading:
            continue
        val = float(reading[field])
        if _matches(val, rule["op"], float(rule["threshold"])):
            ev = _record_event(rule, city, ts, val)
            if ev:
                created.append(ev)
    return created


@alerts_bp.route("/rules", methods=["GET"])
@login_required
def list_rules():
    query = {} if session.get("role") == "admin" else {"user_id": session["user_id"]}
    docs = list(col("alert_rules").find(query).sort("created_at", -1))
    out = []
    for d in docs:
        email = ""
        if d.get("email_enc"):
            try:
                email = decrypt_text(d["email_enc"])
            except Exception:
                email = ""
        out.append({
            "id": str(d["_id"]),
            "city": d["city"],
            "metric": d["metric"],
            "op": d["op"],
            "threshold": d["threshold"],
            "severity": d["severity"],
            "email": email,
            "enabled": d.get("enabled", True),
        })
    return jsonify({"rules": out})


@alerts_bp.route("/rules", methods=["POST"])
@login_required
def create_rule():
    require_csrf()
    data = request.get_json(silent=True) or {}
    city = (data.get("city") or "all").strip()
    metric = (data.get("metric") or "").strip()
    op = (data.get("op") or ">").strip()
    severity = (data.get("severity") or "warn").strip()
    email = (data.get("email") or "").strip()

    if metric not in METRIC_TO_MONTHLY:
        return jsonify({"error": "Invalid metric."}), 400
    if op not in (">", ">=", "<", "<="):
        return jsonify({"error": "Invalid operator."}), 400
    try:
        threshold = float(data.get("threshold"))
    except (TypeError, ValueError):
        return jsonify({"error": "Threshold must be a number."}), 400

    doc = {
        "user_id": session["user_id"],
        "city": city,
        "metric": metric,
        "op": op,
        "threshold": threshold,
        "severity": severity,
        "email_enc": encrypt_text(email) if email else "",
        "enabled": True,
        "created_at": datetime.now(timezone.utc),
    }
    res = col("alert_rules").insert_one(doc)
    return jsonify({"id": str(res.inserted_id)}), 201


@alerts_bp.route("/rules/<rule_id>/toggle", methods=["POST"])
@login_required
def toggle_rule(rule_id):
    require_csrf()
    query = {"_id": ObjectId(rule_id)}
    if session.get("role") != "admin":
        query["user_id"] = session["user_id"]
    rule = col("alert_rules").find_one(query)
    if not rule:
        return jsonify({"error": "Rule not found."}), 404
    new_val = not rule.get("enabled", True)
    col("alert_rules").update_one({"_id": rule["_id"]}, {"$set": {"enabled": new_val}})
    return jsonify({"enabled": new_val})


@alerts_bp.route("/rules/<rule_id>", methods=["DELETE"])
@login_required
def delete_rule(rule_id):
    require_csrf()
    query = {"_id": ObjectId(rule_id)}
    if session.get("role") != "admin":
        query["user_id"] = session["user_id"]
    res = col("alert_rules").delete_one(query)
    if res.deleted_count == 0:
        return jsonify({"error": "Rule not found."}), 404
    return jsonify({"deleted": True})


@alerts_bp.route("/events", methods=["GET"])
@login_required
def list_events():
    query = {} if session.get("role") == "admin" else {"user_id": session["user_id"]}
    docs = list(col("alert_events").find(query, {"_id": 0, "created_at": 0}).sort("created_at", -1).limit(100))
    return jsonify({"events": docs})


@alerts_bp.route("/events", methods=["DELETE"])
@login_required
def clear_events():
    require_csrf()
    query = {} if session.get("role") == "admin" else {"user_id": session["user_id"]}
    col("alert_events").delete_many(query)
    return jsonify({"cleared": True})


@alerts_bp.route("/check", methods=["POST"])
@login_required
def check_now():
    require_csrf()
    query = {"enabled": True}
    if session.get("role") != "admin":
        query["user_id"] = session["user_id"]
    rules = list(col("alert_rules").find(query))
    if not rules:
        return jsonify({"checked": 0, "created": 0})

    latest_rows = list(col("climate_monthly").aggregate([
        {"$sort": {"year": -1, "month": -1}},
        {"$group": {"_id": "$city", "doc": {"$first": "$$ROOT"}}},
        {"$replaceRoot": {"newRoot": "$doc"}},
    ]))

    created_count = 0
    for rule in rules:
        field = METRIC_TO_MONTHLY.get(rule["metric"])
        if not field:
            continue
        for row in latest_rows:
            if rule["city"] != "all" and rule["city"] != row["city"]:
                continue
            val = float(row.get(field, 0))
            if _matches(val, rule["op"], float(rule["threshold"])):
                period = f"{row['year']}-{row['month']:02d}"
                if _record_event(rule, row["city"], period, val):
                    created_count += 1

    return jsonify({"checked": len(rules), "created": created_count})
