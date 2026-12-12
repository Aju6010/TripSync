import hashlib
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from app import main
from app.models import UserSession
from app.security import validate_production_secret
from conftest import sign_in


def test_public_interest_never_grants_workspace_or_vault_access(client):
    owner = sign_in(client)
    outsider = sign_in(client, "rohan")
    trip = client.post("/api/v1/trips", headers=owner, json={
        "name": "Public preview", "description": "Private details", "privacy": "public",
    }).json()
    path = f"/api/v1/trips/{trip['id']}"
    assert client.post(f"{path}/discussion", headers=owner, json={"body": "Members only"}).status_code == 201
    doc = client.post(f"/api/v1/documents?trip_id={trip['id']}", headers=owner,
                      data={"confirm_shared": "true"},
                      files={"file": ("sample.pdf", b"%PDF-1.4\nsample", "application/pdf")}).json()
    preview = client.get(path, headers=outsider).json()
    assert preview["workspace_access"] is False
    assert "description" not in preview
    assert not preview["members"] and not preview["expenses"]
    response = client.post(f"{path}/interest", headers=outsider, json={"interest": "interested"})
    assert response.json()["workspace_access"] is False
    assert client.post(f"{path}/confirm", headers=owner, json={}).status_code == 409
    assert client.get(f"{path}/discussion", headers=outsider).status_code == 403
    assert client.get(f"{path}/expenses/balances", headers=outsider).status_code == 403
    assert client.post(f"{path}/itinerary", headers=outsider, json={"title": "No access"}).status_code == 403
    download = f"/api/v1/documents/{doc['id']}/download"
    assert client.get(download, headers=outsider).status_code == 403
    assert all(row["id"] != doc["id"] for row in client.get("/api/v1/documents", headers=outsider).json())

    invitation = client.post(f"{path}/members", headers=owner, json={"email": "rohan@tripsync.demo"}).json()
    token = invitation["share_url"].split("/")[-1]
    assert client.get(f"/api/v1/trips/invitations/{token}").json().get("invitee") is None
    response = client.post(f"/api/v1/trips/invitations/{token}/respond", headers=outsider,
                           json={"interest": "interested"})
    assert response.status_code == 200
    assert client.get(f"{path}/discussion", headers=outsider).status_code == 200
    assert client.get(download, headers=outsider).status_code == 200
    assert client.post(f"{path}/interest", headers=outsider, json={"interest": "not_interested"}).status_code == 200
    assert client.get(download, headers=outsider).status_code == 403


def test_pending_and_removed_groups_are_not_listed(client):
    owner = sign_in(client)
    guest = sign_in(client, "rohan")
    group = client.post("/api/v1/groups", headers=owner, json={"name": "Private circle"}).json()
    path = f"/api/v1/groups/{group['id']}"
    invite = client.post(f"{path}/invitations", headers=owner, json={"email": "rohan@tripsync.demo"}).json()
    token = invite["share_url"].split("/")[-1]

    def visible():
        return group["id"] in {row["id"] for row in client.get("/api/v1/groups", headers=guest).json()}

    assert not visible()
    assert client.get(path, headers=guest).status_code == 403
    assert client.post(f"/api/v1/groups/invitations/{token}/respond", headers=guest, json={"action": "accept"}).status_code == 200
    assert visible()
    assert client.delete(f"{path}/members/{invite['id']}", headers=owner).status_code == 200
    assert not visible()
    dashboard = client.get("/api/v1/dashboard", headers=guest).json()
    assert group["id"] not in {row["id"] for row in dashboard["groups"]}


