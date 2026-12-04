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

        # Replenish the next seven days every time the container starts.
        # Compare against existing dates so repeated starts do not create duplicates.
        tomorrow = (datetime.now() + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        horizon_end = tomorrow + timedelta(days=7)
        existing_dates = seed_store.existing_tee_time_dates(tomorrow, horizon_end)
        tee_times = []
        for day in range(7):
            day_start = tomorrow + timedelta(days=day, hours=7)
            for slot in range(12):
                slot_time = day_start + timedelta(minutes=30 * slot)
                if slot_time not in existing_dates:
                    tee_times.append(TeeTime(date_time=slot_time))

        seed_store.save_seed(admin_values, tee_times)
        click.echo("Seed data ready.")
