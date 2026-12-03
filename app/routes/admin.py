"""HTTP adapters for administrator operations."""

from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

from ..services import admin as service


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.post("/tee-times")
@jwt_required()
def create_tee_time():
    """Parse the requested date and map admin service results to HTTP."""
    data = request.get_json(silent=True) or {}

    # Validate and parse the requested tee-time date.
    try:
        date_time = datetime.fromisoformat(data["dateTime"])
    except (KeyError, TypeError, ValueError):
        return (
            jsonify(error="validation_error", message="Valid dateTime required."),
            400,
        )

    # Create the tee time, translating service errors into HTTP responses.
    try:
        result = service.create_tee_time(date_time, get_jwt().get("role"))
    except PermissionError:
        return jsonify(error="forbidden", message="Admin access required."), 403
    except service.DuplicateTeeTime:
        return jsonify(error="conflict", message="Tee time already exists."), 409

    return jsonify(result), 201


@admin_bp.get("/email-outbox")
@jwt_required()
def outbox():
    """Return delivery status for queued email messages."""
    try:
        result = service.email_outbox(get_jwt().get("role"))
    except PermissionError:
        return jsonify(error="forbidden", message="Admin access required."), 403

    return jsonify(result)

