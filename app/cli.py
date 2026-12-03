"""Flask command-line utilities for initializing demo data."""

import os
from datetime import datetime, timedelta

import click

from .data_sources import seed as seed_store
from .services.security import hash_password
from .models import TeeTime


def register_commands(app):
    """Attach application-specific commands to the Flask CLI."""

    @app.cli.command("seed")
    def seed():
        """Create a default administrator and a week of sample tee times."""
        email = os.getenv("ADMIN_EMAIL", "admin@example.com").lower()
        admin_values = None
        if not seed_store.has_user(email):
            password = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
            admin_values = {
                "name": "Administrator",
                "email": email,
                "password_hash": hash_password(password),
                "role": "admin",
            }

        tee_times = []
        if not seed_store.has_tee_times():
            first_slot = (datetime.now() + timedelta(days=1)).replace(
                hour=7, minute=0, second=0, microsecond=0
            )
            for day in range(7):
                for slot in range(12):
                    tee_times.append(
                        TeeTime(date_time=first_slot + timedelta(days=day, minutes=30 * slot))
                    )

        seed_store.save_seed(admin_values, tee_times)
        click.echo("Seed data ready.")
