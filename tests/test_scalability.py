import asyncio
import json
from contextlib import nullcontext

from app import main
from app.cache import CacheManager
from app.events import EventStreamer
from app.models import OutboxEvent
from app.nosql import NoSQLStore
from conftest import sign_in


class FakeProducer:
    def __init__(self, results):
        self.results = iter(results)
        self.enqueued = []
        self.callbacks = []

    def produce(self, topic, *, key, value, on_delivery):
        self.enqueued.append((topic, key, json.loads(value)))
        self.callbacks.append(on_delivery)

    def flush(self, _timeout):
        callbacks, self.callbacks = self.callbacks, []
        for callback in callbacks:
            outcome = next(self.results)
            if outcome != "unacknowledged":
                callback(None if outcome == "delivered" else outcome, None)
        return int(not callbacks)


def test_configured_kafka_waits_for_acknowledgement_and_retries(db, tmp_path):
    store = NoSQLStore(mongo_url="", file_path=tmp_path / "events.json")
    streamer = EventStreamer(kafka_servers="broker.invalid:9092", store=store)
    producer = FakeProducer(("delivered", "not delivered", "unacknowledged", "delivered", "delivered"))
    streamer._producer = producer
    for event in ("itinerary.item_added", "expense.created", "expense.settled"):
        streamer.emit_in_tx(db, topic="trip-events", event_type=event, aggregate_type="trip", aggregate_id=1)
    db.commit()

    streamer.publish_local(db)
    assert producer.enqueued == []
    result = streamer.flush_outbox(db)
    assert [event["event_type"] for event in result] == ["itinerary.item_added"]
    assert db.query(OutboxEvent).filter_by(status="pending").count() == 2
    assert len(store.find("cdc_archive")) == 1

    result = streamer.flush_outbox(db)
    assert [event["event_type"] for event in result] == ["expense.created", "expense.settled"]
    assert producer.enqueued[1][2]["event_id"] == producer.enqueued[3][2]["event_id"]
    assert producer.enqueued[2][2]["event_id"] == producer.enqueued[4][2]["event_id"]
    assert db.query(OutboxEvent).filter_by(status="published").count() == 3
    assert len(store.find("cdc_archive")) == 3


def test_trip_changes_are_filtered_and_persisted(client, db, monkeypatch):
    maya = sign_in(client)
    outsider = sign_in(client, "kabir")
    monkeypatch.setattr(main, "SessionLocal", lambda: nullcontext(db))
    assert client.get("/api/v1/trips/1/events").status_code == 401
    assert client.get("/api/v1/trips/1/events", headers=outsider).status_code == 403
    item = client.post("/api/v1/trips/1/itinerary", headers=maya, json={"title": "Travel stop"})
    expense = client.post("/api/v1/trips/1/expenses", headers=maya, json={"title": "Shared ride", "amount": 50})
    assert item.status_code == expense.status_code == 201
    rows = db.query(OutboxEvent).filter(OutboxEvent.event_type.in_(("itinerary.item_added", "expense.created"))).all()
    assert {row.event_type for row in rows} == {"itinerary.item_added", "expense.created"}
    assert all(row.aggregate_id == "1" and set(row.payload) == {"record_id"} for row in rows)

    async def trip_scopes():
        stream = main.event_streamer
        subscribed = stream.subscribe(1)
        other = stream.subscribe(2)
        try:
            stream._fanout({"aggregate_type": "trip", "aggregate_id": "1", "event_type": "trip.created"})
            stream._fanout({"aggregate_type": "trip", "aggregate_id": "1", "event_type": "expense.created"})
            await asyncio.sleep(0)
            assert subscribed.queue.get_nowait()["event_type"] == "expense.created"
            assert subscribed.queue.empty() and other.queue.empty()
        finally:
            stream.unsubscribe(subscribed)
            stream.unsubscribe(other)

    asyncio.run(trip_scopes())


def test_shared_cache_invalidation_does_not_republish_stale_loading_result():
    class RedisFixture:
        def __init__(self):
            self.values = {}

        def get(self, key):
            return self.values.get(key)

        def set(self, key, value, *, nx=False):
            if nx and key in self.values:
                return False
            self.values[key] = value
            return True

        def setex(self, key, _ttl, value):
            self.values[key] = value

    redis = RedisFixture()
    first, second = CacheManager("redis://test.invalid"), CacheManager("redis://test.invalid")
    first._redis_client = second._redis_client = redis
    first.set("properties", "search", {"revision": 1})
    assert second.get("properties", "search") == {"revision": 1}

    def legacy_load():
        second.invalidate_namespace("properties")
        second.set("properties", "other", {"revision": 2})
        return {"revision": 1}

    first.get_or_set("properties", "other", 120, legacy_load)
    assert first.get("properties", "search") is None
    assert first.get("properties", "other") == {"revision": 2}
