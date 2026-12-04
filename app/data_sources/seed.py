"""Persistence operations used to initialize demonstration data."""

from ..extensions import db
from ..models import TeeTime, User


def has_user(email):
    """Return whether a user with the given email exists."""
    return User.query.filter_by(email=email).first() is not None


def existing_tee_time_dates(start, end):
    """Return dates already seeded in the requested half-open interval."""
    return {
        row[0]
        for row in db.session.query(TeeTime.date_time)
        .filter(TeeTime.date_time >= start, TeeTime.date_time < end)
        .all()
    }


def save_seed(admin_values, tee_times):
    """Save the optional administrator and the provided tee times."""
    if admin_values:
        db.session.add(User(**admin_values))

    db.session.add_all(tee_times)
    db.session.commit()

