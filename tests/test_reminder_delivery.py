from datetime import timedelta

from app import reminders
from app.models import Notification, Reminder, ReminderPush, utcnow
from conftest import sign_in


def test_background_reminders_enqueue_once_and_push_keeps_booking_details_private(client, db, monkeypatch):
    maya = sign_in(client)
    monkeypatch.setenv("EXPO_PUSH_ENABLED", "true")
    token = "ExpoPushToken[test-device-123]"
    device = client.put("/api/v1/notifications/push/device", headers=maya, json={"token": token})
    assert device.status_code == 200, device.text
    created = client.post("/api/v1/trips/1/itinerary/1/reminders", headers=maya, json={
        "remind_at": (utcnow() + timedelta(minutes=5)).isoformat(),
    })
    assert created.status_code == 201
    db.query(Reminder).update({"remind_at": utcnow() - timedelta(minutes=1)})
    db.commit()
    assert reminders.deliver_due(db) == 3
    assert reminders.deliver_due(db) == 0
    assert db.query(Notification).filter_by(kind="trip_reminder").count() == 3
    assert db.query(ReminderPush).count() == 1
    accepted = []
    monkeypatch.setattr(reminders, "send_expo_push", lambda device_token: accepted.append(device_token) or "accepted")
    reminders.dispatch_push(db)
    reminders.dispatch_push(db)
    assert accepted == [token]
    db.expire_all()
    assert db.query(ReminderPush).one().status == "accepted"
    assert client.post("/api/v1/auth/logout", headers=maya).status_code == 200
    assert db.query(ReminderPush).count() == 0
