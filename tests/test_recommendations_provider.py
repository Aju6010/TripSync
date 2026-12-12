import json

from app import recommendations


class FakeResponse:
    status=200
    def __init__(self,payload):self.payload=json.dumps(payload).encode("utf-8")
    def __enter__(self):return self
    def __exit__(self,*_):return False
    def read(self):return self.payload


def test_openai_compatible_provider_answers_travel_question_with_grounded_candidates(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY","unit-test-key")
    monkeypatch.setenv("LLM_BASE_URL","https://api.groq.com/openai/v1")
    monkeypatch.setenv("LLM_MODEL","test-free-model")
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    output={"summary":"For a monsoon visit, pack light rain protection and allow flexible indoor breaks.","recommendations":[{"id":"attraction:9","reason":"It matches the nature interest.","caveat":"The record does not confirm seasonal access."}]}
    captured={}
    def fake_urlopen(request,timeout):
        captured["url"]=request.full_url
        captured["headers"]=dict(request.header_items())
        captured["body"]=json.loads(request.data)
        captured["timeout"]=timeout
        return FakeResponse({"choices":[{"message":{"content":json.dumps(output)}}]})
    monkeypatch.setattr(recommendations,"urlopen",fake_urlopen)
    result=recommendations.generate_grounded_explanation(
        {"destination":"Munnar","interests":["nature"],"user_question":"What should I pack for a monsoon visit to Munnar?"},
        [{"id":"attraction:9","name":"Echo Falls","source":"OpenTripMap","facts":"natural; 1.2km from centre","internal_note":"do not send"}],
    )
    assert result=={"summary":output["summary"],"recommendations":output["recommendations"],"model":"test-free-model","engine":"Groq"}
    assert captured["url"]=="https://api.groq.com/openai/v1/chat/completions"
    assert captured["headers"]["Authorization"]=="Bearer unit-test-key"
    assert captured["body"]["model"]=="test-free-model"
    body_text=json.dumps(captured["body"])
    assert "What should I pack" in body_text
    assert "internal_note" not in body_text
    assert "account_profile" not in body_text


def test_model_can_answer_general_travel_question_without_catalogue_candidates(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY","free-router-key")
    monkeypatch.setenv("LLM_BASE_URL","https://openrouter.ai/api/v1")
    monkeypatch.setenv("LLM_MODEL","openrouter/free")
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    monkeypatch.setattr(recommendations,"urlopen",lambda *_args,**_kwargs: FakeResponse({"choices":[{"message":{"content":json.dumps({"summary":"Compare transport time, total cost and weather flexibility before the group votes.","recommendations":[]})}}]}))
    result=recommendations.generate_grounded_explanation({"user_question":"How should friends choose between two day trips?"},[])
    assert result and result["recommendations"]==[]
    assert "group votes" in result["summary"]
    assert result["engine"]=="OpenRouter"


def test_model_can_build_itinerary_from_only_supplied_place_ids(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "unit-test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("LLM_MODEL", "test-planner")
    output = {"days": [{"day": 1, "stops": [{"id": "attraction:7", "slot": "Morning"}], "pacing_note": "Keep the afternoon flexible."}]}
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        return FakeResponse({"choices": [{"message": {"content": json.dumps(output)}}]})

    monkeypatch.setattr(recommendations, "urlopen", fake_urlopen)
    result = recommendations.generate_grounded_itinerary(
        {"destination": "Munnar", "days": 2, "interests": ["nature"], "user_id": 123},
        [{"id": "attraction:7", "name": "Lake View", "facts": "OpenTripMap record", "private": "omit"}],
    )
    assert result == {"days": output["days"], "model": "test-planner", "engine": "Groq"}
    request_text = json.dumps(captured["body"])
    assert "attraction:7" in request_text
    assert "private" not in request_text
    assert "user_id" not in request_text


def test_itinerary_planner_rejects_model_places_not_in_candidates():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from app.agents import ItineraryPlannerAgent

    candidate = {
        "recommendation_id": "attraction:7",
        "recommendation_type": "attraction",
        "name": "Lake View",
        "match_score": 91,
    }
    plan = ItineraryPlannerAgent().run(
        {"days": 1},
        {"attractions": [candidate], "curated_places": [], "destinations": [], "properties": []},
        planner_fn=lambda *_: {
            "days": [{"day": 1, "stops": [
                {"id": "attraction:7", "slot": "Morning"},
                {"id": "made-up:place", "slot": "Afternoon"},
            ]}],
        },
    )
    assert [stop["recommendation_id"] for stop in plan[0]["stops"]] == ["attraction:7"]
    assert plan[0]["planner"] == "LLM"


def test_local_openai_compatible_model_needs_no_api_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY",raising=False)
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.setenv("LLM_BASE_URL","http://localhost:11434/v1")
    monkeypatch.setenv("LLM_MODEL","llama3.2")
    captured={}
    def fake_urlopen(request,timeout):
        captured["url"]=request.full_url
        captured["headers"]=dict(request.header_items())
        return FakeResponse({"choices":[{"message":{"content":json.dumps({"summary":"Compare total travel time and cost before the group votes.","recommendations":[]})}}]})
    monkeypatch.setattr(recommendations,"urlopen",fake_urlopen)
    result=recommendations.generate_grounded_explanation({"user_question":"How should our group choose?"},[])
    assert result and result["model"]=="llama3.2"
    assert result["engine"]=="OpenAI-compatible API"
    assert captured["url"]=="http://localhost:11434/v1/chat/completions"
    assert "Authorization" not in captured["headers"]


def test_custom_compatible_endpoint_requires_its_model_name(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY","test-key")
    monkeypatch.setenv("LLM_BASE_URL","https://api.groq.com/openai/v1")
    monkeypatch.delenv("LLM_MODEL",raising=False)
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    assert recommendations.llm_configuration() is None


def test_missing_provider_key_falls_back_without_external_call(monkeypatch):
    for key in ("LLM_API_KEY","OPENAI_API_KEY","GEMINI_API_KEY"):
        monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv("LLM_BASE_URL","https://openrouter.ai/api/v1")
    monkeypatch.setenv("LLM_MODEL","openrouter/free")
    monkeypatch.setattr(recommendations,"urlopen",lambda *_args,**_kwargs: (_ for _ in ()).throw(AssertionError("must not call without a key")))
    assert recommendations.generate_grounded_explanation({"destination":"Munnar"},[{"id":"destination:munnar"}]) is None


def test_provider_failure_falls_back_without_breaking_recommendations(monkeypatch):
    from urllib.error import URLError

    monkeypatch.setenv("LLM_API_KEY","unit-test-key")
    monkeypatch.setenv("LLM_BASE_URL","https://openrouter.ai/api/v1")
    monkeypatch.setenv("LLM_MODEL","openrouter/free")
    monkeypatch.setattr(recommendations,"urlopen",lambda *_args,**_kwargs: (_ for _ in ()).throw(URLError("offline")))
    assert recommendations.generate_grounded_explanation({"destination":"Munnar"},[{"id":"destination:munnar"}]) is None


def test_provider_links_require_https_and_an_exact_allowed_host():
    assert recommendations._safe_https("https://opentripmap.com/place/1", ("opentripmap.com",))
    assert recommendations._safe_https("http://opentripmap.com/place/1", ("opentripmap.com",)) == ""
    assert recommendations._safe_https("https://opentripmap.com.attacker.invalid/place/1", ("opentripmap.com",)) == ""
    assert recommendations._safe_https("https://user:pass@opentripmap.com/place/1", ("opentripmap.com",)) == ""
