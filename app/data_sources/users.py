"""SQLAlchemy persistence operations for user accounts."""
from ..extensions import db
from ..models import User

def find_by_email(email):
    """Return the account with this normalized email, if present."""
    return User.query.filter_by(email=email).first()

def add_golfer(name, email, password_hash):
    """Persist a new golfer account and return it."""
    user = User(name=name, email=email, password_hash=password_hash, role="golfer")
    db.session.add(user)
    db.session.commit()
    return user
