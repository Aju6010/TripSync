"""Lightweight GraphQL BFF interface (/graphql) complementing the REST API."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from .cache import cache
from .db import get_db
from .events import event_streamer
from .models import Destination, Trip, TripMember, User
from .nosql import nosql_store
from .observability import observability_store
from .security import bearer_value, resolve_session


log = logging.getLogger("tripsync.graphql")

GRAPHQL_SDL = """
type Query {
  destinations(category: String, search: String): [Destination!]!
  destination(slug: String!): Destination
  properties(destination: String, guests: Int, maxPrice: Float, privatePool: Boolean): [Property!]!
  trips: [Trip!]!
  placeRecommendations(message: String!, destination: String, groupSize: Int, maxNightly: Float): AgentRecommendationResult!
  systemHealth: SystemHealth!
}

type Mutation {
  createTrip(name: String!, destination: String, budgetPp: Float): Trip!
}
"""


def _tokenize(query: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(query):
        # Skip whitespace, insignificant GraphQL commas, and comments
        ws = re.match(r'(?:[\s,]+|#[^\n]*)+', query[pos:])
        if ws:
            pos += ws.end()
            continue
        m = re.match(r'"(?:\\.|[^"\\])*"|[{}():\[\]]|-?\d+(?:\.\d+)?|\$[A-Za-z_]\w*|[A-Za-z_]\w*', query[pos:])
        if not m:
            raise ValueError(f"Unexpected character in GraphQL query near: {query[pos:pos + 20]!r}")
        raw = m.group(0)
        pos += len(raw)
        if raw.startswith('"'):
            tokens.append(("STRING", json.loads(raw)))
        elif raw in "{}():[]":
            tokens.append((raw, raw))
        elif raw.startswith("$"):
            tokens.append(("VAR", raw[1:]))
        elif re.fullmatch(r"-?\d+\.\d+", raw):
            tokens.append(("FLOAT", raw))
        elif re.fullmatch(r"-?\d+", raw):
            tokens.append(("INT", raw))
        elif raw in ("true", "false", "null"):
            tokens.append(("BOOL_NULL", raw))
        else:
            tokens.append(("NAME", raw))
    return tokens


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]], variables: dict[str, Any]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.variables = variables
        self.field_count = 0

    def peek(self, offset: int = 0) -> tuple[str, str] | None:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else None

    def pop(self, expected: str | None = None) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise ValueError("Unexpected end of GraphQL query.")
        if expected and tok[0] != expected:
            raise ValueError(f"Expected {expected}, got {tok[1]!r}.")
        self.pos += 1
        return tok

    def parse_document(self) -> tuple[str, list[dict[str, Any]]]:
        op_type = "query"
        tok = self.peek()
        if tok and tok[0] == "NAME" and tok[1] in ("query", "mutation"):
            op_type = self.pop()[1]
            if self.peek() and self.peek()[0] == "NAME":
                self.pop()  # optional operation name
            if self.peek() and self.peek()[0] == "(":
                self._skip_var_defs()
        selections = self.parse_selection_set()
        if self.peek():
            raise ValueError("Submit a single GraphQL operation per request.")
        return op_type, selections

    def _skip_var_defs(self) -> None:
        self.pop("(")
        depth = 1
        while depth > 0:
            t = self.pop()
            if t[0] == "(":
                depth += 1
            elif t[0] == ")":
                depth -= 1

    def parse_selection_set(self, depth: int = 1) -> list[dict[str, Any]]:
        if depth > 10:
            raise ValueError("GraphQL selections are too deeply nested.")
        self.pop("{")
        fields: list[dict[str, Any]] = []
        while self.peek() and self.peek()[0] != "}":
            name_tok = self.pop("NAME")
            self.field_count += 1
            if self.field_count > 100:
                raise ValueError("GraphQL operations may select at most 100 fields.")
            alias = None
            name = name_tok[1]
            if self.peek() and self.peek()[0] == ":":
                self.pop(":")
                alias = name
                name = self.pop("NAME")[1]
            args: dict[str, Any] = {}
            if self.peek() and self.peek()[0] == "(":
                args = self.parse_args()
            children: list[dict[str, Any]] | None = None
            if self.peek() and self.peek()[0] == "{":
                children = self.parse_selection_set(depth + 1)
            fields.append({"name": name, "alias": alias or name, "args": args, "children": children})
        self.pop("}")
        return fields

    def parse_args(self) -> dict[str, Any]:
        self.pop("(")
        args: dict[str, Any] = {}
        while self.peek() and self.peek()[0] != ")":
            key = self.pop("NAME")[1]
            self.pop(":")
            args[key] = self.parse_value()
        self.pop(")")
        return args

    def parse_value(self, depth: int = 1) -> Any:
        if depth > 10:
            raise ValueError("GraphQL arguments are too deeply nested.")
        kind, val = self.pop()
        if kind == "STRING":
            return val
        if kind == "INT":
            return int(val)
        if kind == "FLOAT":
            return float(val)
        if kind == "BOOL_NULL":
            return {"true": True, "false": False, "null": None}[val]
        if kind == "VAR":
            return self.variables.get(val)
        if kind == "[":
            items = []
            while self.peek() and self.peek()[0] != "]":
                items.append(self.parse_value(depth + 1))
            self.pop("]")
            return items
        if kind == "{":
            obj = {}
            while self.peek() and self.peek()[0] != "}":
                k = self.pop("NAME")[1]
                self.pop(":")
                obj[k] = self.parse_value(depth + 1)
            self.pop("}")
            return obj
        return val


def _project(value: Any, children: list[dict[str, Any]] | None) -> Any:
    if children is None or value is None:
        return value
    if isinstance(value, list):
        return [_project(item, children) for item in value]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for child in children:
            fname = child["name"]
            if fname == "__typename":
                out[child["alias"]] = value.get("__typename", "Object")
            else:
                out[child["alias"]] = _project(value.get(fname), child["children"])
        return out
    return value


def create_graphql_router(
    *,
    plain_fn: Callable[[Any], Any],
    rank_properties_fn: Callable[[Session, str, int, float | None, bool], list[dict[str, Any]]],
    budget_calc_fn: Callable[..., dict[str, Any]],
    orchestrator_fn: Callable[..., dict[str, Any]],
    trip_view_fn: Callable[..., dict[str, Any]],
    enable_explorer: bool,
) -> APIRouter:
    gql_router = APIRouter(tags=["GraphQL BFF"])

    @gql_router.get("/graphql", response_class=HTMLResponse, include_in_schema=False)
    def graphql_playground():
        if not enable_explorer:
            raise HTTPException(404, "Not found.")
        return HTMLResponse(
            """<!doctype html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#f09781"><title>TripSync GraphQL BFF</title>
