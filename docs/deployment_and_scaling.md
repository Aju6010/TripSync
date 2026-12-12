# Deployment & Scaling Strategy (Theoretical Blueprint)

## 1. Multi-Region High-Availability Topology

```mermaid
flowchart TB
  Clients[Web MFE + Expo Mobile Clients] --> DNS[Global routing / health checks]
  DNS --> Edge[CDN + WAF + rate limits]
  Edge --> LB_A[Region A: Active write ingress]
  Edge -. promote then redirect .-> LB_B[Region B: Warm standby ingress]
  LB_A --> BFF_A[Stateless FastAPI BFF Pods + HPA]
  LB_B --> BFF_B[Stateless FastAPI BFF Pods + HPA]
  BFF_A --> PG_Primary[(Managed PostgreSQL Primary - Multi-AZ)]
  PG_Primary -->|Streaming Replication| PG_Replica[(Region B Read Replica)]
  BFF_B -. transactions after writer promotion .-> PG_Replica
  BFF_A --> Redis_A[(Regional Redis Cluster)]
  BFF_B --> Redis_B[(Regional Redis Cluster)]
  BFF_A --> Mongo[(MongoDB Atlas / Replica Set)]
  PG_Primary -->|Claim committed outbox batches| Relay[Outbox relay replicas]
  Relay -->|Acknowledged publish| Kafka[Managed Kafka Cluster]
  Kafka --> BFF_A
  Kafka --> Workers[Future durable notification / analytics consumers]
```

## 2. Peak-Hour Auto-Scaling Approach
- **Stateless BFF Tier (Kubernetes HPA + KEDA)**:
  - Baseline: 3 replicas per region across 3 Availability Zones.
  - Scale-out trigger: CPU > 65% or p95 request latency > 400 ms or RPS > 250/pod.
  - Max burst: 30 replicas with pre-warmed container images and readiness probes on `/health`.
- **Event Consumer & AI Worker Tier (KEDA Queue-Lag Scaling)**:
  - Scales independently from the BFF based on Kafka consumer group lag (`ai-agent-events`, `trip-events`, `notification-events`).
  - Long-running LLM/OpenTripMap enrichment runs asynchronously when queued, protecting BFF event-loop responsiveness.
- **Database & Cache Scaling**:
  - Cache public discovery results through **Redis** first. Direct reads to read replicas only where stale results are acceptable. Keep access checks, expense balances and transactional writes on the active primary.

## 3. Max-Load Handling & Resilience Controls
- **Edge & BFF Rate Limiting**: Distributed Redis token-bucket throttling per IP and user ID to absorb traffic spikes and prevent brute-force/scraping abuse.
- **Circuit Breakers & Graceful Degradation**:
  - If OpenAI/Gemini or OpenTripMap times out or rate-limits, `GroundedCriticAgent` and `PlaceDiscoveryAgent` automatically fall back to deterministic local scoring and cached SQL/NoSQL records without failing user requests.
- **Connection Pooling & Backpressure**:
  - PgBouncer transaction pooling in front of PostgreSQL; bounded timeouts (`< 5s` external APIs, `< 500ms` cache).
- **Regional recovery**: Define target RPO and RTO, monitor replication lag, and exercise failover to measure results. Fence the old writer before promoting the standby. Only redirect write traffic after SQL stores, credentials, object storage and event consumers are ready. Geo-DNS is a routing mechanism, not proof of recovery.

For the implemented outbox, cache, and development deployment, see [Scaling TripSync](scalability.md).
