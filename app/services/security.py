"""Adapters for password hashing and access-token creation."""
from datetime import timedelta
from flask_jwt_extended import create_access_token
from ..extensions import bcrypt

def hash_password(password):
    return bcrypt.generate_password_hash(password).decode()

def verify_password(password_hash, password):
    return bcrypt.check_password_hash(password_hash, password)

def access_token(user_id, role):
    hours = 16 if role == "admin" else 1
    return create_access_token(identity=str(user_id), additional_claims={"role": role},
                               expires_delta=timedelta(hours=hours))
