"""SQLAlchemy queries for tee-time availability."""

from datetime import timedelta

from sqlalchemy import func

from ..extensions import db
from ..models import Reservation, TeeTime


def for_day(day):
    """Return tee-time models and confirmed player totals for one day."""
    # Aggregate confirmed players by tee-time ID.
    used = (
        db.session.query(
            Reservation.tee_time_id,
            func.coalesce(func.sum(Reservation.players), 0).label("players_booked"),
        )
        .filter(Reservation.status == "confirmed")
        .group_by(Reservation.tee_time_id)
        .subquery()
    )

    # Include tee times with no confirmed bookings in the results.
    return (
        db.session.query(TeeTime, func.coalesce(used.c.players_booked, 0))
        .outerjoin(used, TeeTime.id == used.c.tee_time_id)
        .filter(
            TeeTime.date_time >= day,
            TeeTime.date_time < day + timedelta(days=1),
        )
        .order_by(TeeTime.date_time)
        .all()
    )

