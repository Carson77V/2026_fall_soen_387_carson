"""Public read endpoint for tee-time availability by calendar date."""

from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from ..domain.reservations import remaining_capacity
from ..extensions import db
from ..models import Reservation, TeeTime

tee_times_bp = Blueprint("tee_times", __name__)


@tee_times_bp.get("/tee-times")
def list_tee_times():
    """Return tee times for a date with remaining player capacity."""
    try:
        day = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d")
    except ValueError:
        return jsonify(error="validation_error", message="Use date=YYYY-MM-DD."), 400

    # Aggregate confirmed player counts once, then join them to the day's slots.
    used_capacity = (
        db.session.query(
            Reservation.tee_time_id,
            func.coalesce(func.sum(Reservation.players), 0).label("used"),
        )
        .filter(Reservation.status == "confirmed")
        .group_by(Reservation.tee_time_id)
        .subquery()
    )
    rows = (
        db.session.query(TeeTime, func.coalesce(used_capacity.c.used, 0))
        .outerjoin(used_capacity, TeeTime.id == used_capacity.c.tee_time_id)
        .filter(TeeTime.date_time >= day, TeeTime.date_time < day + timedelta(days=1))
        .order_by(TeeTime.date_time)
        .all()
    )

    return jsonify(
        [
            {
                "id": tee_time.id,
                "dateTime": tee_time.date_time.isoformat(),
                "maxPlayers": tee_time.max_players,
                "spotsRemaining": remaining_capacity(tee_time.max_players, used),
            }
            for tee_time, used in rows
        ]
    )
