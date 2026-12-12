from __future__ import annotations

import asyncio
import base64
import hmac
import hashlib
import json
import logging
import math
import os
import re
import time
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager, suppress
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

from fastapi import (Depends, FastAPI, File, Form, Header, HTTPException, Request,
                     UploadFile, WebSocket, WebSocketDisconnect)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

APP_ENV = os.getenv("APP_ENV", "development")
if APP_ENV not in {"development", "production"}:
    raise RuntimeError("APP_ENV must be development or production.")
PRODUCTION = APP_ENV == "production"

from .db import Base, SessionLocal, engine, get_db, run_additive_migrations
from .auth_db import (AuthBase, AuthSessionLocal, AuthUser, auth_engine, get_auth_db,
                      migrate_legacy_password_hashes)
from .models import (Activity, Attraction, AuthToken, Conversation, Destination, Document, Expense,
                     GroupMember, ItineraryItem, Notification, Offer, Partner, PushDevice, Reminder,
                     Poll, Property, Report, Review, Settlement, TravelGroup, Trip,
                     TripMember, User, UserSession, participating, utcnow)
from .security import (DEMO_DOMAIN, SESSION_SECONDS, bearer_value, current_user, hash_password,
                       issue_token, require_role, resolve_session, verify_password)
from .hardening import AuthThrottle, RequestBodyLimit, https_origin
from .seed import DEMO_ACCOUNTS, seed
from .recommendations import generate_grounded_explanation
from .cache import cache
from .nosql import nosql_store, seed_place_knowledge
from .events import event_streamer
from .observability import StructuredLogFormatter, observability_store
from .agents import place_orchestrator
from .providers import FX_CURRENCIES, fetch_reference_fx
from .graphql_api import create_graphql_router
from .document_security import scan_document
from .document_storage import document_storage
from .reminders import deliver_due, dispatch_push, push_enabled


DOCUMENT_ENCRYPTION_PREFIX=b"TRIPSYNC-ENC-1:"
DEFAULT_ORIGINS = "http://localhost:8000,http://127.0.0.1:8000,http://localhost:8081,http://127.0.0.1:8081"
ALLOWED_ORIGINS = [value.strip() for value in os.getenv("CORS_ORIGINS", "" if PRODUCTION else DEFAULT_ORIGINS).split(",") if value.strip()]
ALLOWED_HOSTS = [value.strip() for value in os.getenv("TRUSTED_HOSTS", "").split(",") if value.strip()]
METRICS_TOKEN = os.getenv("METRICS_TOKEN", "")
if PRODUCTION:
    if any(not https_origin(origin) for origin in ALLOWED_ORIGINS):
        raise RuntimeError("CORS_ORIGINS must contain exact HTTPS origins in production.")
    if not ALLOWED_HOSTS or any(not re.fullmatch(r"[a-zA-Z0-9.-]+", host) for host in ALLOWED_HOSTS):
        raise RuntimeError("TRUSTED_HOSTS must list exact hostnames in production.")
    if METRICS_TOKEN and (len(METRICS_TOKEN) < 32 or not METRICS_TOKEN.isascii() or any(c.isspace() for c in METRICS_TOKEN)):
        raise RuntimeError("Use a dedicated random METRICS_TOKEN of at least 32 characters.")


def _build_document_ciphers():
    from cryptography.fernet import Fernet

    configured=[item.strip() for item in os.getenv("DOCUMENT_ENCRYPTION_KEYS","").split(",") if item.strip()]
    if not configured:
        single=os.getenv("DOCUMENT_ENCRYPTION_KEY","").strip()
        configured=[single] if single else []
    if not configured and PRODUCTION:
        raise RuntimeError("DOCUMENT_ENCRYPTION_KEY(S) is required in production; back them up separately from the database.")
    if configured:
        keys=[item.encode() for item in configured]
    else:
        secret=os.getenv("APP_SECRET","local-development-secret-change-before-deploy").encode()
        keys=[base64.urlsafe_b64encode(hashlib.sha256(b"TripSync document encryption v1:"+secret).digest())]
    return tuple(Fernet(key) for key in keys)


DOCUMENT_CIPHERS=_build_document_ciphers()
DOCUMENT_CIPHER=DOCUMENT_CIPHERS[0]
if PRODUCTION:
    if not os.getenv("CLAMD_HOST","").strip():
        raise RuntimeError("CLAMD_HOST is required in production; document uploads fail closed without malware scanning.")
    if not document_storage.is_remote:
        raise RuntimeError("UPLOAD_STORAGE_BACKEND=s3 and OBJECT_STORAGE_BUCKET are required in production.")


def encrypt_document(content:bytes)->bytes:
    if content.startswith(DOCUMENT_ENCRYPTION_PREFIX):
        return content
    return DOCUMENT_ENCRYPTION_PREFIX+DOCUMENT_CIPHER.encrypt(content)


def decrypt_document(content:bytes)->bytes:
    if not content.startswith(DOCUMENT_ENCRYPTION_PREFIX):
        return content  # Legacy rows are upgraded during startup migration.
    from cryptography.fernet import InvalidToken
    token=content[len(DOCUMENT_ENCRYPTION_PREFIX):]
    for cipher in DOCUMENT_CIPHERS:
        try:
            return cipher.decrypt(token)
        except InvalidToken:
            continue
    raise HTTPException(503,"No configured document-encryption key can unlock this file.")


def rotate_document_encryption(content:bytes)->bytes:
    """Encrypt plaintext or rewrap a legacy-key blob with the active first key."""
    from cryptography.fernet import InvalidToken
    if not content.startswith(DOCUMENT_ENCRYPTION_PREFIX):
        return encrypt_document(content)
    token=content[len(DOCUMENT_ENCRYPTION_PREFIX):]
    try:
        DOCUMENT_CIPHER.decrypt(token)
        return content
    except InvalidToken:
        for cipher in DOCUMENT_CIPHERS[1:]:
            try:
                return encrypt_document(cipher.decrypt(token))
            except InvalidToken:
                continue
    raise HTTPException(503,"No configured document-encryption key can rotate this file.")


def encrypt_legacy_documents(db:Session)->None:
    rows=db.query(Document).filter(Document.storage_key.is_(None)).yield_per(10)
    changed=False
    for row in rows:
        if row.content:
            original=bytes(row.content)
            if not original.startswith(DOCUMENT_ENCRYPTION_PREFIX):
                row.content=encrypt_document(original)
                changed=True
    if changed:
        db.commit()


_handler = logging.StreamHandler()
if os.getenv("LOG_FORMAT", "json").lower() == "json":
    _handler.setFormatter(StructuredLogFormatter())
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), handlers=[_handler], force=True)
log = logging.getLogger("tripsync")
if os.getenv("TRIPSYNC_INIT_SCHEMA", "true").lower() == "true":
    Base.metadata.create_all(bind=engine)
    AuthBase.metadata.create_all(bind=auth_engine)
    run_additive_migrations()
    with SessionLocal() as startup_db, AuthSessionLocal() as startup_auth_db:
        migrate_legacy_password_hashes(engine, startup_auth_db)
        encrypt_legacy_documents(startup_db)
        if not PRODUCTION:
            seed(startup_db, startup_auth_db)
        if not event_streamer.distributed:
            event_streamer.publish_local(startup_db)
    seed_place_knowledge(nosql_store)

def reminder_tick() -> None:
    with SessionLocal() as db:
        deliver_due(db)
        dispatch_push(db)


async def reminder_loop() -> None:
    while True:
        await asyncio.sleep(15)
        try:
            await run_in_threadpool(reminder_tick)
        except Exception:
            log.exception("Background reminder cycle failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    reminder = (asyncio.create_task(reminder_loop())
                if os.getenv("TRIPSYNC_RUN_REMINDERS", "true").lower() == "true" else None)
    stop = threading.Event()
    consumer = (asyncio.create_task(asyncio.to_thread(consume_events, stop))
                if event_streamer.distributed else None)
    try:
        yield
    finally:
        if reminder:
            reminder.cancel()
            with suppress(asyncio.CancelledError):
                await reminder
        stop.set()
        if consumer:
            await consumer


def consume_events(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            event_streamer.consume_live(stop)
        except Exception as exc:
            log.error("Kafka live consumer interrupted error_type=%s", type(exc).__name__)
            stop.wait(3)


app = FastAPI(title="TripSync API", version="1.1.0", description="Collaborative group travel planning BFF.",
              lifespan=lifespan, openapi_url=None if PRODUCTION else "/openapi.json")
app.add_middleware(RequestBodyLimit)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"])
if ALLOWED_HOSTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS, www_redirect=False)
request_count = 0
request_errors = 0
request_seconds = 0.0
auth_attempts = AuthThrottle()

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; "
       "img-src 'self' https: data: blob:; object-src 'none'; base-uri 'none'; "
       "frame-ancestors 'none'; form-action 'self'")


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    errors = [{"loc": error["loc"], "type": error["type"], "msg": error["msg"]} for error in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


@app.middleware("http")
async def observability(request: Request, call_next):
    global request_count, request_errors, request_seconds
    started = time.perf_counter()
    incoming_id = request.headers.get("x-request-id", "")
    request.state.request_id = incoming_id if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", incoming_id) else uuid.uuid4().hex
    try:
        response = await call_next(request)
    except Exception as exc:
        log.error("request failed request_id=%s error_type=%s", request.state.request_id, type(exc).__name__)
        response = JSONResponse({"detail": "An internal error occurred."}, status_code=500)
    duration = time.perf_counter() - started
    route = getattr(request.scope.get("route"), "path", None)
    if not route:
        route = "/assets/{path}" if request.url.path.startswith("/assets/") else "unmatched"
    request_count += 1
    request_seconds += duration
    if response.status_code >= 500:
        request_errors += 1
    observability_store.record_request(
        request_id=request.state.request_id,
        method=request.method,
        path=route,
        status=response.status_code,
        duration_s=duration,
        cache_status=response.headers.get("X-Cache", ""),
    )
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if PRODUCTION:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if response.headers.get("content-type", "").startswith("text/html") and request.url.path not in {"/docs", "/redoc"}:
        response.headers["Content-Security-Policy"] = CSP
    if request.url.path.startswith("/api/") or request.url.path in {"/graphql", "/metrics"}:
        response.headers["Cache-Control"] = "private, no-store"
    if route.startswith("/api/") or route == "/graphql":
        log.info("request_id=%s method=%s route=%s status=%s duration_ms=%d", request.state.request_id, request.method, route, response.status_code, duration * 1000)
    return response


class Credentials(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=8, max_length=128)


class RegisterData(Credentials):
    name: str = Field(min_length=2, max_length=100)


class InterestData(BaseModel):
    interest: str
    note: str = ""


class ReviewData(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=140)
    body: str = Field(min_length=12, max_length=3000)
    dimensions: dict[str, int] = {}
    visited: bool = False


def plain(obj: Any, *, private: bool = False) -> Any:
    if obj is None:
        return None
    if isinstance(obj, list):
        return [plain(x, private=private) for x in obj]
    if isinstance(obj, dict):
        return {k: plain(v, private=private) for k, v in obj.items()}
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if hasattr(obj, "__table__"):
        out = {column.name: plain(getattr(obj, column.name), private=private) for column in obj.__table__.columns}
        if not private:
            for key in ("password_hash", "invite_token", "content", "token_hash", "storage_key"):
                out.pop(key, None)
        return out
    return obj


def expense_data(expense: Expense) -> dict:
    """Return the receipt amount and only claim an INR conversion when it was recorded."""
    data = plain(expense)
    if expense.currency == "INR":
        data["base_amount_inr"] = round(sum(float(value) for value in (expense.shares or {}).values()), 2)
        data["exchange_rate_to_inr"] = 1.0
        data["conversion_state"] = "converted"
    elif expense.exchange_rate_to_inr is not None:
        data["base_amount_inr"] = round(sum(float(value) for value in (expense.shares or {}).values()), 2)
        data["exchange_rate_to_inr"] = float(expense.exchange_rate_to_inr)
        data["conversion_state"] = "converted"
    else:
        # Pre-upgrade foreign-currency records have no trustworthy FX snapshot.
        data["base_amount_inr"] = None
        data["exchange_rate_to_inr"] = None
        data["conversion_state"] = "needs_rate"
    return data


def require_trip_document_access(db: Session, trip_id: int, user: User) -> Trip:
    """Passport/ticket documents are shared only with trip owner and accepted participants."""
    return require_trip_access(db, trip_id, user)


def require_text(data: dict, key: str, max_len: int = 200, optional: bool = False) -> str:
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise HTTPException(422, f"{key} must be text.")
    value = value.strip()
    if not value and not optional:
        raise HTTPException(422, f"{key} is required.")
    if len(value) > max_len:
        raise HTTPException(422, f"{key} must be {max_len} characters or fewer.")
    return value


def positive_number(value: Any, field: str, maximum: float = 10000000) -> float:
    try:
        n = float(value)
        if not math.isfinite(n) or n < 0 or n > maximum:
            raise ValueError()
        return round(n, 2)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{field} must be a valid non-negative number.")


def audit(db: Session, user_id: int | None, entity: str, entity_id: int | None, action: str, details: dict | None = None):
    db.add(Activity(user_id=user_id, entity=entity, entity_id=entity_id, action=action, details=details or {}))


def notify(db: Session, user_id: int | None, kind: str, title: str, body: str, link: str = ""):
    if user_id:
        db.add(Notification(user_id=user_id, kind=kind, title=title, body=body, link=link))


def auth_throttle(request: Request):
    auth_attempts.check(request)


def user_data(user: User):
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role, "email_verified": user.email_verified, "preferences": user.preferences or {}}


def session_response(db: Session, user: User):
    token, scheme = issue_token(db, user)
    db.commit()
    return {"access_token": token, "token_type": scheme, "expires_in": SESSION_SECONDS, "user": user_data(user)}


def require_group_access(db: Session, group_id: int, user: User, admin: bool = False) -> TravelGroup:
    group = db.get(TravelGroup, group_id)
    if not group:
        raise HTTPException(404, "Group not found.")
    member = db.query(GroupMember).filter_by(group_id=group_id, user_id=user.id, status="active").first()
    if group.owner_id != user.id and not member and not (admin and user.role == "admin"):
        raise HTTPException(403, "You are not a member of this group.")
    return group


def require_trip_access(db: Session, trip_id: int, user: User) -> Trip:
    trip = db.get(Trip, trip_id)
    if not trip:
        raise HTTPException(404, "Trip not found.")
    member = db.query(TripMember).filter_by(trip_id=trip_id, user_id=user.id).first()
    if trip.owner_id != user.id and not participating(trip, member):
        raise HTTPException(403, "Only the organiser and participating invitees can access this trip workspace.")
    return trip


def member_ids(db: Session, trip_id: int) -> list[int]:
    trip = db.get(Trip, trip_id)
    members = db.query(TripMember).filter(TripMember.trip_id == trip_id, TripMember.user_id.isnot(None)).all()
    return [m.user_id for m in members if m.user_id == trip.owner_id or participating(trip, m)]


