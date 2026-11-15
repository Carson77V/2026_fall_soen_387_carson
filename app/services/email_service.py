"""Email outbox worker operations."""

import os
from datetime import datetime, timezone

import requests

from ..extensions import db
from ..models import EmailOutbox


def process_pending_emails():
    """Send a small retryable batch of queued notifications through Mailjet."""
    messages = (
        EmailOutbox.query.filter(
            EmailOutbox.status.in_(["pending", "failed"]),
            EmailOutbox.attempts < 10,
        )
        .limit(10)
    )
    for item in messages:
        item.attempts += 1
        try:
            api_key = os.getenv("MAILJET_API_KEY")
            api_secret = os.getenv("MAILJET_SECRET_KEY")
            if not api_key or not api_secret:
                raise RuntimeError("Mailjet credentials are not configured")

            payload = {
                "Messages": [
                    {
                        "From": {
                            "Email": os.getenv("MAILJET_SENDER_EMAIL"),
                            "Name": os.getenv("MAILJET_SENDER_NAME", "G1 Golf"),
                        },
                        "To": [{"Email": item.recipient}],
                        "Subject": item.subject,
                        "TextPart": item.body,
                    }
                ]
            }
            response = requests.post(
                "https://api.mailjet.com/v3.1/send",
                auth=(api_key, api_secret),
                json=payload,
                timeout=10,
            )
            response.raise_for_status()
            item.status = "sent"
            item.sent_at = datetime.now(timezone.utc)
            item.last_error = None
        except Exception as exc:
            # Keep the error for the admin outbox view; later worker passes retry it.
            item.status = "failed"
            item.last_error = str(exc)[:500]
        db.session.commit()