<link rel="stylesheet" href="/assets/styles.css?v=20261212-6">
<script src="/assets/graphql-explorer.js" defer></script></head>
<body><main class="page utility-shell"><a class="link-button utility-back" href="/">&#8592; Back to TripSync</a>
<header class="page-head"><div class="page-head-copy"><div class="eyebrow">Developer tools</div>
<h1>TripSync GraphQL BFF Explorer</h1>
<p class="page-subtitle">Try a query against the TripSync API.</p></div></header>
<section class="card card-pad"><label class="label" for="q">GraphQL query</label>
<textarea id="q" class="explorer-query" spellcheck="false">query {
  destinations(category: "Hill station") { slug name state best_season }
  systemHealth { status }
}</textarea>
<button class="button" id="run-query">Run Query</button>
<pre class="explorer-output" id="out">Click "Run Query" to execute against /graphql</pre>
</section></main></body></html>"""
        )

    @gql_router.post("/graphql")
    def graphql_endpoint(body: dict, request: Request, db: Session = Depends(get_db)):
        query = body.get("query", "")
        variables = body.get("variables")
        if variables is None:
            variables = {}
        if not isinstance(query, str) or not query.strip():
            raise HTTPException(422, "GraphQL query string is required.")
        if len(query) > 8192 or not isinstance(variables, dict):
            raise HTTPException(422, "Use a query of at most 8192 characters and an object for variables.")

        try:
            tokens = _tokenize(query)
            op_type, selections = _Parser(tokens, variables).parse_document()
            if len(selections) > 10 or sum(field["name"] == "placeRecommendations" for field in selections) > 1:
                raise ValueError("Too many top-level fields.")
            aliases = [field["alias"] for field in selections]
            if len(aliases) != len(set(aliases)):
                raise ValueError("Use unique top-level field names or aliases.")
        except ValueError:
            return {"data": None, "errors": [{"message": "Invalid GraphQL operation or query limit exceeded."}]}

        # Optional user resolution if Authorization header is supplied
        user: User | None = None
        auth_header = request.headers.get("authorization")
        if auth_header is not None:
            user, _ = resolve_session(db, bearer_value(auth_header))

        data: dict[str, Any] = {}
        errors: list[dict[str, str]] = []

        for sel in selections:
            field = sel["name"]
            alias = sel["alias"]
            args = sel["args"]
            children = sel["children"]

            try:
                if op_type == "query":
                    if field == "__schema":
                        schema_obj = {
                            "types": [
                                {"name": "Query"},
                                {"name": "Mutation"},
                                {"name": "Destination"},
                                {"name": "Property"},
                                {"name": "Trip"},
                                {"name": "AgentRecommendationResult"},
                                {"name": "SystemHealth"},
                            ],
                            "sdl": GRAPHQL_SDL.strip(),
                        }
                        data[alias] = _project(schema_obj, children)
                    elif field == "destinations":
                        q = db.query(Destination)
                        if args.get("category") and args["category"] != "All":
                            q = q.filter(Destination.category == str(args["category"]))
                        if args.get("search"):
                            s = f"%{str(args['search']).strip()}%"
                            q = q.filter(Destination.name.ilike(s) | Destination.state.ilike(s))
                        rows = [plain_fn(d) for d in q.order_by(Destination.name).all()]
                        data[alias] = _project(rows, children)
                    elif field == "destination":
                        slug = str(args.get("slug", ""))
                        row = db.query(Destination).filter_by(slug=slug).first()
                        data[alias] = _project(plain_fn(row), children) if row else None
                    elif field == "properties":
                        rows = rank_properties_fn(
                            db,
                            str(args.get("destination") or ""),
                            int(args.get("guests") or 0),
                            float(args["maxPrice"]) if args.get("maxPrice") is not None else None,
                            bool(args.get("privatePool", False)),
                        )
                        data[alias] = _project(rows, children)
                    elif field == "trips":
                        if not user:
                            raise HTTPException(401, "Authentication required for trips query.")
                        member_trip_ids = [
                            m.trip_id for m in db.query(TripMember).filter_by(user_id=user.id).all()
                        ]
                        trips = db.query(Trip).filter(
                            (Trip.owner_id == user.id) | (Trip.id.in_(member_trip_ids or [-1]))
                        ).all()
                        fields = ("id", "name", "destination", "status", "budget_pp", "privacy",
                                  "workspace_access", "my_interest")
                        views = [trip_view_fn(db, trip, user, summary_only=True) for trip in trips]
                        data[alias] = _project([{field: view[field] for field in fields} for view in views], children)
                    elif field == "placeRecommendations":
                        if not user:
                            raise HTTPException(401, "Authentication required for placeRecommendations.")
                        res = orchestrator_fn(
                            db=db,
                            user_id=user.id,
                            query=str(args.get("message") or ""),
                            payload={
                                "destination": args.get("destination"),
                                "group_size": args.get("groupSize"),
                                "max_nightly": args.get("maxNightly"),
                            },
                            rank_properties_fn=rank_properties_fn,
                            budget_calc_fn=budget_calc_fn,
                        )
                        event_streamer.publish_local(db)
                        data[alias] = _project(res, children)
                    elif field == "systemHealth":
                        if not user or user.role != "admin":
                            data[alias] = _project({"status": "ok"}, children)
                            continue
                        c_stats = cache.stats()
                        n_stats = nosql_store.stats()
                        e_stats = event_streamer.stats(db)
                        o_stats = observability_store.summary(cache_stats=c_stats, nosql_stats=n_stats, event_stats=e_stats)
                        health_obj = {
                            "status": "ok",
                            "cache_backend": c_stats["backend"],
                            "cache_hit_rate_pct": c_stats["hit_rate_pct"],
                            "nosql_backend": n_stats["backend"],
                            "nosql_total_documents": n_stats["total_documents"],
                            "event_backend": e_stats["backend"],
                            "events_published": e_stats["published_total"],
                            "requests_total": o_stats["requests"]["total"],
                            "alerts": o_stats["alerts"],
                        }
                        data[alias] = _project(health_obj, children)
                    else:
                        errors.append({"message": f"Unknown query field: {field}"})
                elif op_type == "mutation":
                    if field == "createTrip":
                        if not user:
                            raise HTTPException(401, "Authentication required for createTrip mutation.")
                        name = str(args.get("name") or "").strip()
                        if not name:
                            raise HTTPException(422, "Trip name is required.")
                        trip = Trip(
                            name=name[:140],
                            destination=str(args.get("destination") or "")[:120],
                            budget_pp=float(args.get("budgetPp") or 0),
                            owner_id=user.id,
                            status="interest",
                        )
                        db.add(trip)
                        db.flush()
                        db.add(TripMember(trip_id=trip.id, user_id=user.id, name=user.name, email=user.email, role="organizer", interest="organizer"))
                        event_streamer.emit_in_tx(
                            db,
                            topic="trip-events",
                            event_type="trip.created",
                            aggregate_type="trip",
                            aggregate_id=trip.id,
                            actor_id=user.id,
                            payload={"name": trip.name, "via": "graphql"},
                        )
                        db.commit()
                        event_streamer.publish_local(db)
                        data[alias] = _project(plain_fn(trip), children)
                    else:
                        errors.append({"message": f"Unknown mutation field: {field}"})
            except HTTPException as exc:
                errors.append({"message": str(exc.detail)})
            except (TypeError, ValueError, OverflowError):
                errors.append({"message": "Invalid field arguments."})
            except Exception as exc:
                db.rollback()
                log.error("resolver failed request_id=%s error_type=%s", request.state.request_id, type(exc).__name__)
                errors.append({"message": "Unable to resolve this field."})

        resp: dict[str, Any] = {"data": data}
        if errors:
            resp["errors"] = errors
        return resp

    return gql_router
