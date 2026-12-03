"""Background delivery use case for reservation confirmation email."""
import os
import requests
from ..data_sources import email_outbox

def process_pending_emails():
    """Send a retryable batch; database state is managed by its data source."""
    for item in email_outbox.pending_batch():
        item.attempts += 1
        try:
            key = os.getenv("MAILJET_API_KEY")
            secret = os.getenv("MAILJET_SECRET_KEY")
            if not key or not secret:
                raise RuntimeError("Mailjet credentials are not configured")
            payload = {"Messages": [{
                "From": {"Email": os.getenv("MAILJET_SENDER_EMAIL"),
                         "Name": os.getenv("MAILJET_SENDER_NAME", "G1 Golf")},
                "To": [{"Email": item.recipient}], "Subject": item.subject,
                "TextPart": item.body,
            }]}
            response = requests.post("https://api.mailjet.com/v3.1/send",
                auth=(key, secret), json=payload, timeout=10)
            response.raise_for_status()
            email_outbox.mark_sent(item)
        except Exception as exc:
            email_outbox.mark_failed(item, exc)
