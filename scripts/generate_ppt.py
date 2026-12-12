"""Generate the TripSync Hackathon PowerPoint Presentation (docs/TripSync_Hackathon_Presentation.pptx)."""
from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "TripSync_Hackathon_Presentation.pptx"

BG = RGBColor(247, 247, 244)
GREEN = RGBColor(41, 91, 75)
GREEN_SOFT = RGBColor(234, 241, 235)
INK = RGBColor(29, 40, 42)
MUTED = RGBColor(100, 112, 113)
ORANGE = RGBColor(200, 108, 70)
WHITE = RGBColor(255, 255, 255)


def set_bg(slide, color=BG):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, kicker: str, title: str):
    set_bg(slide)
    tb = slide.shapes.add_textbox(Inches(0.7), Inches(0.45), Inches(11.8), Inches(1.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = kicker.upper()
    p0.font.size = Pt(11)
    p0.font.bold = True
    p0.font.color.rgb = GREEN

    p1 = tf.add_paragraph()
    p1.text = title
    p1.font.size = Pt(28)
    p1.font.bold = True
    p1.font.color.rgb = INK


def add_bullets(slide, items: list[tuple[str, str]], left=0.7, top=1.7, width=11.8):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(5.1))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (heading, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(12)
        r1 = p.add_run()
        r1.text = f"• {heading}: "
        r1.font.bold = True
        r1.font.size = Pt(16)
        r1.font.color.rgb = GREEN
        r2 = p.add_run()
        r2.text = body
        r2.font.size = Pt(15)
        r2.font.color.rgb = INK


def add_cards(slide, cards: list[tuple[str, str]], top=1.8):
    cols = len(cards)
    gap = 0.25
    total_w = 11.9
    card_w = (total_w - gap * (cols - 1)) / cols
    for idx, (title, body) in enumerate(cards):
        x = 0.7 + idx * (card_w + gap)
        shape = slide.shapes.add_shape(1, Inches(x), Inches(top), Inches(card_w), Inches(4.6))
        shape.fill.solid()
        shape.fill.fore_color.rgb = WHITE
        shape.line.color.rgb = GREEN_SOFT
        tf = shape.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.2)
        tf.margin_right = Inches(0.2)
        tf.margin_top = Inches(0.25)
        p0 = tf.paragraphs[0]
        p0.text = title
        p0.font.size = Pt(16)
        p0.font.bold = True
        p0.font.color.rgb = GREEN
        p0.space_after = Pt(10)
        p1 = tf.add_paragraph()
        p1.text = body
        p1.font.size = Pt(13)
        p1.font.color.rgb = INK


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: Title
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, GREEN)
    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.8), Inches(11.4), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "AGENTIC AI & SKILLS HACKATHON · TRV TECHNO PARK"
    p0.font.size = Pt(13)
    p0.font.bold = True
    p0.font.color.rgb = GREEN_SOFT
    p1 = tf.add_paragraph()
    p1.text = "TripSync: Collaborative Group Travel & Multi-Agent AI Place Discovery"
    p1.font.size = Pt(38)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_before = Pt(14)
    p2 = tf.add_paragraph()
    p2.text = "Cross-Platform (React Native Expo) · MFE + FastAPI BFF (REST & GraphQL) · Polyglot SQL+NoSQL · Redis/TTL Cache · Kafka/Outbox CDC · 5-Agent Place Recommender"
    p2.font.size = Pt(17)
    p2.font.color.rgb = GREEN_SOFT
    p2.space_before = Pt(18)

    # Slide 2: Problem & Design Decisions
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "01 · Problem & Architecture", "Why Group Travel Planning Breaks & Key Design Decisions")
    add_bullets(s2, [
        ("The Project Brief", "Friends lose booking confirmations in email, debate who paid for hotels/cabs, and struggle to coordinate daily schedules. TripSync brings a collaborative itinerary, trip document vault, multi-currency splits, and reminders together."),
        ("Zero-Hallucination AI", "Generic chatbots invent hotel prices and hours. Our 5-agent pipeline applies hard SQL filters first and grounds explanations strictly in verified catalogue facts."),
        ("Modular Monolith + MFE + BFF", "Start with cohesive domain boundaries and Micro-Frontends (places-ai-mfe, trips-mfe, stays-partner-mfe, ops-observability-mfe) backed by a unified FastAPI BFF."),
        ("Demo Boundaries", "The local BFF works with SQLite/document-store fallbacks. Dated FX is available; live booking, routing, weather and native push delivery are not verified."),
    ])

    # Slide 3: Cross-Platform + MFE + BFF (REST & GraphQL)
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "02 · Criteria 1, 2 & 3", "Cross-Platform Client, Micro-Frontends & Dual-Protocol BFF")
    add_cards(s3, [
        ("Expo Mobile Codebase", "mobile/ (React Native + Expo)\n• Web, iOS and Android bundles exported\n• Shared itinerary, costs, vault and reminders\n• Unified BffClient calling REST & GraphQL\n• Native device installs still need verification"),
        ("Micro Frontend (MFE) Web Shell", "frontend/mfe/\n• Declarative mfe-manifest.json registry\n• Isolated error boundaries (renderWithBoundary)\n• Cross-MFE pub/sub event bus\n• Independent places-ai-mfe & ops-observability-mfe modules\n• Browser SPA is a separate client"),
        ("REST + GraphQL BFF", "backend/app/main.py & graphql_api.py\n• Versioned REST API (/api/v1/*) + OpenAPI /docs\n• GraphQL endpoint (POST /graphql) + GraphiQL UI\n• SSE real-time stream & WebSocket notifications"),
    ])

    # Slide 4: Multi-Agent AI for Place Recommendations
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "03 · Agentic AI Core", "5-Agent Collaborative Pipeline for Place Recommendations")
    add_cards(s4, [
        ("1. IntentParser", "Extracts destination, group size, nightly/pp budget, month, days & interests."),
        ("2. PlaceDiscovery", "Queries SQL Destinations & Stays, NoSQL place_knowledge & OpenTripMap POIs (cached)."),
        ("3. GroupFitScoring", "Scores every place 0–99 across Interest, Season, Budget & Group fit."),
        ("4. ItineraryPlanner", "LLM sequences only discovered candidate IDs into a relaxed day plan. Server validates each place/day/slot and falls back to local planning."),
        ("5. GroundedCritic", "Uses only supplied candidate IDs for recommendations, adds caveats, and can explain trade-offs with an optional configured LLM."),
    ])

    # Slide 5: Polyglot Persistence & Caching
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "04 · Criteria 4 & 5", "Caching Mechanism & Polyglot Persistence (SQL + NoSQL)")
    add_bullets(s5, [
        ("Cache-Aside Layer (backend/app/cache.py)", "Redis adapter with automatic thread-safe LRU+TTL fallback. Versioned namespaces (destinations, properties, ai_places), X-Cache: HIT|MISS headers, and automatic invalidation on review/property/offer mutations."),
        ("Relational SQL Store (SQLAlchemy)", "Transactional users, trips, itinerary, polls, expenses, settlements, vault metadata, reminders and outbox. Balances use a saved INR conversion from receipts or a dated reference feed; greedy settle-up suggestions simplify transfers."),
        ("NoSQL Document Store (backend/app/nosql.py)", "MongoDB (pymongo) with persistent local JSON collection fallback storing flexible schema-versioned documents: agent_runs (execution traces), place_knowledge (hidden gems & seasonal advisories), and cdc_archive."),
    ])

    # Slide 6: Event Streaming & CDC
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "05 · Criterion 6", "Event Streaming, Transactional Outbox & CDC")
    add_bullets(s6, [
        ("Transactional Outbox Pattern", "Every domain mutation (trip created/confirmed/dropped, property approved, review submitted, AI agent run) writes an OutboxEvent row inside the same ACID SQL transaction."),
        ("Debezium / Kafka Ready + Local Bus", "EventStreamer publishes versioned envelopes (event_id, topic, schema_version, aggregate_id) to Apache Kafka (confluent-kafka) when configured, or an async in-process CDC bus locally."),
        ("Real-Time Push Triggers", "Live SSE endpoint (GET /api/v1/events/stream) and WebSocket notifications push updates instantly to connected Web & Mobile clients without polling overhead."),
    ])

    # Slide 7: Security Scans & Observability
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "06 · Criteria 7 & 8", "Automated Security Scanning, Observability & Alerting")
    add_cards(s7, [
        ("Automated Code & Security Scans", "• CI: pytest, ruff, Bandit, pip-audit, Semgrep, Trivy and TypeScript\n• Trip-member ACL and upload checks\n• Optional fail-closed ClamAV and private S3-compatible storage\n• Fernet key rotation and passphrase-encrypted offline files"),
        ("Observability & Alerting", "• Structured JSON logs with X-Request-ID\n• OpenTelemetry span hooks & p50/p95 tracking\n• Prometheus metrics and Grafana\n• Alerting for FX lookup failures, error rates, latency, cache misses and outbox backlog"),
    ])

    # Slide 8: Deployment & Scaling Strategy
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "07 · Criterion 9 (Theoretical)", "Deployment, Peak-Hour Auto-Scaling & Multi-Region HA")
    add_bullets(s8, [
        ("Multi-Region Active-Read Topology", "Geo-DNS + CDN edge -> Regional Load Balancers -> Stateless FastAPI BFF pods across 3 AZs -> Multi-AZ Managed PostgreSQL Primary + Cross-Region Read Replica."),
        ("Peak-Hour Auto-Scaling (HPA & KEDA)", "FastAPI BFF pods scale 3->30 replicas on CPU (>65%) or p95 latency (>400ms). Kafka consumer workers scale independently on queue lag to protect API latency."),
        ("Max-Load & Resilience", "Redis cache-aside absorbs burst reads; distributed rate limiting prevents abuse; circuit breakers fall back to cached/deterministic AI ranking under external API pressure."),
        ("Disaster Recovery Targets", "RPO <= 1 minute (streaming WAL replication) and RTO <= 5 minutes (automated DNS health failover + stateless pod promotion)."),
    ])

    # Slide 9: Legacy System Integration
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "08 · Criterion 10 (Theoretical)", "Safe Integration with On-Premise Legacy Java / SOAP Systems")
    add_bullets(s9, [
        ("Anti-Corruption Layer (ACL)", "Isolated adapter (demonstrated via GET /api/v1/legacy/availability) translates typed JSON/GraphQL calls to legacy Java SOAP/XML (GetInventory) without leaking legacy schemas."),
        ("Zero-Trust Network & Write Safety", "PrivateLink/VPN + mTLS with service certificates; strict 3s timeouts, bounded retries for idempotent reads, and Idempotency-Key headers on writes."),
        ("Circuit Breaker & Cache Shield", "Short-TTL Redis cache shields the legacy Java server from peak bursts; circuit breaker opens on consecutive faults and degrades gracefully with freshness metadata."),
        ("Non-Invasive AI Modernization", "TripSync's 5-Agent Place Recommender enriches legacy hotel inventory with NoSQL local intelligence and CDC Kafka events without modifying the legacy Java codebase."),
    ])

    # Slide 10: Summary
    s10 = prs.slides.add_slide(blank)
    set_bg(s10, GREEN)
    tb10 = s10.shapes.add_textbox(Inches(0.9), Inches(2.0), Inches(11.4), Inches(3.5))
    tf10 = tb10.text_frame
    tf10.word_wrap = True
    p_end = tf10.paragraphs[0]
    p_end.text = "Ready for Live Architecture & Application Demo"
    p_end.font.size = Pt(36)
    p_end.font.bold = True
    p_end.font.color.rgb = WHITE
    p_sub = tf10.add_paragraph()
    p_sub.text = "10 Evaluation Areas Mapped · Group Itinerary + Document Vault + FX Splits + Reminders · Local Tests Do Not Replace Production Validation"
    p_sub.font.size = Pt(18)
    p_sub.font.color.rgb = GREEN_SOFT
    p_sub.space_before = Pt(16)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    print(f"Generated presentation: {OUT_PATH}")


if __name__ == "__main__":
    build()
