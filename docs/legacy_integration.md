# Legacy Java System Integration Strategy (Theoretical Blueprint)

## Problem Context
Enterprise travel/hospitality partners often run on-premise **traditional Java (J2EE / Spring / SOAP / XML) monoliths** with:
- Tightly coupled relational schemas and synchronous blocking APIs
- No horizontal cloud auto-scaling or native rate-limit protection
- No built-in AI/ML recommendation, semantic search, or event-streaming capabilities

## Safe Integration Architecture: Anti-Corruption Layer (ACL) + AI Overlay

```mermaid
sequenceDiagram
  participant Client as TripSync Web/Mobile
  participant BFF as FastAPI BFF + AI Place Agents
  participant Cache as Redis Cache-Aside
  participant ACL as Legacy Java Adapter (Circuit Breaker + mTLS)
  participant Legacy as On-Prem Java/SOAP System
  Client->>BFF: Request destination/stay availability
  BFF->>Cache: Check short-TTL availability cache
  alt Cache Miss
    BFF->>ACL: Typed JSON request + X-Request-ID + Idempotency-Key
    ACL->>Legacy: PrivateLink/VPN + mTLS SOAP/REST call (3s timeout)
    Legacy-->>ACL: XML/Legacy DTO response
    ACL-->>BFF: Normalized typed JSON (no legacy internals leaked)
    BFF->>Cache: Cache response with short TTL (30-60s)
  end
  BFF->>BFF: AI Place Agents enrich legacy inventory with vibes, scoring & caveats
  BFF-->>Client: Unified JSON / GraphQL response
```

## Key Safety & Modernization Mechanisms
1. **Anti-Corruption Layer (ACL)**:
   - Implemented as an isolated adapter (`GET /api/v1/legacy/availability` demonstrates the contract in TripSync).
   - Translates TripSync's clean REST/GraphQL JSON schema to legacy Java SOAP/XML (`GetInventory(propertyCode, arrival)`) and maps legacy fields (`roomCount`, `rateCurrency`) into typed domain contracts (`available_rooms`, `currency`, `observed_at`).
2. **Network & Transport Security**:
   - **AWS PrivateLink / VPN tunnel** + **Mutual TLS (mTLS)** with short-lived service certificates; zero direct public internet exposure of the on-prem Java server.
3. **Protecting Legacy Capacity (No Thundering Herd)**:
   - **Cache-Aside (Redis)** absorbs repeat reads with a bounded 30–60s TTL.
   - **Circuit Breaker & Bulkhead**: Opens after 5 consecutive timeouts (> 3s), serving last-known cached availability with an explicit `data_freshness` warning instead of cascading failures.
   - **Idempotency Keys**: Any write/enquiry carries an `Idempotency-Key` header so network retries never double-book or duplicate records.
4. **Zero-Touch AI & Event Modernization**:
   - TripSync's **5-Agent Place Recommendation Pipeline** enriches legacy property inventory with NoSQL `place_knowledge`, OpenTripMap POIs, group-fit scoring, and LLM explanations *without touching a single line of legacy Java code*.
   - A **CDC / Poller Bridge** emits changes from the legacy system into TripSync's Kafka `property-events` topic for real-time UI updates.
