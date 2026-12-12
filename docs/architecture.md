# TripSync Architecture, AI Place Agents & Evaluation Traceability

This document reflects what is implemented and runnable locally today, alongside optional cloud adapters (PostgreSQL, MongoDB, Redis, Kafka, OpenAI/Gemini, OpenTripMap) and theoretical enterprise scaling/legacy blueprints.

## 1. End-to-End Solution Architecture

```mermaid
flowchart LR
  Web[Web MFE Host + Remotes<br/>frontend/mfe/] -->|REST /api/v1 & GraphQL /graphql| BFF[FastAPI BFF<br/>backend/app/main.py]
  Mobile[React Native Expo App<br/>mobile/ Web + iOS + Android] -->|REST & GraphQL| BFF
  BFF -->|Cache-Aside X-Cache| Cache[CacheManager<br/>Redis or MemoryTTL]
  BFF -->|Transactional SQL + Outbox| SQL[(SQLAlchemy<br/>SQLite / PostgreSQL)]
  BFF -->|Document Collections| NoSQL[(NoSQLStore<br/>MongoDB / Local Document Store)]
  BFF -->|5-Agent Pipeline| Agents[PlaceRecommendationOrchestrator<br/>Intent -> Discovery -> Scoring -> Planner -> Critic]
  SQL -->|Outbox CDC| Events[EventStreamer<br/>Kafka or In-Process CDC Bus]
  Events -->|SSE /api/v1/events/stream| Web
  BFF -->|Metrics, Traces, Alerts| Obs[ObservabilityStore & Prometheus /metrics]
```

## 2. Multi-Agent AI Architecture for Place Recommendations

Implemented in `backend/app/agents.py`:

