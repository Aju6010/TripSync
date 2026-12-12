# Scaling TripSync

## Architecture choice

Keep the **FastAPI modular monolith** for the API. Add instances behind the same ingress when request load grows; scale the **Kafka outbox relay** independently. Kafka is the better fit here because one published trip event can feed API instances and future consumers such as notifications or analytics, and retained records can be replayed. A smaller work queue would be simpler if only one background task runner needed each message.

```mermaid
flowchart LR
  U[Web and mobile] --> I[HTTPS ingress]
  I --> A[Replicated FastAPI BFF]
  A --> PG[(PostgreSQL: domain rows and outbox)]
  A --> AUTH[(Separate credential database)]
  A --> R[(Redis: shared cache)]
  A --> M[(MongoDB: AI and archive documents)]
  PG --> W[Independently scaled outbox relay]
  W -->|Broker acknowledges| K[(Kafka retained topics)]
  K -->|One live reader per API process| A
  A -->|Authorised trip refresh hints| U
```

### Delivery and consistency

- Itinerary additions, votes and removals, new expenses, and settlement changes commit their domain changes and outbox entries together. Request handlers do not contact Kafka when Kafka is configured.
- The relay claims batches on PostgreSQL with `FOR UPDATE SKIP LOCKED`, sends events with the trip ID as the Kafka key, and marks only acknowledged events as published. Missed acknowledgments leave rows pending. Delivery is **at least once**: a crash between acknowledgement and SQL commit may repeat an event. Use the stable `event_id` to deduplicate durable consumer side effects. Multiple relay workers may enqueue updates out of order; the current hints do not rely on event order.
- API instances use one ephemeral Kafka consumer each and fan out to members of the affected trip. Server-Sent Events carry only a refresh hint; they do not contain receipt values, booking details or other users’ identifiers. Subscribers recheck active session and trip access. Browser users can refresh without losing an in-progress edit. Live connections can miss or repeat hints during reconnects; the authenticated REST API remains the source of truth. Native clients can still fetch the workspace on demand.
- Cache generations live in Redis, so an invalidation on one API instance takes effect on the others without scanning keys. A request that started loading before invalidation writes into the old generation. Redis outages temporarily fall back to per-process TTL caching; shared entries that could not be invalidated during an outage can be stale until their TTL. Authorization and financial writes always use SQL.
- This is **application-level CDC**, not WAL capture. Direct SQL writes must go through services that create matching outbox entries, or a separately designed CDC pipeline. MongoDB is supplemental; it does not determine whether a Kafka publish succeeded.

## Local integration stack

Use Docker Compose v2 from this directory. The scalable overlay uses fresh project volumes; it does not import the original workspace’s SQLite records or credentials.

```powershell
docker compose -p tripsync-scalable -f docker-compose.yml -f docker-compose.scalable.yml --profile enterprise --profile observability up --build
```

The overlay runs PostgreSQL, a separate PostgreSQL credential store, MongoDB, Redis, Kafka with explicit topics, the BFF, and the separate relay. Open `http://127.0.0.1:8000`. Compose uses development credentials and one Kafka broker with replication factor 1. Keep it local. Without Docker, the normal README command still runs the SQLite and local-event demo.

For a two-user demo, open the same seeded trip in two separate browser sessions. Add an itinerary item or expense as the organiser. As the participating member, look for the live update notice and select **Refresh trip**. As administrator, check **System & MFE** for the corresponding published event. If the relay stops, normal writes can proceed; events should be pending in `/api/v1/system/events` and the oldest pending time should grow. Start the relay and check that the backlog drains. Do this only with synthetic data in an isolated environment.

## Growing beyond one API instance

1. Use managed PostgreSQL for both stores, Redis, and a privately networked Kafka deployment. Give API instances Kafka read rights and the relay publish rights. Use scoped database credentials, TLS (`KAFKA_SECURITY_PROTOCOL=SSL` or `SASL_SSL`), managed storage for documents, and a shared session-signing secret. Configure Kafka topics with the availability and retention needed by each consumer.
2. Run the current schema initializer once with `TRIPSYNC_INIT_SCHEMA=true`, then set `TRIPSYNC_INIT_SCHEMA=false` on serving replicas. Run the existing reminder loop on one designated instance with `TRIPSYNC_RUN_REMINDERS=true`; disable it on the rest. Move it to a dedicated worker before using automated failover for that role. Run `python -m app.outbox_worker` from `backend/` with the same profile database URL and Kafka settings as the API.
3. Start with one write region across multiple availability zones. Scale the API on measured p95 latency, CPU and connection limits. Scale the relay on `tripsync_outbox_oldest_pending_seconds`, pending count and broker capacity. Measure locking and pool use before increasing relay concurrency; a worker locks its batch while awaiting bounded Kafka acknowledgements. Reserve database capacity for user writes and keep caches off authorization paths.
4. Limit open streams and request bursts at ingress. Set proxy idle timeouts longer than the 15-second heartbeat and disable buffering for SSE. If gateway fan-out begins to dominate broker traffic, move live sockets onto a dedicated relay tier; ordinary API replicas do not need additional services for every domain.
5. Treat a second region as standby until you have a tested single-writer failover: fence the failed writer, promote data stores, redirect ingress, and resume relay only after primary ownership is clear. Measure recovery time/data loss in a drill. Never redirect transactional reads to a stale replica. Alert on backlog age, consumer readiness, PostgreSQL connections, Redis failures and CDN/ingress errors.
6. Roll back by pausing the relay and restoring the previous compatible API/worker deployment while retaining the outbox. Do not clear Kafka settings on an active distributed deployment to get around an outage: local mode processes pending rows without a broker. Plan retention and archive cleanup for published SQL rows and Kafka topics rather than allowing unbounded growth.

## Verification boundary

The real-broker smoke test used Kafka 4.3.2 with **two API processes, a separate relay, and isolated shared SQLite databases**. It observed an expense pending with the relay stopped, acknowledgement and delivery to a participant connected to the other API process, and updated balances from REST. The PostgreSQL concurrency path, combined Docker stack, Redis and MongoDB services, and load limits are not demonstrated by that smoke test. Unit tests cover missing acknowledgements, retry identity, trip scoping and shared-cache invalidation.
