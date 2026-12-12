from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.auth_db import AuthBase, AuthUser, migrate_legacy_password_hashes
from app.security import hash_password, verify_password


def test_legacy_password_hashes_move_to_auth_db_and_are_erased_from_profile_db():
    profile_engine=create_engine("sqlite://")
    with profile_engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (email TEXT PRIMARY KEY, password_hash TEXT)"))
        connection.execute(text("INSERT INTO users (email,password_hash) VALUES (:email,:password_hash)"),{
            "email":"legacy@example.com","password_hash":hash_password("LegacyPass123!")
        })

    auth_engine=create_engine("sqlite://")
    AuthBase.metadata.create_all(auth_engine)
    auth_factory=sessionmaker(bind=auth_engine,autoflush=False,expire_on_commit=False)
    auth_db=auth_factory()
    assert migrate_legacy_password_hashes(profile_engine,auth_db)==1
    credential=auth_db.get(AuthUser,"legacy@example.com")
    assert credential and verify_password("LegacyPass123!",credential.password_hash)
    with profile_engine.connect() as connection:
        assert connection.execute(text("SELECT password_hash FROM users WHERE email='legacy@example.com'")).scalar_one()==""

    auth_db.close()
    AuthBase.metadata.drop_all(auth_engine)
    auth_engine.dispose()
    profile_engine.dispose()
