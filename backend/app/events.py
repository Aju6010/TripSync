"""Transactional Outbox, CDC relay, Kafka producer adapter, and live SSE/async event bus."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import uuid
from collections import Counter, deque
from datetime import datetime, timezone
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from .models import OutboxEvent, utcnow
from .nosql import NoSQLStore, nosql_store

LOG = logging.getLogger("tripsync.events")
EVENT_TOPICS = ("trip-events", "review-events", "property-events", "ai-agent-events")
TRIP_CHANGES = frozenset({"itinerary.item_added", "itinerary.item_voted", "itinerary.item_removed",
                         "expense.created", "expense.settled", "settlement.created", "settlement.updated"})


class Subscription(NamedTuple):
    loop: asyncio.AbstractEventLoop
    queue: asyncio.Queue
    trip_id: str | None


def kafka_transport_settings(servers: str) -> dict[str, Any]:
    protocol = os.getenv("KAFKA_SECURITY_PROTOCOL", "PLAINTEXT").strip().upper()
    if protocol not in {"PLAINTEXT", "SSL", "SASL_SSL"}:
        raise ValueError("KAFKA_SECURITY_PROTOCOL must be PLAINTEXT, SSL, or SASL_SSL.")
    if os.getenv("APP_ENV") == "production" and protocol == "PLAINTEXT":
        raise ValueError("Production Kafka requires SSL or SASL_SSL.")
    settings = {"bootstrap.servers": servers, "security.protocol": protocol}
    for env, option in {
        "KAFKA_CA_FILE": "ssl.ca.location",
        "KAFKA_CLIENT_CERT": "ssl.certificate.location",
        "KAFKA_CLIENT_KEY": "ssl.key.location",
        "KAFKA_SASL_MECHANISM": "sasl.mechanisms",
        "KAFKA_SASL_USERNAME": "sasl.username",
        "KAFKA_SASL_PASSWORD": "sasl.password",
    }.items():
        if value := os.getenv(env):
            settings[option] = value
    return settings


class EventStreamer:
    """Relay committed events and deliver best-effort refresh hints to connected clients."""

    def __init__(self, kafka_servers: str | None = None, store: NoSQLStore | None = None) -> None:
        self._kafka_servers = (kafka_servers if kafka_servers is not None else os.getenv("KAFKA_BOOTSTRAP_SERVERS", "")).strip()
        self._kafka_config = kafka_transport_settings(self._kafka_servers) if self._kafka_servers else {}
        self._producer = None
        self._store = store or nosql_store
        self._lock = threading.RLock()
        self._relay_lock = threading.Lock()
        self._subscribers: dict[str | None, set[Subscription]] = {}
        self._subscriber_count = 0
        self._recent_memory: deque[dict[str, Any]] = deque(maxlen=100)
        self._topic_counts: Counter[str] = Counter()
        self.published_count = 0
        self.live_consumer_ready = False

    @property
    def distributed(self) -> bool:
        return bool(self._kafka_servers)

    def _get_kafka_producer(self):
        if self.distributed and self._producer is None:
            from confluent_kafka import Producer

            self._producer = Producer({**self._kafka_config, "enable.idempotence": True,
                                       "acks": "all", "message.timeout.ms": 4000})
        return self._producer

    @property
    def backend_name(self) -> str:
        return "kafka+outbox-cdc" if self.distributed else "in-process-outbox-cdc"

    def consume_live(self, stop: threading.Event) -> None:
        """One ephemeral Kafka consumer per API process, not per SSE client."""
        from confluent_kafka import Consumer

        consumer = Consumer({
            **self._kafka_config, "group.id": f"tripsync-live-{uuid.uuid4().hex}",
            "auto.offset.reset": "latest", "enable.auto.commit": False,
            "allow.auto.create.topics": False, "session.timeout.ms": 6000,
        })

        def assigned(_consumer, partitions):
            self.live_consumer_ready = bool(partitions)

        def revoked(_consumer, _partitions):
            self.live_consumer_ready = False

        try:
            consumer.subscribe(list(EVENT_TOPICS), on_assign=assigned, on_revoke=revoked, on_lost=revoked)
            while not stop.is_set():
                message = consumer.poll(0.5)
                if message is None or message.error() is not None:
                    continue
                try:
                    event = json.loads(message.value())
                except (TypeError, ValueError):
                    continue
                if (isinstance(event, dict) and isinstance(event.get("event_id"), str)
                        and isinstance(event.get("event_type"), str)
                        and event.get("topic") == message.topic()):
                    self._fanout(event)
        finally:
            self.live_consumer_ready = False
            consumer.close()

    def emit_in_tx(
        self,
        db: Session,
        *,
        topic: str,
        event_type: str,
        aggregate_type: str,
        aggregate_id: str | int,
        actor_id: int | None = None,
        payload: dict[str, Any] | None = None,
    ) -> OutboxEvent:
        """Record an outbox event inside the active SQL transaction."""
        row = OutboxEvent(
            event_id=f"evt_{uuid.uuid4().hex}",
            topic=topic,
            event_type=event_type,
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate_id),
            actor_id=actor_id,
            schema_version="1.0",
            payload=payload or {},
            status="pending",
        )
        db.add(row)
        return row

    def publish_local(self, db: Session) -> None:
        """Preserve the zero-service demo; configured deployments drain in a separate worker."""
        if not self.distributed:
            self.flush_outbox(db)

    @staticmethod
    def _envelope(row: OutboxEvent, transport: str, now: datetime) -> dict[str, Any]:
        return {
            "event_id": row.event_id,
            "topic": row.topic,
            "event_type": row.event_type,
            "aggregate_type": row.aggregate_type,
            "aggregate_id": row.aggregate_id,
            "actor_id": row.actor_id,
            "schema_version": row.schema_version,
            "occurred_at": (row.created_at or now).isoformat(),
            "published_at": now.isoformat(),
            "payload": row.payload or {},
            "transport": transport,
        }

    def _send_batch(self, envelopes: list[dict[str, Any]]) -> set[str]:
        from confluent_kafka import KafkaException

        producer = self._get_kafka_producer()
        acknowledged: set[str] = set()

        def delivery(error, _message, event_id):
            if error is None:
                acknowledged.add(event_id)

        for envelope in envelopes:
            try:
                producer.produce(
                    envelope["topic"], key=envelope["aggregate_id"],
                    value=json.dumps(envelope, default=str).encode(),
                    on_delivery=lambda error, message, event_id=envelope["event_id"]: delivery(error, message, event_id),
                )
            except (KafkaException, BufferError):
                LOG.warning("Kafka enqueue failed; the outbox event remains pending.")
        producer.flush(5)
        return acknowledged

    def flush_outbox(self, db: Session, limit: int = 50) -> list[dict[str, Any]]:
        """Mark only acknowledged rows; a crash after acknowledgement can cause a redelivery."""
        with self._relay_lock:
            query = db.query(OutboxEvent).filter_by(status="pending").order_by(OutboxEvent.id).limit(limit)
            if db.get_bind().dialect.name == "postgresql":
                query = query.with_for_update(skip_locked=True)
            rows = query.all()
            if not rows:
                db.commit()
                return []
            now = utcnow()
            transport = "kafka" if self.distributed else "local-cdc-bus"
            envelopes = [self._envelope(row, transport, now) for row in rows]
            acknowledged = self._send_batch(envelopes) if self.distributed else {row.event_id for row in rows}
            dispatched = []
            for row, envelope in zip(rows, envelopes, strict=True):
                if row.event_id in acknowledged:
                    row.status = "published"
                    row.published_at = now
                    dispatched.append(envelope)
            db.commit()
        if self.distributed and len(dispatched) < len(rows):
            LOG.warning("Kafka acknowledged %d/%d outbox events; unacknowledged rows will retry.",
                        len(dispatched), len(rows))
        for envelope in dispatched:
            try:
                self._store.upsert_one("cdc_archive", {"event_id": envelope["event_id"]}, envelope)
            except Exception as exc:
                LOG.warning("Outbox archive unavailable error_type=%s", type(exc).__name__)
            with self._lock:
                self._recent_memory.appendleft(envelope)
                self._topic_counts[envelope["topic"]] += 1
                self.published_count += 1
            if not self.distributed:
                self._fanout(envelope)
        return dispatched

    def _fanout(self, envelope: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers.get(None, ()))
            if (envelope.get("aggregate_type") == "trip" and envelope.get("event_type") in TRIP_CHANGES
                    and isinstance(envelope.get("aggregate_id"), str)):
                subs.extend(self._subscribers.get(envelope["aggregate_id"], ()))
        for sub in subs:
            try:
                sub.loop.call_soon_threadsafe(self._safe_put, sub.queue, envelope)
            except RuntimeError:
                pass

    @staticmethod
    def _safe_put(queue: asyncio.Queue, item: dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(item)
        except asyncio.QueueFull:
            pass

    def subscribe(self, trip_id: int | None = None) -> Subscription:
        entry = Subscription(asyncio.get_running_loop(), asyncio.Queue(maxsize=100),
                             str(trip_id) if trip_id is not None else None)
        with self._lock:
            self._subscribers.setdefault(entry.trip_id, set()).add(entry)
            self._subscriber_count += 1
        return entry

    def unsubscribe(self, entry: Subscription) -> None:
        with self._lock:
            entries = self._subscribers.get(entry.trip_id)
            if entries is not None and entry in entries:
                entries.remove(entry)
                self._subscriber_count -= 1
                if not entries:
                    self._subscribers.pop(entry.trip_id)

    def recent(self, db: Session | None = None, limit: int = 30) -> list[dict[str, Any]]:
        if db is not None:
            rows = db.query(OutboxEvent).order_by(OutboxEvent.id.desc()).limit(limit).all()
            if rows:
                return [
                    {
                        "event_id": r.event_id,
                        "topic": r.topic,
                        "event_type": r.event_type,
                        "aggregate_type": r.aggregate_type,
                        "aggregate_id": r.aggregate_id,
                        "actor_id": r.actor_id,
                        "schema_version": r.schema_version,
                        "status": r.status,
                        "payload": r.payload or {},
                        "occurred_at": r.created_at.isoformat() if r.created_at else datetime.now(timezone.utc).isoformat(),
                        "published_at": r.published_at.isoformat() if r.published_at else None,
                    }
                    for r in rows
                ]
        with self._lock:
            return list(self._recent_memory)[:limit]

    def stats(self, db: Session | None = None) -> dict[str, Any]:
        pending = 0
        oldest_pending_s = 0.0
        published = self.published_count
        if db is not None:
            pending = db.query(OutboxEvent).filter(OutboxEvent.status == "pending").count()
            oldest = db.query(OutboxEvent.created_at).filter_by(status="pending").order_by(OutboxEvent.id).limit(1).scalar()
            if oldest:
                oldest_pending_s = max(0.0, (utcnow() - oldest.replace(tzinfo=oldest.tzinfo or timezone.utc)).total_seconds())
            published_db = db.query(OutboxEvent).filter(OutboxEvent.status == "published").count()
            published = max(published, published_db)
        with self._lock:
            return {
                "backend": self.backend_name,
                "kafka_configured": self.distributed,
                "live_consumer_ready": self.live_consumer_ready if self.distributed else True,
                "published_total": published,
                "pending_outbox": pending,
                "oldest_pending_seconds": round(oldest_pending_s, 2),
                "active_subscribers": self._subscriber_count,
                "topics": dict(self._topic_counts),
            }


event_streamer = EventStreamer()
