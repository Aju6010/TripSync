# Verification guide

## Automated checks

Run from the repository root:

```powershell
python -m pytest -q
python -m compileall -q backend/app
python scripts/security_scan.py
# In a Node-enabled environment:
node --check frontend/app.js
node --check frontend/offline-vault.js
node --check frontend/offline-page.js
node --check frontend/service-worker.js
node --check frontend/graphql-explorer.js
node --check frontend/keyboard-submit.js
node --check frontend/mfe/mfe-loader.js
node --check frontend/mfe/places-ai-mfe.js
node --check frontend/mfe/ops-observability-mfe.js
node --test tests/test_keyboard_submit.cjs
```

The tests use isolated in-memory profile and authentication databases plus mocked OpenTripMap and LLM responses; they do not make external provider calls. They cover auth and credential-store separation, object-level access, invitations and trip lifecycle, itinerary and reminder delivery, local-currency expense normalization, secure shared-document ACLs and encrypted storage, budget/concierge filters, cached attraction import, grounded model selection, notifications and admin decisions. Keyboard tests cover Enter submission, concierge Shift+Enter, IME composition and duplicate-submit prevention.

## Evidence from this workspace run

- **51 Python tests and 3 Node tests passed.** Tests cover catalogue ranking, strict stay filters, Kafka acknowledgement and retry, trip-scoped events, shared cache invalidation, invitation boundaries, group access, log redaction, session revocation, production metrics controls, and request limits. See [Scaling TripSync](scalability.md) for the separate real-broker check.
- In the preceding security pass, the Python dependency audit reported no known vulnerabilities and the mobile dependency audit reported no high or critical findings and 35 moderate findings. The first-party scanner found zero findings in the scalability pass.
- Python compile check and JavaScript syntax checks for the app, offline vault, offline page, service worker and existing MFE/keyboard modules: passed.
- Provider tests verify mocked OpenAI-compatible LLM requests, local no-key model support and fallback behavior, not live provider credentials or model quality. A source regression test verifies the sign-in renderer does not include seeded account names, emails or passwords.
- The installed MiniLM model ran end to end in Edge without a hosted AI key. The coffee prompt ranked Estate Coffee Tasting Walk first (66/100); switching to wildlife put Dubare Elephant Camp & Riverbank first (76/100). The stay demo returned no result when the budget was reduced below the eligible listing.
- Keyboard tests exercise the shared event handler module, not browser clicks or the rendered page.
- The security pass verified admin sign-in, authenticated live event delivery and sign-out in Edge, plus administrator bootstrap and startup controls with isolated databases. Earlier Edge smoke tests covered the landing page at desktop and 390 px, destination links, and offline PDF access.
- Expo TypeScript and Metro exports passed for web, Android and iOS. Earlier testing of the exported web client covered sign-in, the shared trip workspace and the vault. Signed native installs, the on-device offline vault, and real APNs/FCM delivery were not exercised.
- A live Frankfurter USD/INR request succeeded. Cache, alert, fallback and expense snapshot tests use mocked rates. ClamAV and S3 integration tests use test doubles; test the real services before deployment.
- The service worker caches static assets and the offline page; private document responses are network-only. Offline copies require explicit per-device save and a separate passphrase. Production server copies require managed keys, a working scanner, and private storage; see `README.md` for setup and rotation.

### Release check · 2026-12-13

- The full release suite passed (51 Python tests, including the installed MiniLM encoder, and 3 Node tests). JavaScript syntax, Python compile, Ruff, Bandit and the local source scan passed. Expo type-checking and web, Android and iOS bundle exports passed.
- Playwright/Chrome checks used isolated demo data at 320px and 1440px. They covered the **Plan with AI** signup flow and recommendations, group invitation acceptance in a separate session, live trip updates, itinerary suggestions and likes, scheduling reminders, split comparisons and voting, discussion, decimal USD expenses, budget estimates, destination comparisons, stay filters, review/report moderation, partner offers and listings, admin events, and health/OpenAPI/GraphQL checks. A synthetic PDF was uploaded, downloaded, then unlocked without a network connection; both downloads matched the original bytes.
- During the browser pass, **Stays** filters were wired to the search form, **Resolve a split** was corrected to send both place names as text, and receipt and offer controls were corrected to accept cents.
- Python dependency auditing found no known vulnerabilities. The Expo runtime-dependency audit reported 35 moderate findings and no high or critical findings. This pass did not exercise signed native installs, device push, or production services.