def test_ops_role_checks_and_redacted_telemetry(client, db, monkeypatch):
    traveller = sign_in(client)
    admin = sign_in(client, "admin")
    # Give the real-time endpoints the same isolated DB as the REST fixtures.
    monkeypatch.setattr(main, "SessionLocal", lambda: nullcontext(db))
    for path in ("/api/v1/system/observability", "/api/v1/system/events", "/api/v1/system/nosql", "/api/v1/events/stream"):
        assert client.get(path, headers=traveller).status_code == 403
    assert client.get("/api/v1/events/stream", params={"token": admin["Authorization"].split()[1]}).status_code == 401
    client.get("/api/v1/trips/invitations/private-link-value", headers={"X-Request-ID": "unsafe id"})
    ops = client.get("/api/v1/system/observability", headers=admin)
    assert "private-link-value" not in ops.text
    assert "/api/v1/trips/invitations/{token}" in ops.text
    client.post("/api/v1/trips", headers=traveller, json={"name": "Hidden event payload"})
    events = client.get("/api/v1/system/events", headers=admin).json()["events"]
    assert events and "payload" not in events[0] and "actor_id" not in events[0]


def test_session_revocation_applies_to_rest_and_notification_websocket(client, db, monkeypatch):
    monkeypatch.setattr(main, "SessionLocal", lambda: nullcontext(db))
    headers = sign_in(client)
    notices = client.get("/api/v1/notifications", headers=headers).json()
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    assert notices
    with client.websocket_connect("/api/v1/ws/notifications", headers=headers) as ws:
        for _ in notices:
            assert ws.receive_json()["user_id"] == user_id
        assert client.post("/api/v1/auth/logout", headers={**headers, "Authorization": headers["Authorization"].replace("Bearer", "bearer")}).status_code == 200
        ws.send_text("refresh")
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    cross_origin = {**sign_in(client), "Origin": "https://other.invalid"}
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/notifications", headers=cross_origin):
            pytest.fail("Cross-origin WebSocket must not connect")


def test_database_expiry_and_admin_role_changes_invalidate_sessions(client, db):
    guest = sign_in(client, "rohan")
    token_hash = hashlib.sha256(guest["Authorization"].split()[1].encode()).hexdigest()
    session = db.query(UserSession).filter_by(token_hash=token_hash).one()
    session.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert client.get("/api/v1/auth/me", headers=guest).status_code == 401
    guest = sign_in(client, "rohan")
    admin = sign_in(client, "admin")
    user_id = client.get("/api/v1/auth/me", headers=guest).json()["id"]
    assert client.patch(f"/api/v1/admin/users/{user_id}", headers=admin, json={"role": "partner"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=guest).status_code == 401


def test_http_guardrails_and_graphql_limits(client, monkeypatch):
    page = client.get("/", headers={"X-Request-ID": "spaces not allowed"})
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-request-id"] != "spaces not allowed"
    assert page.headers["referrer-policy"] == "no-referrer"
    auth = client.post("/api/v1/auth/login", json={"email": "x@example.invalid", "password": "pwQ7!"})
    assert auth.status_code == 422 and "pwQ7!" not in auth.text
    assert auth.headers["cache-control"] == "private, no-store"
    # An iterator exercises the body cap without a Content-Length header.
    big = client.post("/graphql", content=iter([b" " * 262_144, b" "]), headers={"Content-Type": "application/json"})
    assert big.status_code == 413
    deep = client.post("/graphql", json={"query": "{" + "destinations{" * 20 + "name" + "}" * 21})
    assert deep.status_code == 200 and deep.json().get("errors")
    assert client.post("/graphql", json={"query": "query { destinations } query { properties }"}).json().get("errors")
    with pytest.raises(RuntimeError):
        validate_production_secret("replace-with-a-unique-random-value-before-deploying")
    monkeypatch.setattr(main, "PRODUCTION", True)
    assert client.get("/metrics").status_code == 404
    monkeypatch.setattr(main, "METRICS_TOKEN", "metrics-secret-for-isolated-tests-only")
    assert client.get("/metrics", headers={"Authorization": "Bearer metrics-secret-for-isolated-tests-only"}).status_code == 200
    assert client.get("/health").json() == {"status": "ok"}
