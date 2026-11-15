"""Database models for users, tee times, reservations, and email delivery."""

from datetime import datetime, timezone

from .extensions import db


def now_utc():
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(db.Model):
    """A golfer or administrator who can access the service."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="golfer")
    created_at = db.Column(db.DateTime(timezone=True), default=now_utc, nullable=False)


class TeeTime(db.Model):
    """A bookable start time and its player capacity."""

    __tablename__ = "tee_times"

    id = db.Column(db.Integer, primary_key=True)
    date_time = db.Column(db.DateTime, unique=True, nullable=False, index=True)
    max_players = db.Column(db.Integer, nullable=False, default=4)
    reservations = db.relationship("Reservation", back_populates="tee_time")


class Reservation(db.Model):
    """A golfer's confirmed allocation of players at a tee time."""

    __tablename__ = "reservations"

    id = db.Column(db.Integer, primary_key=True)
    tee_time_id = db.Column(db.Integer, db.ForeignKey("tee_times.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    players = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="confirmed")
    created_at = db.Column(db.DateTime(timezone=True), default=now_utc, nullable=False)
    tee_time = db.relationship("TeeTime", back_populates="reservations")
    user = db.relationship("User")


class IdempotencyRecord(db.Model):
    """Stored response used to make repeated booking requests safe."""

    __tablename__ = "idempotency_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    key = db.Column(db.String(100), nullable=False)
    request_hash = db.Column(db.String(64), nullable=False)
    response_json = db.Column(db.Text, nullable=False)
    status_code = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "key"),)


class EmailOutbox(db.Model):
    """An email queued transactionally for asynchronous delivery."""

    __tablename__ = "email_outbox"

    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey("reservations.id"), nullable=False)
    recipient = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.Text)
    sent_at = db.Column(db.DateTime(timezone=True))
