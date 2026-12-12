"""Multi-agent AI orchestration pipeline for grounded place recommendations."""
from __future__ import annotations

import json
import math
import os
import re
import time
import uuid
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from .cache import CacheManager, cache as default_cache
from .events import EventStreamer, event_streamer as default_events
from .models import Attraction, Destination, utcnow
from .nosql import NoSQLStore, nosql_store as default_nosql
from .observability import ObservabilityStore, observability_store as default_obs, start_span
from .place_model import MODEL_NAME, place_relevance
from .recommendations import (
    destination_key,
    generate_grounded_explanation,
    generate_grounded_itinerary,
    llm_is_configured,
    sync_opentripmap,
)


DEFAULT_INTEREST_TERMS = {
    "nature", "wildlife", "heritage", "history", "culture", "food", "beach",
    "architecture", "adventure", "hiking", "trekking", "relaxation", "tea",
    "coffee", "water", "waterfalls", "family", "accessible", "markets",
    "photography", "backwaters", "hills", "forts", "quiet", "scenic",
}
MONTHS = ("January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December")
CANDIDATE_GROUPS = ("properties", "attractions", "destinations", "curated_places")


def _score_order(item: dict[str, Any]) -> tuple:
    score = item.get("match_score")
    return (score is None, -(score or 0), item["name"].casefold(), item["recommendation_id"])


def _plain_model_text(value: object, limit: int) -> str:
    return re.sub(r"\s+", " ", value).strip()[:limit] if isinstance(value, str) else ""


