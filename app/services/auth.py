"""Authentication use cases and account policies."""
from ..data_sources import users
from ..extensions import bcrypt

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
    password_hash = bcrypt.generate_password_hash(password).decode()
    users.add_golfer(name, email, password_hash)

def authenticate(data):
    """Verify credentials and return the account for the interface to tokenise."""
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    user = users.find_by_email(email)
    if not user or not bcrypt.check_password_hash(user.password_hash, password):
        raise InvalidCredentials
    return user
