# TripSync Hackathon Presentation & Video Demo Walkthrough

Use this guide when recording the required **Demonstration Video** (PowerPoint deck walkthrough followed by live application demo with voice narration).

## Part 1: PowerPoint Walkthrough (`docs/TripSync_Hackathon_Presentation.pptx`)
1. **Slide 1 — Title & Vision**: TripSync — Collaborative Group Travel Planning & Multi-Agent AI Place Discovery.
2. **Slide 2 — Problem & Design Decisions**: Scattered confirmations, itinerary arguments and expense confusion; show shared trip documents, FX-aware splits and reminders as direct product responses.
3. **Slide 3 — Cross-Platform & MFE + BFF Architecture**: React Native Expo targets (`mobile/`) + Web Micro-Frontends (`frontend/mfe/`) + FastAPI REST & GraphQL BFF (`POST /graphql`). Be clear that the browser SPA is a separate client and Expo builds still need device/CI validation.
4. **Slide 4 — Multi-Agent AI for Place Recommendations**: 5 collaborative agents (`IntentParserAgent` -> `PlaceDiscoveryAgent` -> `GroupFitScoringAgent` -> `ItineraryPlannerAgent` -> `GroundedCriticAgent`). The optional LLM sequences only discovered candidate IDs; the server validates the result and falls back to local planning.
5. **Slide 5 — Polyglot Persistence & Caching**: SQL (SQLite/PostgreSQL + isolated `auth.sqlite3`) + NoSQL (`agent_runs`, `place_knowledge`, `cdc_archive`) + Cache-Aside (`Redis` / `MemoryTTL` with `X-Cache` & invalidation).
6. **Slide 6 — Event Streaming, CDC & Real-Time Push**: Transactional `outbox_events` table -> Kafka / in-process CDC bus -> Server-Sent Events (`/api/v1/events/stream`) & WebSockets.
7. **Slide 7 — Code Review, Cybersecurity & Observability**: CI checks, encrypted server and offline storage, upload access controls, the optional fail-closed ClamAV adapter, and the FX feed failure alert. Differentiate local tests from production deployments.
8. **Slide 8 — Deployment & Peak-Hour Scaling Strategy**: Multi-region HA, Kubernetes HPA + KEDA queue scaling, Redis edge buffering, RPO <= 1 min / RTO <= 5 min.
9. **Slide 9 — On-Premise Legacy Java System Integration**: Anti-Corruption Layer (ACL), mTLS over PrivateLink, circuit breaker, idempotency keys, and AI overlay without touching legacy Java code.
10. **Slide 10 — Evaluation Checklist & Live Demo Transition**.

## Part 2: Live Application Demo Script
1. Start the server: `cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
2. Open `http://127.0.0.1:8000` and sign in using the local development account documented in `README.md`.
3. Show **Trips & Split-Decision Planner**: open *Monsoon in Munnar* → Itinerary → Resolve a split. Schedule an item reminder, then check Notifications once due. Push requires a configured Expo project, a native build, and device opt-in.
4. Show **Expense Splitter**: add a sample USD receipt, fetch a dated reference quote, and demonstrate how the reference can be replaced by the rate on the receipt. Balances and greedy settle-up suggestions are in INR; TripSync never sends payments.
5. Show **Trip Document Vault** with a non-sensitive test PDF: upload privately, then upload a separate sample to the trip with the explicit sharing confirmation. Sign in as an accepted participant to show shared download access, then as an invited-only user to show access is denied. Pin the document offline on each device with a passphrase and open `/offline.html`. Explain that copies cannot be remotely recalled and real passport files should not be used in this local demo.
6. Open **AI place agents**:
   - Run `"Find a private pool villa in Munnar for 6 people under ₹8,000 per night"` (or `"Recommend nature and coffee places in Coorg for 4 friends in November"`).
   - Point out the **5-Agent Pipeline Visualizer** (timings per agent, Cache MISS -> run again to show Cache HIT!), **0–99 Match Score breakdowns**, **NoSQL Curated Hidden Gems**, and **Synthesized Day-by-Day Plan**.
7. Open **System & MFE**:
   - Show live Cache hit rate, Polyglot NoSQL document counts, MFE registry, and SLO Alerts.
   - Click **Connect Live SSE** to demonstrate real-time CDC event streaming.
   - Click **Test Legacy Java Adapter** to show the ACL contract response.
   - Open `/graphql` in a new tab and run a GraphQL query (`destinations` + `systemHealth`).
   - Open `/metrics` and `/docs` to show Prometheus metrics and OpenAPI specification.
