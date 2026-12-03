"""Adapters for password hashing and access-token creation."""

from datetime import timedelta

from flask_jwt_extended import create_access_token

from ..extensions import bcrypt


def hash_password(password):
    """Hash a password and return the encoded hash as a string."""
    return bcrypt.generate_password_hash(password).decode()


def verify_password(password_hash, password):
    """Check whether a password matches its stored hash."""
    return bcrypt.check_password_hash(password_hash, password)


def access_token(user_id, role):
    """Create an access token with an expiration based on the user's role."""
    hours = 16 if role == "admin" else 1

    return create_access_token(
        identity=str(user_id),
        additional_claims={"role": role},
        expires_delta=timedelta(hours=hours),
    )

