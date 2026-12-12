from app.models import OutboxEvent
from conftest import sign_in


def test_multi_agent_place_recommendations_and_nosql_persistence(client):
    traveller = sign_in(client)
    res = client.post(
        "/api/v1/ai/agents/place-recommendations",
        headers=traveller,
        json={
            "message": "Suggest a 3-day nature and coffee trip in Coorg for 4 friends in November",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["agent_pipeline"] == [
        "IntentParserAgent",
        "PlaceDiscoveryAgent",
        "GroupFitScoringAgent",
        "ItineraryPlannerAgent",
        "GroundedCriticAgent",
    ]
    assert len(data["agent_traces"]) == 5
    assert data["requirements"]["destination"] == "Coorg"
    assert data["requirements"]["group_size"] == 4
    assert data["requirements"]["month"] == "November"
    assert data["curated_places"], "Expected NoSQL place_knowledge hidden gems"
    assert data["day_plan"], "Expected synthesized multi-day itinerary"
    assert all("match_score" in item for item in data["recommendations"])
    assert data["cache_hit"] is False

    # Second call with same constraints hits the ai_places discovery cache
    res2 = client.post(
        "/api/v1/ai/agents/place-recommendations",
        headers=traveller,
        json={"message": "Suggest a 3-day nature and coffee trip in Coorg for 4 friends in November"},
    )
    assert res2.status_code == 200
    assert res2.json()["cache_hit"] is True

    # Run snapshot is persisted in NoSQL and owner-scoped
    runs = client.get("/api/v1/ai/agents/runs", headers=traveller)
    assert runs.status_code == 200
    assert any(r["run_id"] == data["run_id"] for r in runs.json()["runs"])

    detail = client.get(f"/api/v1/ai/agents/runs/{data['run_id']}", headers=traveller)
    assert detail.status_code == 200
    assert detail.json()["run_id"] == data["run_id"]

    other = sign_in(client, "rohan")
    assert client.get(f"/api/v1/ai/agents/runs/{data['run_id']}", headers=other).status_code == 403


def test_cache_aside_headers_and_invalidation_on_mutation(client):
    traveller = sign_in(client)
    r1 = client.get("/api/v1/destinations?category=Hill%20station", headers=traveller)
    assert r1.status_code == 200
    assert r1.headers.get("X-Cache") == "MISS"

    r2 = client.get("/api/v1/destinations?category=Hill%20station", headers=traveller)
    assert r2.status_code == 200
    assert r2.headers.get("X-Cache") == "HIT"

    # Submitting & approving a review invalidates the destinations cache
    created = client.post(
        "/api/v1/destinations/munnar/reviews",
        headers=traveller,
        json={"rating": 5, "title": "Misty tea hills", "body": "Early morning views across the valley were peaceful.", "visited": True},
    )
    assert created.status_code == 201
    admin = sign_in(client, "admin")
    approved = client.post(
        f"/api/v1/admin/reviews/{created.json()['id']}/decision",
        headers=admin,
        json={"decision": "approved"},
    )
    assert approved.status_code == 200

    r3 = client.get("/api/v1/destinations?category=Hill%20station", headers=traveller)
    assert r3.status_code == 200
    assert r3.headers.get("X-Cache") == "MISS"


def test_graphql_bff_queries_mutations_and_agents(client):
    traveller = sign_in(client)
    playground = client.get("/graphql")
    assert playground.status_code == 200 and "TripSync GraphQL" in playground.text

    q_res = client.post(
        "/graphql",
        headers=traveller,
        json={
            "query": """
            query {
              munnar: destination(slug: "munnar") { slug name state }
              systemHealth { status cache_backend nosql_backend event_backend }
              trips { id name status }
            }
            """
        },
    )
    assert q_res.status_code == 200, q_res.text
    gdata = q_res.json()["data"]
    assert gdata["munnar"]["name"] == "Munnar"
    assert gdata["systemHealth"]["status"] == "ok"
    assert len(gdata["trips"]) >= 1

    m_res = client.post(
        "/graphql",
        headers=traveller,
        json={"query": 'mutation { createTrip(name: "GraphQL Hampi Escape", destination: "Hampi", budgetPp: 9500) { id name destination status } }'},
    )
    assert m_res.status_code == 200, m_res.text
    assert m_res.json()["data"]["createTrip"]["name"] == "GraphQL Hampi Escape"

    ai_gql = client.post(
        "/graphql",
        headers=traveller,
        json={"query": 'query { placeRecommendations(message: "Explore backwaters in Alappuzha for 2 days", groupSize: 2) { run_id provider agent_pipeline } }'},
    )
    assert ai_gql.status_code == 200, ai_gql.text
    assert len(ai_gql.json()["data"]["placeRecommendations"]["agent_pipeline"]) == 5


def test_cdc_outbox_events_observability_nosql_and_legacy_acl(client, db):
    traveller = sign_in(client)
    admin = sign_in(client, "admin")
    trip = client.post(
        "/api/v1/trips",
        headers=traveller,
        json={"name": "CDC Test Trip", "destination": "Jaipur", "expected_size": 3, "minimum_size": 2},
    )
    assert trip.status_code == 201

    # Verify transactional outbox row was created and flushed
    outbox_rows = db.query(OutboxEvent).filter_by(event_type="trip.created").all()
    assert outbox_rows and outbox_rows[-1].status == "published"

    events_res = client.get("/api/v1/system/events", headers=admin)
    assert events_res.status_code == 200
    assert any(e["event_type"] == "trip.created" for e in events_res.json()["events"])

    # SSE endpoint enforces token authentication
    assert client.get("/api/v1/events/stream").status_code == 401

    obs_res = client.get("/api/v1/system/observability", headers=admin)
    assert obs_res.status_code == 200
    obs = obs_res.json()
    assert obs["requests"]["total"] >= 1
    assert obs["nosql"]["total_documents"] >= 6
    assert obs["alerts"]

    metrics_res = client.get("/metrics")
    assert metrics_res.status_code == 200
    assert "tripsync_cache_hits_total" in metrics_res.text
    assert "tripsync_cdc_events_published_total" in metrics_res.text

    nosql_res = client.get("/api/v1/system/nosql", headers=admin)
    assert nosql_res.status_code == 200
    assert len(nosql_res.json()["place_knowledge_sample"]) >= 6

    legacy_res = client.get("/api/v1/legacy/availability?property_ref=PROP-MNR-101&start_date=2026-12-20", headers=traveller)
    assert legacy_res.status_code == 200
    assert legacy_res.json()["adapter"] == "legacy-java-acl-v1"
    assert legacy_res.json()["translated_payload"]["currency"] == "INR"
