"""Grounded travel catalogue lookup and optional live model explanations."""
from __future__ import annotations

import html
import json
import os
import re
from datetime import timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from .models import Attraction, AttractionSync, utcnow

OPEN_TRIP_MAP = "https://api.opentripmap.com/0.1/en/places"
SYNC_TTL = timedelta(days=30)
ERROR_TTL = timedelta(minutes=10)


def destination_key(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).casefold()


def _get_json(url: str, timeout: float = 5) -> object:
    request = Request(url, headers={"User-Agent": "TripSync/1.0 (travel-recommendations; contact: configure-in-app)"})
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"Catalogue provider returned HTTP {response.status}.")
        return json.loads(response.read().decode("utf-8"))


def _plain_text(value: object, limit: int = 4000) -> str:
    if not isinstance(value, str):
        return ""
    return html.unescape(re.sub(r"<[^>]*>", " ", value)).strip()[:limit]


def _safe_https(value: object, allowed_hosts: tuple[str, ...] = ()) -> str:
    if not isinstance(value, str):
        return ""
    parsed = urlparse(value)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not hostname or parsed.username or parsed.password:
        return ""
    if allowed_hosts and not any(hostname == host or hostname.endswith("." + host) for host in allowed_hosts):
        return ""
    return value[:500]


def _sync_rows(db: Session, key: str) -> list[Attraction]:
    return (db.query(Attraction).filter_by(destination_key=key)
            .order_by(Attraction.distance_m.asc(), Attraction.name.asc()).limit(100).all())


def sync_opentripmap(db: Session, name: str) -> tuple[list[Attraction], str]:
    """Fetch and cache up to 60 real POIs for a destination; never fails the concierge."""
    key = destination_key(name)
    rows = _sync_rows(db, key)
    api_key = os.getenv("OPENTRIPMAP_API_KEY", "").strip()
    if not api_key:
        return rows, "not_configured" if not rows else "cached_no_key"

    now = utcnow()
    sync = db.query(AttractionSync).filter_by(destination_key=key).first()
    if sync and sync.last_checked_at:
        checked = sync.last_checked_at
        if checked.tzinfo is None:
            checked = checked.replace(tzinfo=timezone.utc)
        ttl = SYNC_TTL if sync.status == "ok" else ERROR_TTL
        if now - checked < ttl:
            return rows, "cached" if sync.status == "ok" else "temporarily_unavailable"

    def mark(status: str, count: int = 0) -> None:
        nonlocal sync
        if not sync:
            sync = AttractionSync(destination_key=key, destination_name=name[:180])
            db.add(sync)
        sync.destination_name = name[:180]
        sync.last_checked_at = now
        sync.status = status
        sync.record_count = count
        if status == "ok":
            sync.last_success_at = now

    try:
        geoname_url = f"{OPEN_TRIP_MAP}/geoname?{urlencode({'name': name, 'country': 'IN', 'apikey': api_key})}"
        geoname = _get_json(geoname_url)
        if not isinstance(geoname, dict) or geoname.get("status") != "OK":
            mark("empty", 0)
            db.flush()
            return rows, "no_results"
        lat, lon = float(geoname["lat"]), float(geoname["lon"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("The catalogue returned invalid coordinates.")
        params = {"radius": 30000, "lon": lon, "lat": lat, "rate": 2, "format": "json", "limit": 60, "apikey": api_key}
        raw = _get_json(f"{OPEN_TRIP_MAP}/radius?{urlencode(params)}")
        if not isinstance(raw, list):
            raise ValueError("The catalogue returned an unexpected place list.")

        points: list[dict] = []
        seen: set[str] = set()
        for item in raw[:60]:
            if not isinstance(item, dict):
                continue
            xid = str(item.get("xid", "")).strip()[:80]
            title = _plain_text(item.get("name"), 240)
            if not xid or not title or xid in seen:
                continue
            seen.add(xid)
            point = item.get("point") if isinstance(item.get("point"), dict) else {}
            geometry = item.get("geometry") if isinstance(item.get("geometry"), dict) else {}
            coords = geometry.get("coordinates", [])
            point_lat = point.get("lat")
            point_lon = point.get("lon")
            if (point_lat is None or point_lon is None) and isinstance(coords, list) and len(coords) >= 2:
                point_lon, point_lat = coords[0], coords[1]
            try:
                point_lat = float(point_lat) if point_lat is not None else None
                point_lon = float(point_lon) if point_lon is not None else None
                distance = max(0, int(float(item.get("dist", 0))))
            except (TypeError, ValueError):
                point_lat = point_lon = None
                distance = 0
            points.append({"xid": xid, "name": title, "kinds": _plain_text(item.get("kinds", item.get("kind", "")), 500),
                           "latitude": point_lat, "longitude": point_lon, "distance_m": distance,
                           "wikidata": str(item.get("wikidata", ""))[:40], "osm": str(item.get("osm", ""))[:80]})

        existing = {row.xid: row for row in db.query(Attraction).filter(Attraction.destination_key == key, Attraction.xid.in_([x["xid"] for x in points])).all()} if points else {}
        for point in points:
            row = existing.get(point["xid"])
            if row is None:
                row = Attraction(destination_key=key, destination_name=name[:180], xid=point["xid"], name=point["name"])
                db.add(row)
            row.destination_key = key
            row.destination_name = name[:180]
            row.name = point["name"]
            row.kinds = point["kinds"]
            row.latitude = point["latitude"]
            row.longitude = point["longitude"]
            row.distance_m = point["distance_m"]
            row.source = "OpenTripMap"
            row.updated_at = now
            row.wikipedia = point["wikidata"]
            row.source_url = (f"https://www.wikidata.org/wiki/{point['wikidata']}" if point["wikidata"] else
                              f"https://www.openstreetmap.org/{point['osm']}" if re.fullmatch(r"(node|way|relation)/\d+", point["osm"]) else "")

        db.flush()
        # Details are fetched only for the eight closest records and only when the
        # cached row lacks a description; the remaining nearby results stay searchable.
        for point in sorted(points, key=lambda item: item["distance_m"])[:8]:
            row = existing.get(point["xid"])
            if row is None:
                row = db.query(Attraction).filter_by(destination_key=key,xid=point["xid"]).first()
            if not row or row.description:
                continue
            try:
                details = _get_json(f"{OPEN_TRIP_MAP}/xid/{quote(point['xid'], safe='')}?{urlencode({'apikey': api_key})}", timeout=3)
            except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError):
                continue
            if not isinstance(details, dict):
                continue
            extracts = details.get("wikipedia_extracts") if isinstance(details.get("wikipedia_extracts"), dict) else {}
            info = details.get("info") if isinstance(details.get("info"), dict) else {}
            row.description = _plain_text(extracts.get("text") or info.get("descr"), 4000)
            row.wikipedia = str(details.get("wikipedia", row.wikipedia or ""))[:500]
            row.source_url = _safe_https(details.get("otm"), ("opentripmap.com",)) or row.source_url
            preview = details.get("preview") if isinstance(details.get("preview"), dict) else {}
            row.image = _safe_https(preview.get("source"))

        mark("ok", len(points))
        db.flush()
        return _sync_rows(db, key), "live" if points else "no_results"
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError, RuntimeError, json.JSONDecodeError):
        mark("error", len(rows))
        db.flush()
        return rows, "temporarily_unavailable"


