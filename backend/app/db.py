"""Database setup. SQLite is the zero-configuration development adapter."""
import os
from pathlib import Path
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'tripsync.db').as_posix()}")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragmas(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_additive_migrations():
    """Small additive SQLite/Postgres migration used by the local starter deployment."""
    inspector = inspect(engine)
    if "outbox_events" in inspector.get_table_names():
        with engine.begin() as connection:
            connection.execute(text("CREATE INDEX IF NOT EXISTS ix_outbox_events_status_id ON outbox_events (status, id)"))
    if "expenses" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("expenses")}
        with engine.begin() as connection:
            if "exchange_rate_to_inr" not in columns:
                connection.execute(text("ALTER TABLE expenses ADD COLUMN exchange_rate_to_inr NUMERIC(12, 6)"))
            if "exchange_rate_source" not in columns:
                connection.execute(text("ALTER TABLE expenses ADD COLUMN exchange_rate_source VARCHAR(100) NOT NULL DEFAULT 'manual receipt'"))
            if "exchange_rate_date" not in columns:
                connection.execute(text("ALTER TABLE expenses ADD COLUMN exchange_rate_date VARCHAR(10) NOT NULL DEFAULT ''"))
    if "documents" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("documents")}
        if "storage_key" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE documents ADD COLUMN storage_key VARCHAR(512)"))
        indexes = {index["name"] for index in inspect(engine).get_indexes("documents")}
        if "ix_documents_storage_key" not in indexes:
            with engine.begin() as connection:
                connection.execute(text("CREATE INDEX ix_documents_storage_key ON documents (storage_key)"))
    if "trip_members" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("trip_members")}
        with engine.begin() as connection:
            if "invite_token" not in columns:
                connection.execute(text("ALTER TABLE trip_members ADD COLUMN invite_token VARCHAR(64)"))
            if "invite_expires_at" not in columns:
                connection.execute(text("ALTER TABLE trip_members ADD COLUMN invite_expires_at TIMESTAMP"))
        indexes = {index["name"] for index in inspect(engine).get_indexes("trip_members")}
        if "uq_trip_members_invite_token" not in indexes:
            with engine.begin() as connection:
                connection.execute(text("CREATE UNIQUE INDEX uq_trip_members_invite_token ON trip_members (invite_token)"))
