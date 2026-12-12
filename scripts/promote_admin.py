"""Operator-only bootstrap of an existing TripSync account."""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", help="Existing account whose ownership was verified outside TripSync")
    parser.add_argument("--confirm", action="store_true", help="Apply the role change to the configured database")
    args = parser.parse_args()
    email = args.email.strip().lower()
    if email.endswith("@tripsync.demo"):
        parser.error("Demo accounts cannot be promoted using this command.")
    if not args.confirm:
        parser.error("Verify the intended database and identity, then pass --confirm to apply.")

    load_dotenv(ROOT / ".env")
    sys.path.insert(0, str(ROOT / "backend"))
    from app.auth_db import AuthSessionLocal, AuthUser
    from app.db import SessionLocal
    from app.models import Activity, PushDevice, User, UserSession

    with SessionLocal.begin() as profile, AuthSessionLocal() as auth:
        user = profile.query(User).filter_by(email=email).with_for_update().one_or_none()
        if user is None or auth.get(AuthUser, email) is None:
            parser.exit(1, "The account must exist in both the profile and credential databases.\n")
        if user.role == "suspended":
            parser.exit(1, "The account is suspended; investigate before changing its role.\n")
        if user.role == "admin":
            print(f"Account #{user.id} is already an administrator.")
            return
        previous_role = user.role
        user.role = "admin"
        profile.query(UserSession).filter_by(user_id=user.id, revoked=False).update({"revoked": True})
        profile.query(PushDevice).filter_by(user_id=user.id).delete()
        profile.add(Activity(entity="user", entity_id=user.id, action="admin.bootstrap",
                             details={"previous_role": previous_role, "role": "admin", "source": "operator_cli"}))
        user_id = user.id
    print(f"Account #{user_id} is now an administrator. Sign in again to get a new session.")


if __name__ == "__main__":
    main()
