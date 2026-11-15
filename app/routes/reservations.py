"""Create, list, update, and cancel golfer reservations."""

import hashlib
import json

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from sqlalchemy import func

from ..domain.reservations import CapacityExceeded, can_manage_reservation, ensure_capacity
from ..extensions import db, limiter
from ..models import EmailOutbox, IdempotencyRecord, Reservation, TeeTime

reservations_bp = Blueprint("reservations", __name__)


def serialize(reservation):
    """Convert a reservation model to the API's public response shape."""
    return {
        "reservationId": reservation.id,
        "teeTimeId": reservation.tee_time_id,
        "userId": reservation.user_id,
        "players": reservation.players,
        "status": reservation.status,
        "dateTime": reservation.tee_time.date_time.isoformat(),
        "createdAt": reservation.created_at.isoformat(),
    }


def can_access(reservation, user_id, role):
    """Return whether the user owns the reservation or is an administrator."""
    return can_manage_reservation(reservation.user_id, user_id, role)


@reservations_bp.post("/reservations")
@jwt_required()
@limiter.limit("5 per minute")
def create_reservation():
    """Book available capacity once, even if the client retries the request."""
    user_id = int(get_jwt_identity())
    key = request.headers.get("Idempotency-Key", "").strip()
    if not key or len(key) > 100:
        return jsonify(
            error="validation_error",
            message="A valid Idempotency-Key header is required.",
        ), 400

    data = request.get_json(silent=True) or {}
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    existing = IdempotencyRecord.query.filter_by(user_id=user_id, key=key).first()
    if existing:
        if existing.request_hash != digest:
            return jsonify(
                error="idempotency_conflict",
                message="This key was used with a different request.",
            ), 409
        return jsonify(json.loads(existing.response_json)), existing.status_code

    try:
        tee_time_id = int(data.get("teeTimeId"))
        players = ensure_capacity(4, 0, data.get("players"))
    except (TypeError, ValueError):
        return jsonify(
            error="validation_error",
            message="teeTimeId and players (1-4) are required.",
        ), 400

    # Lock SQLite for writing before reading capacity so concurrent bookings cannot oversell.
    db.session.rollback()
    db.session.execute(db.text("BEGIN IMMEDIATE"))
    tee_time = db.session.get(TeeTime, tee_time_id)
    if not tee_time:
        db.session.rollback()
        return jsonify(error="not_found", message="Tee time not found."), 404

    booked_players = (
        db.session.query(func.coalesce(func.sum(Reservation.players), 0))
        .filter_by(tee_time_id=tee_time_id, status="confirmed")
        .scalar()
    )
    try:
        players = ensure_capacity(tee_time.max_players, booked_players, players)
    except CapacityExceeded:
        db.session.rollback()
        return jsonify(error="capacity_conflict", message="Not enough spots available."), 409

    reservation = Reservation(tee_time_id=tee_time_id, user_id=user_id, players=players)
    db.session.add(reservation)
    db.session.flush()
    response = serialize(reservation)
    response["spotsRemaining"] = tee_time.max_players - booked_players - players

    # Queue the email in the same transaction so a confirmed booking cannot lose its notice.
    db.session.add(
        EmailOutbox(
            reservation_id=reservation.id,
            recipient=reservation.user.email,
            subject="Tee time confirmed",
            body=(
                f"Your reservation for {players} player(s) at "
                f"{tee_time.date_time.isoformat()} is confirmed."
            ),
        )
    )
    db.session.add(
        IdempotencyRecord(
            user_id=user_id,
            key=key,
            request_hash=digest,
            response_json=json.dumps(response),
            status_code=201,
        )
    )
    db.session.commit()
    return jsonify(response), 201


@reservations_bp.get("/reservations")
@jwt_required()
def list_reservations():
    """List the caller's reservations, or all reservations for an admin."""
    user_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    query = Reservation.query
    if role != "admin":
        query = query.filter_by(user_id=user_id)
    reservations = query.order_by(Reservation.created_at.desc()).all()
    return jsonify([serialize(reservation) for reservation in reservations])


@reservations_bp.put("/reservations/<int:reservation_id>")
@jwt_required()
def update_reservation(reservation_id):
    """Change a reservation's tee time or player count within available capacity."""
    user_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    reservation = db.session.get(Reservation, reservation_id)
    if not reservation or not can_access(reservation, user_id, role):
        return jsonify(error="not_found", message="Reservation not found."), 404

    data = request.get_json(silent=True) or {}
    try:
        new_players = ensure_capacity(4, 0, data.get("players", reservation.players))
        new_tee_time_id = int(data.get("teeTimeId", reservation.tee_time_id))
    except (TypeError, ValueError):
        return jsonify(error="validation_error", message="Invalid update."), 400

    # Apply the same write lock used by booking before checking the destination slot.
    db.session.rollback()
    db.session.execute(db.text("BEGIN IMMEDIATE"))
    tee_time = db.session.get(TeeTime, new_tee_time_id)
    if not tee_time:
        db.session.rollback()
        return jsonify(error="not_found", message="Tee time not found."), 404

    booked_players = (
        db.session.query(func.coalesce(func.sum(Reservation.players), 0))
        .filter(
            Reservation.tee_time_id == new_tee_time_id,
            Reservation.status == "confirmed",
            Reservation.id != reservation.id,
        )
        .scalar()
    )
    try:
        new_players = ensure_capacity(tee_time.max_players, booked_players, new_players)
    except CapacityExceeded:
        db.session.rollback()
        return jsonify(error="capacity_conflict", message="Tee time full."), 409

    reservation.tee_time_id = new_tee_time_id
    reservation.players = new_players
    db.session.commit()
    return jsonify(serialize(reservation))


@reservations_bp.delete("/reservations/<int:reservation_id>")
@jwt_required()
def delete_reservation(reservation_id):
    """Delete a reservation owned by the caller or managed by an admin."""
    user_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    reservation = db.session.get(Reservation, reservation_id)
    if not reservation or not can_access(reservation, user_id, role):
        return jsonify(error="not_found", message="Reservation not found."), 404

    db.session.delete(reservation)
    db.session.commit()
    return "", 204
