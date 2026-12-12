import atexit
import os
import sys
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

startup_data = tempfile.TemporaryDirectory(prefix="tripsync-tests-")
data_dir = Path(startup_data.name)
os.environ.update({
    "PYTHON_DOTENV_DISABLED": "1",
    "APP_ENV": "development",
    "APP_SECRET": "isolated-tests-only",
    "DATABASE_URL": f"sqlite:///{(data_dir / 'profiles.db').as_posix()}",
    "AUTH_DATABASE_URL": f"sqlite:///{(data_dir / 'auth.db').as_posix()}",
    "NOSQL_FILE": str(data_dir / "nosql.json"),
    "TRUSTED_HOSTS": "",
    "METRICS_TOKEN": "",
    "REDIS_URL": "",
    "MONGODB_URL": "",
    "KAFKA_BOOTSTRAP_SERVERS": "",
    "KAFKA_SECURITY_PROTOCOL": "PLAINTEXT",
    "TRIPSYNC_INIT_SCHEMA": "true",
    "CLAMD_HOST": "",
    "DOCUMENT_ENCRYPTION_KEY": "",
    "DOCUMENT_ENCRYPTION_KEYS": "",
    "UPLOAD_STORAGE_BACKEND": "database",
    "OPENTRIPMAP_API_KEY": "",
    "LLM_API_KEY": "",
    "LLM_BASE_URL": "",
    "PLACE_MODEL_ENABLED": "false",
    "OPENAI_API_KEY": "",
    "GEMINI_API_KEY": "",
    "EXPO_PUSH_ENABLED": "false",
})

from app.db import Base, engine, get_db
from app.auth_db import AuthBase, auth_engine, get_auth_db
from app import main as main_module
from app.main import app
from app.seed import DEMO_ACCOUNTS, seed


@atexit.register
def cleanup_startup_data():
    engine.dispose()
    auth_engine.dispose()
    startup_data.cleanup()


@pytest.fixture
def auth_db():
    auth_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    AuthBase.metadata.create_all(auth_engine)
    factory = sessionmaker(bind=auth_engine, autoflush=False, expire_on_commit=False)
    session = factory()
    yield session
    session.close()
    AuthBase.metadata.drop_all(auth_engine)
    auth_engine.dispose()


@pytest.fixture
def db(auth_db):
    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    @event.listens_for(test_engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(test_engine)
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    session = factory()
    seed(session, auth_db)
    yield session
    session.close()
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def client(db, auth_db):
    from app.cache import cache
    # Each TestClient starts a fresh simulated user/IP space; do not leak the
    # in-memory auth throttle or cache entries between independent integration tests.
    main_module.auth_attempts.clear()
    cache.reset()
    def override_db():
        yield db
    def override_auth_db():
        yield auth_db
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_auth_db] = override_auth_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    main_module.auth_attempts.clear()
    cache.reset()


def sign_in(client, role="traveller"):
    account = next((item for item in DEMO_ACCOUNTS if item["role"] == role), None) if role in ("traveller", "partner", "admin") else next((item for item in DEMO_ACCOUNTS if item["name"].split()[0].lower() == role.lower()), None)
    assert account, f"Unknown demo account: {role}"
    response = client.post("/api/v1/auth/login", json={"email":account["email"],"password":account["password"]})
    assert response.status_code == 200, response.text
    return {"Authorization":f"Bearer {response.json()['access_token']}"}
