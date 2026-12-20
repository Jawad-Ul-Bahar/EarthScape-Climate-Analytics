import re
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for
from app.db import col
from app.monitor import get_logger
from app.security import hash_password, validate_csrf_token, verify_password

auth = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 10


def _utcnow():
    return datetime.now(timezone.utc)


def _ensure_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth.login"))
        return fn(*args, **kwargs)
    return wrapper


def role_required(role):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") != role:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden."}), 403
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def require_csrf():
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not validate_csrf_token(token):
        abort(403)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if session.get("user_id"):
            return redirect(url_for("main.overview"))
        return render_template("login.html", errors={}, email="")

    require_csrf()
    logger = get_logger()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    errors = {}

    if not email:
        errors["email"] = "Enter your email address."
    elif not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."

    if not password:
        errors["password"] = "Enter your password."
    elif len(password) < 8:
        errors["password"] = "Password must be at least 8 characters long."

    if errors:
        return render_template("login.html", errors=errors, email=email), 400

    now = _utcnow()
    attempts_col = col("login_attempts")
    attempt = attempts_col.find_one({"email": email})
    if attempt:
        locked_until = _ensure_utc(attempt.get("locked_until"))
        if locked_until and locked_until > now:
            mins = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            logger.warning("Blocked login attempt for locked account: %s", email)
            errors["form"] = f"Too many failed attempts. Try again in {mins} minute(s)."
            return render_template("login.html", errors=errors, email=email), 429

    user = col("users").find_one({"email": email})
    if not user or not verify_password(user["password_hash"], password):
        count = 1
        if attempt:
            locked_until = _ensure_utc(attempt.get("locked_until"))
            if locked_until and locked_until <= now:
                count = 1
            else:
                count = attempt.get("count", 0) + 1

        update_doc = {"count": count, "updated_at": now}
        if count >= MAX_FAILED_ATTEMPTS:
            update_doc["locked_until"] = now + timedelta(minutes=LOCK_MINUTES)
            errors["form"] = "Too many failed attempts. Account blocked for 10 minutes."
        else:
            update_doc["locked_until"] = None
            errors["form"] = "Invalid email or password."

        attempts_col.update_one({"email": email}, {"$set": update_doc}, upsert=True)
        logger.warning("Failed login for %s (attempt %d)", email, count)
        return render_template("login.html", errors=errors, email=email), 401

    if not user.get("active", True):
        logger.warning("Inactive account login attempt: %s", email)
        errors["form"] = "Account is deactivated. Contact an administrator."
        return render_template("login.html", errors=errors, email=email), 403

    attempts_col.delete_one({"email": email})
    col("users").update_one({"_id": user["_id"]}, {"$set": {"last_active": now}})

    csrf_token = session.get("_csrf_token")
    session.clear()
    if csrf_token:
        session["_csrf_token"] = csrf_token
    session["user_id"] = str(user["_id"])
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]
    session["role"] = user["role"]

    logger.info("User logged in: %s (%s)", user["email"], user["role"])
    return redirect(url_for("main.overview"))


@auth.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        if session.get("user_id"):
            return redirect(url_for("main.overview"))
        return render_template("register.html", errors={}, name="", email="")

    require_csrf()
    logger = get_logger()
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm", "")
    errors = {}

    if not name:
        errors["name"] = "Enter your full name."
    if not email:
        errors["email"] = "Enter your email address."
    elif not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email address."
    if not password:
        errors["password"] = "Enter a password."
    elif len(password) < 8:
        errors["password"] = "Password must be at least 8 characters long."
    if not confirm:
        errors["confirm"] = "Repeat your password to confirm."
    elif confirm != password:
        errors["confirm"] = "Passwords do not match."

    if not errors and col("users").find_one({"email": email}):
        errors["email"] = "An account with this email already exists."

    if errors:
        return render_template("register.html", errors=errors, name=name, email=email), 400

    now = _utcnow()
    res = col("users").insert_one({
        "name": name,
        "email": email,
        "password_hash": hash_password(password),
        "role": "analyst",
        "active": True,
        "created_at": now,
        "last_active": now,
    })

    csrf_token = session.get("_csrf_token")
    session.clear()
    if csrf_token:
        session["_csrf_token"] = csrf_token
    session["user_id"] = str(res.inserted_id)
    session["user_name"] = name
    session["user_email"] = email
    session["role"] = "analyst"

    logger.info("New analyst registered: %s", email)
    return redirect(url_for("main.overview"))


@auth.route("/logout", methods=["GET", "POST"])
def logout():
    email = session.get("user_email")
    session.clear()
    if email:
        get_logger().info("User logged out: %s", email)
    return redirect(url_for("auth.login"))
