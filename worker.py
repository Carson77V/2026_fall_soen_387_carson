"""Poll the email outbox and send pending messages."""

import time

from app import create_app
from app.services.email_service import process_pending_emails

app = create_app()


if __name__ == "__main__":
    while True:
        with app.app_context():
            process_pending_emails()
        time.sleep(15)
