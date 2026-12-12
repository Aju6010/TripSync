# TripSync

**Plan Together. Explore Better. Travel Smarter.**

TripSync is a responsive collaborative travel-planning web application with a FastAPI BFF and persistent relational data. This workspace was empty when implementation began, so this is a new local-first build.

## Scalable deployment path

This future-development copy keeps one FastAPI codebase and a separately scaled Kafka outbox worker. Deploy with PostgreSQL for transactions, Redis for the shared cache, and optional MongoDB for document collections. Clients receive member-authorized live refresh hints and read fresh itinerary and expense data from the API. See [the scalability guide](docs/scalability.md) for running the integration stack, scaling safely, monitoring and rollback.

## Run locally

Requires Python 3.12+ and pip. The current environment also runs it on Python 3.13.

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --no-access-log
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API reference is at `/docs`; `/health` checks the API and database; `/metrics` exposes basic local request counters.

### Enable model-ranked suggestions

From the project root, run `python scripts/setup_place_model.py` once after installing `backend/requirements.txt`. It verifies and saves the pinned [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) model under `backend/data/place-model`. No API key is required. Start or restart the API, open **AI Place Agents & Concierge**, and try “Recommend places for a coffee tasting and plantation walk in Coorg.” The results identify whether MiniLM or catalogue rules ranked them.

MiniLM compares the prompt with descriptions and other published place facts on the server. Eligibility filters for stays are applied before ranking, and the scores are fit indicators rather than ratings or availability. An optional configured LLM can explain or arrange the catalogue matches; it does not assign the displayed scores. For Docker Compose, run the same setup command on the host before starting the stack. Other deployments can provision the same verified files at `PLACE_MODEL_DIR`. Set `PLACE_MODEL_ENABLED=false` to use catalogue rules only.

