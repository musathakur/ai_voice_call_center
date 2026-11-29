# IHMS Voice AI Helpline — SRS & Integration Design

Document ID: SRS-VCS-2026-007  
Version: 5.4  
Date: 2026-11-29 (Asia/Dhaka)  
Status: Current application baseline and future integration roadmap  
Target: Bangladesh healthcare / hospital call-center deployment  
Supersedes: SRS v5.3 as the project working baseline

> This document clearly separates the current local proof build from production work that is still required.

## 1. Purpose

IHMS Voice AI Helpline is a bilingual Bangla, English, and Banglish voice-concierge service for hospital callers. It is intended to receive patient requests, identify appointment intent, provide safe non-clinical assistance, request human escalation, and integrate with a hospital IHMS through versioned interfaces.

The product has three layers:

1. Voice service: authenticated media session, greeting, speech input, safety guards, response events, and transfer signals.
2. Hospital integration: doctor and schedule lookup, appointment creation, webhooks, SMS fallback, and reconciliation.
3. Operations console: branding, provider guidance, runtime limits, blacklist, KPI cards, searchable details, call history, reports, and printing.

## 2. Current implementation status

### 2.1 Implemented now

- FastAPI service with health and readiness endpoints.
- Local proof WebSocket at /api/v1/ws/voice.
- Short-lived HMAC voice-session token at /api/v1/admin/voice-session.
- Bangla greeting using the configured assistant identity.
- Offline proof transcript and response event flow.
- Factual consistency and medical-advice refusal guards.
- Appointment-intent, transfer, and guard-event counters.
- Runtime limits persisted across restart.
- Authenticated admin API using the local proof token.
- Company name, product name, tagline, horizontal logo, favicon upload, reset, and persistence.
- Today calls, Active calls, appointments, transfers, and safety guard KPI cards.
- Searchable inline details panel and Today call history.
- Custom date-range report opened in a branded report page.
- Bengali Help manual with one Print action and A4-friendly styling.
- Provider guidance for Deepgram, Gemini, OpenAI, Azure Speech, and Twilio.
- Local audio test script and automated test suite.
- Integration comments in the main adapter, webhook, provider, and configuration seams.

### 2.2 Not production-ready

- Real SIP/PBX media and phone routing.
- Real Deepgram STT, Gemini/OpenAI LLM, and Azure Speech TTS adapters.
- PostgreSQL/Redis persistence and distributed limits.
- Real IHMS doctor, schedule, appointment, cancellation, and rescheduling APIs.
- SMS dispatch and delivery receipts.
- PHI encryption, retention workers, KMS/Vault, and production audit storage.
- Multi-replica failover, observability, load testing, canary, and disaster recovery.
- Clinical/legal approval and Bangladesh healthcare release sign-off.

## 3. Scope

### 3.1 In scope

- Inbound hospital voice-concierge workflow.
- Bangla, English, and Banglish input.
- Appointment request intake and future IHMS booking.
- Safe information handling and medical-advice refusal.
- Human escalation and transfer metadata.
- Admin operations, reports, branding, and runtime controls.
- Versioned REST and webhook boundaries for hospital integration.

### 3.2 Out of scope

- Diagnosis, prescription, dosage recommendation, or lab-result interpretation.
- Payment, refund, outbound campaign, WhatsApp/chat, and IVR menu trees.
- Multi-tenant onboarding in this release.
- Automatic provider subscription billing management.
- Automatic reading of provider subscription expiry from third-party consoles.
- Appointment cancellation/rescheduling until the IHMS contract is approved.

## 4. Actors and external systems

| Actor/system | Responsibility |
|---|---|
| Patient or attendant | Calls and speaks in Bangla, English, or Banglish |
| Hospital admin/operator | Manages limits, blacklist, branding, reports, and provider guidance |
| Hospital agent | Receives escalated or transferred calls |
| PBX/SIP gateway | Issues call identity/token and carries bidirectional audio |
| IHMS core | Source of truth for doctors, schedules, patients, and appointments |
| STT provider | Converts audio to text |
| LLM provider | Produces bounded conversational responses |
| TTS provider | Produces Bangla/English audio |
| SMS gateway | Sends confirmations and transfer fallback messages |
| PostgreSQL/Redis | Production persistence, cache, limits, breakers, and audit state |

## 5. Functional requirements

### FR-001 Voice admission

Validate call_sid, short-lived HMAC token, timestamp, and source-IP policy before media initialization.

Current: local HMAC proof flow exists.  
Production: PBX issuance, rotation, CIDR allowlist, replay protection, and end-to-end SIP testing are required.

### FR-002 Caller screening

Normalize caller identity to E.164, apply blacklist/rate policies, and store only masked or hashed identifiers.

Current: local blacklist and HMAC phone hashing exist.  
Production: distributed phone/IP limits and immutable security audit storage are required.

