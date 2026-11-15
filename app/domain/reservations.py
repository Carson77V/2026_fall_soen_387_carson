"""Pure reservation rules, independent of Flask and persistence."""

class ReservationRuleError(ValueError):
    """A requested reservation violates a domain rule."""

class InvalidPlayerCount(ReservationRuleError):
    """The reservation player count is outside the supported range."""

class CapacityExceeded(ReservationRuleError):
    """The requested players exceed the tee time's remaining capacity."""

def validate_player_count(players):
    """Return players as an integer when it is between one and four."""
    try:
        count = int(players)
    except (TypeError, ValueError) as exc:
        raise InvalidPlayerCount from exc
    if not 1 <= count <= 4:
        raise InvalidPlayerCount
    return count

def remaining_capacity(max_players, booked_players):
    """Calculate unbooked capacity, clamped at zero for display purposes."""
    return max(0, int(max_players) - int(booked_players))

def can_manage_reservation(owner_id, actor_id, actor_role):
    """Return whether the actor owns the reservation or is an administrator."""
    return actor_role == "admin" or int(owner_id) == int(actor_id)

def ensure_capacity(max_players, booked_players, requested_players):
    """Raise when a booking would exceed tee-time capacity."""
    count = validate_player_count(requested_players)
    if int(booked_players) + count > int(max_players):
        raise CapacityExceeded
    return count