RECOMMENDATION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "recommendations"],
    "properties": {
        "summary": {"type": "string"},
        "recommendations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "reason", "caveat"],
                "properties": {"id": {"type": "string"}, "reason": {"type": "string"}, "caveat": {"type": "string"}},
            },
        },
    },
}


def llm_configuration() -> dict | None:
    """Resolve a generic OpenAI-compatible provider, legacy OpenAI, or local server."""
    key = os.getenv("LLM_API_KEY", "").strip()
    base = os.getenv("LLM_BASE_URL", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    if key:
        base = base or "https://openrouter.ai/api/v1"
        if not model:
            model = "openrouter/free" if (urlparse(base).hostname or "").lower().endswith("openrouter.ai") else ""
    elif base:
        parsed = urlparse(base)
        if parsed.hostname in ("localhost", "127.0.0.1", "::1"):
            model = model or "llama3.2"
            key = ""
        elif os.getenv("OPENAI_API_KEY", "").strip():
            key = os.getenv("OPENAI_API_KEY", "").strip()
            model = (model or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()
        else:
            base = ""
    elif os.getenv("OPENAI_API_KEY", "").strip():
        key = os.getenv("OPENAI_API_KEY", "").strip()
        base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
        model = (os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL") or "gpt-4o-mini").strip()
    if not base or not model:
        return None
    parsed = urlparse(base)
    host = (parsed.hostname or "").lower()
    local = host in ("localhost", "127.0.0.1", "::1")
    if parsed.scheme != "https" and not (local and parsed.scheme == "http"):
        return None
    if not host or parsed.username or parsed.password or parsed.query or parsed.fragment:
        return None
    if not key and not local:
        return None
    provider = os.getenv("LLM_PROVIDER", "").strip()
    if not provider:
        provider = "OpenRouter" if host.endswith("openrouter.ai") else "Groq" if host == "api.groq.com" else "OpenAI-compatible API"
    return {"api_key": key, "base_url": base.rstrip("/"), "model": model, "provider": provider}


def llm_is_configured() -> bool:
    return llm_configuration() is not None or bool(os.getenv("GEMINI_API_KEY", "").strip())


def generate_grounded_explanation(requirements: dict, candidates: list[dict]) -> dict | None:
    """Answer the current travel question and explain only supplied recommendation candidates."""
    config = llm_configuration()
    question = requirements.get("user_question") if isinstance(requirements.get("user_question"), str) else ""
    if not config or (not candidates and not question):
        return None
    safe_candidates = [{key: item.get(key) for key in ("id", "kind", "name", "destination", "facts", "source", "source_url") if key in item}
                       for item in candidates[:20]]
    safe_requirements = {key: value for key, value in requirements.items() if key != "user_question"}
    body = {
        "model": config["model"],
        "temperature": 0.2,
        "max_tokens": 1200,
        "messages": [
            {"role": "system", "content": "You are TripSync's travel planning assistant. Answer the user's current travel question directly, including broad travel planning suggestions. Use supplied catalogue facts for claims about the listed places; never invent candidate IDs, prices, routes, opening hours, availability, safety, or reviews. You may give general travel guidance, clearly framed as general guidance rather than live or verified data. For recommendations, use only supplied candidate IDs, explain the fit and trade-offs, and include a caveat when data is missing. Return one JSON object with keys summary (string) and recommendations (array of objects with id, reason, caveat). Do not include markdown fences or hidden chain-of-thought."},
            {"role": "user", "content": json.dumps({"question": question[:1500], "requirements": safe_requirements, "candidates": safe_candidates, "required_output": RECOMMENDATION_SCHEMA}, ensure_ascii=False)},
        ],
    }
    endpoint = config["base_url"] if config["base_url"].endswith("/chat/completions") else config["base_url"] + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if config["api_key"]:
        headers["Authorization"] = f"Bearer {config['api_key']}"
    request = Request(endpoint, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=25) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(result, dict):
        return None
    choices = result.get("choices") if isinstance(result.get("choices"), list) else []
    message = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
    content = message.get("content", "") if isinstance(message, dict) else ""
    text = "".join(block.get("text", "") for block in content if isinstance(block, dict)) if isinstance(content, list) else content
    if not isinstance(text, str):
        return None
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("summary"), str) or not isinstance(parsed.get("recommendations"), list):
        return None
    return {"summary": parsed["summary"][:2000], "recommendations": parsed["recommendations"][:20], "model": config["model"], "engine": config["provider"]}


def generate_grounded_itinerary(requirements: dict, candidates: list[dict]) -> dict | None:
    """Ask the configured model to sequence only places discovered by TripSync."""
    config = llm_configuration()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if (not config and not gemini_key) or not candidates:
        return None
    safe_candidates = [
        {key: item.get(key) for key in ("id", "kind", "name", "destination", "facts") if key in item}
        for item in candidates[:30]
    ]
    safe_requirements = {
        key: requirements.get(key)
        for key in ("destination", "days", "group_size", "month", "interests")
    }
    prompt = (
        "You are TripSync's itinerary planning agent. Create a practical, relaxed sequence using ONLY "
        "the supplied candidate IDs. Do not invent places, opening hours, travel times, routes, prices, "
        "availability, or access. Use at most two stops per day and only days from 1 to the requested trip "
        "length (maximum 5). Pick Morning, Afternoon, or Evening for each stop. Return exactly one JSON "
        "object: {\"days\":[{\"day\":1,\"stops\":[{\"id\":\"candidate-id\",\"slot\":\"Morning\"}],"
        "\"pacing_note\":\"short general note\"}]}. No markdown.\n"
        + json.dumps({"requirements": safe_requirements, "candidates": safe_candidates}, ensure_ascii=False)
    )
    try:
        if config:
            body = {
                "model": config["model"],
                "temperature": 0.2,
                "max_tokens": 1200,
                "messages": [
                    {"role": "system", "content": prompt.split("\n", 1)[0]},
                    {"role": "user", "content": prompt.split("\n", 1)[1]},
                ],
            }
            endpoint = config["base_url"] if config["base_url"].endswith("/chat/completions") else config["base_url"] + "/chat/completions"
            headers = {"Content-Type": "application/json"}
            if config["api_key"]:
                headers["Authorization"] = f"Bearer {config['api_key']}"
            request = Request(endpoint, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
            with urlopen(request, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            choices = result.get("choices") if isinstance(result, dict) else []
            message = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
            content = message.get("content", "") if isinstance(message, dict) else ""
            text = "".join(block.get("text", "") for block in content if isinstance(block, dict)) if isinstance(content, list) else content
            engine = config["provider"]
            model = config["model"]
        else:
            model = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
            }
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
            request = Request(endpoint, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(request, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = result["candidates"][0]["content"]["parts"][0]["text"]
            engine = "Gemini"
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None
    except (KeyError, IndexError, TypeError):
        return None
    if not isinstance(text, str) or not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("days"), list):
        return None
    return {"days": parsed["days"][:5], "model": model, "engine": engine}
