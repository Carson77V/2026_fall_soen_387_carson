"""Reservation use cases and business policy."""

import hashlib
import json

from ..domain.reservations import (
    CapacityExceeded,
    can_manage_reservation,
    ensure_capacity,
)
from ..data_sources import reservations as store


class InvalidReservation(ValueError):
    """Raised when reservation input is invalid."""


class ReservationNotFound(Exception):
    """Raised when a reservation is missing or cannot be managed by the actor."""


class TeeTimeNotFound(Exception):
    """Raised when the requested tee time does not exist."""


class IdempotencyConflict(Exception):
    """Raised when an idempotency key is reused with different request data."""


def _id(value):
    """Convert a value to a positive integer reservation-related ID."""
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise InvalidReservation from exc

    if number < 1:
        raise InvalidReservation

    return number


def create(user_id, key, data):
    """Create a reservation, returning a prior result for an idempotent replay."""
    if not key or len(key) > 100:
        raise InvalidReservation

    # Hash normalized request data so the same key cannot be reused
    # with a different request.
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True).encode()
    ).hexdigest()

    try:
        replay = store.replay(user_id, key, digest)
    except store.IdempotencyConflict as exc:
        raise IdempotencyConflict from exc

    if replay is not None:
        return replay

    tee_id = _id(data.get("teeTimeId"))
    players = ensure_capacity(4, 0, data.get("players"))

    try:
        return store.create(user_id, key, digest, tee_id, players), 201
    except store.TeeTimeNotFound as exc:
        raise TeeTimeNotFound from exc
    except CapacityExceeded:
        raise


def list_for_actor(user_id, role):
    """Return reservations visible to the specified actor."""
    return store.list_for_actor(user_id, role)


def update(reservation_id, user_id, role, data):
    """Update a reservation if the actor is permitted to manage it."""
    row = store.get(reservation_id)

    if row is None or not can_manage_reservation(row.user_id, user_id, role):
        raise ReservationNotFound

    # Use the existing values when the corresponding fields are omitted.
    tee_id = _id(data.get("teeTimeId", row.tee_time_id))
    players = ensure_capacity(4, 0, data.get("players", row.players))

    try:
        return store.update(row, tee_id, players)
    except store.TeeTimeNotFound as exc:
        raise TeeTimeNotFound from exc
    except CapacityExceeded:
        raise


def delete(reservation_id, user_id, role):
    """Delete a reservation if the actor is permitted to manage it."""
    row = store.get(reservation_id)

    if row is None or not can_manage_reservation(row.user_id, user_id, role):
        raise ReservationNotFound

    store.delete(row)
