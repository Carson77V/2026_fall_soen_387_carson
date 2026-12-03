"""Persistence operations used to initialize demonstration data."""
from ..extensions import db
from ..models import TeeTime, User

def has_user(email):
    return User.query.filter_by(email=email).first() is not None

def has_tee_times():
    return TeeTime.query.count() > 0

def save_seed(admin_values, tee_times):
    if admin_values:
        db.session.add(User(**admin_values))
    db.session.add_all(tee_times)
    db.session.commit()
