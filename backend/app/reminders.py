"""Durable in-app reminders and optional Expo push dispatch."""
from __future__ import annotations

import json
import logging
import os
from datetime import UTC, timedelta
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from .models import ItineraryItem, Notification, PushDevice, Reminder, ReminderPush, Trip, TripMember, User, UserSession, participating, utcnow

logger = logging.getLogger("tripsync.reminders")


def push_enabled() -> bool:
    return os.getenv("EXPO_PUSH_ENABLED", "").lower() == "true"


def can_receive(db: Session, trip: Trip | None, user_id: int) -> bool:
    user = db.get(User, user_id)
    if not trip or trip.status in ("dropped", "completed") or not user or user.role == "suspended":
        return False
    if trip.owner_id == user_id:
        return True
    member = db.query(TripMember).filter_by(trip_id=trip.id, user_id=user_id).first()
    return participating(trip, member)


def deliver_due(db: Session, user_id: int | None = None) -> int:
    now = utcnow()
    query = db.query(Reminder).filter_by(status="scheduled").filter(Reminder.remind_at <= now)
    if user_id is not None:
        query = query.filter_by(user_id=user_id)
    rows = query.order_by(Reminder.remind_at, Reminder.id).limit(100).all()
    delivered = 0
    for row in rows:
        if not db.query(Reminder).filter_by(id=row.id, status="scheduled").update(
            {"status": "delivered"}, synchronize_session=False
        ):
            continue
        item = db.get(ItineraryItem, row.itinerary_item_id)
        trip = db.get(Trip, row.trip_id)
        if not item or not can_receive(db, trip, row.user_id):
            db.query(Reminder).filter_by(id=row.id).update({"status": "cancelled"}, synchronize_session=False)
            continue
        db.add(Notification(
            user_id=row.user_id, kind="trip_reminder", title=f"Trip reminder: {item.title}"[:180],
            body=f"Your group reminder for {trip.name} is due. Check the shared plan and confirm booking details with the provider.",
            link="/trips",
        ))
        if push_enabled():
            devices = db.query(PushDevice).filter_by(user_id=row.user_id).all()
            db.add_all(ReminderPush(reminder_id=row.id, device_id=device.id) for device in devices)
        delivered += 1
    if rows:
        db.commit()
    return delivered


def send_expo_push(token: str) -> str:
    headers = {"Content-Type": "application/json"}
    access_token = os.getenv("EXPO_PUSH_ACCESS_TOKEN", "").strip()
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    # Keep booking names and group details off the lock screen and the provider.
    body = {"to": token, "title": "TripSync reminder", "body": "Open TripSync to view your trip reminder.", "ttl": 3600}
    request = Request("https://exp.host/--/api/v2/push/send", json.dumps(body).encode(), headers)
    with urlopen(request, timeout=6) as response:
        ticket = json.load(response)["data"]
    if ticket.get("status") == "ok":
        return "accepted"
    if (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
        return "invalid"
    return "retry"


def dispatch_push(db: Session) -> None:
    if not push_enabled():
        return
    for _ in range(10):
        now = utcnow()
        eligible = db.query(ReminderPush).filter(
            ReminderPush.status.in_(("pending", "sending")), ReminderPush.retry_at <= now
        )
        row = eligible.order_by(ReminderPush.retry_at, ReminderPush.id).first()
        if not row:
            return
        claimed = eligible.filter(ReminderPush.id == row.id).update(
            {"status": "sending", "retry_at": now + timedelta(minutes=2)}, synchronize_session=False
        )
        db.commit()
        if not claimed:
            continue
        device = db.get(PushDevice, row.device_id)
        reminder = db.get(Reminder, row.reminder_id)
        session = db.query(UserSession).filter_by(token_hash=device.session_hash, revoked=False).first() if device else None
        if not (device and reminder and session and session.user_id == reminder.user_id == device.user_id
                and session.expires_at.replace(tzinfo=session.expires_at.tzinfo or UTC) > now
                and can_receive(db, db.get(Trip, reminder.trip_id), device.user_id)):
            row.status = "cancelled"
        else:
            try:
                result = send_expo_push(device.token)
            except (OSError, ValueError, KeyError, TypeError):
                result = "retry"
            row.attempts += 1
            if result == "invalid":
                db.delete(device)
            elif result == "accepted":
                row.status = "accepted"
            elif row.attempts >= 5:
                row.status = "failed"
                logger.warning("Expo push dispatch exhausted retries; in-app reminder is available")
            else:
                row.status = "pending"
                row.retry_at = now + timedelta(seconds=30 * 2 ** (row.attempts - 1))
        db.commit()
