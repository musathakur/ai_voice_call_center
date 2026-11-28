# IHMS Voice Concierge — Handover

## Milestone 2 — cross-platform runner and admin dashboard

Date: 2026-11-28 (Asia/Dhaka)

Implemented a subscription-free, deterministic proof harness from SRS v5.3. It includes:

- FastAPI health/readiness endpoints and RFC-7807-style webhook rejection.
- Signed IHMS webhook verification, timestamp replay protection, and event idempotency.
- Trusted-proxy XFF resolution, Bangladesh E.164 normalization, HMAC phone hash and masking.
- Local admission state, concurrent-call cap, TTS budget counters, and security headers.
- WebSocket greeting, graceful capacity fallback, drain close code path, output sanitization.
- Banglish negation normalization with protected healthcare/scheduling terms.
- Factual-consistency and medical-advice refusal guards.
- Pydantic booking bounds, 15-minute slot validation, E.164 validation and tool-call budget.
- Mock IHMS/provider boundaries so no Deepgram/Gemini/Azure/SMS/PBX subscription is needed.
- Cross-platform run documentation in `RUN.md` and Windows one-click runner in `run_windows.bat`.
- Static, no-CDN admin dashboard at `/admin/` with authenticated local-proof admin APIs.
- Admin Brand & Identity settings: company name, product name, tagline, horizontal logo upload, and browser favicon upload. Default DDT assets are in `static/branding/`; uploaded runtime assets are kept under ignored `runtime/branding/`.
- Medical operations snapshot: appointment voice-intake count, transfer/escalation count, safety-guard events, and future IHMS/SIP adapter readiness indicators.
- KPI cards are clickable and open authenticated detail tables for calls, appointment requests, transfers/escalations, and safety guard events. Local proof call records include call ID, timestamps, status, audio bytes, turns, transcript excerpt, and related events.
- Branding upload controls now show the selected file immediately, preview the attached image, load saved identity fields before admin Connect, and refresh the uploaded logo/favicon after success. Fixed an `app.js` syntax error that previously prevented all dashboard event handlers from loading.
- Branding form now includes authenticated `Remove / reset` actions for logo and favicon; reset safely returns to the bundled DDT default assets without deleting defaults.
- Windows preflight tests now preserve user-uploaded runtime branding assets instead of deleting the favicon before server startup.
- Bengali end-user manual in `USER_MANUAL_BN.md` plus browser version at `/admin/manual.html`; the Dashboard `সহায়তা / Help` button opens it in a new tab.
- Caller blacklist add/remove with masked display and HMAC-only storage.
- Runtime limit update API for concurrent calls, TTS budget and response length.
- Local WebSocket media harness in `scripts/local_audio_test.py`: short-lived HMAC SIP token, `call_sid`, binary chunk streaming, greeting and guard/pipeline events.

## Proof commands

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test]"
pytest
uvicorn app.main:app --reload
```

Open `/docs` for the REST proof surface and `/health/ready` for readiness.

Verified on 2026-11-28:

- `py -m pytest` → **10 passed**.
- `py -m compileall app tests` → syntax/import compilation passed.
- FastAPI health and security-header contract exercised by the test suite.
- Admin API/dashboard assets compiled and served from the application package.
- End-to-end Uvicorn smoke test passed: greeting → 16,000 audio bytes → medical refusal/transfer → pipeline complete.

## Deliberately not claimed as production-complete

Real SIP/PBX token issuance and media, Redis/PostgreSQL persistence, Pipecat 0.0.58 audio pipeline, Deepgram/Gemini/Azure failover, SMS DLR/retry, encrypted PHI storage/KMS, S3 retention purge, Prometheus/OTel, k6/SIPp load proof, 200-utterance Banglish evaluation, legal sign-off, provider RTT, and canary/DR automation require infrastructure/subscriptions or formal evidence. They remain the next integration milestone and are not faked by this proof build.

The local audio script intentionally uses an offline proof adapter for transcript/TTS events. It validates transport, admission, greeting, guard and event sequencing, but cannot prove real provider STT/LLM/TTS quality.

The free browser Live Voice Test is available at `/admin/voice-test.html`. It uses browser speech recognition, a short-lived local WebSocket proof session, and browser speech synthesis; no SIP/PBX or paid provider subscription is required.

## Next handover gate

Replace `app/services/state.py` and `app/adapters/mock.py` behind the same interfaces with Redis/PostgreSQL/IHMS adapters; then add migration-backed persistence and provider contract tests before enabling production mode.

## GitHub handover

- Repository: https://github.com/musathakur/ai_voice_call_center
- Branch: `main`
- Initial upload commit: `00576f9`
- Visibility: Public (the repository was created with GitHub's default visibility; change it to Private in Settings if required).
- No `.env`, provider key, password, or generated runtime artifact was included.
