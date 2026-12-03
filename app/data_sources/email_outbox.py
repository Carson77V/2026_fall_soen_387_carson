"""Database operations for queued email delivery."""
from datetime import datetime, timezone
from ..extensions import db
from ..models import EmailOutbox

def pending_batch(limit=10, max_attempts=10):
    return EmailOutbox.query.filter(
        EmailOutbox.status.in_(["pending", "failed"]),
        EmailOutbox.attempts < max_attempts,
    ).order_by(EmailOutbox.id).limit(limit).all()

def mark_sent(item):
    item.status = "sent"
    item.sent_at = datetime.now(timezone.utc)
    item.last_error = None
    db.session.commit()

def mark_failed(item, error):
    item.status = "failed"
    item.last_error = str(error)[:500]
    db.session.commit()
