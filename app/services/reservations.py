"""Reservation use cases and business policy."""
import hashlib, json
from ..domain.reservations import ensure_capacity, can_manage_reservation, CapacityExceeded
from ..data_sources import reservations as store

class InvalidReservation(ValueError): pass
class ReservationNotFound(Exception): pass
class TeeTimeNotFound(Exception): pass
class IdempotencyConflict(Exception): pass

def _id(value):
    try: number=int(value)
    except (TypeError, ValueError) as exc: raise InvalidReservation from exc
    if number < 1: raise InvalidReservation
    return number

def create(user_id,key,data):
    if not key or len(key)>100: raise InvalidReservation
    digest=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    try: replay=store.replay(user_id,key,digest)
    except store.IdempotencyConflict as exc: raise IdempotencyConflict from exc
    if replay is not None: return replay
    tee_id=_id(data.get('teeTimeId'))
    players=ensure_capacity(4,0,data.get('players'))
    try: return store.create(user_id,key,digest,tee_id,players),201
    except store.TeeTimeNotFound as exc: raise TeeTimeNotFound from exc
    except CapacityExceeded: raise

def list_for_actor(user_id,role): return store.list_for_actor(user_id,role)

def update(reservation_id,user_id,role,data):
    row=store.get(reservation_id)
    if row is None or not can_manage_reservation(row.user_id,user_id,role): raise ReservationNotFound
    tee_id=_id(data.get('teeTimeId',row.tee_time_id))
    players=ensure_capacity(4,0,data.get('players',row.players))
    try: return store.update(row,tee_id,players)
    except store.TeeTimeNotFound as exc: raise TeeTimeNotFound from exc
    except CapacityExceeded: raise

def delete(reservation_id,user_id,role):
    row=store.get(reservation_id)
    if row is None or not can_manage_reservation(row.user_id,user_id,role): raise ReservationNotFound
    store.delete(row)
