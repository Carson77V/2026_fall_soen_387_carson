"""Smoke test for the application health endpoint."""

import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app import create_app
from app.extensions import db


def test_health():
    """The health route should respond successfully without authentication."""
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.create_all()

    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "healthy"
