from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request, session
from app.auth import login_required, require_csrf, role_required
from app.db import col

feedback_bp = Blueprint("feedback_bp", __name__, url_prefix="/api/support")


@feedback_bp.route("/tickets", methods=["GET"])
@login_required
def list_tickets():
    query = {} if session.get("role") == "admin" else {"user_id": session["user_id"]}
    docs = list(col("support_tickets").find(query).sort("created_at", -1))
    out = []
    for d in docs:
        out.append({
            "id": str(d["_id"]),
            "user_name": d.get("user_name", ""),
            "category": d["category"],
            "subject": d["subject"],
            "message": d["message"],
            "status": d.get("status", "open"),
            "reply": d.get("reply", ""),
            "created_at": d["created_at"].strftime("%Y-%m-%d") if d.get("created_at") else "",
        })
    return jsonify({"tickets": out})


@feedback_bp.route("/tickets", methods=["POST"])
@login_required
def create_ticket():
    require_csrf()
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "Data Issue").strip()
    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()

    if not subject:
        return jsonify({"error": "Subject is required."}), 400
    if len(message) < 10:
        return jsonify({"error": "Message must be at least 10 characters."}), 400

    res = col("support_tickets").insert_one({
        "user_id": session["user_id"],
        "user_name": session.get("user_name", ""),
        "category": category,
        "subject": subject,
        "message": message,
        "status": "open",
        "reply": "",
        "created_at": datetime.now(timezone.utc),
    })
    return jsonify({"id": str(res.inserted_id)}), 201


@feedback_bp.route("/tickets/<ticket_id>/reply", methods=["POST"])
@role_required("admin")
def reply_ticket(ticket_id):
    require_csrf()
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "in progress").strip().lower()
    reply = (data.get("reply") or "").strip()
    if status not in ("open", "in progress", "closed"):
        return jsonify({"error": "Invalid status."}), 400

    res = col("support_tickets").update_one(
        {"_id": ObjectId(ticket_id)},
        {"$set": {"status": status, "reply": reply, "updated_at": datetime.now(timezone.utc)}},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Ticket not found."}), 404
    return jsonify({"updated": True})


@feedback_bp.route("/tickets/<ticket_id>", methods=["DELETE"])
@login_required
def delete_ticket(ticket_id):
    require_csrf()
    query = {"_id": ObjectId(ticket_id)}
    if session.get("role") != "admin":
        query["user_id"] = session["user_id"]
    res = col("support_tickets").delete_one(query)
    if res.deleted_count == 0:
        return jsonify({"error": "Ticket not found."}), 404
    return jsonify({"deleted": True})