## Seeded browser walkthrough

1. Open the local app and sign in with a development traveller account.
2. Open **My trips → Monsoon in Munnar**. In the itinerary tab, open **Resolve a split**, enter two places and manual cost/time estimates, compare the single-place and visit-both plans, then open the group poll when at least two options are feasible. Add an itinerary idea and a reminder; confirm it appears in the in-app feed after it is due. Add a sample USD receipt, compare the dated reference rate with a manually entered rate, and check the INR balances and suggested settle-up. Also respond to the trip, invite a participant, extend the deadline, vote, add a discussion note and try the organiser lifecycle controls.
3. Open **Groups → The Weekend Collective**. Invite a manual email and copy the expiring share link. Group members remain separate from trip responses.
4. Open **Discover → Munnar**. Read the sample details, submit a review and check that it enters moderation.
5. Open **Stays**, try the destination, capacity, nightly-price and private-pool filters, inspect the sample partner listing and record an enquiry click. The result explicitly does not confirm availability or booking.
6. Open **Plan with AI** and ask: `Find a private pool villa in Munnar for 6 people under ₹8,000 per night`. Press Enter to send; use Shift+Enter for a newline. Inspect exact-filter matches, source links, caveats and save one to a trip. With API keys configured, verify imported places and model explanations; without keys, confirm the UI reports local or cached mode. Then ask for a destination-unknown weekend and inspect estimate limitations.
7. Open **Budget planner**. Change group size, month and one cost assumption; compare 2–5 destinations.
8. Use only a non-sensitive test PDF/image in **Document vault**. Upload one privately and a separate one to a trip with explicit sharing consent. Confirm accepted members can access it and invited-only/declined users cannot; only the uploader can delete it. Save a copy encrypted offline on a device, then open `/offline.html` and unlock it with the passphrase. A file with mismatched content and MIME type should be rejected. Never test with a real passport or insurance document in this local build.
9. Open **Notifications**, mark an item read and mark all read.
10. Sign out and sign in as the partner account. Add a draft listing and offer; inspect analytics. Sign out and sign in as the admin account to approve/reject submissions, resolve a report, and inspect **System & MFE**. Verify that this operations page and its stream are unavailable to traveller and partner accounts.
11. Create a trip with a public preview. In a second browser session, express interest without an invitation and verify no shared workspace data is visible. With a fresh organiser-issued invite, accept and verify access; decline and verify server access is removed again.

## Screen sizes and platforms

Test the browser app and the Expo web client at phone, tablet, laptop and wide desktop sizes. Include short landscape viewports as well as narrow portrait ones. Check browser zoom, keyboard-only navigation and reduced motion. Modal actions must remain reachable by scrolling, and wide tables should scroll inside their own card rather than widening the page.

The Expo client uses bottom tabs on compact screens and a side rail when there is enough room. Wider discovery and operations views can use two columns. On native devices, rotate while a trip or draft is open, focus a lower form field to open the keyboard, and check that the navigation stays clear of the notch and home indicator. Repeat on an iPad or Android tablet in split-screen. Expo exports verify that the iOS and Android bundles build; confirm the native device behavior separately.

The responsive pass exercised the browser app in Edge and WebKit from 320px phone widths through a 2560×1080 desktop, including tablet and short landscape layouts. Expo Web passed phone, tablet, and desktop navigation checks in both engines; the WebKit rotation check preserved an unfinished prompt while switching from bottom tabs to the side rail.

## Production gate

This guide is a procedure, not a claim that every step or every browser/device combination was exercised. Do not mark the final product acceptance criteria complete until live services, native targets, enterprise infrastructure, recovery/security reviews and all applicable browser/mobile test runs have evidence.
