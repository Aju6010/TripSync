"""Dedicated local SQLite store for account credentials."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DateTime, String, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
AUTH_DATABASE_URL = os.getenv("AUTH_DATABASE_URL", f"sqlite:///{(DATA_DIR / 'auth.sqlite3').as_posix()}")
connect_args = {"check_same_thread": False} if AUTH_DATABASE_URL.startswith("sqlite") else {}
auth_engine = create_engine(AUTH_DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
if AUTH_DATABASE_URL.startswith("sqlite"):
    @event.listens_for(auth_engine, "connect")
    def set_sqlite_pragmas(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


class AuthBase(DeclarativeBase):
    pass


class AuthUser(AuthBase):
    """Login identity and password hash; profile and trip data live in TripSync's database."""
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


AuthSessionLocal = sessionmaker(bind=auth_engine, autoflush=False, expire_on_commit=False)


def get_auth_db():
    db = AuthSessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_legacy_password_hashes(profile_engine, auth_db) -> int:
    """Move legacy hashes out of the profile DB, then erase the old column values."""
    inspector = inspect(profile_engine)
    if "users" not in inspector.get_table_names():
        return 0
    columns = {column["name"] for column in inspector.get_columns("users")}
    if "password_hash" not in columns:
        return 0
    with profile_engine.connect() as connection:
        rows = connection.execute(text("SELECT email, password_hash FROM users WHERE password_hash IS NOT NULL AND password_hash != ''")).all()
    migrated = 0
    known_emails = {email for (email,) in auth_db.query(AuthUser.email).all()}
    for email, password_hash in rows:
        normalized = str(email).strip().lower()
        if not normalized or not password_hash:
            continue
        if normalized not in known_emails:
            auth_db.add(AuthUser(email=normalized, password_hash=password_hash))
            known_emails.add(normalized)
            migrated += 1
    if migrated:
        auth_db.commit()
    if rows:
        # Keep compatibility with an old SQLite table without leaving credential
        # material behind; new profile schemas do not have this column.
        with profile_engine.begin() as connection:
            connection.execute(text("UPDATE users SET password_hash = '' WHERE password_hash IS NOT NULL AND password_hash != ''"))
    return migrated