The public landing page takes visual inspiration from the [Triped Dribbble shot](https://dribbble.com/shots/20969759-Travel-Agency-website-landing-page). The Munnar postcard uses [Midhun Subhash’s CC0 photo of the tea fields](https://commons.wikimedia.org/wiki/File:Tea_Fields_Of_Munnar,_Kerala,_India.jpg), resized for the site.

On first run, TripSync creates `backend/data/tripsync.db` for trip/profile data and a separate `backend/data/auth.sqlite3` for account emails and password hashes. Demo accounts (development only):

| Account | Email | Password |
|---|---|---|
| Traveller · Maya | `maya@tripsync.demo` | `TripSync2026!` |
| Traveller · Rohan | `rohan@tripsync.demo` | `RohanTrip2026!` |
| Traveller · Aisha | `aisha@tripsync.demo` | `AishaTrip2026!` |
| Traveller · Kabir | `kabir@tripsync.demo` | `KabirTrip2026!` |
| Property partner | `stay@tripsync.demo` | `TripSync2026!` |
| Administrator | `admin@tripsync.demo` | `TripSync2026!` |

The sign-in page contains only the standard email and password form; development credentials are documented here for local testing, not displayed in the app. Profile rows stay in `tripsync.db` so trip records can reference them; password hashes live only in `auth.sqlite3`. Do not use development accounts or default secrets in a public deployment.

## Security and operations

- Public trip previews show basic planning details. Posting interest does not unlock the shared itinerary, discussion, finances or vault; the organiser must invite you, and you must respond as interested or maybe.
- The operations dashboard and event stream require an active administrator session. Browser sessions are now tab-scoped; upgrading from the old browser session storage requires a fresh sign-in.
- See the [security and operations runbook](docs/security_operations.md) for administrator bootstrap, deployment gates, backups, recovery and release checks. Treat local Compose as a development stack; it binds published ports to loopback.

## Implemented in this workspace

- Account sign-up and sign-in, signed expiring sessions, refresh and logout, profile preferences, password-reset token workflow, and Argon2id when `argon2-cffi` is installed. Password hashes live in a separate local auth database; the local fallback uses PBKDF2-HMAC-SHA256.
- Reusable groups, manual email invitations with expiring share links, membership roles and trip plans created from groups.
- Trip interest responses, minimum-participant confirmation, deadline extension, explicit drop reasons, lifecycle transitions, duplicate plans, invitation links, discussion, collaborative itinerary suggestions/votes, background group reminders with optional Expo push, and polls.
- A split-decision planner that compares either place or both against the per-person trip budget and outing time, then opens a group poll containing feasible choices. It uses manually entered estimates, not live maps or provider quotes.
- Shared expenses in INR, USD, EUR or GBP, equal/custom splits, INR-normalized balances, greedy settle-up suggestions, and manually recorded settlement proposals/acknowledgements. Use a receipt conversion rate or fetch a dated Frankfurter reference rate. The rate is saved with the expense. Reference rates exclude bank/card fees, and greedy suggestions are not guaranteed globally minimal. TripSync never initiates payment.
- Destination discovery, moderated reviews, content reports, partner listing search/filters, enquiry-click logging, partner offer management and admin decision queues.
- Concierge with hard stay filters, MiniLM semantic ranking when the local model is installed, and sourced explanations. With `OPENTRIPMAP_API_KEY`, it imports up to 60 nearby points of interest per destination into a 30-day local cache. An optional LLM can explain the matches and build a day-by-day sequence from known place IDs. OpenRouter, Groq-compatible APIs, local OpenAI-compatible servers, Gemini and legacy OpenAI settings are supported. If the local ranking model is unavailable, TripSync labels the catalogue-rule fallback. Partner listings and prices remain local samples, not live inventory or quotes.
- Private or trip-shared PDF/image document upload/download/delete with size, MIME and signature checks, accepted-member access controls, authenticated encryption at rest, and passphrase-encrypted per-device offline copies. Optional ClamAV and private S3-compatible storage adapters are available. Each member saves their own copy; downloaded or exported copies cannot be recalled.
- The Expo client shares the REST and GraphQL BFF and includes itinerary add/vote, group reminders, equal expense splits and balances, document uploads/downloads, and a native encrypted offline vault. It adapts between bottom tabs and a side rail, with portrait and landscape enabled. The full browser workspace remains available.
- Responsive traveller, partner and admin workspaces; accessible labels and focus indicators; reduced-motion styling; health endpoint and structured request logs.

## Deliberate development boundaries

This is a functional local web product; it is **not the complete commercial/mobile/enterprise product described in the supplied master prompt**. The current workspace has no external provider credentials or container runtime. In particular, the following are not live or not implemented:

- Expo bundle export covers web, Android and iOS. Signed native installs, on-device push delivery, and a native contact picker are not verified here.
- Independently deployable Module Federation frontends. The web client is a single static JavaScript application served by the BFF.
- Managed PostgreSQL in the tested local run. SQLAlchemy supports a configured PostgreSQL URL; SQLite is the local default. PostGIS queries are not implemented.
- Kafka delivery across two live API processes and a separate worker was exercised with a local Kafka broker. Managed PostgreSQL, MongoDB, Redis, production throughput and multi-region operations still need environment-specific verification. Events are app-level transactional outbox changes; this build does not capture arbitrary PostgreSQL writes through Debezium.
- Live weather, routing/geocoding, external property inventory, date availability, booking, email/SMS/WhatsApp delivery, and payments are not connected. OpenTripMap and LLM providers are optional integrations. Database filters remain the source of truth.
- No production account deletion/retention workflow, MFA, real email delivery, or independent security review. Use synthetic documents for demos.
- A production security review, accessibility audit, autoscaling or load-test baseline.

The catalogue and budget engine are labelled as development samples. Property prices are starting references only; they are not date-specific quotes or availability. Cancelling a TripSync plan never cancels an independent booking.

## Test and quality checks

```powershell
python -m pip install -r backend/requirements.txt pytest httpx2
python -m pytest -q
node --test tests/test_keyboard_submit.cjs
node --check frontend/app.js
node --check frontend/offline-vault.js
node --check frontend/offline-page.js
node --check frontend/service-worker.js
node --check frontend/keyboard-submit.js
python -m compileall -q backend/app
```

Browser acceptance steps are in [docs/verification.md](docs/verification.md). Tests and checks report only what ran in this workspace; infrastructure components that are unavailable are marked accordingly in [docs/architecture.md](docs/architecture.md).

## Configuration

Copy `.env.example` to `.env` in the project root and change `APP_SECRET` before using anything beyond local development. `DATABASE_URL` configures trip/profile data; `AUTH_DATABASE_URL` configures the separate credential database. Set `DOCUMENT_ENCRYPTION_KEY` to a stable Fernet key and back it up separately from the database; generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Production requires this key. Local development derives a key from `APP_SECRET`; changing that secret without setting a stable document key can make stored documents unreadable. Set `OPENTRIPMAP_API_KEY` to enable cached place imports. For a free OpenRouter router, set `LLM_API_KEY` to your OpenRouter key and keep `LLM_BASE_URL=https://openrouter.ai/api/v1` and `LLM_MODEL=openrouter/free`. For another OpenAI-compatible provider, use its API key, base URL, and model name in those same `LLM_*` fields. A local OpenAI-compatible server can use a localhost base URL without a key. `GEMINI_API_KEY` remains supported as a fallback; legacy OpenAI uses `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`, and `OPENAI_MODEL`. The selected provider receives the current prompt, extracted trip constraints, and filtered catalogue facts; it does not receive account profiles or earlier conversation turns. Avoid entering sensitive personal details. Free model access and quotas depend on the provider and can change. The application loads the root `.env` at startup. Never share or commit it. Set `APP_ENV=production` only with strong unique secrets, Argon2 installed, restricted `CORS_ORIGINS`, HTTPS termination, malware scanning, and managed database/storage.

### Verify the integrations

- **Expo:** `cd mobile`, then `npm ci`, `npm run typecheck`, and `npm run export:all`. Run `npm run web` against the local BFF. In `mobile/.env.local` set `EXPO_PUBLIC_BFF_URL` to the BFF's HTTPS address for real devices; allow the Expo web origin in `CORS_ORIGINS`.
- **Push:** Set `EXPO_PUSH_ENABLED=true` on the BFF. Link the mobile app to your EAS project, configure FCM/APNs credentials, and set `EXPO_PUBLIC_EAS_PROJECT_ID` in the Expo build environment. If using Expo push security, add its `EXPO_PUSH_ACCESS_TOKEN` to the BFF only. Use a native development build and opt in from **Reminders**. A background worker records due in-app reminders even with no open client. Expo ticket acceptance is not confirmation of delivery to the device.
- **Scanning and storage:** Connect an internal, updated ClamAV `clamd` using `CLAMD_HOST` and `CLAMD_PORT`; `CLAMD_HOST=clamav` with the Compose `uploads` profile enables the local container path. Configured scanner or storage outages reject uploads rather than bypassing checks. Production mode requires ClamAV and `UPLOAD_STORAGE_BACKEND=s3` with `OBJECT_STORAGE_BUCKET`. Use a private bucket with public access blocked, least-privilege IAM/role credentials and a lifecycle policy for object versions. `OBJECT_STORAGE_ENDPOINT_URL` is optional for compatible HTTPS storage; `OBJECT_STORAGE_KMS_KEY_ID` enables AWS KMS in addition to app-level encryption. Existing encrypted SQL blobs remain readable; enabling S3 writes new uploads there.
- **Key rotation:** Back up both the data and the current key. Set `DOCUMENT_ENCRYPTION_KEYS=new_key,previous_key` in a secret store; the first key encrypts new files, and earlier keys still decrypt existing files. During a maintenance window with writes stopped, run `python scripts/rotate_document_keys.py` from the project root with the same environment and database paths as the app. Verify sample restores and retain earlier keys for backups and older object versions. Never replace a sole key before re-encrypting; if the old key was derived from `APP_SECRET`, rotate using that exact derived key.

OpenTripMap documents its worldwide points-of-interest catalogue and API [here](https://dev.opentripmap.org/product); access and stored data are governed by [its provider terms](https://dev.opentripmap.org/legal/short-offer). OpenStreetMap-derived data requires attribution and follows the [ODbL](https://www.openstreetmap.org/copyright). OpenRouter documents its OpenAI-compatible API and free model router [here](https://openrouter.ai/developers) and [here](https://learn.openrouter.ai/courses/first-request/make-a-request). Its free models have availability and rate limits; check its [current free model list](https://openrouter.ai/collections/free-models). Groq documents its OpenAI-compatible endpoint [here](https://console.groq.com/docs/openai).

`docker-compose.yml` is a proposed local infrastructure stack. It has not been run here because Docker is unavailable in the execution environment.

