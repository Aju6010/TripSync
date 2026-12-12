"""Polyglot NoSQL document store supporting MongoDB with a local JSON-collection fallback."""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_NOSQL_FILE = DATA_DIR / "nosql_collections.json"


class NoSQLStore:
    """Document-oriented NoSQL store for AI agent runs, place knowledge, and CDC mirrors."""

    def __init__(self, mongo_url: str | None = None, file_path: Path | None = None) -> None:
        self._mongo_url = (mongo_url if mongo_url is not None else os.getenv("MONGODB_URL", "")).strip()
        self._file_path = file_path or Path(os.getenv("NOSQL_FILE") or DEFAULT_NOSQL_FILE)
        self._lock = threading.RLock()
        self._mongo_db = None
        self._mongo_checked = False
        self._collections: dict[str, list[dict[str, Any]]] = {}
        self._load_local()

    def _load_local(self) -> None:
        with self._lock:
            if self._file_path.exists():
                try:
                    raw = json.loads(self._file_path.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        self._collections = {str(k): list(v) for k, v in raw.items() if isinstance(v, list)}
                        return
                except Exception:
                    pass
            self._collections = {"agent_runs": [], "place_knowledge": [], "cdc_archive": []}

    def _save_local(self) -> None:
        try:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            self._file_path.write_text(json.dumps(self._collections, default=str, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _get_mongo(self):
        if self._mongo_checked:
            return self._mongo_db
        self._mongo_checked = True
        if not self._mongo_url:
            return None
        try:
            from pymongo import MongoClient  # type: ignore

            client = MongoClient(self._mongo_url, serverSelectionTimeoutMS=500)
            client.admin.command("ping")
            db_name = self._mongo_url.rsplit("/", 1)[-1].split("?")[0] or "tripsync"
            self._mongo_db = client[db_name]
        except Exception:
            self._mongo_db = None
        return self._mongo_db

    @property
    def backend_name(self) -> str:
        return "mongodb" if self._get_mongo() is not None else "local-document-store"

    def insert_one(self, collection: str, document: dict[str, Any]) -> dict[str, Any]:
        doc = json.loads(json.dumps(document, default=str))
        doc.setdefault("_id", uuid.uuid4().hex[:16])
        doc.setdefault("schema_version", "1.0")
        doc.setdefault("stored_at", datetime.now(timezone.utc).isoformat())

        mongo = self._get_mongo()
        if mongo is not None:
            try:
                mongo[collection].insert_one(dict(doc))
                return doc
            except Exception:
                self._mongo_db = None

        with self._lock:
            bucket = self._collections.setdefault(collection, [])
            bucket.append(doc)
            if len(bucket) > 500:
                self._collections[collection] = bucket[-500:]
            self._save_local()
        return doc

    def upsert_one(self, collection: str, match: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
        doc = json.loads(json.dumps(document, default=str))
        doc.setdefault("schema_version", "1.0")
        doc["updated_at"] = datetime.now(timezone.utc).isoformat()

        mongo = self._get_mongo()
        if mongo is not None:
            try:
                mongo[collection].update_one(match, {"$set": doc}, upsert=True)
                return doc
            except Exception:
                self._mongo_db = None

        with self._lock:
            bucket = self._collections.setdefault(collection, [])
            for idx, existing in enumerate(bucket):
                if all(existing.get(k) == v for k, v in match.items()):
                    merged = {**existing, **doc}
                    bucket[idx] = merged
                    self._save_local()
                    return merged
            doc.setdefault("_id", uuid.uuid4().hex[:16])
            bucket.append(doc)
            self._save_local()
        return doc

    def find(
        self,
        collection: str,
        filters: dict[str, Any] | None = None,
        limit: int = 20,
        reverse: bool = True,
    ) -> list[dict[str, Any]]:
        filters = filters or {}
        mongo = self._get_mongo()
        if mongo is not None:
            try:
                cursor = mongo[collection].find(filters).sort("stored_at", -1 if reverse else 1).limit(limit)
                return [dict(item) for item in cursor]
            except Exception:
                self._mongo_db = None

        with self._lock:
            bucket = list(self._collections.get(collection, []))
        matched = [doc for doc in bucket if all(doc.get(k) == v for k, v in filters.items())]
        if reverse:
            matched.reverse()
        return matched[:limit]

    def find_one(self, collection: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        results = self.find(collection, filters=filters, limit=1)
        return results[0] if results else None

    def clear_collection(self, collection: str) -> None:
        with self._lock:
            self._collections[collection] = []
            self._save_local()

    def stats(self) -> dict[str, Any]:
        mongo = self._get_mongo()
        if mongo is not None:
            try:
                names = mongo.list_collection_names()
                counts = {name: mongo[name].count_documents({}) for name in names}
                return {
                    "backend": "mongodb",
                    "mongodb_configured": bool(self._mongo_url),
                    "collections": counts,
                    "total_documents": sum(counts.values()),
                }
            except Exception:
                self._mongo_db = None

        with self._lock:
            counts = {k: len(v) for k, v in self._collections.items()}
            return {
                "backend": "local-document-store",
                "mongodb_configured": bool(self._mongo_url),
                "collections": counts,
                "total_documents": sum(counts.values()),
            }


nosql_store = NoSQLStore()


def seed_place_knowledge(store: NoSQLStore | None = None) -> None:
    """Seed flexible NoSQL place intelligence documents used by the AI Place Agents."""
    target = store or nosql_store
    docs = [
        {
            "destination_slug": "munnar",
            "name": "Munnar",
            "vibe_profiles": ["misty hills", "tea estates", "slow nature", "couple & group villas"],
            "peak_months": ["September", "October", "November", "December", "January", "February", "March"],
            "monsoon_months": ["June", "July", "August"],
            "hidden_gems": [
                {"name": "Kolukkumalai Sunrise Ridge", "best_window": "05:30–08:30", "vibe": "adventure", "note": "High-altitude tea estate; 4x4 access recommended."},
                {"name": "Lakkam Waterfalls & Pine Trail", "best_window": "09:00–12:00", "vibe": "nature", "note": "Cool mist trail along the Marayoor road."},
                {"name": "Lockhart Tea Museum & Tasting", "best_window": "14:00–16:30", "vibe": "culture", "note": "Good afternoon backup if mist reduces viewpoint visibility."},
            ],
            "local_tips": ["Book 4x4 sunrise jeep early for Kolukkumalai.", "Carry light rain shells between June and September."],
            "accessibility": "Main viewpoints have roadside parking; ridge trails are steep.",
        },
        {
            "destination_slug": "coorg",
            "name": "Coorg",
            "vibe_profiles": ["coffee plantations", "forest treks", "riverfront stays", "foodie"],
            "peak_months": ["October", "November", "December", "January", "February", "March"],
            "monsoon_months": ["June", "July", "August", "September"],
            "hidden_gems": [
                {"name": "Mandalpatti Viewpoint Ridge", "best_window": "06:30–09:00", "vibe": "adventure", "note": "Panoramic Shola grassland views."},
                {"name": "Dubare Elephant Camp & Riverbank", "best_window": "08:30–11:00", "vibe": "wildlife", "note": "Morning riverside walk and boat crossing."},
                {"name": "Estate Coffee Tasting Walk", "best_window": "15:30–17:30", "vibe": "food", "note": "Guided shade-grown Arabica & pepper walk."},
            ],
            "local_tips": ["Try Pandi curry or Kodava bamboo shoot dishes at homestays.", "Roads to Mandalpatti require high-clearance vehicles."],
            "accessibility": "Coffee estates and Abbey Falls approach involve steps.",
        },
        {
            "destination_slug": "jaipur",
            "name": "Jaipur",
            "vibe_profiles": ["royal forts", "bazaars", "architecture", "culinary heritage"],
            "peak_months": ["October", "November", "December", "January", "February", "March"],
            "monsoon_months": ["July", "August"],
            "hidden_gems": [
                {"name": "Nahargarh Fort Sunset Ramparts", "best_window": "16:30–18:30", "vibe": "photography", "note": "Golden-hour skyline views across the Pink City."},
                {"name": "Panna Meena ka Kund Stepwell", "best_window": "07:30–09:00", "vibe": "heritage", "note": "Geometric 16th-century stepwell near Amer."},
                {"name": "Johari & Bapu Bazaar Walk", "best_window": "17:00–20:00", "vibe": "markets", "note": "Block prints, textiles, and evening street snacks."},
            ],
            "local_tips": ["Visit Amer Fort right at opening to avoid midday heat and queues.", "Winter evenings drop below 12°C in Dec–Jan."],
            "accessibility": "City Palace courtyards are largely step-free; fort ramparts have steep stone slopes.",
        },
        {
            "destination_slug": "south-goa",
            "name": "South Goa",
            "vibe_profiles": ["quiet coves", "palm beaches", "Portuguese heritage", "wellness"],
            "peak_months": ["November", "December", "January", "February", "March"],
            "monsoon_months": ["June", "July", "August", "September"],
            "hidden_gems": [
                {"name": "Kakolem & Butterfly Cove", "best_window": "08:00–11:00", "vibe": "beach", "note": "Secluded cove accessible by boat or forest track."},
                {"name": "Cabo de Rama Cliff Fort", "best_window": "16:30–18:15", "vibe": "heritage", "note": "Quiet sea-facing battlements for sunset."},
                {"name": "Chandor Heritage Mansions", "best_window": "10:30–13:00", "vibe": "culture", "note": "Restored Indo-Portuguese homes away from beach crowds."},
            ],
            "local_tips": ["Rent scooters or pre-book local cabs between Palolem and Agonda.", "Many beach shacks close during June–September monsoon."],
            "accessibility": "Main beaches like Colva and Palolem have easy flat road access.",
        },
        {
            "destination_slug": "meghalaya",
            "name": "Meghalaya",
            "vibe_profiles": ["living root bridges", "canyons", "waterfalls", "adventure"],
            "peak_months": ["October", "November", "December", "January", "February", "March", "April"],
            "monsoon_months": ["June", "July", "August", "September"],
            "hidden_gems": [
                {"name": "Nongriat Double-Decker Root Bridge", "best_window": "07:00–13:00", "vibe": "hiking", "note": "3,500-step trek from Tyrna; start early."},
                {"name": "Laitlum Canyons Rim", "best_window": "14:30–17:00", "vibe": "photography", "note": "Dramatic gorge views above Smit valley."},
                {"name": "Dawki & Shnongpdeng Riverbank", "best_window": "09:00–12:30", "vibe": "water", "note": "Crystal-clear Umngot river in dry post-monsoon months."},
            ],
            "local_tips": ["Umngot river clarity is highest Nov–Mar.", "Pack good grip shoes for damp stone steps."],
            "accessibility": "Root bridge treks are strenuous; Laitlum and Elephant Falls upper decks are easier.",
        },
        {
            "destination_slug": "alappuzha",
            "name": "Alappuzha",
            "vibe_profiles": ["backwaters", "houseboats", "village canals", "relaxation"],
            "peak_months": ["October", "November", "December", "January", "February", "March"],
            "monsoon_months": ["June", "July", "August"],
            "hidden_gems": [
                {"name": "Kuttanad Sunrise Shikara Canal Tour", "best_window": "06:30–09:00", "vibe": "backwaters", "note": "Narrow village canals unreachable by large houseboats."},
                {"name": "Marari Quiet Beach Stretch", "best_window": "16:30–18:30", "vibe": "beach", "note": "Calm fishing-village coastline 20 mins north."},
                {"name": "Punnamada Lake Kayak Route", "best_window": "07:00–09:30", "vibe": "water", "note": "Low-wake morning paddle past paddy bunds."},
            ],
            "local_tips": ["Combine a 3-hour morning shikara with a lakeside homestay for better value.", "Confirm AC hours on overnight houseboats."],
            "accessibility": "Boarding houseboats requires short gangplank steps; lakeside resorts are accessible.",
        },
    ]
    for doc in docs:
        target.upsert_one("place_knowledge", {"destination_slug": doc["destination_slug"]}, doc)