### FR-003 Concurrency and budget

Enforce concurrent-call and daily TTS-character limits across replicas.

Current: local limits persist across restart.  
Production: Redis atomic counters and Asia/Dhaka daily boundaries are required.

### FR-004 Greeting

Greet callers promptly in the configured hospital identity and assistant name without requiring an LLM call.

Current greeting uses the configured local assistant identity.  
Production: pre-synthesized or provider TTS greeting with TTFA measurement is required.

### FR-005 Speech and Banglish

Accept Bangla, English, and Banglish and normalize protected healthcare and scheduling terms.

Current: browser/local proof transcript path and Banglish module exist.  
Production: Deepgram configuration, endpointing, VAD tuning, and a held-out Banglish evaluation set are required.

### FR-006 Guarded response

Every response must pass sanitization, factual consistency, medical-advice refusal, and length checks before TTS.

Current: both guards, sanitization, transfer flags, and guard events exist.  
Production: persistent guard audit, adversarial datasets, metrics, and refusal gates are required.

### FR-007 IHMS discovery

Query doctor, department, specialty, date, and availability through a versioned IHMS adapter.

Current: MockIHMS boundary exists.  
Production: replace MockIHMS.slots with the approved IHMS REST or read-only view contract.

### FR-008 Appointment booking

After explicit caller confirmation, create one idempotent appointment request and return a hospital booking reference.

Current: booking argument bounds exist in app/modules/tools.py; live booking is not connected.  
Production: replace MockIHMS.book, add idempotency storage, confirmation state, and contract tests.

### FR-009 Human escalation

Escalate on explicit human request, repeated recognition failure, emergency keywords, medical refusal, or provider failure.

Current: transfer flags are generated in proof flow for explicit human requests, urgent/complex language, and medical-advice refusal.
Production: SIP REFER or bridge, agent routing, metadata handoff, timeout, and SMS fallback are required.

### FR-010 SMS fallback

Send confirmation or transfer-fallback SMS asynchronously with idempotency, retry, and delivery status.

Status: future integration; gateway contract and UCS-2/cost validation are required.

### FR-011 IHMS webhook

Accept signed IHMS events for schedule updates and asynchronous booking reconciliation.

Current: POST /api/v1/internal/webhooks/ihms-sync validates HMAC, timestamp, and event idempotency.  
Production: IP allowlist, persistent event table, schema validation, and event processors are required.

### FR-012 Admin configuration

Authenticated admins update runtime limits, blacklist, branding, and provider guidance without exposing secrets.

Current: local admin API, runtime persistence, branding upload/reset, and provider UI exist.  
Production: JWT/RBAC, CSRF/session controls, secret manager, and immutable audit storage are required.

### FR-013 Operations dashboard

Show Today calls, Active calls, appointments, transfers, and guard events. Each card opens a searchable details table.

Current: implemented with inline details and Today call history.

### FR-014 Reporting

Generate a default daily or custom date-range report in a separate branded page. Support search and one Print action; the browser print dialog may use Adobe PDF Printer.

Current: implemented with branded logo, title border, summary/table, and A4-oriented print CSS.

### FR-015 Help guidance

Provide sequential Bengali setup/use instructions, provider guidance, integration warnings, and one Print action.

Current: implemented in static/admin/manual.html, with USER_MANUAL_BN.md as the source guide.

### FR-016 Branding

Admins update company name, product name, tagline, horizontal logo, and favicon. Reset removes runtime assets without deleting bundled defaults.

Current: implemented and persisted under ignored runtime/branding/.

## 6. Non-functional requirements

| ID | Requirement | Status |
|---|---|---|
| NFR-001 | Python 3.11+ and FastAPI service | Implemented |
| NFR-002 | No runtime CDN dependency for admin UI | Implemented |
| NFR-003 | UTC storage and Asia/Dhaka display/budget boundary | Partial; production audit required |
| NFR-004 | PHI encrypted at rest with KMS-managed keys | Not implemented |
| NFR-005 | No raw phone/PHI in logs or reports | Partial; production audit required |
| NFR-006 | Redis/PostgreSQL distributed state | Not implemented |
| NFR-007 | Provider circuit breakers and failover | Not implemented in live pipeline |
| NFR-008 | Graceful drain and readiness behavior | Proof path exists; staging verification required |
| NFR-009 | Security headers and CSP | Implemented |
| NFR-010 | Banglish WER at or below 15% on at least 200 utterances | Not measured |
| NFR-011 | Intent accuracy at or above 90% | Not measured |
| NFR-012 | Booking accuracy at or above 98% in staging | Not measured |
| NFR-013 | P95 TTFA/conversational/transactional latency targets | Not measured |
| NFR-014 | 30 simultaneous full-duplex streams | Not load-tested |
| NFR-015 | Audit, retention, backup, RPO/RTO | Not implemented |

