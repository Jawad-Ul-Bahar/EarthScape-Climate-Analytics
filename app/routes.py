from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, render_template, request, session
from app.auth import login_required, require_csrf, role_required
from app.db import col, get_db
from app.security import hash_password, verify_password

main = Blueprint("main", __name__)


@main.route("/")
@login_required
def overview():
    return render_template("dashboard.html", active_page="overview")


@main.route("/explorer")
@login_required
def explorer():
    return render_template("explorer.html", active_page="explorer")


@main.route("/analysis")
@login_required
def analysis():
    return render_template("analysis.html", active_page="analysis")


@main.route("/extremes")
@login_required
def extremes():
    return render_template("extremes.html", active_page="extremes")


@main.route("/forecast")
@login_required
def forecast():
    return render_template("forecast.html", active_page="forecast")


@main.route("/live")
@login_required
def live_feed():
    return render_template("live.html", active_page="live")


@main.route("/alerts")
@login_required
def alerts():
    return render_template("alerts.html", active_page="alerts")


@main.route("/support")
@login_required
def support():
    return render_template("support.html", active_page="support")


@main.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    name_msg = name_err = pw_msg = pw_err = ""
    if request.method == "POST":
        require_csrf()
        action = request.form.get("action")
        uid = ObjectId(session["user_id"])
        if action == "name":
            new_name = request.form.get("name", "").strip()
            if not new_name:
                name_err = "Enter your full name."
            else:
                col("users").update_one({"_id": uid}, {"$set": {"name": new_name}})
                session["user_name"] = new_name
                name_msg = "Name updated."
        elif action == "password":
            cur = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            conf = request.form.get("confirm_password", "")
            user = col("users").find_one({"_id": uid})
            if not user or not verify_password(user["password_hash"], cur):
                pw_err = "Current password is incorrect."
            elif len(new_pw) < 8:
                pw_err = "New password must be at least 8 characters long."
            elif new_pw != conf:
                pw_err = "New passwords do not match."
            else:
                col("users").update_one({"_id": uid}, {"$set": {"password_hash": hash_password(new_pw)}})
                pw_msg = "Password updated."

    return render_template(
        "profile.html",
        active_page="profile",
        name_msg=name_msg,
        name_err=name_err,
        pw_msg=pw_msg,
        pw_err=pw_err,
    )


@main.route("/admin/users")
@role_required("admin")
def admin_users():
    return render_template("users.html", active_page="users")


@main.route("/admin/system")
@role_required("admin")
def admin_system():
    return render_template("system.html", active_page="system")


@main.route("/health")
def health():
    mongo_ok = False
    data_loaded = False
    try:
        get_db().command("ping")
        mongo_ok = True
        data_loaded = col("climate_monthly").count_documents({}, limit=1) > 0
    except Exception:
        mongo_ok = False

    status = "ok" if mongo_ok else "degraded"
    code = 200 if mongo_ok else 503
    return jsonify({
        "status": status,
        "mongo_reachable": mongo_ok,
        "data_loaded": data_loaded,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }), code
