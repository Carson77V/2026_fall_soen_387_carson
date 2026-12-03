"""Authentication use cases and account policies."""
from ..data_sources import users
from . import security

class InvalidRegistration(ValueError): pass
class EmailAlreadyRegistered(Exception): pass
class InvalidCredentials(Exception): pass

def register(data):
    """Validate input, hash the password, and create a golfer account."""
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    if not name or "@" not in email or len(password) < 8:
        raise InvalidRegistration
    if users.find_by_email(email):
        raise EmailAlreadyRegistered
    password_hash = security.hash_password(password)
    users.add_golfer(name, email, password_hash)

def authenticate(data):
    """Verify credentials and return the account for the interface to tokenise."""
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    user = users.find_by_email(email)
    if not user or not security.verify_password(user.password_hash, password):
        raise InvalidCredentials
    return user

def issue_token(user):
    """Create a role-bearing access token through the security adapter."""
    return security.access_token(user.id, user.role)
