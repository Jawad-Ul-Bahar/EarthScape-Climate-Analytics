import hmac
import secrets
from cryptography.fernet import Fernet
from flask import session
from werkzeug.security import check_password_hash, generate_password_hash
from config import Config


def hash_password(password):
    return generate_password_hash(password)


def verify_password(password_hash, password):
    return check_password_hash(password_hash, password)


def _get_fernet():
    key = Config.ENCRYPTION_KEY
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not configured")
    return Fernet(key.encode("utf-8"))


def encrypt_text(plain_text):
    if not plain_text:
        return ""
    return _get_fernet().encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_text(token):
    if not token:
        return ""
    return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")


def get_csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_token(submitted):
    expected = session.get("_csrf_token")
    if not expected or not submitted:
        return False
    return hmac.compare_digest(expected, submitted)