def group_query(db: Session, user: User):
    active_group_ids = db.query(GroupMember.group_id).filter_by(user_id=user.id, status="active")
    return db.query(TravelGroup).filter(or_(TravelGroup.owner_id == user.id, TravelGroup.id.in_(active_group_ids)))


def serialize_trip(db: Session, trip: Trip, viewer: User, *, summary_only: bool = False):
    members = db.query(TripMember).filter_by(trip_id=trip.id).order_by(TripMember.id).all()
    membership = next((m for m in members if m.user_id == viewer.id), None)
    my_interest = membership.interest if membership else None
    can_access = trip.owner_id == viewer.id or participating(trip, membership)
    if summary_only or not can_access:
        summary_fields = ("id", "name", "destination", "start_date", "end_date", "budget_pp", "status", "privacy")
        return {**{field: plain(getattr(trip, field)) for field in summary_fields},
                "workspace_access": can_access, "my_interest": my_interest,
                "members": [], "itinerary": [], "polls": [], "expenses": []}
    accepted = [m for m in members if m.user_id == trip.owner_id or participating(trip, m)]
    interested = sum(1 for m in accepted if m.interest in ("interested", "organizer"))
    maybe = sum(1 for m in accepted if m.interest == "maybe")
    polls = db.query(Poll).filter_by(trip_id=trip.id).all()
    serialized_members=[]
    roster = members if viewer.id == trip.owner_id else accepted
    for m in roster:
        entry=plain(m)
        if m.user_id!=viewer.id and viewer.id!=trip.owner_id and viewer.role!="admin": entry["email"]=""
        entry["workspace_access"] = m in accepted
        if viewer.id==trip.owner_id and m.invite_token and m.invite_expires_at and m.invite_expires_at.replace(tzinfo=None)>=utcnow().replace(tzinfo=None): entry["share_url"]=f"/invite/trip/{m.invite_token}"
        serialized_members.append(entry)
    return {**plain(trip), "workspace_access": True, "my_interest": my_interest, "counts": {"interested": interested, "maybe": maybe, "invited": len(roster), "minimum": trip.minimum_size},
            "members": serialized_members,
            "itinerary": [plain(x) for x in db.query(ItineraryItem).filter_by(trip_id=trip.id).order_by(ItineraryItem.day, ItineraryItem.time).all()],
            "polls": [plain(p) for p in polls],
             "expenses": [expense_data(e) for e in db.query(Expense).filter_by(trip_id=trip.id).order_by(Expense.id.desc()).all()]}


def property_card(db: Session, prop: Property):
    partner = db.get(Partner, prop.partner_id)
    offers = db.query(Offer).filter_by(property_id=prop.id).all()
    active = []
    for offer in offers:
        if offer.status == "active" and (not offer.valid_until or offer.valid_until >= date.today().isoformat()):
            active.append(plain(offer))
    clicks = db.query(Activity).filter_by(entity="property", entity_id=prop.id, action="contact_click").count()
    return {**plain(prop), "partner_name": partner.business_name if partner else "", "partner_verified": bool(partner and partner.status == "approved"), "offers": active,
            "rating": None, "reviews_count": 0, "engagement_clicks": clicks}


def can_manage_property(db: Session, user: User, prop: Property):
    partner = db.get(Partner, prop.partner_id)
    if not partner or partner.user_id != user.id:
        raise HTTPException(403, "This listing belongs to another partner.")
    return partner


@app.get("/health")
def health(db: Session = Depends(get_db), auth_db: Session = Depends(get_auth_db)):
    try:
        db.query(User.id).limit(1).all()
        auth_db.query(AuthUser.email).limit(1).all()
    except Exception:
        raise HTTPException(503, "Database is unavailable.")
    if PRODUCTION:
        return {"status": "ok"}
    return {
        "status": "ok",
        "database": "connected",
        "nosql": nosql_store.backend_name,
        "cache": cache.backend_name,
        "events": event_streamer.backend_name,
        "documents": {
            "storage": document_storage.backend,
            "encryption": "fernet",
            "malware_scanner": "clamav-configured" if os.getenv("CLAMD_HOST","").strip() else "not-configured",
        },
        "mode": os.getenv("APP_ENV", "development"),
    }


@app.get("/metrics", include_in_schema=False)
def metrics(db: Session = Depends(get_db), authorization: str = Header(default="")):
    if PRODUCTION or METRICS_TOKEN:
        supplied = bearer_value(authorization)
        if not (METRICS_TOKEN and supplied.isascii() and hmac.compare_digest(supplied, METRICS_TOKEN)):
            raise HTTPException(404, "Not found.")
    avg = request_seconds / request_count if request_count else 0
    c_stats = cache.stats()
    e_stats = event_streamer.stats(db)
    o_stats = observability_store.summary(cache_stats=c_stats, nosql_stats=nosql_store.stats(), event_stats=e_stats)
    firing_alerts = sum(1 for a in o_stats["alerts"] if a["status"] == "firing")
    body = (
        f"# TYPE tripsync_http_requests_total counter\ntripsync_http_requests_total {request_count}\n"
        f"# TYPE tripsync_http_errors_total counter\ntripsync_http_errors_total {request_errors}\n"
        f"# TYPE tripsync_http_request_duration_seconds_avg gauge\ntripsync_http_request_duration_seconds_avg {avg:.6f}\n"
        f"# TYPE tripsync_http_request_duration_p95_ms gauge\ntripsync_http_request_duration_p95_ms {o_stats['requests']['p95_ms']:.2f}\n"
        f"# TYPE tripsync_cache_hits_total counter\ntripsync_cache_hits_total {c_stats['hits']}\n"
        f"# TYPE tripsync_cache_misses_total counter\ntripsync_cache_misses_total {c_stats['misses']}\n"
        f"# TYPE tripsync_cdc_events_published_total counter\ntripsync_cdc_events_published_total {e_stats['published_total']}\n"
        f"# TYPE tripsync_outbox_pending gauge\ntripsync_outbox_pending {e_stats['pending_outbox']}\n"
        f"# TYPE tripsync_outbox_oldest_pending_seconds gauge\ntripsync_outbox_oldest_pending_seconds {e_stats['oldest_pending_seconds']}\n"
        f"# TYPE tripsync_event_consumer_ready gauge\ntripsync_event_consumer_ready {int(e_stats['live_consumer_ready'])}\n"
        f"# TYPE tripsync_ai_agent_runs_total counter\ntripsync_ai_agent_runs_total {o_stats['ai_agents']['runs_total']}\n"
        f"# TYPE tripsync_fx_lookup_failures_total counter\ntripsync_fx_lookup_failures_total {observability_store.fx_failures_total}\n"
        f"# TYPE tripsync_active_alerts gauge\ntripsync_active_alerts {firing_alerts}\n"
    )
    return Response(body, media_type="text/plain; version=0.0.4")


@app.get("/api/v1/meta")
def metadata():
    if PRODUCTION:
        return {"product": "TripSync", "version": app.version}
    return {
        "product": "TripSync",
        "version": app.version,
        "environment": os.getenv("APP_ENV", "development"),
        "api_protocols": ["REST /api/v1", "GraphQL /graphql", "SSE /api/v1/events/stream", "WebSocket /api/v1/ws/notifications"],
        "providers": {
            "database": "postgresql" if os.getenv("DATABASE_URL", "").startswith(("postgresql", "postgres")) else "sqlite-local",
            "nosql": nosql_store.backend_name,
            "cache": cache.backend_name,
            "events": event_streamer.backend_name,
            "authentication_database": "separate-auth-store",
            "document_storage": document_storage.backend,
            "document_encryption": "Fernet",
            "malware_scanning": "ClamAV" if os.getenv("CLAMD_HOST","").strip() else "not_configured",
            "fx_reference": "Frankfurter/ECB data",
            "ai_agents": "5-agent-place-recommendation-orchestrator",
            "maps": "not_configured",
            "weather": "not_configured",
            "email": "not_configured",
            "llm": "openai-gemini-optional-local-fallback",
        },
        "demo_accounts": [account["email"] for account in DEMO_ACCOUNTS] if os.getenv("APP_ENV", "development") == "development" else [],
    }


# Authentication and profile
@app.post("/api/v1/auth/register", status_code=201)
def register(payload: RegisterData, request: Request, db: Session = Depends(get_db), auth_db: Session = Depends(get_auth_db)):
    auth_throttle(request)
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(422, "Enter a valid email address.")
    if PRODUCTION and email.endswith(DEMO_DOMAIN):
        raise HTTPException(422, "Enter a non-demo email address.")
    if db.query(User).filter(func.lower(User.email) == email).first() or auth_db.get(AuthUser, email):
        raise HTTPException(409, "An account already exists for this email.")
    user = User(email=email, name=payload.name.strip(), role="traveller", email_verified=False, preferences={})
    db.add(user); db.flush()
    import secrets
    verification = secrets.token_urlsafe(36)
    db.add(AuthToken(user_id=user.id, token_hash=hashlib.sha256(verification.encode()).hexdigest(), kind="email_verification", expires_at=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(hours=24)))
    if os.getenv("APP_ENV", "development") == "development": log.info("email_verification_link user_id=%s token=%s; email provider is not configured", user.id, verification)
    audit(db, user.id, "user", user.id, "user.registered")
    credential = AuthUser(email=email, password_hash=hash_password(payload.password))
    auth_db.add(credential)
    auth_saved = False
    try:
        auth_db.commit()
        auth_saved = True
        db.commit()
    except Exception:
        db.rollback(); auth_db.rollback()
        stored = auth_db.get(AuthUser, email) if auth_saved else None
        if stored:
            auth_db.delete(stored); auth_db.commit()
        raise
    return session_response(db, user)


@app.post("/api/v1/auth/login")
def login(payload: Credentials, request: Request, db: Session = Depends(get_db), auth_db: Session = Depends(get_auth_db)):
    auth_throttle(request)
    email = payload.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == email).first()
    credential = auth_db.get(AuthUser, email)
    if (not user or not credential or (PRODUCTION and email.endswith(DEMO_DOMAIN))
            or not verify_password(payload.password, credential.password_hash)):
        raise HTTPException(401, "Email or password is incorrect.")
    if user.role == "suspended": raise HTTPException(403, "This account is suspended. Contact TripSync support.")
    return session_response(db, user)


