"""Administrator endpoints for tee-time setup and email monitoring."""

from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models import EmailOutbox, TeeTime

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_only():
    """Return whether the authenticated JWT carries the administrator role."""
    return get_jwt().get("role") == "admin"


@admin_bp.post("/tee-times")
@jwt_required()
def create_tee_time():
    """Create a tee time with the service's standard four-player capacity."""
    if not admin_only():
        return jsonify(error="forbidden", message="Admin access required."), 403

    data = request.get_json(silent=True) or {}
    try:
        date_time = datetime.fromisoformat(data["dateTime"])
    except (KeyError, ValueError):
        return jsonify(error="validation_error", message="Valid dateTime required."), 400

    if TeeTime.query.filter_by(date_time=date_time).first():
        return jsonify(error="conflict", message="Tee time already exists."), 409

    tee_time = TeeTime(date_time=date_time, max_players=4)
    db.session.add(tee_time)
    db.session.commit()
    return jsonify(
        id=tee_time.id,
        dateTime=tee_time.date_time.isoformat(),
        maxPlayers=4,
        spotsRemaining=4,
    ), 201


@admin_bp.get("/email-outbox")
@jwt_required()
def outbox():
    """List delivery status and recent errors for queued email notifications."""
    if not admin_only():
        return jsonify(error="forbidden", message="Admin access required."), 403

    messages = EmailOutbox.query.order_by(EmailOutbox.id.desc()).all()
    return jsonify(
        [
            {
                "id": item.id,
                "reservationId": item.reservation_id,
                "recipient": item.recipient,
                "status": item.status,
                "attempts": item.attempts,
                "lastError": item.last_error,
            }
            for item in messages
        ]
    )