## 7. Integration contracts

### 7.1 IHMS adapter

Create a production adapter behind the current mock contract:

- slots(doctor_id/date/department) maps to schedule lookup.
- book(idempotency_key/patient/doctor/date/time) maps to appointment creation.
- Add patient lookup only after consent and identity verification are approved.
- Use versioned REST endpoints or approved read-only DB views.
- Never write directly to arbitrary IHMS tables.
- Apply timeout, retry, circuit breaker, idempotency, and structured errors.

### 7.2 IHMS webhook

Endpoint: POST /api/v1/internal/webhooks/ihms-sync

Required controls:

- HMAC over timestamp and raw body.
- Replay window of plus or minus 300 seconds.
- Unique event ID.
- IP allowlist.
- Persistent receive and processing audit.
- Pydantic schema validation before business processing.

### 7.3 Provider configuration

Provider credentials belong in deployment secrets, not the dashboard:

- STT: STT_PROVIDER, DEEPGRAM_API_KEY, language, endpointing.
- LLM: LLM_PROVIDER, LLM_API_KEY, model, timeout.
- TTS: TTS_PROVIDER, AZURE_SPEECH_KEY, region, voice.
- SIP/PBX: provider secret, number, media endpoint, token TTL.
- Infrastructure: DATABASE_URL, REDIS_URL, admin/JWT and encryption secrets.

The dashboard links are official-console guidance only. They do not provision, validate, or automatically renew subscriptions.

## 8. Security and privacy

- Use HTTPS/TLS outside local development.
- Replace the local admin token with JWT/RBAC and MFA-capable operator authentication.
- Use parameterized queries and strict Pydantic validation.
- Store phone hashes with a dedicated rotated pepper.
- Encrypt PHI at rest using PostgreSQL pgcrypto/TDE and KMS/Vault-managed keys.
- Redact transcripts, phone numbers, names, and booking payloads in logs.
- Keep immutable security, guard, tool, webhook, retention, and admin audit trails.
- Add consent announcement before recording or transcript persistence.
- Never commit .env, provider keys, runtime assets, patient data, or recordings.

## 9. Data and persistence roadmap

Current proof state:

LocalState holds calls, metrics, blacklist, branding metadata, and audit-like records in process memory. Branding and runtime configuration use ignored local runtime files.

Production state must use PostgreSQL 16 and Redis 7 for:

- call_sessions
- call_turns
- call_events
- booking_requests
- idempotency_keys
- voice_security_config
- voice_security_audit
- tool_call_audit
- guard_events
- ihms_sync_events
- sms_notifications
- retention_audit

Migrations, indexes, retention jobs, encrypted columns, backups, and restore tests are release requirements.

## 10. Admin and report acceptance criteria

- Dashboard loads Connected after valid admin authentication.
- Today calls shows today’s call-record count.
- KPI click opens the correct inline details table.
- Search filters call ID, status, transcript, and event content.
- Generate report opens a new branded report page.
- Report contains logo, title, border, date period, summary, searchable table, and one Print button.
- Print preview preserves report branding and table hierarchy.
- Help page has sequential Bengali instructions and one Print action.
- Logo and favicon persist across restart and reset cleanly.
- Runtime limits persist across restart.
- No secret is returned by provider UI or committed to GitHub.

## 11. Verification commands

PowerShell:

    .\.venv\Scripts\Activate.ps1
    py -m pytest
    node --check static/admin/app.js
    node --check static/admin/details.js
    node --check static/admin/manual.js
    git diff --check

Local smoke checks:

    Invoke-WebRequest http://127.0.0.1:8000/health/live
    Invoke-WebRequest http://127.0.0.1:8000/health/ready
    py scripts/local_audio_test.py --text "আগামীকাল ডাক্তার দেখাতে চাই"

## 12. Production release gates

Production release is blocked until these are evidenced:

1. Approved IHMS REST/view and webhook contracts.
2. Real SIP/PBX media and token issuance test.
3. Real STT, LLM, TTS adapters with primary/secondary failover.
4. PostgreSQL/Redis migrations, persistence, backup, and restore test.
5. PHI encryption, consent, retention, and deletion evidence.
6. JWT/RBAC, TLS, secret manager, audit, and IP policy.
7. Banglish, intent, booking, latency, concurrency, and chaos reports.
8. SMS dispatch, DLR, retry, and cost test.
9. Clinical/legal review under applicable Bangladesh healthcare obligations.
10. Canary, monitoring, alerting, drain, rollback, and DR rehearsal.

## 13. Change control

- Keep this SRS versioned with implementation changes.
- Update the status column when a requirement moves from proof to production.
- Add or update a test ID for every FR/NFR change.
- Do not mark a requirement implemented based only on UI availability.
- Record provider/API contract changes in HANDOVER.md and a reviewed pull request.

End of SRS — Version 1