@app.post("/api/v1/auth/verify-email")
def verify_email(payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    token = require_text(payload, "token", 200)
    row = db.query(AuthToken).filter_by(user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(), kind="email_verification", used_at=None).first()
    if not row: raise HTTPException(400, "Verification link is invalid or has already been used.")
    now = utcnow().replace(tzinfo=None)
    if row.expires_at.replace(tzinfo=None) < now: raise HTTPException(410, "Verification link has expired.")
    row.used_at = now; user.email_verified = True; db.commit()
    return {"ok": True, "email_verified": True}


@app.post("/api/v1/auth/refresh")
def refresh(user: User = Depends(current_user), authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(bearer_value(authorization or "").encode()).hexdigest()
    updated = db.query(UserSession).filter_by(token_hash=token_hash, user_id=user.id, revoked=False).update({"revoked": True})
    if not updated:
        raise HTTPException(401, "Session cannot be refreshed.")
    new_token, scheme = issue_token(db, user)
    db.query(PushDevice).filter_by(session_hash=token_hash,user_id=user.id).update(
        {"session_hash":hashlib.sha256(new_token.encode()).hexdigest()}
    )
    db.commit()
    return {"access_token":new_token,"token_type":scheme,"expires_in":SESSION_SECONDS,"user":user_data(user)}


@app.post("/api/v1/auth/logout")
def logout(authorization: str | None = Header(default=None), user: User = Depends(current_user), db: Session = Depends(get_db)):
    token = bearer_value(authorization or "")
    session = db.query(UserSession).filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id, revoked=False).first()
    if session:
        session.revoked = True
        db.query(PushDevice).filter_by(session_hash=session.token_hash,user_id=user.id).delete()
        db.commit()
    return {"ok": True}


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return user_data(user)


@app.patch("/api/v1/profile")
def update_profile(payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if "name" in payload:
        user.name = require_text(payload, "name", 100)
    if "preferences" in payload:
        prefs = payload["preferences"]
        if not isinstance(prefs, dict) or len(json.dumps(prefs)) > 8000:
            raise HTTPException(422, "Preferences must be a small JSON object.")
        user.preferences = prefs
    audit(db, user.id, "user", user.id, "profile.updated"); db.commit()
    return user_data(user)


@app.post("/api/v1/auth/password-reset/request")
def password_reset_request(payload: dict, request: Request, db: Session = Depends(get_db)):
    auth_throttle(request)
    email = require_text(payload, "email", 320).lower()
    user = db.query(User).filter(func.lower(User.email) == email).first()
    # The local build deliberately returns the same response for known and unknown addresses.
    if user and not PRODUCTION:
        import secrets
        reset = secrets.token_urlsafe(36)
        db.add(AuthToken(user_id=user.id, token_hash=hashlib.sha256(reset.encode()).hexdigest(), kind="password_reset", expires_at=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(minutes=30)))
        db.commit()
        log.info("password_reset_requested user_id=%s; email provider is not configured", user.id)
        return {"message": "If an account exists, password reset instructions will be sent when email delivery is configured.", "development_reset_token": reset}
    return {"message": "If an account exists, password reset instructions will be sent when email delivery is configured."}


@app.post("/api/v1/auth/password-reset/confirm")
def password_reset_confirm(payload: dict, request: Request, db: Session = Depends(get_db), auth_db: Session = Depends(get_auth_db)):
    auth_throttle(request)
    if PRODUCTION:
        raise HTTPException(404, "Password reset is unavailable until a verified email delivery provider is configured.")
    token=require_text(payload,"token",200); password=payload.get("password")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise HTTPException(422, "Password must contain between 8 and 128 characters.")
    row=db.query(AuthToken).filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest(),kind="password_reset",used_at=None).first()
    if not row: raise HTTPException(400,"Reset token is invalid or has already been used.")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if row.expires_at.replace(tzinfo=None) <= now: raise HTTPException(410,"Reset token has expired.")
    user=db.get(User,row.user_id)
    credential=auth_db.get(AuthUser,user.email) if user else None
    if not user or not credential: raise HTTPException(400,"Account credentials could not be found.")
    claimed = db.query(AuthToken).filter(AuthToken.id == row.id, AuthToken.used_at.is_(None), AuthToken.expires_at > now).update({"used_at": now})
    if not claimed:
        raise HTTPException(400, "Reset token is invalid or has already been used.")
    db.query(AuthToken).filter_by(user_id=user.id, kind="password_reset", used_at=None).update({"used_at": now})
    db.query(UserSession).filter_by(user_id=user.id).update({"revoked":True})
    db.query(PushDevice).filter_by(user_id=user.id).delete()
    credential.password_hash=hash_password(password); auth_db.commit()
    db.commit()
    return {"ok":True,"message":"Password updated. Sign in again with the new password."}


# Dashboard, groups and invitations
@app.get("/api/v1/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    trips = db.query(Trip).join(TripMember, TripMember.trip_id == Trip.id, isouter=True).filter(or_(Trip.owner_id == user.id, TripMember.user_id == user.id)).distinct().all()
    groups = group_query(db, user).all()
    unread = db.query(Notification).filter_by(user_id=user.id, read=False).count()
    return {"user": user_data(user), "trips": [serialize_trip(db, x, user) for x in trips], "groups": [plain(g) for g in groups], "unread_notifications": unread,
            "upcoming": len([t for t in trips if t.status not in ("completed", "dropped")]), "pending_approvals": db.query(Property).filter_by(status="pending").count() if user.role == "admin" else 0}


@app.get("/api/v1/groups")
def list_groups(user: User = Depends(current_user), db: Session = Depends(get_db)):
    groups = group_query(db, user).all()
    result = []
    for g in groups:
        members = db.query(GroupMember).filter_by(group_id=g.id).all()
        result.append({**plain(g), "members": [plain(x) for x in members], "active_count": sum(x.status == "active" for x in members), "pending_count": sum(x.status == "pending" for x in members), "trips_count": db.query(Trip).filter_by(group_id=g.id).count()})
    return result


@app.post("/api/v1/groups", status_code=201)
def create_group(payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = TravelGroup(name=require_text(payload, "name", 120), description=require_text(payload, "description", 1200, True), category=require_text(payload, "category", 40, True) or "Friends", owner_id=user.id)
    db.add(group); db.flush()
    db.add(GroupMember(group_id=group.id, user_id=user.id, name=user.name, email=user.email, role="admin", status="active"))
    audit(db, user.id, "group", group.id, "group.created"); db.commit()
    return {**plain(group), "members": [plain(db.query(GroupMember).filter_by(group_id=group.id).first())]}


@app.get("/api/v1/groups/{group_id}")
def get_group(group_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = require_group_access(db, group_id, user, admin=True)
    members = db.query(GroupMember).filter_by(group_id=group.id).all()
    member_trips = db.query(TripMember.trip_id).filter_by(user_id=user.id)
    trips = db.query(Trip).filter(Trip.group_id == group.id, or_(Trip.owner_id == user.id, Trip.id.in_(member_trips))).order_by(Trip.created_at.desc()).all()
    return {**plain(group), "members": [plain(x) for x in members], "trips": [serialize_trip(db, t, user) for t in trips], "activity": [plain(x) for x in db.query(Activity).filter_by(entity="group", entity_id=group.id).order_by(Activity.created_at.desc()).limit(12).all()]}


@app.patch("/api/v1/groups/{group_id}")
def edit_group(group_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = require_group_access(db, group_id, user, admin=True)
    role = db.query(GroupMember).filter_by(group_id=group_id, user_id=user.id, status="active").first()
    if group.owner_id != user.id and (not role or role.role != "admin") and user.role != "admin":
        raise HTTPException(403, "Only group administrators can change settings.")
    if "name" in payload: group.name = require_text(payload, "name", 120)
    if "description" in payload: group.description = require_text(payload, "description", 1200, True)
    if "category" in payload: group.category = require_text(payload, "category", 40)
    audit(db, user.id, "group", group.id, "group.updated"); db.commit()
    return plain(group)


@app.post("/api/v1/groups/{group_id}/invitations", status_code=201)
def invite_group_member(group_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = require_group_access(db, group_id, user)
    member = db.query(GroupMember).filter_by(group_id=group_id, user_id=user.id, status="active").first()
    if group.owner_id != user.id and (not member or member.role != "admin"):
        raise HTTPException(403, "Only group administrators can invite people.")
    email = require_text(payload, "email", 320).lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email): raise HTTPException(422, "Enter a valid email address.")
    existing = db.query(GroupMember).filter_by(group_id=group_id, email=email).first()
    if existing and existing.status in ("active", "pending"):
        raise HTTPException(409, "This person is already in the group or has an open invitation.")
    linked_user = db.query(User).filter(func.lower(User.email) == email).first()
    invitee_name = require_text(payload, "name", 100, True) or (linked_user.name if linked_user else email.split("@")[0])
    import secrets
    token = secrets.token_urlsafe(32)
    if existing:
        existing.user_id = linked_user.id if linked_user else None; existing.name = invitee_name; existing.status = "pending"; existing.invite_token = token; existing.invite_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)
        row = existing
    else:
        row = GroupMember(group_id=group_id, user_id=linked_user.id if linked_user else None, name=invitee_name, email=email, status="pending", invite_token=token, invite_expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7))
        db.add(row)
    audit(db, user.id, "group", group_id, "group.invitation_created", {"email": email})
    if linked_user: notify(db, linked_user.id, "group", "You're invited to a travel group", f"{user.name} invited you to {group.name}.", "/groups")
    db.commit()
    return {**plain(row), "share_url": f"/invite/group/{token}", "delivery": "pending email provider configuration"}


@app.get("/api/v1/groups/invitations/{token}")
def preview_group_invite(token: str, db: Session = Depends(get_db)):
    row = db.query(GroupMember).filter_by(invite_token=token, status="pending").first()
    if not row or not row.invite_expires_at or row.invite_expires_at.replace(tzinfo=None) < utcnow().replace(tzinfo=None): raise HTTPException(404, "Invitation is invalid or expired.")
    group = db.get(TravelGroup, row.group_id)
    return {"group": group.name, "expires_at": plain(row.invite_expires_at)}


@app.post("/api/v1/groups/invitations/{token}/respond")
def respond_group_invite(token: str, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.query(GroupMember).filter_by(invite_token=token, status="pending").first()
    if not row or row.email.lower() != user.email.lower(): raise HTTPException(404, "Invitation not found for this account.")
    if not row.invite_expires_at or row.invite_expires_at.replace(tzinfo=None) < utcnow().replace(tzinfo=None): raise HTTPException(410, "This invitation has expired.")
    action = payload.get("action")
    if action not in ("accept", "decline"): raise HTTPException(422, "Choose accept or decline.")
    row.status = "active" if action == "accept" else "declined"; row.user_id = user.id; row.invite_token = None
    audit(db, user.id, "group", row.group_id, f"group.invitation_{action}"); db.commit()
    return plain(row)


@app.post("/api/v1/groups/{group_id}/invitations/{member_id}/resend")
def resend_group_invite(group_id: int, member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group=require_group_access(db,group_id,user)
    if group.owner_id!=user.id: raise HTTPException(403,"Only the group creator can resend this invitation.")
    row=db.query(GroupMember).filter_by(group_id=group_id,id=member_id,status="pending").first()
    if not row: raise HTTPException(404,"Pending invitation not found.")
    import secrets
    token=secrets.token_urlsafe(32); row.invite_token=token; row.invite_expires_at=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(days=7)
    db.commit(); return {**plain(row),"share_url":f"/invite/group/{token}","delivery":"pending email provider configuration"}


@app.post("/api/v1/groups/{group_id}/members/{member_id}/role")
def group_member_role(group_id: int, member_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = require_group_access(db, group_id, user)
    if group.owner_id != user.id: raise HTTPException(403, "Only the group creator can assign administrators.")
    row = db.query(GroupMember).filter_by(id=member_id, group_id=group_id, status="active").first()
    if not row: raise HTTPException(404, "Active group member not found.")
    role = payload.get("role")
    if role not in ("admin", "member"): raise HTTPException(422, "Role must be admin or member.")
    row.role = role; db.commit(); return plain(row)


@app.delete("/api/v1/groups/{group_id}/members/{member_id}")
def remove_group_member(group_id: int, member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = require_group_access(db, group_id, user)
    row = db.query(GroupMember).filter_by(id=member_id, group_id=group_id).first()
    if not row: raise HTTPException(404, "Group member not found.")
    if row.user_id != user.id and group.owner_id != user.id: raise HTTPException(403, "Only the person or group creator can remove this member.")
    if row.user_id == group.owner_id: raise HTTPException(409, "The group creator cannot leave before transferring ownership.")
    row.status = "removed"; db.commit(); return {"ok": True}


# Trips, participants, itineraries, polls and shared expenses
def commit_trip_change(db: Session, trip_id: int, actor_id: int, event_type: str, record_id: int) -> None:
    event_streamer.emit_in_tx(db, topic="trip-events", event_type=event_type,
                              aggregate_type="trip", aggregate_id=trip_id,
                              actor_id=actor_id, payload={"record_id": record_id})
    db.commit()
    event_streamer.publish_local(db)


@app.get("/api/v1/trips")
def list_trips(user: User = Depends(current_user), db: Session = Depends(get_db)):
    visibility = [Trip.owner_id == user.id, TripMember.user_id == user.id]
    if user.role == "traveller":
        visibility.append(Trip.privacy == "public")
    rows = db.query(Trip).join(TripMember, TripMember.trip_id == Trip.id, isouter=True).filter(or_(*visibility)).distinct().order_by(Trip.created_at.desc()).all()
    return [serialize_trip(db, x, user) for x in rows]


@app.post("/api/v1/trips", status_code=201)
def create_trip(payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    name = require_text(payload, "name", 140)
    start = require_text(payload, "start_date", 10, True); end = require_text(payload, "end_date", 10, True)
    try:
        if start: date.fromisoformat(start)
        if end: date.fromisoformat(end)
        if start and end and date.fromisoformat(end) < date.fromisoformat(start): raise ValueError()
    except ValueError: raise HTTPException(422, "Use valid dates and make the end date no earlier than the start date.")
    group_id = payload.get("group_id")
    group = require_group_access(db, int(group_id), user) if group_id else None
    expected = int(payload.get("expected_size", 4)); minimum = int(payload.get("minimum_size", 2))
    if expected < 1 or minimum < 1 or minimum > expected or expected > 100: raise HTTPException(422, "Participant numbers must be between 1 and 100, with minimum no larger than expected.")
    interests = payload.get("interests", [])
    if not isinstance(interests, list) or len(interests) > 20: raise HTTPException(422, "Interests must be a short list.")
    trip = Trip(name=name, destination=require_text(payload,"destination",120,True), departure=require_text(payload,"departure",120,True), start_date=start, end_date=end,
        flexible_dates=bool(payload.get("flexible_dates",False)), budget_pp=positive_number(payload.get("budget_pp",0),"budget"), expected_size=expected, minimum_size=minimum,
        deadline=require_text(payload,"deadline",10,True), accommodation=require_text(payload,"accommodation",40,True) or "Any", interests=interests,
        privacy=payload.get("privacy","invite") if payload.get("privacy") in ("invite","group","public") else "invite", description=require_text(payload,"description",2000,True),
        group_id=group.id if group else None, owner_id=user.id, status="interest")
    db.add(trip); db.flush()
    db.add(TripMember(trip_id=trip.id,user_id=user.id,name=user.name,email=user.email,role="organizer",interest="organizer"))
    if group:
        import secrets
        for gm in db.query(GroupMember).filter_by(group_id=group.id,status="active").all():
            if gm.user_id != user.id:
                account = db.get(User, gm.user_id) if gm.user_id else None
                linked_id = gm.user_id if not PRODUCTION or (account and account.email_verified) else None
                db.add(TripMember(trip_id=trip.id,user_id=linked_id,name=gm.name,email=gm.email,interest="invited",invite_token=secrets.token_urlsafe(32),invite_expires_at=utcnow().replace(tzinfo=None)+timedelta(days=7)))
    audit(db,user.id,"trip",trip.id,"trip.created",{"group_id":group.id if group else None})
    event_streamer.emit_in_tx(db,topic="trip-events",event_type="trip.created",aggregate_type="trip",aggregate_id=trip.id,actor_id=user.id,payload={"name":trip.name,"destination":trip.destination})
    db.commit()
    event_streamer.publish_local(db)
    return serialize_trip(db, trip, user)


@app.get("/api/v1/trips/{trip_id}")
def get_trip(trip_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    trip = db.get(Trip, trip_id)
    if not trip:
        raise HTTPException(404, "Trip not found.")
    membership = db.query(TripMember.id).filter_by(trip_id=trip_id, user_id=user.id).first()
    if trip.owner_id != user.id and not membership and not (trip.privacy == "public" and user.role == "traveller"):
        raise HTTPException(403, "This trip is private.")
    return serialize_trip(db, trip, user)


@app.patch("/api/v1/trips/{trip_id}")
def update_trip(trip_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    trip = require_trip_access(db, trip_id, user)
    if trip.owner_id != user.id: raise HTTPException(403,"Only the trip organiser can edit trip settings.")
    fields = {"name": ("name",140),"destination":("destination",120),"departure":("departure",120),"start_date":("start_date",10),"end_date":("end_date",10),"deadline":("deadline",10),"description":("description",2000),"accommodation":("accommodation",40)}
    for key,(field,limit) in fields.items():
        if key in payload: setattr(trip,field,require_text(payload,key,limit,True))
    if "budget_pp" in payload: trip.budget_pp=positive_number(payload["budget_pp"],"budget")
    audit(db,user.id,"trip",trip.id,"trip.updated"); db.commit(); return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/interest")
def update_interest(trip_id: int, payload: InterestData, user: User = Depends(current_user), db: Session = Depends(get_db)):
    trip = db.get(Trip,trip_id)
    if not trip: raise HTTPException(404,"Trip not found.")
    if trip.status in ("dropped","completed"): raise HTTPException(409,"This trip is no longer collecting responses.")
    if payload.interest not in ("interested","maybe","not_interested"): raise HTTPException(422,"Select interested, maybe, or not interested.")
    row = db.query(TripMember).filter_by(trip_id=trip_id,user_id=user.id).first()
    if not row and (not PRODUCTION or user.email_verified):
        row=db.query(TripMember).filter(TripMember.trip_id==trip_id,func.lower(TripMember.email)==user.email.lower()).first()
        if row: row.user_id=user.id
    if row and row.interest == "invited":
        if row.invite_expires_at and row.invite_expires_at.replace(tzinfo=None) < utcnow().replace(tzinfo=None):
            raise HTTPException(410, "This invitation has expired. Ask the organiser for a new link.")
        if PRODUCTION and not user.email_verified:
            raise HTTPException(403, "Use the invitation link from the organiser to respond.")
    if not row:
        if (trip.privacy != "public" or user.role != "traveller"
                or db.query(TripMember.id).filter_by(trip_id=trip_id,email=user.email).first()):
            raise HTTPException(403,"Use the invitation link from the organiser to respond.")
        row=TripMember(trip_id=trip_id,user_id=user.id,name=user.name,email=user.email); db.add(row)
    row.interest=payload.interest; row.note=payload.note[:1000]
    row.invite_token=None
    notify(db,trip.owner_id,"trip",f"{user.name} responded to {trip.name}",f"Response: {payload.interest.replace('_',' ')}.","/trips")
    audit(db,user.id,"trip",trip.id,"trip.interest_updated",{"interest":payload.interest}); db.commit()
    return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/members")
def invite_trip_member(trip_id: int,payload: dict,user: User=Depends(current_user),db: Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    if trip.owner_id != user.id: raise HTTPException(403,"Only the organiser can invite participants.")
    email=require_text(payload,"email",320).lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email): raise HTTPException(422,"Enter a valid email address.")
    row=db.query(TripMember).filter_by(trip_id=trip_id,email=email).first()
    if row and (row.user_id == trip.owner_id or participating(trip, row)):
        raise HTTPException(409,"This person is already participating.")
    account=db.query(User).filter(func.lower(User.email)==email).first()
    import secrets
    row = row or TripMember(trip_id=trip_id, email=email)
    row.user_id = account.id if account and (not PRODUCTION or account.email_verified) else None
    row.name = require_text(payload,"name",100,True) or (account.name if account else email.split("@")[0])
    row.interest = "invited"
    row.invite_token = secrets.token_urlsafe(32)
    row.invite_expires_at = utcnow().replace(tzinfo=None) + timedelta(days=7)
    db.add(row); notify(db,account.id if account else None,"trip",f"Trip invitation: {trip.name}",f"{user.name} invited you to a trip.","/trips"); db.commit(); return {**plain(row),"share_url":f"/invite/trip/{row.invite_token}","delivery":"pending email provider configuration"}


@app.get("/api/v1/trips/invitations/{token}")
def preview_trip_invite(token:str,db:Session=Depends(get_db)):
    row=db.query(TripMember).filter_by(invite_token=token,interest="invited").first()
    if not row or not row.invite_expires_at or row.invite_expires_at.replace(tzinfo=None)<utcnow().replace(tzinfo=None): raise HTTPException(404,"Trip invitation is invalid or expired.")
    trip=db.get(Trip,row.trip_id)
    return {"trip":trip.name,"destination":trip.destination,"expires_at":plain(row.invite_expires_at)}


@app.post("/api/v1/trips/invitations/{token}/respond")
def respond_trip_invite(token:str,payload:InterestData,user:User=Depends(current_user),db:Session=Depends(get_db)):
    row=db.query(TripMember).filter_by(invite_token=token,interest="invited").first()
    if not row or row.email.lower()!=user.email.lower(): raise HTTPException(404,"Invitation not found for this account.")
    if not row.invite_expires_at or row.invite_expires_at.replace(tzinfo=None)<utcnow().replace(tzinfo=None): raise HTTPException(410,"This invitation has expired.")
    if payload.interest not in ("interested","maybe","not_interested"): raise HTTPException(422,"Choose interested, maybe, or not interested.")
    trip=db.get(Trip,row.trip_id)
    if trip.status in ("dropped", "completed"):
        raise HTTPException(409, "This trip is no longer collecting responses.")
    row.user_id=user.id;row.interest=payload.interest;row.note=payload.note[:1000];row.invite_token=None
    notify(db,trip.owner_id,"trip",f"{user.name} responded to {trip.name}",f"Response: {payload.interest.replace('_',' ')}.","/trips");audit(db,user.id,"trip",trip.id,"trip.invitation_responded",{"interest":payload.interest});db.commit();return plain(row)


@app.post("/api/v1/trips/{trip_id}/confirm")
def confirm_trip(trip_id: int,payload: dict,user: User=Depends(current_user),db: Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    if trip.owner_id != user.id: raise HTTPException(403,"Only the organiser can confirm a trip.")
    if trip.status in ("dropped","completed"): raise HTTPException(409,"A closed trip cannot be confirmed.")
    accepted_ids = member_ids(db, trip_id)
    count=db.query(TripMember).filter(TripMember.trip_id==trip_id,TripMember.user_id.in_(accepted_ids),TripMember.interest.in_(["interested","organizer"])).count()
    force=bool(payload.get("continue_below_minimum",False))
    if count<trip.minimum_size and not force: raise HTTPException(409,f"{count} interested participant(s); {trip.minimum_size} required. Extend the deadline or explicitly continue with fewer.")
    trip.status="confirmed"
    for uid in member_ids(db,trip_id):
        if uid != user.id: notify(db,uid,"trip",f"{trip.name} is confirmed","The organiser confirmed this TripSync plan. External bookings remain separate.","/trips")
    audit(db,user.id,"trip",trip.id,"trip.confirmed",{"below_minimum":count<trip.minimum_size})
    event_streamer.emit_in_tx(db,topic="trip-events",event_type="trip.confirmed",aggregate_type="trip",aggregate_id=trip.id,actor_id=user.id,payload={"status":"confirmed"})
    db.commit()
    event_streamer.publish_local(db)
    return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/extend-deadline")
def extend_trip_deadline(trip_id: int,payload: dict,user: User=Depends(current_user),db: Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    if trip.owner_id!=user.id: raise HTTPException(403,"Only the organiser can extend the deadline.")
    deadline=require_text(payload,"deadline",10)
    try: date.fromisoformat(deadline)
    except ValueError: raise HTTPException(422,"Use a valid YYYY-MM-DD deadline.")
    trip.deadline=deadline; trip.status="interest"; db.commit(); return plain(trip)


@app.post("/api/v1/trips/{trip_id}/transition")
def transition_trip(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    if trip.owner_id!=user.id: raise HTTPException(403,"Only the organiser can change the trip lifecycle.")
    transitions={"confirmed":{"planning"},"planning":{"upcoming"},"upcoming":{"ongoing"},"ongoing":{"completed"}}
    target=payload.get("status")
    if target not in transitions.get(trip.status,set()): raise HTTPException(409,f"Cannot move this trip from {trip.status} to {target}.")
    trip.status=target
    for uid in set(member_ids(db,trip_id))-{user.id}: notify(db,uid,"trip",f"{trip.name} is now {target}",f"The organiser updated the trip lifecycle to {target}.","/trips")
    audit(db,user.id,"trip",trip.id,"trip.lifecycle_changed",{"status":target})
    event_streamer.emit_in_tx(db,topic="trip-events",event_type="trip.lifecycle_changed",aggregate_type="trip",aggregate_id=trip.id,actor_id=user.id,payload={"status":target})
    db.commit()
    event_streamer.publish_local(db)
    return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/drop")
def drop_trip(trip_id: int,payload: dict,user: User=Depends(current_user),db: Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    if trip.owner_id!=user.id: raise HTTPException(403,"Only the organiser can drop this trip plan.")
    if trip.status in ("dropped","completed"): raise HTTPException(409,"This trip is already closed.")
    reason=require_text(payload,"reason",180)
    if reason not in ("Insufficient participants","Budget constraints","Date conflicts","Changed plans","Destination disagreement","Other"):
        raise HTTPException(422,"Select a cancellation reason from the available options.")
    trip.status="dropped"; trip.drop_reason=reason
    for uid in set(member_ids(db,trip_id)):
        notify(db,uid,"trip",f"{trip.name} plan was dropped",f"Reason: {reason}. Cancelling this TripSync plan does not cancel bookings made independently through external providers.","/trips")
    audit(db,user.id,"trip",trip.id,"trip.dropped",{"reason":reason})
    event_streamer.emit_in_tx(db,topic="trip-events",event_type="trip.dropped",aggregate_type="trip",aggregate_id=trip.id,actor_id=user.id,payload={"reason":reason})
    db.commit()
    event_streamer.publish_local(db)
    return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/duplicate",status_code=201)
def duplicate_trip(trip_id: int,user: User=Depends(current_user),db: Session=Depends(get_db)):
    source=require_trip_access(db,trip_id,user)
    trip=Trip(name=f"{source.name} (copy)",destination=source.destination,departure=source.departure,start_date="",end_date="",flexible_dates=source.flexible_dates,budget_pp=source.budget_pp,expected_size=source.expected_size,minimum_size=source.minimum_size,deadline="",accommodation=source.accommodation,interests=source.interests,privacy="invite",description=source.description,group_id=source.group_id,owner_id=user.id,status="interest")
    db.add(trip); db.flush(); db.add(TripMember(trip_id=trip.id,user_id=user.id,name=user.name,email=user.email,role="organizer",interest="organizer")); db.commit(); return serialize_trip(db,trip,user)


@app.post("/api/v1/trips/{trip_id}/itinerary",status_code=201)
def add_itinerary(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    item=ItineraryItem(trip_id=trip_id,day=int(payload.get("day",1)),time=require_text(payload,"time",10,True),title=require_text(payload,"title",160),location=require_text(payload,"location",160,True),description=require_text(payload,"description",1600,True),cost=positive_number(payload.get("cost",0),"cost"),url=require_text(payload,"url",500,True),created_by=user.id)
    if item.day<1 or item.day>60: raise HTTPException(422,"Day must be between 1 and 60.")
    if item.url and urlparse(item.url).scheme not in ("https","http"): raise HTTPException(422,"Activity links must use http or https.")
    db.add(item)
    db.flush()
    audit(db, user.id, "trip", trip_id, "itinerary.item_added")
    commit_trip_change(db, trip_id, user.id, "itinerary.item_added", item.id)
    return plain(item)


@app.post("/api/v1/trips/{trip_id}/itinerary/{item_id}/vote")
def vote_itinerary(trip_id:int,item_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    item=db.query(ItineraryItem).filter_by(id=item_id,trip_id=trip_id).with_for_update().first()
    if not item: raise HTTPException(404,"Itinerary suggestion not found.")
    votes=list(item.votes or [])
    if user.id in votes: votes.remove(user.id)
    else: votes.append(user.id)
    item.votes = votes
    commit_trip_change(db, trip_id, user.id, "itinerary.item_voted", item.id)
    return plain(item)


@app.delete("/api/v1/trips/{trip_id}/itinerary/{item_id}")
def delete_itinerary(trip_id:int,item_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user); item=db.query(ItineraryItem).filter_by(id=item_id,trip_id=trip_id).first()
    if not item: raise HTTPException(404,"Itinerary item not found.")
    if trip.owner_id!=user.id and item.created_by!=user.id: raise HTTPException(403,"Only the organiser or suggestion author can remove this item.")
    db.delete(item)
    commit_trip_change(db, trip_id, user.id, "itinerary.item_removed", item.id)
    return {"ok": True}


@app.post("/api/v1/trips/{trip_id}/itinerary/{item_id}/reminders",status_code=201)
def create_itinerary_reminder(trip_id:int,item_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    item=db.query(ItineraryItem).filter_by(id=item_id,trip_id=trip_id).first()
    if not item: raise HTTPException(404,"Itinerary item not found.")
    value=require_text(payload,"remind_at",40)
    try:
        remind_at=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:
        raise HTTPException(422,"Choose a valid reminder date and time.")
    if remind_at.tzinfo is None or remind_at.utcoffset() is None:
        raise HTTPException(422,"Reminder time must include a timezone.")
    remind_at=remind_at.astimezone(timezone.utc)
    if remind_at<=datetime.now(timezone.utc):
        raise HTTPException(422,"Reminder time must be in the future.")
    recipients=set(member_ids(db, trip_id))
    rows=[
        Reminder(
            trip_id=trip_id,
            itinerary_item_id=item_id,
            user_id=recipient_id,
            created_by=user.id,
            remind_at=remind_at,
        )
        for recipient_id in recipients
    ]
    db.add_all(rows)
    audit(db,user.id,"trip",trip_id,"itinerary.reminder_scheduled",{"item_id":item_id,"remind_at":remind_at.isoformat(),"recipients":len(rows)})
    db.commit()
    return {"scheduled":True,"remind_at":remind_at.isoformat(),"recipient_count":len(rows),"delivery":"In-app notifications and optional opt-in mobile push"}


@app.post("/api/v1/trips/{trip_id}/polls",status_code=201)
def create_poll(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    choices=payload.get("choices")
    if not isinstance(choices,list) or not 2<=len(choices)<=12 or any(not isinstance(x,str) or not x.strip() for x in choices): raise HTTPException(422,"Add between 2 and 12 poll options.")
    if len({x.strip().casefold() for x in choices}) != len(choices): raise HTTPException(422,"Poll options must be unique.")
    poll=Poll(trip_id=trip_id,question=require_text(payload,"question",240),choices=[x.strip()[:100] for x in choices],multi_select=bool(payload.get("multi_select",False)),deadline=require_text(payload,"deadline",10,True),created_by=user.id)
    db.add(poll); db.commit(); return plain(poll)


@app.post("/api/v1/trips/{trip_id}/polls/{poll_id}/vote")
def cast_poll_vote(trip_id:int,poll_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user); poll=db.query(Poll).filter_by(id=poll_id,trip_id=trip_id).first()
    if not poll: raise HTTPException(404,"Poll not found.")
    if poll.closed or (poll.deadline and poll.deadline < date.today().isoformat()): raise HTTPException(409,"This poll is closed.")
    selection=payload.get("choices") if poll.multi_select else [payload.get("choice")]
    if not isinstance(selection,list) or not selection or len(selection)!=(len(set(selection))) or any(x not in poll.choices for x in selection): raise HTTPException(422,"Choose valid poll options.")
    votes=dict(poll.votes or {})
    votes[str(user.id)]=selection
    poll.votes=votes; db.commit(); return plain(poll)


@app.post("/api/v1/trips/{trip_id}/discussion",status_code=201)
def add_trip_comment(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user)
    body=require_text(payload,"body",2000)
    row=Activity(user_id=user.id,entity="trip",entity_id=trip.id,action="discussion.comment",details={"author":user.name,"body":body})
    db.add(row)
    for uid in set(member_ids(db,trip_id))-{user.id}: notify(db,uid,"trip",f"New discussion on {trip.name}",f"{user.name} added a comment to the trip discussion.","/trips")
    db.commit();return plain(row)


@app.get("/api/v1/trips/{trip_id}/discussion")
def list_trip_comments(trip_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    rows=db.query(Activity).filter_by(entity="trip",entity_id=trip_id,action="discussion.comment").order_by(Activity.created_at.asc()).limit(100).all()
    return [plain(x) for x in rows]


@app.post("/api/v1/trips/{trip_id}/polls/{poll_id}/close")
def close_poll(trip_id:int,poll_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    trip=require_trip_access(db,trip_id,user); poll=db.query(Poll).filter_by(id=poll_id,trip_id=trip_id).first()
    if not poll: raise HTTPException(404,"Poll not found.")
    if trip.owner_id!=user.id and poll.created_by!=user.id: raise HTTPException(403,"Only the organiser or poll creator can close it.")
    poll.closed=True; db.commit(); return plain(poll)


@app.post("/api/v1/trips/{trip_id}/expenses",status_code=201)
def create_expense(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    amount=positive_number(payload.get("amount"),"amount",100000000)
    if amount<=0: raise HTTPException(422,"Amount must be greater than zero.")
    currency=str(payload.get("currency","INR")).upper()
    if currency not in ("INR","USD","EUR","GBP"):
        raise HTTPException(422,"Choose INR, USD, EUR, or GBP.")
    raw_rate=payload.get("exchange_rate_to_inr",1 if currency=="INR" else None)
    if raw_rate is None:
        raise HTTPException(422,"Enter the receipt exchange rate in INR per 1 unit of the expense currency.")
    try:
        exchange_rate=round(float(raw_rate),6)
    except (ValueError,TypeError,OverflowError):
        raise HTTPException(422,"Enter a valid exchange rate.")
    if not 0<exchange_rate<=100000 or (currency=="INR" and exchange_rate!=1):
        raise HTTPException(422,"Exchange rate must be greater than zero; INR expenses must use rate 1.")
    submitted_source=require_text(payload,"exchange_rate_source",100,True)
    rate_source="identity conversion" if currency=="INR" else "manual receipt"
    rate_date=require_text(payload,"exchange_rate_date",10,True)
    if currency!="INR" and submitted_source not in ("", "manual receipt"):
        reference=cache.get("fx_reference",f"{currency}:INR")
        if not reference or reference.get("date")!=rate_date or round(reference["rate"],6)!=exchange_rate or reference["source"]!=submitted_source:
            raise HTTPException(409,"The reference rate is no longer cached. Fetch it again or enter your receipt rate manually.")
        rate_source=reference["source"]
    elif currency=="INR":
        rate_date=""
    if rate_date:
        try:
            date.fromisoformat(rate_date)
        except ValueError:
            raise HTTPException(422,"Exchange-rate date must use YYYY-MM-DD.")
    participants=payload.get("participants",[user.id])
    allowed=set(member_ids(db,trip_id))
    if not isinstance(participants,list) or not participants: raise HTTPException(422,"Select one or more trip participants.")
    try:
        participants=list(dict.fromkeys(int(str(uid)) for uid in participants))
        payer=int(str(payload.get("payer_id",user.id)))
    except ValueError as exc:
        raise HTTPException(422,"Select valid trip participants and a payer.") from exc
    if not set(participants)<=allowed or payer not in allowed:
        raise HTTPException(422,"Select valid trip participants and a payer.")
    receipt_minor=round(amount*100)
    shares_payload=payload.get("shares")
    if shares_payload:
        if not isinstance(shares_payload,dict):
            raise HTTPException(422,"Custom shares must be an object of participant IDs and amounts.")
        original_shares={key:round(positive_number(value,"share",100000000)*100) for key,value in shares_payload.items()}
        if set(original_shares)!={str(uid) for uid in participants} or sum(original_shares.values())!=receipt_minor:
            raise HTTPException(422,"Custom shares must include each selected participant and add up to the receipt total in its original currency.")
    else:
        each,remainder=divmod(receipt_minor,len(participants))
        original_shares={str(uid):each+int(index<remainder) for index,uid in enumerate(participants)}
    fx=Decimal(str(exchange_rate))
    converted={key:minor*fx for key,minor in original_shares.items()}
    total_minor=int((receipt_minor*fx).to_integral_value(rounding=ROUND_HALF_UP))
    base_total=total_minor/100
    if not 0<base_total<=100000000:
        raise HTTPException(422,"The converted total must be between INR 0.01 and INR 100,000,000.")
    minor_shares={key:int(value) for key,value in converted.items()}
    by_remainder=sorted(converted,key=lambda key:converted[key]-minor_shares[key],reverse=True)
    for key in by_remainder[:total_minor-sum(minor_shares.values())]:
        minor_shares[key]+=1
    shares={key:minor/100 for key,minor in minor_shares.items()}
    expense=Expense(trip_id=trip_id,title=require_text(payload,"title",160),category=require_text(payload,"category",40,True) or "Other",amount=amount,currency=currency,exchange_rate_to_inr=exchange_rate,exchange_rate_source=rate_source,exchange_rate_date=rate_date,payer_id=payer,participants=participants,shares=shares)
    db.add(expense)
    db.flush()
    audit(db,user.id,"trip",trip_id,"expense.created",{"amount":amount,"currency":currency,"base_amount_inr":base_total,"exchange_rate_to_inr":exchange_rate,"exchange_rate_source":rate_source,"exchange_rate_date":rate_date})
    commit_trip_change(db, trip_id, user.id, "expense.created", expense.id)
    return expense_data(expense)


@app.get("/api/v1/trips/{trip_id}/expenses/balances")
def expense_balances(trip_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user); members={m.user_id: m.name for m in db.query(TripMember).filter_by(trip_id=trip_id).all() if m.user_id}
    rows=db.query(Expense).filter_by(trip_id=trip_id).all(); balances={};converted_rows=[];unconverted=[]
    for exp in rows:
        if exp.currency!="INR" and exp.exchange_rate_to_inr is None:
            unconverted.append({"expense_id":exp.id,"title":exp.title,"amount":float(exp.amount),"currency":exp.currency,"reason":"Legacy foreign-currency record has no saved receipt exchange rate."})
            continue
        converted_rows.append(exp)
        if exp.settled: continue
        base_amount=round(sum(float(value) for value in (exp.shares or {}).values()),2)
        balances[exp.payer_id]=balances.get(exp.payer_id,0)+base_amount
        for uid,share in (exp.shares or {}).items(): balances[int(uid)]=balances.get(int(uid),0)-float(share)
    settlements=db.query(Settlement).filter_by(trip_id=trip_id).all()
    for settlement in settlements:
        if settlement.status=="received":
            balances[settlement.from_user_id]=balances.get(settlement.from_user_id,0)+float(settlement.amount)
            balances[settlement.to_user_id]=balances.get(settlement.to_user_id,0)-float(settlement.amount)
    debtors=[[uid,int(round(-value*100))] for uid,value in balances.items() if value < -0.005]
    creditors=[[uid,int(round(value*100))] for uid,value in balances.items() if value > 0.005]
    debtors.sort(key=lambda row:row[0]);creditors.sort(key=lambda row:row[0])
    suggested=[]
    debtor_idx=creditor_idx=0
    while debtor_idx<len(debtors) and creditor_idx<len(creditors):
        debtor_id,debt=debtors[debtor_idx];creditor_id,credit=creditors[creditor_idx]
        cents=min(debt,credit)
        if cents>0:
            suggested.append({
                "from_user_id":debtor_id,
                "from_name":members.get(debtor_id,"Member"),
                "to_user_id":creditor_id,
                "to_name":members.get(creditor_id,"Member"),
                "amount":round(cents/100,2),
                "currency":"INR",
            })
        debtors[debtor_idx][1]-=cents;creditors[creditor_idx][1]-=cents
        if debtors[debtor_idx][1]==0: debtor_idx+=1
        if creditors[creditor_idx][1]==0: creditor_idx+=1
    return {"balances":[{"member_id":uid,"name":members.get(uid,"Member"),"net":round(value,2)} for uid,value in balances.items()],"total":round(sum(sum(float(value) for value in (x.shares or {}).values()) for x in converted_rows),2),"currency":"INR","unconverted_expenses":unconverted,"suggested_settlements":suggested,"settlements":[{**plain(x),"from_name":members.get(x.from_user_id,"Member"),"to_name":members.get(x.to_user_id,"Member")} for x in settlements],"note":"Receipt amounts stay in their original currencies. Balances and settlement suggestions are in INR using each saved INR-per-unit receipt rate (not a live exchange-rate feed). Suggested transfers use greedy netting to simplify settle-up; this is not guaranteed globally minimal. Confirm rates and payments with the group. Legacy foreign-currency entries without a rate are excluded until reviewed. TripSync does not initiate or verify payments."}


@app.post("/api/v1/trips/{trip_id}/settlements",status_code=201)
def create_settlement(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)
    allowed=set(member_ids(db,trip_id));from_id=int(payload.get("from_user_id",0));to_id=int(payload.get("to_user_id",0))
    amount=positive_number(payload.get("amount"),"settlement amount",100000000)
    if from_id not in allowed or to_id not in allowed or from_id==to_id: raise HTTPException(422,"Select two different trip participants.")
    if amount<=0: raise HTTPException(422,"Settlement amount must be greater than zero.")
    row=Settlement(trip_id=trip_id,from_user_id=from_id,to_user_id=to_id,amount=amount,note=require_text(payload,"note",300,True),created_by=user.id,status="proposed")
    db.add(row)
    db.flush()
    notify(db,from_id,"expense","Settlement suggestion",f"A TripSync member recorded a proposed settlement of ₹{amount:.2f}.","/trips")
    commit_trip_change(db, trip_id, user.id, "settlement.created", row.id)
    return plain(row)


@app.get("/api/v1/trips/{trip_id}/settlements")
def list_settlements(trip_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user);rows=db.query(Settlement).filter_by(trip_id=trip_id).order_by(Settlement.created_at.desc()).all()
    names={m.user_id:m.name for m in db.query(TripMember).filter_by(trip_id=trip_id).all() if m.user_id}
    return [{**plain(x),"from_name":names.get(x.from_user_id,"Member"),"to_name":names.get(x.to_user_id,"Member")} for x in rows]


@app.post("/api/v1/trips/{trip_id}/settlements/{settlement_id}/decision")
def settlement_decision(trip_id:int,settlement_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user);row=db.query(Settlement).filter_by(trip_id=trip_id,id=settlement_id).first()
    if not row: raise HTTPException(404,"Settlement not found.")
    decision=payload.get("decision")
    if decision=="paid" and user.id==row.from_user_id and row.status=="proposed": row.status="paid"
    elif decision=="received" and user.id==row.to_user_id and row.status=="paid": row.status="received"
    elif decision=="dismissed" and user.id in (row.from_user_id,row.to_user_id) and row.status in ("proposed","paid"): row.status="dismissed"
    else: raise HTTPException(403,"Only the payer can mark paid and only the payee can confirm receipt. No payment is sent by TripSync.")
    commit_trip_change(db, trip_id, user.id, "settlement.updated", row.id)
    return plain(row)


@app.post("/api/v1/trips/{trip_id}/expenses/{expense_id}/settle")
def settle_expense(trip_id:int,expense_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user); row=db.query(Expense).filter_by(id=expense_id,trip_id=trip_id).first()
    if not row: raise HTTPException(404,"Expense not found.")
    if row.payer_id!=user.id and db.get(Trip,trip_id).owner_id!=user.id: raise HTTPException(403,"Only the payer or organiser can mark this expense settled.")
    if not row.settled:
        row.settled = True
        commit_trip_change(db, trip_id, user.id, "expense.settled", row.id)
    return plain(row)


# Destination discovery, reviews and moderation reports
@app.get("/api/v1/destinations")
def destinations(response:Response,q:str="",category:str="",user:User=Depends(current_user),db:Session=Depends(get_db)):
    cache_key=f"q={q[:80].casefold()}:cat={category.casefold()}"
    def load():
        query=db.query(Destination)
        if q: query=query.filter(or_(Destination.name.ilike(f"%{q[:80]}%"),Destination.state.ilike(f"%{q[:80]}%"),Destination.description.ilike(f"%{q[:80]}%")))
        if category and category!="All": query=query.filter(Destination.category.ilike(f"%{category}%"))
        result=[]
        for place in query.order_by(Destination.name).all():
            reviews=db.query(Review).filter_by(destination_id=place.id,status="approved").all()
            result.append({**plain(place),"rating":round(sum(r.rating for r in reviews)/len(reviews),1) if reviews else None,"reviews_count":len(reviews),"confidence":"community sample" if reviews else "not enough reviews"})
        return result
    data,meta=cache.get_or_set("destinations",cache_key,180,load)
    response.headers["X-Cache"]="HIT" if meta["hit"] else "MISS"
    response.headers["X-Cache-Backend"]=meta["backend"]
    return data


@app.get("/api/v1/destinations/{slug}")
def destination_detail(slug:str,response:Response,user:User=Depends(current_user),db:Session=Depends(get_db)):
    def load():
        place=db.query(Destination).filter_by(slug=slug).first()
        if not place: return None
        reviews=db.query(Review).filter_by(destination_id=place.id,status="approved").order_by(Review.created_at.desc()).all()
        return {**plain(place),"rating":round(sum(r.rating for r in reviews)/len(reviews),1) if reviews else None,"reviews":[plain(r) for r in reviews],"nearby": [x.name for x in db.query(Destination).filter(Destination.id!=place.id,Destination.state==place.state).limit(3).all()]}
    data,meta=cache.get_or_set("destinations",f"slug={slug}",180,load)
    if data is None: raise HTTPException(404,"Destination not found.")
    response.headers["X-Cache"]="HIT" if meta["hit"] else "MISS"
    response.headers["X-Cache-Backend"]=meta["backend"]
    return data


@app.post("/api/v1/destinations/{slug}/reviews",status_code=201)
def add_review(slug:str,payload:ReviewData,user:User=Depends(current_user),db:Session=Depends(get_db)):
    place=db.query(Destination).filter_by(slug=slug).first()
    if not place: raise HTTPException(404,"Destination not found.")
    if db.query(Review).filter_by(destination_id=place.id,user_id=user.id).count()>=3: raise HTTPException(409,"You have reached the review limit for this destination.")
    allowed={"cleanliness","accessibility","value","safety","crowds","facilities"}
    dimensions={k:v for k,v in payload.dimensions.items() if k in allowed and isinstance(v,int) and 1<=v<=5}
    row=Review(destination_id=place.id,user_id=user.id,author=user.name,rating=payload.rating,title=payload.title.strip(),body=payload.body.strip(),dimensions=dimensions,verified_visit=payload.visited,status="pending")
    db.add(row); db.flush()
    audit(db,user.id,"review",row.id,"review.submitted")
    event_streamer.emit_in_tx(db,topic="review-events",event_type="review.submitted",aggregate_type="review",aggregate_id=row.id,actor_id=user.id,payload={"destination":slug,"rating":row.rating})
    db.commit()
    event_streamer.publish_local(db)
    return {**plain(row),"message":"Thanks. Reviews appear after a moderator approves them."}


@app.post("/api/v1/reports",status_code=201)
def report_content(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    entity=payload.get("entity"); entity_id=int(payload.get("entity_id",0)); reason=require_text(payload,"reason",240)
    if entity not in ("review","property","destination","user") or entity_id<=0: raise HTTPException(422,"Choose a valid item to report.")
    row=Report(user_id=user.id,entity=entity,entity_id=entity_id,reason=reason); db.add(row); audit(db,user.id,entity,entity_id,"content.reported"); db.commit(); return plain(row)


# Stay search, click tracking and partner portal
@app.get("/api/v1/properties")
def properties(response:Response,q:str="",destination:str="",property_type:str="",max_price:float|None=None,guests:int|None=None,private_pool:bool=False,amenities:str="",db:Session=Depends(get_db)):
    cache_key=f"q={q[:80]}:d={destination[:80]}:t={property_type[:40]}:p={max_price}:g={guests}:pool={private_pool}:a={amenities[:120]}"
    def load():
        query=db.query(Property).filter(Property.status=="approved")
        if q: query=query.filter(or_(Property.name.ilike(f"%{q[:80]}%"),Property.destination.ilike(f"%{q[:80]}%")))
        if destination: query=query.filter(Property.destination.ilike(f"%{destination[:80]}%"))
        if property_type: query=query.filter(Property.property_type.ilike(f"%{property_type[:40]}%"))
        if max_price is not None: query=query.filter(Property.price_from<=max_price)
        if guests is not None: query=query.filter(Property.capacity>=min(guests,100))
        if private_pool: query=query.filter(Property.private_pool.is_(True))
        required=[x.strip().casefold() for x in amenities.split(",") if x.strip()]
        return [property_card(db,p) for p in query.order_by(Property.featured.desc(),Property.price_from).limit(100).all() if all(any(a in x.casefold() for x in (p.amenities or [])) for a in required)]
    data,meta=cache.get_or_set("properties",cache_key,120,load)
    response.headers["X-Cache"]="HIT" if meta["hit"] else "MISS"
    response.headers["X-Cache-Backend"]=meta["backend"]
    return data


@app.get("/api/v1/properties/{property_id}")
def property_detail(property_id:int,db:Session=Depends(get_db)):
    prop=db.get(Property,property_id)
    if not prop or prop.status!="approved": raise HTTPException(404,"Property listing not found.")
    return property_card(db,prop)


@app.post("/api/v1/properties/{property_id}/contact")
def property_contact(property_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    prop=db.get(Property,property_id)
    if not prop or prop.status!="approved": raise HTTPException(404,"Property listing not found.")
    channel=payload.get("channel")
    if channel not in ("website","phone","whatsapp"): raise HTTPException(422,"Choose a supported contact channel.")
    audit(db,user.id,"property",prop.id,"contact_click",{"channel":channel}); db.commit()
    return {"channel":channel,"url":prop.booking_url if channel=="website" else f"tel:{prop.phone}" if channel=="phone" else f"https://wa.me/{re.sub(r'\D','',prop.whatsapp)}","disclaimer":"Contact/enquiry only. A click is not a confirmed booking."}


@app.post("/api/v1/partners/register",status_code=201)
def register_partner(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    existing=db.query(Partner).filter_by(user_id=user.id).first()
    if existing: raise HTTPException(409,"A partner profile already exists.")
    phone=require_text(payload,"phone",30)
    if not re.search(r"\d{7,}",phone): raise HTTPException(422,"Enter a valid contact phone number.")
    row=Partner(user_id=user.id,business_name=require_text(payload,"business_name",160),representative=require_text(payload,"representative",100),phone=phone,address=require_text(payload,"address",300),business_type=require_text(payload,"business_type",60),status="pending")
    db.add(row); audit(db,user.id,"partner",None,"partner.registration_submitted"); db.commit(); return plain(row)


@app.get("/api/v1/partners/me")
def partner_profile(user:User=Depends(current_user),db:Session=Depends(get_db)):
    row=db.query(Partner).filter_by(user_id=user.id).first()
    if not row: raise HTTPException(404,"Partner profile not found. Register a business to get started.")
    return {**plain(row),"properties":[property_card(db,p) for p in db.query(Property).filter_by(partner_id=row.id).all()]}


def valid_booking_url(value: str, key: str):
    if not value: return ""
    if len(value)>500 or urlparse(value).scheme!="https" or not urlparse(value).netloc:
        raise HTTPException(422,f"{key} must be a valid HTTPS link.")
    return value


@app.post("/api/v1/partner/properties",status_code=201)
def create_property(payload:dict,user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    partner=db.query(Partner).filter_by(user_id=user.id).first()
    if not partner or partner.status!="approved": raise HTTPException(403,"Your partner verification must be approved before adding listings.")
    booking=valid_booking_url(require_text(payload,"booking_url",500,True),"Booking website")
    phone=require_text(payload,"phone",30,True) or partner.phone
    whatsapp=require_text(payload,"whatsapp",30,True)
    if not (booking or phone or whatsapp): raise HTTPException(422,"Add at least one official website, phone number, or WhatsApp contact.")
    amenities=payload.get("amenities",[])
    if not isinstance(amenities,list) or len(amenities)>40: raise HTTPException(422,"Amenities must be a list of up to 40 items.")
    row=Property(partner_id=partner.id,name=require_text(payload,"name",180),destination=require_text(payload,"destination",120),state=require_text(payload,"state",80,True),property_type=require_text(payload,"property_type",40),description=require_text(payload,"description",3000),amenities=[str(x)[:60] for x in amenities],capacity=int(payload.get("capacity",2)),rooms=int(payload.get("rooms",1)),price_from=positive_number(payload.get("price_from"),"starting price"),private_pool=bool(payload.get("private_pool",False)),booking_url=booking,phone=phone,whatsapp=whatsapp,status="pending",image=valid_booking_url(require_text(payload,"image",500,True),"Image URL") if payload.get("image") else "")
    if row.capacity<1 or row.capacity>1000 or row.rooms<1 or row.rooms>200: raise HTTPException(422,"Capacity or room count is out of range.")
    db.add(row); audit(db,user.id,"property",None,"property.submitted"); db.commit(); return plain(row)


@app.patch("/api/v1/partner/properties/{property_id}")
def edit_property(property_id:int,payload:dict,user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    prop=db.get(Property,property_id)
    if not prop: raise HTTPException(404,"Listing not found.")
    can_manage_property(db,user,prop)
    fields={"name":("name",180),"destination":("destination",120),"state":("state",80),"description":("description",3000),"property_type":("property_type",40)}
    for key,(field,limit) in fields.items():
        if key in payload: setattr(prop,field,require_text(payload,key,limit,True))
    if "price_from" in payload: prop.price_from=positive_number(payload["price_from"],"starting price")
    if "amenities" in payload: prop.amenities=payload["amenities"]
    if prop.status=="approved": prop.status="pending"; prop.verified=False
    db.commit()
    cache.invalidate_namespace("properties")
    cache.invalidate_namespace("ai_places")
    return plain(prop)


@app.post("/api/v1/partner/properties/{property_id}/offers",status_code=201)
def create_offer(property_id:int,payload:dict,user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    prop=db.get(Property,property_id)
    if not prop: raise HTTPException(404,"Property not found.")
    can_manage_property(db,user,prop)
    valid_until=require_text(payload,"valid_until",10)
    try: date.fromisoformat(valid_until)
    except ValueError: raise HTTPException(422,"Use a valid YYYY-MM-DD offer end date.")
    kind=payload.get("kind","percent"); value=positive_number(payload.get("value"),"offer value",1000000)
    if kind not in ("percent","fixed") or value<=0 or (kind=="percent" and value>100): raise HTTPException(422,"Enter a positive fixed discount or a percentage from 1 to 100.")
    if valid_until<date.today().isoformat(): raise HTTPException(422,"Offer end date must be today or later.")
    row=Offer(property_id=prop.id,title=require_text(payload,"title",140),kind=kind,value=value,valid_until=valid_until,terms=require_text(payload,"terms",1200,True),status="active"); db.add(row); db.commit()
    cache.invalidate_namespace("properties")
    return plain(row)


@app.delete("/api/v1/partner/offers/{offer_id}")
def end_offer(offer_id:int,user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    offer=db.get(Offer,offer_id)
    if not offer: raise HTTPException(404,"Offer not found.")
    prop=db.get(Property,offer.property_id); can_manage_property(db,user,prop); offer.status="ended"; db.commit()
    cache.invalidate_namespace("properties")
    return plain(offer)


@app.post("/api/v1/partner/properties/{property_id}/review-response")
def respond_to_review(property_id:int,payload:dict,user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    prop=db.get(Property,property_id)
    if not prop: raise HTTPException(404,"Property not found.")
    can_manage_property(db,user,prop)
    # Partner responses are logged publicly as replies; they cannot alter the underlying review.
    review_id=int(payload.get("review_id",0)); review=db.get(Review,review_id)
    if not review or review.status!="approved": raise HTTPException(404,"Published review not found.")
    if len(require_text(payload,"response",1600))<8: raise HTTPException(422,"Response must be at least 8 characters.")
    audit(db,user.id,"property",property_id,"partner.review_response",{"review_id":review_id,"response":payload["response"][:1600]}); db.commit()
    return {"review_id":review_id,"response":payload["response"][:1600],"message":"Response recorded. Public display needs the review-response migration."}


@app.get("/api/v1/partner/analytics")
def partner_analytics(user:User=Depends(require_role("partner")),db:Session=Depends(get_db)):
    partner=db.query(Partner).filter_by(user_id=user.id).first()
    if not partner: raise HTTPException(404,"Partner profile not found.")
    result=[]
    for prop in db.query(Property).filter_by(partner_id=partner.id).all():
        clicks=db.query(Activity).filter_by(entity="property",entity_id=prop.id,action="contact_click").count()
        result.append({"property_id":prop.id,"name":prop.name,"status":prop.status,"views":db.query(Activity).filter_by(entity="property",entity_id=prop.id,action="property.view").count(),"search_appearances":db.query(Activity).filter_by(entity="property",entity_id=prop.id,action="property.search_appearance").count(),"contact_clicks":clicks,"confirmed_bookings":None})
    return {"properties":result,"note":"Engagement counts are recorded clicks, not bookings. Date-specific availability is not integrated."}


# AI concierge tools and transparent budget estimates
@app.post("/api/v1/trips/{trip_id}/compromise-plan")
def compare_group_compromise(trip_id:int,payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    require_trip_access(db,trip_id,user)

    def number(key:str,label:str,default:float=0,maximum:float=10000000)->float:
        try: value=float(payload.get(key,default))
        except (TypeError,ValueError): raise HTTPException(422,f"{label} must be a valid non-negative number.")
        if not math.isfinite(value) or value<0 or value>maximum: raise HTTPException(422,f"{label} must be between 0 and {maximum:g}.")
        return value

    def whole(key:str,label:str,default:int,minimum:int,maximum:int)->int:
        value=number(key,label,default,maximum)
        if not value.is_integer() or value<minimum: raise HTTPException(422,f"{label} must be a whole number from {minimum} to {maximum}.")
        return int(value)

    place_a=require_text(payload,"place_a",120);place_b=require_text(payload,"place_b",120)
    if place_a.casefold()==place_b.casefold(): raise HTTPException(422,"Enter two different places to compare.")
    budget=number("budget_pp","Budget per person");other_spend=number("other_spend_pp","Other planned spend per person")
    if budget<=0: raise HTTPException(422,"Set a trip budget per person greater than zero before comparing options.")
    cost_a=number("cost_a_pp","Place A visit cost per person");cost_b=number("cost_b_pp","Place B visit cost per person")
    transport_a=number("transport_a_pp","Place A transport per person");transport_b=number("transport_b_pp","Place B transport per person")
    transport_both=number("transport_both_pp","Both places transport per person")
    minutes_a=number("minutes_a","Stay-to-A travel minutes",0,1440);minutes_b=number("minutes_b","Stay-to-B travel minutes",0,1440);minutes_between=number("minutes_between","Travel minutes between places",0,1440)
    hours_a=number("hours_a","Time at place A",2,24);hours_b=number("hours_b","Time at place B",2,24)
    days=whole("days","Trip days",3,1,30);hours_per_day=number("hours_per_day","Usable outing hours per day",8,24)
    if hours_per_day<1: raise HTTPException(422,"Usable outing hours per day must be between 1 and 24.")
    base=other_spend
    a_total=round(base+cost_a+transport_a,2);b_total=round(base+cost_b+transport_b,2)
    both_total=round(base+cost_a+cost_b+transport_both,2)
    a_hours=round((2*minutes_a)/60+hours_a,2);b_hours=round((2*minutes_b)/60+hours_b,2)
    both_same_day=round((minutes_a+minutes_between+minutes_b)/60+hours_a+hours_b,2)
    both_split=round((2*minutes_a+2*minutes_b)/60+hours_a+hours_b,2)
    if both_same_day<=hours_per_day: both_schedule="one outing"
    elif both_split<=days*hours_per_day and a_hours<=hours_per_day and b_hours<=hours_per_day: both_schedule="two outings"
    else: both_schedule=None

    def scenario(name:str,total:float,hours:float,time_limit:float,schedule:str|None=None)->dict:
        within_budget=total<=budget;within_time=hours<=time_limit
        return {"name":name,"total_per_person":total,"remaining_per_person":round(budget-total,2),"hours":hours,"within_budget":within_budget,"within_time":within_time,"feasible":within_budget and within_time,"schedule":schedule}

    both_candidate=scenario(f"{place_a} + {place_b}",both_total,both_same_day if both_schedule=="one outing" else both_split, hours_per_day if both_schedule=="one outing" else days*hours_per_day,both_schedule)
    if both_schedule is None:
        both_candidate["within_time"]=False
        both_candidate["feasible"]=False
    candidates={
        "a":scenario(place_a,a_total,a_hours,hours_per_day,"one outing"),
        "b":scenario(place_b,b_total,b_hours,hours_per_day,"one outing"),
        "both":both_candidate,
    }
    vote_options=[key for key in ("a","b","both") if candidates[key]["feasible"]]
    if candidates["both"]["feasible"]:
        recommendation="Both places fit the budget and available time. Offer them as the compromise and let the group vote."
    elif len(vote_options)>1:
        limits=[]
        if not candidates["both"]["within_budget"]: limits.append("the per-person budget")
        if not candidates["both"]["within_time"]: limits.append("available outing time")
        limit_text=" and ".join(limits)
        recommendation=f"Visiting both does not fit {limit_text}. Keep the trip budget fixed and let the group vote among the feasible choices."
    elif len(vote_options)==1:
        key=vote_options[0];recommendation=f"{candidates[key]['name']} is the only option that fits the current budget and time estimates. Ask the group before making any bookings."
    else:
        recommendation="Neither option fits the current budget and time estimates. Recheck costs, timing or the group’s budget before choosing."
    return {"budget_per_person":budget,"other_planned_spend_per_person":other_spend,"candidates":candidates,"vote_options":vote_options,"recommendation":recommendation,"assumptions":"Uses the estimates entered by the group. Travel times and costs are not live map data, quotes or availability."}


PRICE_REFERENCE={"Munnar":{"stay":6200,"food":950,"activities":1200,"travel":2800},"South Goa":{"stay":7600,"food":1200,"activities":1500,"travel":3200},"Coorg":{"stay":5200,"food":850,"activities":900,"travel":2200},"Jaipur":{"stay":5400,"food":900,"activities":1100,"travel":2100},"Meghalaya":{"stay":7200,"food":1100,"activities":1800,"travel":4800},"Alappuzha":{"stay":5700,"food":900,"activities":1200,"travel":2800}}
SEASON_INDEX={"January":1.05,"February":1.02,"March":1.0,"April":1.0,"May":0.96,"June":0.88,"July":0.88,"August":0.9,"September":0.92,"October":1.0,"November":1.08,"December":1.22}


def budget_calc(destination:str,days:int,group_size:int,month:str,transport_mode:str="mixed",custom:dict|None=None):
    if days<1 or days>30 or group_size<1 or group_size>100: raise HTTPException(422,"Choose 1–30 days and 1–100 travellers.")
    reference=PRICE_REFERENCE.get(destination,{"stay":6000,"food":950,"activities":1200,"travel":3000})
    season=SEASON_INDEX.get(month,1.0)
    mode_factor={"flight":1.8,"train":0.9,"road":1.0,"mixed":1.0}.get(transport_mode,1.0)
    stay_nightly=positive_number((custom or {}).get("stay_per_night_group",reference["stay"]),"stay per night")
    food_daily=positive_number((custom or {}).get("food_per_person_day",reference["food"]),"food per person/day")
    activities_daily=positive_number((custom or {}).get("activities_per_person_day",reference["activities"]),"activities per person/day")
    travel=positive_number((custom or {}).get("transport_per_person",reference["travel"]),"transport per person")*mode_factor
    nights=max(0,days-1)
    stay_pp=stay_nightly*nights/group_size
    food_pp=food_daily*days
    activities_pp=activities_daily*days
    parts={"transport":{"low":travel*.75,"likely":travel,"high":travel*1.45},"stay":{"low":stay_pp*.7,"likely":stay_pp,"high":stay_pp*1.55},"food":{"low":food_pp*.8,"likely":food_pp,"high":food_pp*1.3},"activities":{"low":activities_pp*.65,"likely":activities_pp,"high":activities_pp*1.6}}
    for part in parts.values():
        for key in part: part[key]=round(part[key]*season)
    total={key:round(sum(p[key] for p in parts.values())) for key in ("low","likely","high")}
    return {"destination":destination,"days":days,"nights":nights,"group_size":group_size,"month":month or "Flexible", "seasonal_factor":season,"breakdown":parts,"per_person":total,"group_total":{k:v*group_size for k,v in total.items()},"confidence":"indicative planning range","source":"Local sample reference values. Not live hotel quotes, transport fares or weather data.","assumptions":{"transport_mode":transport_mode,"stay_split":"shared evenly across the stated group size","currency":"INR"}}


@app.post("/api/v1/ai/budget-estimate")
def budget_endpoint(payload:dict,user:User=Depends(current_user)):
    days=int(payload.get("days",3)); size=int(payload.get("group_size",2)); destination=require_text(payload,"destination",120)
    return budget_calc(destination,days,size,require_text(payload,"month",20,True),payload.get("transport_mode","mixed"),payload)


@app.get("/api/v1/fx/reference")
def reference_fx_rate(base:str="USD",quote_currency:str="INR",user:User=Depends(current_user)):
    base=base.upper();quote_currency=quote_currency.upper()
    if base not in FX_CURRENCIES or quote_currency not in FX_CURRENCIES:
        raise HTTPException(422,"Supported currencies are INR, USD, EUR, and GBP.")
    def load_reference():
        result=fetch_reference_fx(base,quote_currency)
        if base!=quote_currency:
            observability_store.record_fx_lookup(failed=False)
        return result
    try:
        result,meta=cache.get_or_set(
            "fx_reference",
            f"{base}:{quote_currency}",
            1800,
            load_reference,
        )
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    except RuntimeError as exc:
        observability_store.record_fx_lookup(failed=True)
        log.warning("Reference FX lookup failed for %s/%s",base,quote_currency)
        raise HTTPException(503,f"{exc} Enter the conversion printed on your receipt instead.") from exc
    return {**result,"cached":meta["hit"],"cache_backend":meta["backend"]}


@app.post("/api/v1/ai/compare-destinations")
def compare_budgets(payload:dict,user:User=Depends(current_user)):
    destinations=payload.get("destinations")
    if not isinstance(destinations,list) or not 2<=len(destinations)<=5: raise HTTPException(422,"Compare 2–5 destinations.")
    days=int(payload.get("days",3)); size=int(payload.get("group_size",2)); month=require_text(payload,"month",20,True)
    results=[budget_calc(str(destination)[:120],days,size,month,payload.get("transport_mode","mixed"),payload) for destination in destinations]
    return {"results":results,"note":"Like-for-like planning estimates; live transport, room rates and weather are not connected."}


@app.post("/api/v1/ai/shortlist",status_code=201)
def save_to_trip_shortlist(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    trip_id=int(payload.get("trip_id",0));trip=require_trip_access(db,trip_id,user)
    kind=payload.get("entity_type");entity_id=payload.get("entity_id")
    if kind=="destination":
        place=db.query(Destination).filter_by(slug=str(entity_id)).first()
        if not place: raise HTTPException(404,"Destination not found.")
        title=f"Destination idea: {place.name}";location=f"{place.name}, {place.state}";description=place.description;cost=0
    elif kind=="property":
        prop=db.get(Property,int(entity_id))
        if not prop or prop.status!="approved": raise HTTPException(404,"Property listing not found.")
        title=f"Stay shortlist: {prop.name}";location=f"{prop.destination}, {prop.state}";description=f"Sample starting price {float(prop.price_from):.0f} INR per night. Contact the property to check dates and confirm current rates.";cost=float(prop.price_from)
    elif kind=="attraction":
        attraction=db.get(Attraction,int(entity_id))
        if not attraction: raise HTTPException(404,"Attraction record not found.")
        title=f"Place to explore: {attraction.name}";location=attraction.destination_name;description=attraction.description or f"{attraction.kinds}. Check the source listing for current visitor information.";cost=0
        if attraction.source_url: description+=f" Source: {attraction.source_url}"
    else: raise HTTPException(422,"Choose a destination or property recommendation.")
    item=ItineraryItem(trip_id=trip_id,day=1,time="",title=title,location=location,description=description,cost=cost,created_by=user.id)
    db.add(item);audit(db,user.id,"trip",trip.id,"ai.shortlist_saved",{"type":kind,"id":str(entity_id)})
    for uid in set(member_ids(db,trip_id))-{user.id}:notify(db,uid,"trip",f"A new idea was shared to {trip.name}",f"{user.name} added {title} to the shared itinerary.","/trips")
    db.commit();return plain(item)


def rank_properties(db:Session, destination:str, people:int, max_price:float|None, pool:bool):
    rows=db.query(Property).filter(Property.status=="approved").all()
    scored=[]
    for prop in rows:
        match_dest=destination.casefold() in prop.destination.casefold() if destination else True
        hard=[]
        if people and prop.capacity<people: hard.append("capacity")
        if max_price is not None and float(prop.price_from)>max_price: hard.append("nightly budget")
        if pool and not prop.private_pool: hard.append("private pool")
        if not match_dest and destination: hard.append("destination")
        if hard: continue
        score=(5 if prop.verified else 0)+(2 if prop.featured else 0)+(1 if prop.capacity>=people else 0)+(1 if destination else 0)
        scored.append((score,prop))
    return [property_card(db,p) for _,p in sorted(scored,key=lambda x:(-x[0],float(x[1].price_from)))[:8]]


def _plain_model_text(value:object,limit:int)->str:
    return re.sub(r"\s+"," ",value).strip()[:limit] if isinstance(value,str) else ""


@app.post("/api/v1/ai/concierge")
def concierge(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    query=require_text(payload,"message",1500)
    result=place_orchestrator.recommend(
        db=db,
        user_id=user.id,
        query=query,
        payload=payload,
        rank_properties_fn=rank_properties,
        budget_calc_fn=budget_calc,
        grounded_explainer=generate_grounded_explanation,
    )
    convo_id=payload.get("conversation_id")
    conversation=db.query(Conversation).filter_by(id=convo_id,user_id=user.id).first() if convo_id else None
    messages=conversation.messages if conversation else []
    messages=(messages+[{"role":"user","content":query,"at":utcnow().isoformat()}])[-30:]
    messages.append({"role":"assistant","content":result["explanation"],"at":utcnow().isoformat()}); messages=messages[-30:]
    if conversation: conversation.messages=messages; conversation.updated_at=utcnow()
    else: conversation=Conversation(user_id=user.id,messages=messages); db.add(conversation); db.flush()
    audit(db,user.id,"ai",conversation.id,"ai.concierge_used",{"tools":result["tool_calls"],"run_id":result["run_id"]})
    db.commit()
    event_streamer.publish_local(db)
    return {"conversation_id":conversation.id,**result}


@app.post("/api/v1/ai/agents/place-recommendations")
def multi_agent_place_recommendations(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    query=require_text(payload,"message",1500,optional=True) or (f"Recommend places in {payload.get('destination')}" if payload.get("destination") else "Recommend top destinations for our group")
    result=place_orchestrator.recommend(
        db=db,
        user_id=user.id,
        query=query,
        payload=payload,
        rank_properties_fn=rank_properties,
        budget_calc_fn=budget_calc,
        grounded_explainer=generate_grounded_explanation,
    )
    audit(db,user.id,"ai",None,"ai.place_agents_invoked",{"run_id":result["run_id"],"destination":result["requirements"]["destination"]})
    db.commit()
    event_streamer.publish_local(db)
    return result


@app.get("/api/v1/ai/agents/runs")
def list_agent_runs(user:User=Depends(current_user)):
    filters={} if user.role=="admin" else {"user_id":user.id}
    return {"backend":nosql_store.backend_name,"collection":"agent_runs","runs":nosql_store.find("agent_runs",filters=filters,limit=20)}


@app.get("/api/v1/ai/agents/runs/{run_id}")
def get_agent_run(run_id:str,user:User=Depends(current_user)):
    doc=nosql_store.find_one("agent_runs",{"run_id":run_id})
    if not doc: raise HTTPException(404,"Agent run not found.")
    if user.role!="admin" and doc.get("user_id")!=user.id: raise HTTPException(403,"Access denied for this agent run.")
    return doc


# Documents and notifications
ALLOWED_DOC_TYPES={"application/pdf","image/jpeg","image/png","image/webp"}


@app.get("/api/v1/documents")
def list_documents(user:User=Depends(current_user),db:Session=Depends(get_db)):
    personal=db.query(Document).filter_by(owner_id=user.id).all()
    trip_ids={trip.id for trip in db.query(Trip).filter_by(owner_id=user.id).all()}
    trip_ids.update(
        trip.id
        for trip, member in db.query(Trip, TripMember).join(TripMember, TripMember.trip_id == Trip.id).filter(TripMember.user_id == user.id)
        if participating(trip, member)
    )
    shared=db.query(Document).filter(Document.trip_id.in_(trip_ids)).all() if trip_ids else []
    documents={row.id:row for row in [*personal,*shared]}
    result=[]
    for doc in sorted(documents.values(),key=lambda row:row.created_at,reverse=True):
        data=plain(doc)
        data["shared_with_trip"]=bool(doc.trip_id)
        data["can_delete"]=doc.owner_id==user.id
        if doc.trip_id:
            trip=db.get(Trip,doc.trip_id)
            data["trip_name"]=trip.name if trip else "Trip"
        result.append(data)
    return result


@app.post("/api/v1/documents",status_code=201)
async def upload_document(file:UploadFile=File(...),trip_id:int|None=None,confirm_shared:bool=Form(False),user:User=Depends(current_user),db:Session=Depends(get_db)):
    filename=Path(file.filename or "").name[:255]
    if not filename or filename in (".","..") or file.content_type not in ALLOWED_DOC_TYPES: raise HTTPException(415,"Upload a PDF, JPEG, PNG or WebP file.")
    if any(ord(char)<32 for char in filename): raise HTTPException(422,"Filename contains unsupported control characters.")
    content=await file.read(10*1024*1024+1)
    if not content or len(content)>10*1024*1024: raise HTTPException(413,"Documents must be between 1 byte and 10 MB.")
    signatures={"application/pdf":content.startswith(b"%PDF-"),"image/jpeg":content.startswith(b"\xff\xd8\xff"),"image/png":content.startswith(b"\x89PNG\r\n\x1a\n"),"image/webp":len(content)>=12 and content[:4]==b"RIFF" and content[8:12]==b"WEBP"}
    if not signatures.get(file.content_type,False): raise HTTPException(415,"File contents do not match the selected document type.")
    if trip_id:
        require_trip_document_access(db,trip_id,user)
        if not confirm_shared:
            raise HTTPException(422,"Confirm that this file will be shared with participating trip members.")
    scan_result=await run_in_threadpool(scan_document,content)
    encrypted=encrypt_document(content)
    storage_key=None
    if document_storage.is_remote:
        storage_key=f"documents/{uuid.uuid4().hex}"
        try:
            await run_in_threadpool(document_storage.put,storage_key,encrypted)
        except Exception as exc:
            raise HTTPException(503,"Encrypted document storage is unavailable; upload was not accepted.") from exc
    doc=Document(owner_id=user.id,trip_id=trip_id,filename=filename,media_type=file.content_type,size=len(content),content=b"" if storage_key else encrypted,storage_key=storage_key)
    try:
        db.add(doc); db.commit()
    except Exception:
        db.rollback()
        if storage_key:
            try:
                await run_in_threadpool(document_storage.delete,storage_key)
            except Exception:
                log.exception("orphaned encrypted document cleanup failed")
        raise
    result=plain(doc)
    result["malware_scan"]=scan_result
    result["storage_backend"]=document_storage.backend
    return result


@app.get("/api/v1/documents/{document_id}/download")
def download_document(document_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    doc=db.get(Document,document_id)
    if not doc: raise HTTPException(404,"Document not found.")
    if doc.owner_id!=user.id:
        if not doc.trip_id:
            raise HTTPException(403,"Only the document owner can download this private file.")
        require_trip_document_access(db,doc.trip_id,user)
    headers={"Content-Disposition":f"attachment; filename*=UTF-8''{quote(doc.filename,safe='')}","X-Content-Type-Options":"nosniff","Cache-Control":"private, no-store"}
    try:
        stored=document_storage.get(doc.storage_key) if doc.storage_key else bytes(doc.content)
        if doc.storage_key and not stored.startswith(DOCUMENT_ENCRYPTION_PREFIX):
            raise ValueError("Expected authenticated encrypted document.")
    except Exception as exc:
        raise HTTPException(503,"Encrypted document storage is temporarily unavailable.") from exc
    return Response(decrypt_document(stored),media_type=doc.media_type,headers=headers)


@app.delete("/api/v1/documents/{document_id}")
def delete_document(document_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    doc=db.get(Document,document_id)
    if not doc: raise HTTPException(404,"Document not found.")
    if doc.owner_id!=user.id: raise HTTPException(403,"Only the document owner can delete this file.")
    if doc.storage_key:
        try:
            document_storage.delete(doc.storage_key)
        except Exception as exc:
            raise HTTPException(503,"Document storage could not confirm deletion.") from exc
    db.delete(doc); db.commit(); return {"ok":True}


@app.get("/api/v1/notifications")
def list_notifications(user:User=Depends(current_user),db:Session=Depends(get_db)):
    deliver_due(db,user.id)
    return [plain(x) for x in db.query(Notification).filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(100).all()]


@app.get("/api/v1/notifications/push/status")
def push_status(user:User=Depends(current_user)):
    return {"enabled":push_enabled()}


@app.put("/api/v1/notifications/push/device")
def register_push_device(payload:dict,authorization:str=Header(),user:User=Depends(current_user),db:Session=Depends(get_db)):
    if not push_enabled():
        raise HTTPException(503,"Mobile push is not enabled on this server. In-app reminders still work.")
    token=require_text(payload,"token",220)
    if not re.fullmatch(r"(?:ExpoPushToken|ExponentPushToken)\[[a-zA-Z0-9_-]{8,180}\]",token):
        raise HTTPException(422,"Provide a valid Expo push token.")
    session_hash=hashlib.sha256(authorization.split()[-1].encode()).hexdigest()
    device=db.query(PushDevice).filter_by(token=token).first() or PushDevice(token=token)
    device.user_id=user.id
    device.session_hash=session_hash
    db.add(device)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409,"Device registration changed concurrently. Try again.") from exc
    return {"enabled":True}


@app.delete("/api/v1/notifications/push/device")
def remove_push_device(payload:dict,user:User=Depends(current_user),db:Session=Depends(get_db)):
    token=require_text(payload,"token",220)
    db.query(PushDevice).filter_by(token=token,user_id=user.id).delete()
    db.commit()
    return {"enabled":False}


@app.patch("/api/v1/notifications/{notification_id}/read")
def mark_notification(notification_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    row=db.query(Notification).filter_by(id=notification_id,user_id=user.id).first()
    if not row: raise HTTPException(404,"Notification not found.")
    row.read=True; db.commit(); return plain(row)


@app.post("/api/v1/notifications/read-all")
def mark_all_notifications(user:User=Depends(current_user),db:Session=Depends(get_db)):
    db.query(Notification).filter_by(user_id=user.id,read=False).update({"read":True}); db.commit(); return {"ok":True}


@app.websocket("/api/v1/ws/notifications")
async def notifications_ws(websocket: WebSocket):
    token = bearer_value(websocket.headers.get("authorization", ""))
    origin = websocket.headers.get("origin")
    scheme = "https" if websocket.url.scheme == "wss" else "http"
    same_origin = f"{scheme}://{websocket.url.netloc}"
    if origin and origin != same_origin and origin not in ALLOWED_ORIGINS:
        await websocket.close(code=1008)
        return

    def notifications_after(last_id: int) -> list[dict]:
        with SessionLocal() as db:
            user, _ = resolve_session(db, token)
            rows = db.query(Notification).filter(
                Notification.user_id == user.id, Notification.id > last_id,
            ).order_by(Notification.id).limit(100).all()
            return plain(rows)

    try:
        rows = await run_in_threadpool(notifications_after, 0)
        await websocket.accept()
        last_id = 0
        while True:
            for row in rows:
                await websocket.send_json(row)
                last_id = row["id"]
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=15)
                await asyncio.sleep(1)
            except TimeoutError:
                pass
            rows = await run_in_threadpool(notifications_after, last_id)
    except WebSocketDisconnect:
        return
    except HTTPException:
        await websocket.close(code=1008, reason="Session unavailable")


# Admin review queue, approvals, user management and activity metrics
@app.get("/api/v1/admin/overview")
def admin_overview(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return {"users":db.query(User).count(),"groups":db.query(TravelGroup).count(),"trips":db.query(Trip).count(),"properties":db.query(Property).count(),"pending_properties":db.query(Property).filter_by(status="pending").count(),"pending_partners":db.query(Partner).filter_by(status="pending").count(),"pending_reviews":db.query(Review).filter_by(status="pending").count(),"open_reports":db.query(Report).filter_by(status="open").count(),"recent_activity":[plain(a) for a in db.query(Activity).order_by(Activity.created_at.desc()).limit(25).all()]}


@app.get("/api/v1/admin/users")
def admin_users(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return [{"id":x.id,"email":x.email,"name":x.name,"role":x.role,"email_verified":x.email_verified,"created_at":plain(x.created_at)} for x in db.query(User).order_by(User.created_at.desc()).all()]


@app.patch("/api/v1/admin/users/{user_id}")
def admin_update_user(user_id:int,payload:dict,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    target=db.get(User,user_id)
    if not target: raise HTTPException(404,"User not found.")
    changes_role = payload.get("role") in ("traveller", "partner", "admin")
    suspension = payload.get("suspended") is True
    if changes_role == suspension or (changes_role and "suspended" in payload) or (suspension and "role" in payload):
        raise HTTPException(422, "Choose either an account role or suspension.")
    if target.id==user.id and (suspension or payload.get("role") in ("traveller", "partner")):
        raise HTTPException(409,"You cannot suspend or demote your own admin account.")
    previous_role = target.role
    if suspension:
        target.role="suspended"
    else:
        target.role=payload["role"]
    if target.role != previous_role:
        db.query(UserSession).filter_by(user_id=target.id, revoked=False).update({"revoked":True})
        db.query(PushDevice).filter_by(user_id=target.id).delete()
    audit(db,user.id,"user",target.id,"admin.user_updated",{"previous_role":previous_role,"role":target.role}); db.commit(); return user_data(target)


@app.get("/api/v1/admin/partners")
def admin_partners(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    rows=db.query(Partner).order_by(Partner.created_at.desc()).all()
    return [{**plain(p),"user":user_data(db.get(User,p.user_id)),"properties_count":db.query(Property).filter_by(partner_id=p.id).count()} for p in rows]


@app.post("/api/v1/admin/partners/{partner_id}/decision")
def decide_partner(partner_id:int,payload:dict,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    row=db.get(Partner,partner_id)
    if not row: raise HTTPException(404,"Partner application not found.")
    decision=payload.get("decision")
    if decision not in ("approved","rejected"): raise HTTPException(422,"Choose approve or reject.")
    row.status=decision
    partner_user=db.get(User,row.user_id)
    if partner_user and decision=="approved" and partner_user.role == "traveller":
        partner_user.role="partner"
        db.query(UserSession).filter_by(user_id=partner_user.id, revoked=False).update({"revoked":True})
        db.query(PushDevice).filter_by(user_id=partner_user.id).delete()
    notify(db,row.user_id,"partner",f"Partner verification {decision}",f"Your partner application was {decision}.","/partner"); audit(db,user.id,"partner",row.id,f"partner.{decision}"); db.commit(); return plain(row)


@app.get("/api/v1/admin/properties")
def admin_properties(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return [{**plain(p),"partner_name":db.get(Partner,p.partner_id).business_name if db.get(Partner,p.partner_id) else ""} for p in db.query(Property).order_by(Property.created_at.desc()).all()]


@app.post("/api/v1/admin/properties/{property_id}/decision")
def decide_property(property_id:int,payload:dict,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    row=db.get(Property,property_id)
    if not row: raise HTTPException(404,"Property listing not found.")
    decision=payload.get("decision")
    if decision not in ("approved","rejected"): raise HTTPException(422,"Choose approve or reject.")
    row.status=decision; row.verified=decision=="approved"; partner=db.get(Partner,row.partner_id)
    notify(db,partner.user_id if partner else None,"property",f"Listing {decision}",f"{row.name} was {decision} by TripSync moderation.","/partner")
    audit(db,user.id,"property",row.id,f"property.{decision}")
    event_streamer.emit_in_tx(db,topic="property-events",event_type=f"property.{decision}",aggregate_type="property",aggregate_id=row.id,actor_id=user.id,payload={"name":row.name,"destination":row.destination})
    db.commit()
    cache.invalidate_namespace("properties")
    cache.invalidate_namespace("ai_places")
    event_streamer.publish_local(db)
    return plain(row)


@app.get("/api/v1/admin/reviews")
def admin_reviews(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return [{**plain(r),"destination":db.get(Destination,r.destination_id).name if db.get(Destination,r.destination_id) else ""} for r in db.query(Review).order_by(Review.created_at.desc()).all()]


@app.post("/api/v1/admin/reviews/{review_id}/decision")
def decide_review(review_id:int,payload:dict,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    row=db.get(Review,review_id)
    if not row: raise HTTPException(404,"Review not found.")
    decision=payload.get("decision")
    if decision not in ("approved","rejected"): raise HTTPException(422,"Choose approve or reject.")
    row.status=decision; notify(db,row.user_id,"review",f"Your review was {decision}",f"Your destination review was {decision} by moderation.","/discover"); audit(db,user.id,"review",row.id,f"review.{decision}")
    event_streamer.emit_in_tx(db,topic="review-events",event_type=f"review.{decision}",aggregate_type="review",aggregate_id=row.id,actor_id=user.id,payload={"destination_id":row.destination_id})
    db.commit()
    cache.invalidate_namespace("destinations")
    event_streamer.publish_local(db)
    return plain(row)


@app.get("/api/v1/admin/reports")
def admin_reports(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return [plain(x) for x in db.query(Report).order_by(Report.created_at.desc()).all()]


@app.post("/api/v1/admin/reports/{report_id}/resolve")
def resolve_report(report_id:int,payload:dict,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    row=db.get(Report,report_id)
    if not row: raise HTTPException(404,"Report not found.")
    if payload.get("status") not in ("resolved","dismissed"): raise HTTPException(422,"Choose resolved or dismissed.")
    row.status=payload["status"]; audit(db,user.id,"report",row.id,"report.resolved",{"status":row.status}); db.commit(); return plain(row)


@app.get("/api/v1/admin/analytics")
def admin_analytics(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return {"activity_by_action":[{"action":action,"count":count} for action,count in db.query(Activity.action,func.count(Activity.id)).group_by(Activity.action).order_by(func.count(Activity.id).desc()).all()],"trips_by_status":[{"status":status,"count":count} for status,count in db.query(Trip.status,func.count(Trip.id)).group_by(Trip.status).all()],"listing_engagement":db.query(Activity).filter(Activity.action.in_(["contact_click","property.view","property.search_appearance"])).count(),"data":"Current local database counters; not production analytics."}


# System Observability, Polyglot NoSQL, CDC Event Stream & Legacy Adapter
@app.get("/api/v1/system/observability")
def system_observability(user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return observability_store.summary(cache_stats=cache.stats(),nosql_stats=nosql_store.stats(),event_stats=event_streamer.stats(db))


def event_metadata(event: dict) -> dict:
    return {field: event[field] for field in ("event_id", "event_type", "topic", "aggregate_type",
            "aggregate_id", "status", "occurred_at", "published_at") if field in event}


@app.get("/api/v1/system/events")
def system_events(limit:int=30,user:User=Depends(require_role("admin")),db:Session=Depends(get_db)):
    return {"stats":event_streamer.stats(db),"events":[event_metadata(event) for event in event_streamer.recent(db,limit=max(1,min(100,limit)))]}


@app.get("/api/v1/events/stream")
def stream_events(authorization: str = Header(default="")):
    """Stream redacted event metadata only to active admin sessions."""
    return live_change_stream(bearer_value(authorization))


@app.get("/api/v1/trips/{trip_id}/events")
def stream_trip_changes(trip_id: int, authorization: str = Header(default="")):
    """Stream refresh hints without exposing another trip's changes or financial payloads."""
    return live_change_stream(bearer_value(authorization), trip_id)


def live_change_stream(token: str, trip_id: int | None = None):
    def verify_access():
        with SessionLocal() as db:
            user, _ = resolve_session(db, token)
            if trip_id is not None:
                require_trip_access(db, trip_id, user)
            elif user.role != "admin":
                raise HTTPException(403, "You don't have permission to do that.")

    verify_access()
    if event_streamer.distributed and not event_streamer.live_consumer_ready:
        raise HTTPException(503, "The live event stream is connecting. Try again shortly.")

    async def generator():
        sub = event_streamer.subscribe(trip_id)
        try:
            yield 'event: connected\ndata: {"status":"connected"}\n\n'
            while True:
                try:
                    event = await asyncio.wait_for(sub.queue.get(), timeout=15)
                except TimeoutError:
                    event = None
                await run_in_threadpool(verify_access)
                if event is None:
                    yield ": keepalive\n\n"
                    continue
                metadata = event_metadata(event) if trip_id is None else {
                    "event_id": event["event_id"], "event_type": event["event_type"],
                }
                yield f"data: {json.dumps(metadata, default=str)}\n\n"
        except HTTPException:
            return
        finally:
            event_streamer.unsubscribe(sub)
    return StreamingResponse(generator(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@app.get("/api/v1/system/nosql")
def system_nosql(user:User=Depends(require_role("admin"))):
    return {
        "stats":nosql_store.stats(),
        "place_knowledge_sample":nosql_store.find("place_knowledge",limit=6,reverse=False),
        "recent_agent_runs":[{"run_id": run.get("run_id"), "provider": run.get("provider"),
                              "recommendation_count": len(run.get("top_recommendations") or [])}
                             for run in nosql_store.find("agent_runs",limit=10)],
    }


@app.get("/api/v1/legacy/availability")
def legacy_java_adapter_preview(request:Request,property_ref:str="PROP-MNR-101",start_date:str="2026-12-20",user:User=Depends(current_user)):
    """Anti-Corruption Layer (ACL) contract demonstrating safe typed translation from an on-prem Java/SOAP system."""
    return {
        "adapter":"legacy-java-acl-v1",
        "mode":"sandbox-contract-simulation",
        "correlation_id":getattr(request.state,"request_id",""),
        "upstream_protocol":"SOAP/1.1 over mTLS (simulated)",
        "upstream_operation":"GetInventory(propertyCode, arrival)",
        "translated_payload":{
            "property_ref":property_ref[:60],
            "start_date":start_date[:10],
            "available_rooms":3,
            "currency":"INR",
            "circuit_breaker_state":"CLOSED",
            "observed_at":utcnow().isoformat(),
        },
        "note":"Theoretical/sandbox adapter demonstrating safe legacy Java integration without direct database coupling.",
    }


app.include_router(
    create_graphql_router(
        plain_fn=plain,
        rank_properties_fn=rank_properties,
        budget_calc_fn=budget_calc,
        orchestrator_fn=lambda **kw: place_orchestrator.recommend(**kw, grounded_explainer=generate_grounded_explanation),
        trip_view_fn=serialize_trip,
        enable_explorer=not PRODUCTION,
    )
)


# Serve the responsive product shell from the same origin as the BFF.
FRONTEND=Path(__file__).resolve().parents[2]/"frontend"
if FRONTEND.exists():
    app.mount("/assets",StaticFiles(directory=FRONTEND),name="assets")
    @app.get("/service-worker.js",include_in_schema=False)
    def service_worker():
        return FileResponse(FRONTEND/"service-worker.js",media_type="application/javascript",headers={"Cache-Control":"no-cache","Service-Worker-Allowed":"/"})
    @app.get("/offline.html",include_in_schema=False)
    def offline_page():
        return FileResponse(FRONTEND/"offline.html")
    @app.get("/",include_in_schema=False)
    def index(): return FileResponse(FRONTEND/"index.html")
    @app.get("/{path:path}",include_in_schema=False)
    def spa_fallback(path:str):
        if path.startswith(("api/","docs","redoc","openapi.json","health","metrics","graphql")): raise HTTPException(404,"Not found.")
        return FileResponse(FRONTEND/"index.html")
