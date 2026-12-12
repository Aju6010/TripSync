"""Small, auditable local auth adapter. Replace tokens/password derivation with managed providers for production."""
import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import UTC, datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, UserSession

SECRET = os.getenv("APP_SECRET", "local-development-secret-change-before-deploy")
SESSION_SECONDS = 8 * 60 * 60
DEMO_DOMAIN = "@tripsync.demo"
bearer = HTTPBearer(auto_error=False)
try:
    from argon2 import PasswordHasher
    from argon2.exceptions import InvalidHashError, VerificationError
    _argon = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)
except ImportError:
    _argon = None
    if os.getenv("APP_ENV") == "production":
        raise RuntimeError("argon2-cffi is required in production; install backend/requirements.txt")


def hash_password(password: str) -> str:
    if _argon is not None:
        return _argon.hash(password)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"


def verify_password(password: str, encoded: str) -> bool:
    if encoded.startswith("$argon2"):
        try:
            return bool(_argon and _argon.verify(encoded, password))
        except (InvalidHashError, VerificationError):
            return False
    try:
        scheme, rounds, salt64, digest64 = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256" or rounds != "310000":
            return False
        salt = base64.urlsafe_b64decode(salt64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(rounds))
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(digest64.encode()))
    except (ValueError, TypeError):
        return False


def validate_production_secret(secret: str) -> None:
    placeholders = ("local-development-", "local-compose-", "replace-with-")
    if len(secret) < 32 or secret != secret.strip() or secret.lower().startswith(placeholders):
        raise RuntimeError("APP_SECRET must be a unique, random value of at least 32 characters in production.")


if os.getenv("APP_ENV") == "production":
    validate_production_secret(SECRET)


def issue_token(db: Session, user: User) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(seconds=SESSION_SECONDS)
    payload = base64.urlsafe_b64encode(json.dumps({"sub": user.id, "exp": int(expiry.timestamp()), "jti": secrets.token_hex(12)}).encode()).decode().rstrip("=")
    signature = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    token = f"{payload}.{signature}"
    db.add(UserSession(user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=expiry.replace(tzinfo=None)))
    return token, "Bearer"


def bearer_value(authorization: str) -> str:
    scheme, _, token = authorization.partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def resolve_session(db: Session, token: str) -> tuple[User, UserSession]:
    expired = HTTPException(401, "Your session has expired. Please sign in again.", headers={"WWW-Authenticate": "Bearer"})
    try:
        if not token or len(token) > 512 or not token.isascii():
            raise ValueError("token")
        payload, signature = token.rsplit(".", 1)
        expected = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        user_id = int(data["sub"])
        now = datetime.now(UTC)
        if int(data["exp"]) <= now.timestamp():
            raise ValueError("expired")
    except (ValueError, TypeError, KeyError) as exc:
        raise expired from exc
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = db.query(UserSession).filter_by(token_hash=token_hash, user_id=user_id, revoked=False).first()
    if not session or session.expires_at.replace(tzinfo=session.expires_at.tzinfo or UTC) <= now:
        raise expired
    user = db.get(User, user_id)
    if (not user or user.role == "suspended"
            or (os.getenv("APP_ENV") == "production" and user.email.endswith(DEMO_DOMAIN))):
        raise expired
    return user, session


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Please sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
    return resolve_session(db, credentials.credentials)[0]


def require_role(*roles: str):
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "You don't have permission to do that.")
        return user
    return dependency