1. **`IntentParserAgent`**: Extracts destination, group size, nightly/per-person budget, travel month, duration, private pool requirements, and interest tags from natural language and structured inputs.
2. **`PlaceDiscoveryAgent`**: Queries SQL (`Destination`, `Property`, `Attraction`), NoSQL `place_knowledge` (vibe profiles, hidden gems, best time windows, local tips), and optional OpenTripMap POIs (`sync_opentripmap`), backed by `CacheManager` (`ai_places` namespace).
3. **`GroupFitScoringAgent`**: Uses the pinned local MiniLM sentence model to compare the prompt with catalogue facts, then computes a 0–100 fit score from applicable relevance, season, budget and capacity evidence. It labels the catalogue-rule fallback and omits scores without evidence. Hard stay filters run before this stage. See the [setup instructions](../README.md#enable-model-ranked-suggestions).
4. **`ItineraryPlannerAgent`**: Uses the configured LLM to sequence only discovered candidate IDs into a multi-day `day_plan`; validates every ID/slot/day and falls back to local sequencing if the model is unavailable or malformed.
5. **`GroundedCriticAgent`**: Enforces strict recommendation grounding (zero invented candidate IDs), attaches source freshness caveats, and optionally calls a configured OpenAI-compatible provider or Gemini over supplied facts only. Place opening hours, routes, availability and prices are not invented or guaranteed.

Every run persists a snapshot document in NoSQL (`agent_runs`), records OpenTelemetry/latency metrics, and emits an `ai.place_recommendations.generated` CDC outbox event.

## 3. Problem-Statement Workflows & Safety

- **Collaborative itinerary and reminders:** A BFF background worker claims due reminders transactionally, rechecks membership and trip status and creates durable in-app notifications. Opt-in Expo push jobs are stored separately with a retry lease; a successful Expo ticket indicates provider acceptance, not device delivery. Workers may retry after a crash, so duplicate pushes are possible. Push text contains no booking details.
- **Multi-currency expenses:** Keep INR/USD/EUR/GBP receipts in their original currency, choose a manual rate or a dated Frankfurter quote, and store the INR snapshot and rate provenance. Allocations use integer minor units to avoid negative rounding remainders. Failed provider lookups trigger observability alerts; manual rates remain available. Greedy settle-up is not guaranteed globally minimal. Legacy entries without a saved rate are excluded.
- **Shared travel-document vault:** Personal documents remain owner-only. A trip-linked document is visible only to its organiser and accepted/interested/maybe participants; invited or declined users cannot list or download it. The uploader controls server deletion. Server copies use authenticated Fernet encryption at rest; older plaintext rows are encrypted during startup migration. In production, configure and back up a stable `DOCUMENT_ENCRYPTION_KEY` separately from the database.
- **Per-device offline copies:** Web IndexedDB and the native Expo sandbox store user-selected AES-GCM encrypted copies protected by a passphrase-derived key (PBKDF2-HMAC-SHA-256). The app cannot recover the passphrase or recall exported copies. Opening a native copy for sharing temporarily writes decrypted bytes to the app cache and removes them after the share sheet returns; recipients and other apps control exported copies.
- **Upload controls:** The API checks size, MIME type and signature, requires explicit confirmation before trip sharing, and authenticates file access. Configured ClamAV failures reject new uploads. An optional private S3-compatible backend stores app-encrypted data and requests server-side encryption. Back up and rotate application keys using the documented maintenance command. Continue to use synthetic demo files.

## 4. Ten-Point Hackathon Evaluation Traceability

| # | Technical Area | Status | Implementation & Verification |
|---|---|---|---|
| 1 | Cross-Platform Front End | **Expo type check and three-platform bundle export** | `mobile/` targets Web/iOS/Android from a single Expo codebase. The full browser SPA remains a separate client. Device installs and full feature parity are not verified. |
| 2 | MFE & BFF Architecture | **Implemented** | `frontend/mfe/` declarative MFE manifest (`mfe-manifest.json`), isolated error-boundary loader (`mfe-loader.js`), cross-MFE event bus, and modular remotes (`places-ai-mfe.js`, `ops-observability-mfe.js`) paired with the FastAPI BFF. |
| 3 | BFF API Protocol | **Implemented & Tested** | RESTful `/api/v1/*` with OpenAPI `/docs` AND GraphQL BFF at `POST /graphql` + GraphiQL explorer at `GET /graphql` (`backend/app/graphql_api.py`). |
| 4 | Caching Mechanism | **Implemented & Tested** | `backend/app/cache.py` (`CacheManager`): Redis adapter with automatic thread-safe LRU+TTL fallback, versioned namespaces, write invalidation, `X-Cache: HIT|MISS` headers, and `/metrics` telemetry. |
| 5 | Polyglot Persistence | **Implemented & Tested locally** | Relational SQL (`SQLAlchemy` -> SQLite/PostgreSQL + separate `auth.sqlite3`) + NoSQL Document Store (`backend/app/nosql.py` -> MongoDB via `pymongo` with persistent JSON collection fallback for `agent_runs`, `place_knowledge`, `cdc_archive`). |
| 6 | Event Streaming & CDC | **Cross-instance Kafka delivery verified with an isolated broker** | Domain writes and event rows commit together. A separate relay marks only Kafka-acknowledged rows as published; member-authorized SSE at `GET /api/v1/trips/{id}/events` delivers refresh hints. This is application-level change capture, not Debezium/WAL capture. See [Scaling TripSync](scalability.md). |
| 7 | Code Review & Security Scans | **Configured & Runnable** | `.github/workflows/quality.yml` (`ruff`, `bandit`, `pip-audit`, `semgrep`, `trivy`, `tsc`), `.github/dependabot.yml`, and local runnable scanner `scripts/security_scan.py`. |
| 8 | Observability & Alerting | **Implemented & Tested** | `backend/app/observability.py`: JSON structured logs, OpenTelemetry span hooks, p50/p95 latency tracking, real-time `AlertEvaluator`, Prometheus `/metrics`, `monitoring/alerts.yml`, `monitoring/grafana-dashboard.json`, and live System & MFE UI. |
| 9 | Deployment & Scaling Strategy | **Theoretical Blueprint + Artifacts** | `docs/deployment_and_scaling.md`, `Dockerfile`, `docker-compose.yml`, and presentation slides covering peak-hour HPA auto-scaling, max-load handling, and multi-region HA. |
| 10 | Legacy System Integration | **Theoretical Blueprint + Sandbox ACL** | `docs/legacy_integration.md` + `GET /api/v1/legacy/availability` Anti-Corruption Layer simulation showing mTLS, idempotency, circuit breaker, and AI augmentation over legacy Java/SOAP systems. |

## 5. Remaining Demo/Production Gaps

- Install signed Android/iOS builds and validate native workflows and real FCM/APNs push on enrolled physical devices. Several workflows remain richer in the browser SPA.
- Run real ClamAV/S3 integration, recovery, retention and access tests in the deployment environment. Keep secrets, object versions, backups and administrative access under separate controls.
- The Kafka smoke test does not validate MongoDB, Redis, managed PostgreSQL, autoscaling, multi-region recovery or the legacy Java design.
