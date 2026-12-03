"""HTTP adapters for registration and login."""

from flask import Blueprint, jsonify, request

from ..extensions import limiter
from ..services import auth as service


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def register():
    """Register a golfer and translate service outcomes to HTTP."""
    try:
        service.register(request.get_json(silent=True) or {})
    except service.InvalidRegistration:
        return (
            jsonify(
                error="validation_error",
                message=(
                    "Name, valid email, and password of at least 8 characters "
                    "are required."
                ),
            ),
            400,
        )
    except service.EmailAlreadyRegistered:
        return (
            jsonify(
                error="email_exists",
                message="An account already uses this email.",
            ),
            409,
        )

    return jsonify(message="Account created."), 201


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    """Authenticate credentials and issue a JWT."""
    try:
        user = service.authenticate(request.get_json(silent=True) or {})
    except service.InvalidCredentials:
        return (
            jsonify(
                error="invalid_credentials",
                message="Email or password is incorrect.",
            ),
            401,
        )

    token = service.issue_token(user)
    return jsonify(token=token, role=user.role), 200
