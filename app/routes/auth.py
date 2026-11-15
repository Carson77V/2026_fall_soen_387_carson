"""Account registration and password-based login endpoints."""

from datetime import timedelta

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token

from ..extensions import bcrypt, db, limiter
from ..models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def register():
    """Validate and create a golfer account."""
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or "@" not in email or len(password) < 8:
        return jsonify(
            error="validation_error",
            message="Name, valid email, and password of at least 8 characters are required.",
        ), 400

    if User.query.filter_by(email=email).first():
        return jsonify(error="email_exists", message="An account already uses this email."), 409

    password_hash = bcrypt.generate_password_hash(password).decode()
    db.session.add(User(name=name, email=email, password_hash=password_hash, role="golfer"))
    db.session.commit()
    return jsonify(message="Account created."), 201


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    """Verify credentials and issue a role-bearing access token."""
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip().lower()
    user = User.query.filter_by(email=email).first()
    password = data.get("password", "")

    if not user or not bcrypt.check_password_hash(user.password_hash, password):
        return jsonify(error="invalid_credentials", message="Email or password is incorrect."), 401

    # Administrator tokens last longer so routine admin tasks require fewer logins.
    expires = timedelta(hours=16 if user.role == "admin" else 1)
    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role},
        expires_delta=expires,
    )
    return jsonify(token=token, role=user.role), 200
