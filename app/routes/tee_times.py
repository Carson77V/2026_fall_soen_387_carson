"""HTTP interface for public tee-time availability."""

from datetime import datetime

from flask import Blueprint, jsonify, request

from ..services.tee_times import availability


tee_times_bp = Blueprint("tee_times", __name__)


@tee_times_bp.get("/tee-times")
def list_tee_times():
    """Validate the date query parameter and return matching tee times."""
    try:
        day = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d")
    except ValueError:
        return (
            jsonify(
                error="validation_error",
                message="Use date=YYYY-MM-DD.",
            ),
            400,
        )

    return jsonify(availability(day))