def generate_gemini_grounded_explanation(requirements: dict, candidates: list[dict]) -> dict | None:
    """Optional Gemini API explanation over supplied candidate facts only (if GEMINI_API_KEY is set)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or (not candidates and not requirements.get("user_question")):
        return None
    model = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
    safe_candidates = [
        {k: item.get(k) for k in ("id", "kind", "name", "destination", "facts", "source", "source_url") if k in item}
        for item in candidates[:20]
    ]
    prompt = (
        "You are TripSync's grounded place recommendation critic. Use ONLY supplied candidate IDs and facts. "
        "Never invent prices, hours, routes, or reviews. Return JSON with keys: "
        '{"summary": string, "recommendations": [{"id": string, "reason": string, "caveat": string}]}. '
        f"Input: {json.dumps({'requirements': requirements, 'candidates': safe_candidates}, ensure_ascii=False)}"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    request = Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("summary"), str) or not isinstance(parsed.get("recommendations"), list):
            return None
        return {"summary": parsed["summary"][:2000], "recommendations": parsed["recommendations"][:20], "model": model, "engine": "Gemini"}
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError):
        return None


class IntentParserAgent:
    """Agent 1: Extracts structured travel constraints, group size, budget, season, and interests."""

    name = "IntentParserAgent"
    role = "Constraint & Intent Extraction"

    def run(self, query: str, payload: dict[str, Any], known_places: list[Destination]) -> dict[str, Any]:
        destination = str(payload.get("destination") or "").strip()[:120]
        if not destination:
            for place in sorted(known_places, key=lambda item: len(item.name), reverse=True):
                aliases = {place.name, place.slug.replace("-", " ")}
                if any(re.search(rf"\b{re.escape(alias)}\b", query, re.I) for alias in aliases):
                    destination = place.name
                    break
        if not destination:
            match = re.search(
                r"\b(?i:in|around|near)\s+([A-Z][A-Za-z-]+(?:\s+[A-Z][A-Za-z-]+){0,3})(?=\s|[,.!?;]|$)",
                query,
            )
            if match and match.group(1) not in MONTHS:
                destination = match.group(1)[:120]

        people_match = re.search(r"(\d{1,3})\s*(?:people|guests|travellers|travelers|of us|friends)", query, re.I)
        people = int(people_match.group(1)) if people_match else int(payload.get("group_size") or 2)
        people = max(1, min(100, people))

        pool = bool(re.search(r"private[ -]pool", query, re.I)) or bool(payload.get("private_pool"))
        budget_person = re.search(r"₹\s*([\d,]+)\s*(?:per person|each|pp)\b", query, re.I)
        stays = pool or payload.get("max_nightly") is not None or bool(
            re.search(r"\b(?:stays?|hotels?|villas?|resorts?|homestays?|lodging|accommodation|hostels?)\b", query, re.I)
        )
        budget_match = re.search(r"(?:under|below|max(?:imum)?|budget(?: of)?)\s*(?:₹|rs\.?\s*)?([\d,]+)\b", query, re.I)
        if budget_match and budget_person and budget_match.span(1) == budget_person.span(1):
            budget_match = None
        max_price = (
            float(budget_match.group(1).replace(",", ""))
            if budget_match
            else (float(payload["max_nightly"]) if payload.get("max_nightly") is not None else None)
        )
        month_match = re.search(
            r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b",
            query,
            re.I,
        )
        month = month_match.group(1).capitalize() if month_match else (str(payload.get("month") or "Flexible").strip() or "Flexible")
        days_match = re.search(r"(\d+)\s*[- ]?day", query, re.I)
        days = int(days_match.group(1)) if days_match else int(payload.get("days") or 3)
        days = max(1, min(14, days))

        interest_terms = set(DEFAULT_INTEREST_TERMS)
        interest_terms |= {str(tag).casefold() for place in known_places for tag in (place.tags or [])}
        requested = {tag for tag in interest_terms if re.search(rf"\b{re.escape(tag)}\b", query, re.I)}
        if isinstance(payload.get("interests"), list):
            requested |= {value.strip().casefold()[:64] for value in payload["interests"][:20]
                          if isinstance(value, str) and value.strip()}

        return {
            "destination": destination or None,
            "group_size": people,
            "private_pool_required": pool,
            "max_nightly_budget_inr": max_price,
            "budget_per_person_inr": float(budget_person.group(1).replace(",", "")) if budget_person else payload.get("budget_per_person_inr"),
            "month": month,
            "days": days,
            "interests": sorted(requested),
            "focus": "stays" if stays else "places",
            "mode": "destination-known" if destination else "destination-unknown",
        }


class PlaceDiscoveryAgent:
    """Agent 2: Discovers places from SQL catalogue, NoSQL place_knowledge, partner stays, and OpenTripMap."""

    name = "PlaceDiscoveryAgent"
    role = "Multi-Source Place & Stay Discovery"

    def __init__(self, cache_mgr: CacheManager, nosql: NoSQLStore) -> None:
        self.cache = cache_mgr
        self.nosql = nosql

    def run(
        self,
        db: Session,
        requirements: dict[str, Any],
        places: list[Destination],
        rank_properties_fn: Callable[[Session, str, int, float | None, bool], list[dict[str, Any]]],
        budget_calc_fn: Callable[..., dict[str, Any]],
    ) -> dict[str, Any]:
        destination = requirements["destination"] or ""
        people = requirements["group_size"]
        max_price = requirements["max_nightly_budget_inr"]
        pool = requirements["private_pool_required"]
        month = requirements["month"]
        days = requirements["days"]
        requested_interests = set(requirements["interests"])

        tool_calls = ["parse_requirements", "search_destination_catalogue", "query_nosql_place_knowledge", "rank_recommendations"]
        if destination:
            tool_calls += ["search_partner_listings", "search_open_trip_map", "load_cached_attractions"]

        if destination:
            place_candidates = [p for p in places if p.name.casefold() == destination.casefold()]
        else:
            place_candidates = sorted(
                places,
                key=lambda p: (-len({str(tag).casefold() for tag in (p.tags or [])} & requested_interests), p.name.casefold()),
            )

        # Cache-aside lookup for destination knowledge cards
        cache_hit = False
        destination_cards: list[dict[str, Any]] = []
        hidden_gem_cards: list[dict[str, Any]] = []
        for p in place_candidates[:8]:
            estimate = budget_calc_fn(p.name, days, max(1, people), month)
            knowledge = (self.nosql.find_one("place_knowledge", {"destination_slug": p.slug})
                         or self.nosql.find_one("place_knowledge", {"name": p.name}) or {})
            tags = sorted({str(tag) for tag in (p.tags or []) if str(tag).casefold() in requested_interests})
            reasons = [
                f"{p.category} destination",
                *(["Matches your interest in " + ", ".join(tags)] if tags else []),
                *(["Best-season reference: " + p.best_season] if p.best_season else []),
                f"Indicative local sample budget: ₹{estimate['per_person']['low']:,}–₹{estimate['per_person']['high']:,} per person",
            ]
            destination_cards.append(
                {
                    "id": p.id,
                    "slug": p.slug,
                    "name": p.name,
                    "state": p.state,
                    "category": p.category,
                    "description": p.description,
                    "best_season": p.best_season,
                    "budget_range": p.budget_range,
                    "image": p.image,
                    "tags": p.tags or [],
                    "recommendation_type": "destination",
                    "recommendation_id": f"destination:{p.slug}",
                    "estimate": estimate,
                    "vibe_profiles": knowledge.get("vibe_profiles", []),
                    "peak_months": knowledge.get("peak_months", []),
                    "monsoon_months": knowledge.get("monsoon_months", []),
                    "local_tips": knowledge.get("local_tips", []),
                    "match_reasons": reasons,
                    "source": "TripSync curated reference + NoSQL knowledge",
                    "data_freshness": "Local destination profile; budget inputs are sample references, not live quotes",
                }
            )
            for idx, gem in enumerate(knowledge.get("hidden_gems", [])):
                hidden_gem_cards.append(
                    {
                        "id": f"{p.slug}-gem-{idx + 1}",
                        "recommendation_type": "curated_place",
                        "recommendation_id": f"place:{p.slug}:{idx + 1}",
                        "name": gem["name"],
                        "destination": p.name,
                        "state": p.state,
                        "best_window": gem.get("best_window", "Morning"),
                        "vibe": gem.get("vibe", "explore"),
                        "description": gem.get("note", ""),
                        "peak_months": knowledge.get("peak_months", []),
                        "monsoon_months": knowledge.get("monsoon_months", []),
                        "match_reasons": [
                            f"Curated place in {p.name} ({gem.get('vibe', 'explore')})",
                            f"Recommended window: {gem.get('best_window', 'Morning')}",
                        ],
                        "source": "TripSync NoSQL place_knowledge",
                        "data_freshness": "Curated local intelligence; confirm local access & weather before travelling",
                    }
                )

        properties_found = rank_properties_fn(db, destination, people, max_price, pool) if destination or requirements.get("focus") == "stays" else []
        property_cards = [
            {
                **p,
                "recommendation_type": "property",
                "recommendation_id": f"property:{p['id']}",
                "match_reasons": [
                    "Published partner listing" + (" in the requested destination" if destination else ""),
                    f"Capacity for {people} traveller(s)",
                    *(["Private pool is listed on this partner record"] if pool else []),
                    *([f"Listed starting rate at or below ₹{max_price:,.0f}"] if max_price is not None else []),
                    *(["Active partner offer is listed"] if p.get("offers") else []),
                ],
                "data_freshness": "Partner-provided starting rate; confirm dates, final price and terms directly",
            }
            for p in properties_found
        ]

        attraction_rows: list[Attraction] = []
        catalogue_status = "not_requested"
        if destination:
            attraction_rows, catalogue_status = sync_opentripmap(db, destination)
        attraction_cards: list[dict[str, Any]] = []
        for row in attraction_rows[:12]:
            kinds = [kind.replace("_", " ").strip() for kind in (row.kinds or "").split(",") if kind.strip()]
            distance = round(row.distance_m / 1000, 1) if row.distance_m else None
            reason = "OpenTripMap catalogue record" + (f" · {', '.join(kinds[:3])}" if kinds else "")
            if distance is not None:
                reason += f" · {distance:g} km from destination centre (straight-line catalogue distance)"
            attraction_cards.append(
                {
                    "id": row.id,
                    "recommendation_type": "attraction",
                    "recommendation_id": f"attraction:{row.id}",
                    "name": row.name,
                    "destination": row.destination_name,
                    "state": "",
                    "description": row.description or "The source has no description for this place. Confirm access and opening details before visiting.",
                    "kinds": row.kinds,
                    "distance_km": distance,
                    "source": row.source,
                    "source_url": row.source_url,
                    "image": row.image,
                    "match_reasons": [reason],
                    "data_freshness": "Cached OpenTripMap place record; opening hours, access and routes are not confirmed",
                }
            )

        # Record a discovery cache check for repeatable queries
        cache_key = f"{destination_key(destination)}:{people}:{max_price}:{pool}:{','.join(sorted(requested_interests))}"
        _, cache_meta = self.cache.get_or_set(
            "ai_places",
            cache_key,
            ttl_seconds=120,
            loader=lambda: {
                "dest_count": len(destination_cards),
                "prop_count": len(property_cards),
                "attr_count": len(attraction_cards),
                "gem_count": len(hidden_gem_cards),
            },
        )
        cache_hit = bool(cache_meta["hit"])

        return {
            "tool_calls": tool_calls,
            "properties": property_cards,
            "attractions": attraction_cards,
            "destinations": destination_cards,
            "curated_places": hidden_gem_cards,
            "catalogue_status": catalogue_status,
            "catalogue_record_count": len(attraction_rows),
            "cache_hit": cache_hit,
            "cache_backend": cache_meta["backend"],
        }


class GroupFitScoringAgent:
    """Agent 3: Ranks eligible catalogue candidates with semantic and evidenced criteria."""

    name = "GroupFitScoringAgent"
    role = "Semantic Relevance, Season, Budget & Capacity"
    _weights = {"interest_fit": 70, "season_fit": 12, "budget_fit": 12, "group_fit": 6}

    @staticmethod
    def _catalogue_text(item: dict[str, Any]) -> str:
        fields = ("name", "description", "kinds", "vibe", "category", "property_type",
                  "tags", "vibe_profiles", "amenities")
        return ". ".join(
            ", ".join(map(str, value)) if isinstance(value, list) else str(value)
            for field in fields if (value := item.get(field))
        )[:1400]

    @staticmethod
    def _positive_budget(value) -> float | None:
        try:
            amount = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return amount if math.isfinite(amount) and amount > 0 else None

    def _score_candidate(
        self, item: dict[str, Any], text: str, relevance: float | None, requirements: dict[str, Any],
        interest_terms: list[str], lexical_terms: set[str],
    ) -> dict[str, Any]:
        words = set(re.findall(r"\w+", text.casefold()))
        matches = [term for term in interest_terms if (tokens := set(re.findall(r"\w+", term))) and tokens <= words]
        lexical_fit = len(words & lexical_terms) / len(lexical_terms) if lexical_terms else None
        interest_fit = relevance
        if relevance is not None and interest_terms:
            interest_fit = .85 * relevance + .15 * len(matches) / len(interest_terms)
        elif relevance is None:
            interest_fit = len(matches) / len(interest_terms) if interest_terms else lexical_fit

        month = (requirements.get("month") or "Flexible").casefold()
        season_fit = None
        season_note = ""
        if month in {m.casefold() for m in item.get("peak_months", [])}:
            season_fit = 1.0
            season_note = f"{month.capitalize()} is within the area's listed peak season."
        elif month in {m.casefold() for m in item.get("monsoon_months", [])}:
            season_fit = .35
            season_note = f"{month.capitalize()} is within the area's listed monsoon period; check local conditions."

        budget_fit = group_fit = None
        budget_pp = self._positive_budget(requirements.get("budget_per_person_inr"))
        if item["recommendation_type"] == "property":
            cap = self._positive_budget(requirements.get("max_nightly_budget_inr"))
            price = item.get("price_from")
            if cap is not None and isinstance(price, (int, float)) and math.isfinite(price) and price >= 0:
                budget_fit = max(0.0, 1 - .5 * float(price) / cap) if price <= cap else 0.0
            capacity = item.get("capacity")
            if isinstance(capacity, int):
                group_fit = float(capacity >= requirements["group_size"])
        elif budget_pp and item.get("estimate"):
            likely = self._positive_budget(item["estimate"]["per_person"]["likely"])
            if likely:
                budget_fit = min(1.0, budget_pp / likely)

        fits = {"interest_fit": interest_fit, "season_fit": season_fit, "budget_fit": budget_fit, "group_fit": group_fit}
        weighted = [(fit, self._weights[key]) for key, fit in fits.items() if fit is not None]
        score = round(100 * sum(fit * weight for fit, weight in weighted) / sum(weight for _, weight in weighted)) if weighted else None
        return {
            **item,
            "match_score": score,
            "season_advisory": season_note,
            "score_breakdown": {key: round(fit * 100) for key, fit in fits.items() if fit is not None},
            "match_reasons": [*(item.get("match_reasons") or []),
                              *(["Catalogue mentions " + ", ".join(matches)] if matches else [])],
        }

    def run(self, requirements: dict[str, Any], discovery: dict[str, Any], query: str = "") -> dict[str, Any]:
        candidates = [item for group in CANDIDATE_GROUPS for item in discovery[group]]
        documents = [self._catalogue_text(item) for item in candidates]
        interest_terms = requirements.get("interests") or []
        intent = " ".join([query, " ".join(interest_terms)]).strip()
        similarities = place_relevance(intent, documents)
        if similarities is not None and (len(similarities) != len(candidates) or not all(
            math.isfinite(value) and 0 <= value <= 1 for value in similarities
        )):
            similarities = None
        lexical_terms = set(re.findall(r"\b[a-z]{3,}\b", query.casefold())) - {
            "suggest", "recommend", "find", "best", "some", "places", "place", "trip", "travel", "for", "with",
            "want", "like", "and", "the", "our", "looking", "around", "what", "where", "can", "that", "are",
        }
        scored = {group: [] for group in CANDIDATE_GROUPS}
        group_names = {"property": "properties", "attraction": "attractions",
                       "destination": "destinations", "curated_place": "curated_places"}
        for index, (item, text) in enumerate(zip(candidates, documents, strict=True)):
            result = self._score_candidate(
                item, text, similarities[index] if similarities is not None else None, requirements, interest_terms, lexical_terms,
            )
            scored[group_names[item["recommendation_type"]]].append(result)
        for group in CANDIDATE_GROUPS:
            scored[group].sort(key=_score_order)
        return {**scored, "scoring_model": MODEL_NAME if similarities is not None else None,
                "scoring_provider": f"{MODEL_NAME} · local semantic model" if similarities is not None else "Catalogue rules"}


class ItineraryPlannerAgent:
    """Agent 4: Uses an LLM to sequence grounded places, with a local fallback."""

    name = "ItineraryPlannerAgent"
    role = "Day-by-Day Place Sequence Synthesis"

    def run(
        self,
        requirements: dict[str, Any],
        scored: dict[str, Any],
        planner_fn: Callable[[dict, list[dict]], dict | None] | None = None,
    ) -> list[dict[str, Any]]:
        days = min(5, max(1, int(requirements.get("days") or 3)))
        places = sorted(scored["attractions"] + scored["curated_places"] + scored["destinations"], key=_score_order)
        preferred = requirements.get("destination") or ""
        if not preferred and places:
            preferred = places[0].get("destination") or places[0]["name"]
        places_pool = [
            item for item in places if not item.get("destination") or item["destination"].casefold() == preferred.casefold()
        ]
        points_of_interest = [item for item in places_pool if item.get("recommendation_type") != "destination"]
        places_pool = points_of_interest or [item for item in places_pool if item["name"].casefold() == preferred.casefold()]
        if not places_pool:
            return []

        top_stay = next((item["name"] for item in scored["properties"]
                         if item.get("destination", "").casefold() == preferred.casefold()), "Stay to be confirmed")
        by_id = {item["recommendation_id"]: item for item in places_pool[:30]}
        planner = planner_fn or generate_grounded_itinerary
        facts = [
            {
                "id": item["recommendation_id"],
                "kind": item.get("recommendation_type", ""),
                "name": item.get("name", ""),
                "destination": item.get("destination") or item.get("state") or "",
                "facts": "; ".join(
                    [
                        *(item.get("match_reasons") or []),
                        str(item.get("description") or ""),
                        *((item.get("kinds") or "").split(",")[:5] if isinstance(item.get("kinds"), str) else []),
                    ]
                )[:1000],
            }
            for item in places_pool[:30]
        ]
        model_plan = planner(requirements, facts)
        if isinstance(model_plan, dict) and isinstance(model_plan.get("days"), list):
            llm_plan: list[dict[str, Any]] = []
            used_ids: set[str] = set()
            valid_slots = {"Morning", "Afternoon", "Evening"}
            for day in model_plan["days"]:
                if not isinstance(day, dict):
                    continue
                try:
                    day_number = int(day.get("day"))
                except (TypeError, ValueError):
                    continue
                if not 1 <= day_number <= days:
                    continue
                stops = []
                for suggestion in day.get("stops", [])[:2] if isinstance(day.get("stops"), list) else []:
                    if not isinstance(suggestion, dict):
                        continue
                    recommendation_id = str(suggestion.get("id", ""))
                    pick = by_id.get(recommendation_id)
                    slot = suggestion.get("slot")
                    if not pick or recommendation_id in used_ids or slot not in valid_slots:
                        continue
                    used_ids.add(recommendation_id)
                    stops.append(
                        {
                            "slot": slot,
                            "place_name": pick["name"],
                            "recommendation_id": recommendation_id,
                            "vibe": pick.get("vibe") or pick.get("category") or "sightseeing",
                            "recommended_window": pick.get("best_window")
                            or ("08:30–12:00" if slot == "Morning" else "14:30–17:30"),
                            "match_score": pick.get("match_score"),
                        }
                    )
                if stops:
                    llm_plan.append(
                        {
                            "day": day_number,
                            "base_stay": top_stay,
                            "stops": stops,
                            "pacing_note": _plain_model_text(day.get("pacing_note"), 240)
                            or "A relaxed day with time to enjoy each stop.",
                            "planner": "LLM",
                        }
                    )
            if llm_plan:
                return sorted(llm_plan, key=lambda item: item["day"])

        slots = ["Morning", "Afternoon", "Evening"]
        plan: list[dict[str, Any]] = []
        cursor = 0
        for day_idx in range(1, days + 1):
            activities = []
            for slot in slots[:2]:
                if cursor < len(places_pool):
                    pick = places_pool[cursor]
                    cursor += 1
                    activities.append(
                        {
                            "slot": slot,
                            "place_name": pick["name"],
                            "recommendation_id": pick["recommendation_id"],
                            "vibe": pick.get("vibe") or pick.get("category") or "sightseeing",
                            "recommended_window": pick.get("best_window") or ("08:30–12:00" if slot == "Morning" else "14:30–17:30"),
                            "match_score": pick.get("match_score"),
                        }
                    )
            if not activities:
                break
            plan.append(
                {
                    "day": day_idx,
                    "base_stay": top_stay,
                    "stops": activities,
                    "pacing_note": "Balanced morning exploration with unhurried afternoon transit.",
                    "planner": scored.get("scoring_model") or "Local rules",
                }
            )
        return plan


class GroundedCriticAgent:
    """Agent 5: Validates candidate grounding, enforces caveats, and runs optional LLM explainer."""

    name = "GroundedCriticAgent"
    role = "Grounding Verification & Explanation"

    def run(
        self,
        requirements: dict[str, Any],
        scored: dict[str, Any],
        discovery: dict[str, Any],
        grounded_explainer: Callable[[dict, list[dict]], dict | None] | None = None,
    ) -> dict[str, Any]:
        stays_requested = requirements.get("focus") == "stays"
        visits = scored["attractions"] + scored["curated_places"]
        if stays_requested:
            options = scored["properties"]
        elif requirements.get("destination") and visits:
            options = visits
        else:
            options = visits + scored["destinations"]
        candidate_cards = sorted(options, key=_score_order)
        facts = [
            {
                "id": item["recommendation_id"],
                "kind": item["recommendation_type"],
                "name": item["name"],
                "destination": item.get("destination") or item.get("state"),
                "facts": "; ".join([*(item.get("match_reasons") or []), item.get("description", "")])[:1600],
                "source": item.get("source", ""),
                "source_url": item.get("source_url", ""),
            }
            for item in candidate_cards[:20]
        ]

        explainer = grounded_explainer or generate_grounded_explanation
        model_requirements = {**requirements, "user_question": str(requirements.get("user_question") or "")[:1500]}
        model_result = explainer(model_requirements, facts)
        if not model_result and not os.getenv("LLM_API_KEY") and not os.getenv("OPENAI_API_KEY") and os.getenv("GEMINI_API_KEY"):
            model_result = generate_gemini_grounded_explanation(model_requirements, facts)

        destination = requirements["destination"] or ""
        requested_interests = requirements["interests"]
        catalogue_status = discovery["catalogue_status"]

        if model_result:
            by_id = {item["recommendation_id"]: item for item in candidate_cards[:20]}
            seen: set[str] = set()
            for suggestion in model_result["recommendations"]:
                if not isinstance(suggestion, dict):
                    continue
                item = by_id.get(str(suggestion.get("id", "")))
                if not item or item["recommendation_id"] in seen:
                    continue
                reason = _plain_model_text(suggestion.get("reason"), 700)
                caveat = _plain_model_text(suggestion.get("caveat"), 500)
                item["match_reasons"] = [*(item.get("match_reasons") or []),
                                         *(text for text in (reason, caveat) if text)]
                seen.add(item["recommendation_id"])
            explanation = _plain_model_text(model_result["summary"], 2000) or "See the ranked catalogue matches for your request."
            engine_label = model_result.get("engine", "LLM")
            provider = f"{engine_label} · {model_result['model']} · grounded in catalogue records"
            used_llm = True
        else:
            if stays_requested:
                explanation = (
                    f"I applied your stay filters{' in ' + destination if destination else ''}, then ranked eligible listings. "
                    if candidate_cards else "No listing in the current catalogue met your stay filters. I did not relax them. "
                )
            else:
                explanation = (
                    f"I ranked recorded places{' in ' + destination if destination else ''} for your prompt. "
                    if candidate_cards else "No matching places were found in the available catalogue. "
                )
            if candidate_cards:
                explanation += "Top suggestions: " + ", ".join(card["name"] for card in candidate_cards[:3]) + ". "
            if requested_interests:
                explanation += f"The strongest requested interest tags are {', '.join(requested_interests)}. "
            if scored["attractions"]:
                explanation += f"I found {len(scored['attractions'])} nearby place records; each card shows its source category and straight-line distance when available. "
            elif destination and catalogue_status in ("not_configured", "cached_no_key"):
                explanation += "Live attraction lookup is not configured, so I am not claiming live nearby-place results. "
            if scored["curated_places"]:
                explanation += f"The discovery agent also surfaced {len(scored['curated_places'])} curated local places from NoSQL place intelligence. "
            explanation += "Confirm prices, opening hours, routes and availability with providers before travelling."
            provider = scored["scoring_provider"] if scored["scoring_model"] else "Deterministic local ranking"
            used_llm = False

        if catalogue_status == "temporarily_unavailable":
            explanation += " The live place catalogue is unavailable right now; any attraction cards shown are cached records."

        limitations: list[str] = []
        if not scored["scoring_model"]:
            limitations.append("Local semantic model not used for this request; scores use available catalogue attributes.")
        if not llm_is_configured():
            limitations.append("No hosted LLM is configured for open-ended travel advice.")
        if not os.getenv("OPENTRIPMAP_API_KEY"):
            limitations.append("OPENTRIPMAP_API_KEY is not configured; only cached attraction records can be used.")
        limitations.extend(
            [
                "Partner listings are not live inventory; reconfirm rates and availability.",
                "No live directions, road travel time, booking or weather service is connected.",
            ]
        )

        return {
            "recommendations": candidate_cards,
            "explanation": explanation,
            "provider": provider,
            "used_llm": used_llm,
            "limitations": limitations,
        }


class PlaceRecommendationOrchestrator:
    """Coordinates all 5 specialized AI place recommendation agents with tracing, NoSQL & CDC."""

    def __init__(
        self,
        cache_mgr: CacheManager | None = None,
        nosql: NoSQLStore | None = None,
        events: EventStreamer | None = None,
        obs: ObservabilityStore | None = None,
    ) -> None:
        self.cache = cache_mgr or default_cache
        self.nosql = nosql or default_nosql
        self.events = events or default_events
        self.obs = obs or default_obs
        self.intent_agent = IntentParserAgent()
        self.discovery_agent = PlaceDiscoveryAgent(self.cache, self.nosql)
        self.scoring_agent = GroupFitScoringAgent()
        self.itinerary_agent = ItineraryPlannerAgent()
        self.critic_agent = GroundedCriticAgent()

    def recommend(
        self,
        *,
        db: Session,
        user_id: int,
        query: str,
        payload: dict[str, Any],
        rank_properties_fn: Callable[[Session, str, int, float | None, bool], list[dict[str, Any]]],
        budget_calc_fn: Callable[..., dict[str, Any]],
        grounded_explainer: Callable[[dict, list[dict]], dict | None] | None = None,
    ) -> dict[str, Any]:
        run_id = f"run_{uuid.uuid4().hex[:12]}"
        traces: list[dict[str, Any]] = []
        places = db.query(Destination).all()

        with start_span("agents.place_recommendation"):
            t0 = time.perf_counter()
            with start_span("agent.intent_parser"):
                requirements = self.intent_agent.run(query, payload, places)
            traces.append(
                {
                    "agent": self.intent_agent.name,
                    "role": self.intent_agent.role,
                    "status": "completed",
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "summary": f"Parsed mode={requirements['mode']}, destination={requirements['destination'] or 'open'}, group={requirements['group_size']}, days={requirements['days']}",
                }
            )

            t1 = time.perf_counter()
            with start_span("agent.place_discovery"):
                discovery = self.discovery_agent.run(db, requirements, places, rank_properties_fn, budget_calc_fn)
            traces.append(
                {
                    "agent": self.discovery_agent.name,
                    "role": self.discovery_agent.role,
                    "status": "completed",
                    "duration_ms": round((time.perf_counter() - t1) * 1000, 2),
                    "summary": f"Found {len(discovery['destinations'])} destinations, {len(discovery['curated_places'])} curated places, {len(discovery['attractions'])} POIs, {len(discovery['properties'])} stays (cache_hit={discovery['cache_hit']})",
                }
            )

            t2 = time.perf_counter()
            with start_span("agent.group_fit_scoring"):
                scored = self.scoring_agent.run(requirements, discovery, query)
            traces.append(
                {
                    "agent": self.scoring_agent.name,
                    "role": self.scoring_agent.role,
                    "status": "completed",
                    "duration_ms": round((time.perf_counter() - t2) * 1000, 2),
                    "summary": f"Ranked candidates with {scored['scoring_provider']} and available trip criteria",
                }
            )

            t3 = time.perf_counter()
            with start_span("agent.itinerary_planner"):
                day_plan = self.itinerary_agent.run(requirements, scored)
            traces.append(
                {
                    "agent": self.itinerary_agent.name,
                    "role": self.itinerary_agent.role,
                    "status": "completed",
                    "duration_ms": round((time.perf_counter() - t3) * 1000, 2),
                    "summary": (
                        f"Built a {len(day_plan)}-day place sequence with "
                        f"{day_plan[0].get('planner', 'local rules') if day_plan else 'no available place records'}"
                    ),
                }
            )

            t4 = time.perf_counter()
            with start_span("agent.grounded_critic"):
                critic = self.critic_agent.run({**requirements, "user_question": query}, scored, discovery, grounded_explainer=grounded_explainer)
            traces.append(
                {
                    "agent": self.critic_agent.name,
                    "role": self.critic_agent.role,
                    "status": "completed",
                    "duration_ms": round((time.perf_counter() - t4) * 1000, 2),
                    "summary": f"Verified candidate grounding via {critic['provider']}",
                }
            )

        self.obs.record_agent_run(used_llm=critic["used_llm"])

        candidate_cards = critic["recommendations"]
        run_doc = {
            "run_id": run_id,
            "user_id": user_id,
            "query": query,
            "requirements": requirements,
            "agent_traces": traces,
            "top_recommendations": [
                {"id": c["recommendation_id"], "name": c["name"], "score": c.get("match_score")}
                for c in candidate_cards[:6]
            ],
            "curated_places": scored["curated_places"][:8],
            "day_plan": day_plan,
            "itinerary_provider": day_plan[0].get("planner", "Local rules") if day_plan else "No place records",
            "provider": critic["provider"],
            "scoring_provider": scored["scoring_provider"],
            "scoring_model": scored["scoring_model"],
            "created_at": utcnow().isoformat(),
        }
        self.nosql.insert_one("agent_runs", run_doc)
        self.events.emit_in_tx(
            db,
            topic="ai-agent-events",
            event_type="ai.place_recommendations.generated",
            aggregate_type="agent_run",
            aggregate_id=run_id,
            actor_id=user_id,
            payload={
                "destination": requirements["destination"],
                "candidates": len(candidate_cards),
                "curated_places": len(scored["curated_places"]),
                "cache_hit": discovery["cache_hit"],
            },
        )

        return {
            "run_id": run_id,
            "nosql_collection": "agent_runs",
            "mode": requirements["mode"],
            "requirements": requirements,
            "tool_calls": discovery["tool_calls"],
            "agent_pipeline": [t["agent"] for t in traces],
            "agent_traces": traces,
            "properties": scored["properties"],
            "attractions": scored["attractions"],
            "destinations": scored["destinations"],
            "curated_places": scored["curated_places"][:9],
            "day_plan": day_plan,
            "itinerary_provider": day_plan[0].get("planner", "Local rules") if day_plan else "No place records",
            "recommendations": candidate_cards,
            "explanation": critic["explanation"],
            "provider": critic["provider"],
            "scoring_provider": scored["scoring_provider"],
            "scoring_model": scored["scoring_model"],
            "llm_configured": llm_is_configured(),
            "catalogue_provider": "OpenTripMap" if discovery["catalogue_status"] in ("live", "cached", "temporarily_unavailable") else None,
            "catalogue_status": discovery["catalogue_status"],
            "catalogue_record_count": discovery["catalogue_record_count"],
            "cache_hit": discovery["cache_hit"],
            "cache_backend": discovery["cache_backend"],
            "limitations": critic["limitations"],
        }


place_orchestrator = PlaceRecommendationOrchestrator()
