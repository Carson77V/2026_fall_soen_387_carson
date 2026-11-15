"""Flask command-line utilities for initializing demo data."""

import os
from datetime import datetime, timedelta

import click

from .extensions import bcrypt, db
from .models import TeeTime, User


def register_commands(app):
    """Attach application-specific commands to the Flask CLI."""

    @app.cli.command("seed")
    def seed():
        """Create a default administrator and a week of sample tee times."""
        email = os.getenv("ADMIN_EMAIL", "admin@example.com").lower()
        if not User.query.filter_by(email=email).first():
            password = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
            password_hash = bcrypt.generate_password_hash(password).decode()
            db.session.add(
                User(
                    name="Administrator",
                    email=email,
                    password_hash=password_hash,
                    role="admin",
                )
            )

        if TeeTime.query.count() == 0:
            first_slot = (datetime.now() + timedelta(days=1)).replace(
                hour=7, minute=0, second=0, microsecond=0
            )
            for day in range(7):
                for slot in range(12):
                    db.session.add(
                        TeeTime(date_time=first_slot + timedelta(days=day, minutes=30 * slot))
                    )

        db.session.commit()
        click.echo("Seed data ready.")
