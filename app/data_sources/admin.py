"""SQLAlchemy persistence operations for administrator tools."""

from ..extensions import db
from ..models import EmailOutbox, TeeTime


def tee_time_exists(date_time):
    """Return whether a tee time exists at the specified date and time."""
    return TeeTime.query.filter_by(date_time=date_time).first() is not None


def add_tee_time(date_time):
    """Create a tee time and return its details."""
    tee_time = TeeTime(date_time=date_time, max_players=4)

    db.session.add(tee_time)
    db.session.commit()

    return {
        "id": tee_time.id,
        "dateTime": tee_time.date_time.isoformat(),
        "maxPlayers": 4,
        "spotsRemaining": 4,
    }


def list_outbox():
    """Return outbox entries, ordered from newest to oldest."""
    return [
        {
            "id": row.id,
            "reservationId": row.reservation_id,
            "recipient": row.recipient,
            "status": row.status,
            "attempts": row.attempts,
            "lastError": row.last_error,
        }
        for row in EmailOutbox.query.order_by(EmailOutbox.id.desc()).all()
    ]
