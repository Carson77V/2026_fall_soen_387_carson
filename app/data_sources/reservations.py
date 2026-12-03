"""SQLAlchemy repository for reservation workflows."""

import hashlib
import json

from sqlalchemy import func

from ..extensions import db
from ..models import EmailOutbox, IdempotencyRecord, Reservation, TeeTime


class ReservationNotFound(Exception):
    """Raised when a reservation cannot be found or accessed."""
    pass


class IdempotencyConflict(Exception):
    """Raised when an idempotency key is reused for a different request."""
    pass


class TeeTimeNotFound(Exception):
    """Raised when a tee time cannot be found."""
    pass


def request_digest(data):
    """Create a stable hash of request data."""
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def replay(user_id, key, digest):
    """Return a saved response for a matching idempotency key, if present."""
    row = IdempotencyRecord.query.filter_by(user_id=user_id, key=key).first()

    if not row:
        return None

    if row.request_hash != digest:
        raise IdempotencyConflict

    return json.loads(row.response_json), row.status_code


def _lock_writes():
    """Start an immediate transaction after clearing any existing transaction."""
    db.session.rollback()
    db.session.execute(db.text("BEGIN IMMEDIATE"))


def _booked_players(tee_time_id, excluding_id=None):
    """Count confirmed players for a tee time, optionally excluding a reservation."""
    query = db.session.query(
        func.coalesce(func.sum(Reservation.players), 0)
    ).filter(
        Reservation.tee_time_id == tee_time_id,
        Reservation.status == "confirmed",
    )

    if excluding_id is not None:
        query = query.filter(Reservation.id != excluding_id)

    return query.scalar()


def capacity_snapshot(tee_time_id, exclude_reservation_id=None):
    """Return a tee time and its current confirmed-player count."""
    tee = db.session.get(TeeTime, tee_time_id)

    if tee is None:
        raise TeeTimeNotFound

    return tee, _booked_players(tee_time_id, exclude_reservation_id)


def create(user_id, key, digest, tee_time_id, players):
    """Create a reservation and record its email and idempotency response."""
    _lock_writes()

    tee_time = db.session.get(TeeTime, tee_time_id)
    if tee_time is None:
        db.session.rollback()
        raise TeeTimeNotFound

    used = _booked_players(tee_time_id)

    from ..domain.reservations import ensure_capacity

    ensure_capacity(tee_time.max_players, used, players)

    reservation = Reservation(
        tee_time_id=tee_time_id,
        user_id=user_id,
        players=players,
    )
    db.session.add(reservation)
    db.session.flush()

    result = serialize(reservation)
    result["spotsRemaining"] = tee_time.max_players - used - players

    # Queue a confirmation email for the reservation.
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

    # Save the response so a matching retry can be replayed.
    db.session.add(
        IdempotencyRecord(
            user_id=user_id,
            key=key,
            request_hash=digest,
            response_json=json.dumps(result),
            status_code=201,
        )
    )

    db.session.commit()
    return result


def get(reservation_id):
    """Return a reservation by its ID."""
    return db.session.get(Reservation, reservation_id)


def get_for_actor(reservation_id, actor_id, role):
    """Return a reservation if the actor is allowed to access it."""
    reservation = db.session.get(Reservation, reservation_id)

    if reservation is None or (role != "admin" and reservation.user_id != actor_id):
        raise ReservationNotFound

    return reservation


def update(reservation, tee_time_id, players):
    """Update a reservation after checking the selected tee time's capacity."""
    _lock_writes()

    tee_time = db.session.get(TeeTime, tee_time_id)
    if tee_time is None:
        db.session.rollback()
        raise TeeTimeNotFound

    used = _booked_players(tee_time_id, excluding_id=reservation.id)

    from ..domain.reservations import ensure_capacity

    ensure_capacity(tee_time.max_players, used, players)

    reservation.tee_time_id = tee_time_id
    reservation.players = players

    db.session.commit()
    return serialize(reservation)


def delete(reservation):
    """Delete a reservation and commit the change."""
    db.session.delete(reservation)
    db.session.commit()


def list_for_actor(user_id, role):
    """List reservations visible to the actor, newest first."""
    query = Reservation.query

    if role != "admin":
        query = query.filter_by(user_id=user_id)

    return [
        serialize(row)
        for row in query.order_by(Reservation.created_at.desc()).all()
    ]


def serialize(reservation):
    """Convert a reservation into its API response representation."""
    return {
        "reservationId": reservation.id,
        "teeTimeId": reservation.tee_time_id,
        "userId": reservation.user_id,
        "players": reservation.players,
        "status": reservation.status,
        "dateTime": reservation.tee_time.date_time.isoformat(),
        "createdAt": reservation.created_at.isoformat(),
    }
