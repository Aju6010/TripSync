import pytest

from app import agents, place_model
from conftest import sign_in


def test_ranking_reacts_to_prompt_and_prioritizes_real_place_records(client, monkeypatch):
    def evidence(query, documents):
        preference = "Estate Coffee Tasting Walk" if query.startswith("Coffee") else "Dubare Elephant Camp"
        return [.86 if doc.startswith(preference) else .25 for doc in documents]

    monkeypatch.setattr(agents, "place_relevance", evidence)
    headers = sign_in(client)
    coffee = client.post("/api/v1/ai/concierge", json={"message": "Coffee tasting at an estate in Coorg"}, headers=headers).json()
    wildlife = client.post("/api/v1/ai/agents/place-recommendations", json={"message": "Elephant and wildlife visits in Coorg"}, headers=headers).json()
    coffee_cards = coffee["recommendations"]
    wildlife_cards = wildlife["recommendations"]
    assert coffee["scoring_model"] == wildlife["scoring_model"] == place_model.MODEL_NAME
    assert coffee_cards[0]["recommendation_type"] == "curated_place"
    assert coffee_cards[0]["name"] == "Estate Coffee Tasting Walk"
    assert wildlife_cards[0]["name"] == "Dubare Elephant Camp & Riverbank"
    for cards in (coffee_cards, wildlife_cards):
        scores = [item["match_score"] for item in cards]
        assert scores == sorted(scores, reverse=True)
        assert len(set(scores)) > 1
        assert all(item["source"] for item in cards)
    assert coffee["day_plan"][0]["stops"][0]["place_name"] == coffee_cards[0]["name"]


def test_stay_intent_never_relaxes_eligibility_to_find_higher_scoring_stays(client, monkeypatch):
    monkeypatch.setattr(agents, "place_relevance", lambda query, docs: [.99] * len(docs))
    headers = sign_in(client)
    path = "/api/v1/ai/agents/place-recommendations"
    first = client.post(path, headers=headers, json={
        "message": "Find a private pool villa in Munnar for 6 people under ₹8000 per night",
    }).json()
    assert first["recommendations"]
    assert all(item["recommendation_type"] == "property" and item["private_pool"]
               and item["capacity"] >= 6 and item["price_from"] <= 8000 for item in first["recommendations"])
    second = client.post(path, headers=headers, json={
        "message": "Find a private pool villa in Munnar for 6 people under ₹100 per night",
    }).json()
    assert second["recommendations"] == second["properties"] == []
    assert "I did not relax them" in second["explanation"]


def test_no_score_is_invented_when_nothing_can_be_compared(monkeypatch):
    monkeypatch.setattr(agents, "place_relevance", lambda *_: None)
    ranker = agents.GroupFitScoringAgent()
    result = ranker.run(
        {"group_size": 2, "month": "Flexible", "interests": []},
        {"properties": [], "attractions": [], "destinations": [], "curated_places": [
            {"name": "Sample place", "recommendation_id": "place:sample:1", "recommendation_type": "curated_place"},
        ]},
        query="Recommend places",
    )
    assert result["scoring_model"] is None
    assert result["curated_places"][0]["match_score"] is None
    assert result["curated_places"][0]["score_breakdown"] == {}


def test_installed_model_prefers_semantically_related_places(monkeypatch):
    monkeypatch.setenv("PLACE_MODEL_ENABLED", "true")
    monkeypatch.delenv("PLACE_MODEL_DIR", raising=False)
    if not all((place_model.model_directory() / name.rsplit("/", 1)[-1]).is_file() for name in place_model.MODEL_FILES):
        pytest.skip("Run scripts/setup_place_model.py to exercise the real encoder.")
    result = place_model.place_relevance("a guided coffee tasting and plantation walk", [
        "Arabica coffee estate tasting and farm tour", "a sunrise jeep wildlife safari", "a boat ride on tropical canals",
    ])
    assert result is not None and 0 <= min(result) < result[0] <= 1
    assert result[0] == max(result)
