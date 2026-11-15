"""Tee-time availability use case and response-independent projection."""
from ..domain.reservations import remaining_capacity
from ..data_sources import tee_times as store

def availability(day):
    """Return available tee-time data for the requested calendar day."""
    return [
        {"id": tee.id, "dateTime": tee.date_time.isoformat(),
         "maxPlayers": tee.max_players,
         "spotsRemaining": remaining_capacity(tee.max_players, booked)}
        for tee, booked in store.for_day(day)
    ]
