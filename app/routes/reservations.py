"""HTTP adapters for reservation use cases."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from ..extensions import limiter
from ..services import reservations as service


reservations_bp = Blueprint("reservations", __name__)


@reservations_bp.post("/reservations")
@jwt_required()
@limiter.limit("5 per minute")
def create_reservation():
    """Create a reservation and map service outcomes to HTTP responses."""
    try:
        result, status = service.create(
            int(get_jwt_identity()),
            request.headers.get("Idempotency-Key", "").strip(),
            request.get_json(silent=True) or {},
        )
    except service.InvalidReservation:
        return (
            jsonify(
                error="validation_error",
                message=(
                    "A valid Idempotency-Key, teeTimeId, and players "
                    "(1-4) are required."
                ),
            ),
            400,
        )
    except service.IdempotencyConflict:
        return (
            jsonify(
                error="idempotency_conflict",
                message="This key was used with a different request.",
            ),
            409,
        )
    except service.TeeTimeNotFound:
        return jsonify(error="not_found", message="Tee time not found."), 404
    except service.CapacityExceeded:
        return (
            jsonify(
                error="capacity_conflict",
                message="Not enough spots available.",
            ),
            409,
        )

    return jsonify(result), status


@reservations_bp.get("/reservations")
@jwt_required()
def list_reservations():
    """Return reservations visible to the authenticated actor."""
    return jsonify(
        service.list_for_actor(
            int(get_jwt_identity()),
            get_jwt().get("role"),
        )
    )


@reservations_bp.put("/reservations/<int:reservation_id>")
@jwt_required()
def update_reservation(reservation_id):
    """Update a reservation and map service outcomes to HTTP responses."""
    try:
        result = service.update(
            reservation_id,
            int(get_jwt_identity()),
            get_jwt().get("role"),
            request.get_json(silent=True) or {},
        )
    except service.InvalidReservation:
        return jsonify(error="validation_error", message="Invalid update."), 400
    except service.ReservationNotFound:
        return jsonify(error="not_found", message="Reservation not found."), 404
    except service.TeeTimeNotFound:
        return jsonify(error="not_found", message="Tee time not found."), 404
    except service.CapacityExceeded:
        return jsonify(error="capacity_conflict", message="Tee time full."), 409

    return jsonify(result)


@reservations_bp.delete("/reservations/<int:reservation_id>")
@jwt_required()
def delete_reservation(reservation_id):
    """Delete a reservation belonging to the authenticated actor."""
    try:
        service.delete(
            reservation_id,
            int(get_jwt_identity()),
            get_jwt().get("role"),
        )
    except service.ReservationNotFound:
        return jsonify(error="not_found", message="Reservation not found."), 404

    return "", 204
