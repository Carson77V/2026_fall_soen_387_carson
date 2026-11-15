"""SQLAlchemy repository for reservation workflows."""

import hashlib
import json

from sqlalchemy import func

from ..extensions import db
from ..models import EmailOutbox, IdempotencyRecord, Reservation, TeeTime


class ReservationNotFound(Exception):
    pass


class IdempotencyConflict(Exception):
    pass


class TeeTimeNotFound(Exception):
    pass


def request_digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def replay(user_id, key, digest):
    row = IdempotencyRecord.query.filter_by(user_id=user_id, key=key).first()
    if not row:
        return None
    if row.request_hash != digest:
        raise IdempotencyConflict
    return json.loads(row.response_json), row.status_code


def _lock_writes():
    db.session.rollback()
    db.session.execute(db.text("BEGIN IMMEDIATE"))


def _booked_players(tee_time_id, excluding_id=None):
    query = db.session.query(func.coalesce(func.sum(Reservation.players), 0)).filter(
        Reservation.tee_time_id == tee_time_id, Reservation.status == "confirmed"
    )
    if excluding_id is not None:
        query = query.filter(Reservation.id != excluding_id)
    return query.scalar()


def capacity_snapshot(tee_time_id, exclude_reservation_id=None):
    tee = db.session.get(TeeTime, tee_time_id)
    if tee is None: raise TeeTimeNotFound
    return tee, _booked_players(tee_time_id, exclude_reservation_id)

def create(user_id, key, digest, tee_time_id, players):
    _lock_writes()
    tee_time = db.session.get(TeeTime, tee_time_id)
    if tee_time is None:
        db.session.rollback()
        raise TeeTimeNotFound
    used = _booked_players(tee_time_id)
    from ..domain.reservations import ensure_capacity
    ensure_capacity(tee_time.max_players, used, players)
    reservation = Reservation(tee_time_id=tee_time_id, user_id=user_id, players=players)
    db.session.add(reservation)
    db.session.flush()
    result = serialize(reservation)
    result["spotsRemaining"] = tee_time.max_players - used - players
    db.session.add(EmailOutbox(
        reservation_id=reservation.id,
        recipient=reservation.user.email,
        subject="Tee time confirmed",
        body=f"Your reservation for {players} player(s) at {tee_time.date_time.isoformat()} is confirmed.",
    ))
    db.session.add(IdempotencyRecord(
        user_id=user_id, key=key, request_hash=digest,
        response_json=json.dumps(result), status_code=201,
    ))
    db.session.commit()
    return result


def get(reservation_id):
    return db.session.get(Reservation, reservation_id)

def get_for_actor(reservation_id, actor_id, role):
    reservation = db.session.get(Reservation, reservation_id)
    if reservation is None or (role != "admin" and reservation.user_id != actor_id):
        raise ReservationNotFound
    return reservation


def update(reservation, tee_time_id, players):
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
    db.session.delete(reservation)
    db.session.commit()


def list_for_actor(user_id, role):
    query = Reservation.query
    if role != "admin":
        query = query.filter_by(user_id=user_id)
    return [serialize(row) for row in query.order_by(Reservation.created_at.desc()).all()]


def serialize(reservation):
    return {
        "reservationId": reservation.id,
        "teeTimeId": reservation.tee_time_id,
        "userId": reservation.user_id,
        "players": reservation.players,
        "status": reservation.status,
        "dateTime": reservation.tee_time.date_time.isoformat(),
        "createdAt": reservation.created_at.isoformat(),
    }
