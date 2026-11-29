from __future__ import annotations

import json
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.adapters.mock import MockIHMS
from app.core.config import Settings
from app.core.net import resolve_source_ip
from app.core.security import normalize_phone, phone_hash, phone_masked, sign_sip_token, verify_sip_token, verify_webhook
from app.modules.guards import FactualConsistencyGuard, HumanEscalationGuard, MedicalAdviceGuard, sanitize_output
from app.services.state import LocalState

settings = Settings()
_RUNTIME_LIMITS_FILE = Path("runtime/runtime_limits.json")
_RUNTIME_LIMIT_FIELDS = ("concurrent_call_cap", "daily_character_budget_cap", "max_chars_per_call")


def _load_runtime_limits() -> None:
    try:
        saved = json.loads(_RUNTIME_LIMITS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return
    if not isinstance(saved, dict):
        return
    bounds = {"concurrent_call_cap": (1, 500), "daily_character_budget_cap": (1000, None), "max_chars_per_call": (200, 20000)}
    for field in _RUNTIME_LIMIT_FIELDS:
        value = saved.get(field)
        low, high = bounds[field]
        if isinstance(value, int) and value >= low and (high is None or value <= high):
            setattr(settings, field, value)


def _save_runtime_limits() -> None:
    _RUNTIME_LIMITS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = _RUNTIME_LIMITS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps({field: getattr(settings, field) for field in _RUNTIME_LIMIT_FIELDS}, indent=2), encoding="utf-8")
    temporary.replace(_RUNTIME_LIMITS_FILE)


_load_runtime_limits()
state = LocalState()
# Integration seam: replace MockIHMS with a REST/DB-backed adapter in production;
# keep the slots/book contract stable so voice tools and tests do not change.
ihms = MockIHMS()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.draining = False
    yield


app = FastAPI(title="IHMS Voice AI Helpline", version="0.1.0", lifespan=lifespan)
app.mount("/admin", StaticFiles(directory="static/admin", html=True), name="admin")


@app.middleware("http")
async def disable_admin_html_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/admin/" or request.url.path.startswith("/admin/") and request.url.path.endswith(".html"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


class BlacklistRequest(BaseModel):
    phone: str
    reason: str = Field(default="admin action", max_length=200)


class RuntimeConfigPatch(BaseModel):
    concurrent_call_cap: int | None = Field(default=None, ge=1, le=500)
    daily_character_budget_cap: int | None = Field(default=None, ge=1000)
    max_chars_per_call: int | None = Field(default=None, ge=200, le=20000)


class BrandingPatch(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    product_name: str = Field(min_length=2, max_length=120)
    tagline: str = Field(default="", max_length=240)


def require_admin(token: str | None) -> None:
    if token != settings.admin_jwt_secret.get_secret_value():
        raise HTTPException(status_code=401, detail="admin authentication required")


def branding_path(kind: str) -> Path | None:
    key = "logo_file" if kind == "logo" else "favicon_file"
    if not state.branding[key]:
        return None
    path = Path(state.branding[key])
    return path if path.exists() else None


def branding_metadata() -> dict:
    data = dict(state.branding)
    if branding_path("logo") is None:
        data["logo_name"] = ""
    if branding_path("favicon") is None:
        data["favicon_name"] = ""
    return data


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/health/live")
def live():
    return {"status": "ok"}


@app.get("/health/ready")
def ready(request: Request):
    if getattr(request.app.state, "draining", False):
        return JSONResponse({"status": "draining"}, status_code=503)
    return {"status": "ready", "mode": "proof", "active_calls": state.active_calls}


@app.get("/api/v1/public/branding")
def public_branding_meta():
    data = branding_metadata()
    return {key: data[key] for key in ("company_name", "product_name", "tagline", "logo_name", "favicon_name")}


@app.get("/api/v1/public/branding/{kind}")
def public_branding(kind: str):
    if kind not in {"logo", "favicon"}:
        raise HTTPException(status_code=404, detail="branding asset not found")
    path = branding_path(kind)
    return Response(status_code=204) if path is None else FileResponse(path, media_type="image/jpeg")


@app.post("/api/v1/admin/voice-session")
def create_local_voice_session(x_admin_token: str | None = Header(default=None)):
    """Issue a short-lived browser token for the local proof voice test."""
    require_admin(x_admin_token)
    call_sid = f"browser-{uuid.uuid4().hex[:12]}"
    timestamp = str(int(time.time()))
    return {
        "call_sid": call_sid,
        "timestamp": timestamp,
        "sip_token": sign_sip_token(call_sid, timestamp, settings.sip_hmac_secret.get_secret_value()),
        "expires_in": 120,
    }


@app.post("/api/v1/internal/webhooks/ihms-sync")
async def ihms_sync(request: Request):
    # Hospital system webhook boundary: keep HMAC, timestamp replay protection,
    # and event-idempotency here when connecting the real IHMS event publisher.
    body = await request.body()
    timestamp = request.headers.get("X-IHMS-Timestamp", "")
    signature = request.headers.get("X-IHMS-Signature", "")
    if not verify_webhook(timestamp, body, signature, settings.ihms_webhook_secret.get_secret_value(), int(time.time())):
        return JSONResponse({"type": "about:blank", "title": "Unauthorized", "status": 401}, status_code=401, media_type="application/problem+json")
    payload = json.loads(body)
    event_id = payload["event_id"]
    if event_id in state.webhook_events:
        return {"status": "duplicate"}
    state.webhook_events.add(event_id)
    return {"status": "processed", "event_id": event_id}


@app.websocket("/api/v1/ws/voice")
async def voice(websocket: WebSocket):
    if getattr(websocket.app.state, "draining", False):
        await websocket.close(code=1012)
        return
    call_sid = websocket.query_params.get("call_sid", "")
    # Browser proof mode cannot attach custom WebSocket headers, so it may use
    # the short-lived query token issued by /admin/voice-session. SIP/PBX still
    # uses the headers, and the same 120-second HMAC verification applies.
    sip_timestamp = websocket.headers.get("X-SIP-Timestamp", "") or websocket.query_params.get("sip_timestamp", "")
    sip_token = websocket.headers.get("X-SIP-Token", "") or websocket.query_params.get("sip_token", "")
    if not call_sid or not verify_sip_token(call_sid, sip_timestamp, sip_token, settings.sip_hmac_secret.get_secret_value(), int(time.time())):
        await websocket.close(code=1008)
        return
    peer = websocket.client.host if websocket.client else "unknown"
    source, _ = resolve_source_ip(peer, websocket.headers.get("X-Forwarded-For"), settings.trusted_proxy_cidrs)
    requested_phone = websocket.query_params.get("phone")
    if requested_phone:
        try:
            caller_hash = phone_hash(requested_phone, settings.phone_hash_pepper.get_secret_value())
        except ValueError:
            await websocket.close(code=1008)
            return
        if caller_hash in state.blocked_callers:
            state.metrics["calls_blocked_blacklist"] += 1
            await websocket.close(code=1008)
            return
    if not state.admit(settings.concurrent_call_cap):
        await websocket.accept()
        await websocket.send_json({"event": "fallback", "reason": "capacity", "source_ip": source})
        await websocket.close()
        return
    await websocket.accept()
    audio_bytes = 0
    call_record = state.start_call(call_sid, source)
    try:
        # Provider integration boundary: replace the proof STT/LLM/TTS steps
        # below with provider adapters, while preserving guard and audit events.
        await websocket.send_json({"event": "greeting", "text": "আসসালামু আলাইকুম। আমি মাহমুদা খান। Digital Healthcare Voice Assistant-এ আপনাকে স্বাগতম। কীভাবে আপনাকে সাহায্য করতে পারি?"})
        while True:
            received = await websocket.receive()
            if received.get("bytes") is not None:
                audio_bytes += len(received["bytes"])
                call_record["audio_bytes"] = audio_bytes
                await websocket.send_json({"event": "audio_chunk", "bytes_received": audio_bytes})
                continue
            message = json.loads(received.get("text", "{}"))
            if message.get("type") == "end":
                await websocket.send_json({"event": "pipeline_complete", "audio_bytes": audio_bytes, "stt": "offline-audio-adapter", "tts": "offline-proof-adapter"})
                break
            text = sanitize_output(message.get("text", ""), settings.max_chars_per_call)
            facts = message.get("facts", {})
            checked = FactualConsistencyGuard().apply(text, facts)
            medical = MedicalAdviceGuard().apply(checked.text)
            escalation = HumanEscalationGuard().apply(medical.text)
            appointment_request = any(word in text.lower() for word in ("appointment", "doctor", "সিরিয়াল", "অ্যাপয়েন্টমেন্ট", "ডাক্তার"))
            call_record["turns"] += 1
            call_record["last_text"] = text[:240]
            call_record["appointment_request"] = call_record["appointment_request"] or appointment_request
            if appointment_request:
                state.metrics["appointment_requests"] += 1
            transfer_requested = checked.transfer_requested or medical.transfer_requested or escalation.transfer_requested
            state.metrics["guard_events"] += len(checked.events) + len(medical.events) + len(escalation.events)
            if transfer_requested:
                state.metrics["transfers_requested"] += 1
            call_record["transfer_requested"] = call_record["transfer_requested"] or transfer_requested
            call_record["guard_events"].extend(checked.events + medical.events + escalation.events)
            state.charge_tts(len(escalation.text), settings.daily_character_budget_cap)
            await websocket.send_json({"event": "response", "text": escalation.text, "transfer_requested": transfer_requested, "guard_events": checked.events + medical.events + escalation.events})
    except WebSocketDisconnect:
        pass
    finally:
        state.finish_call(call_record)
        state.release()


@app.get("/api/v1/admin/metrics")
def metrics():
    return {"active_calls": state.active_calls, "tts_chars": dict(state.tts_chars), "metrics": dict(state.metrics)}


@app.get("/api/v1/admin/overview")
def admin_overview(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    return {
        "service": "IHMS Voice AI Helpline",
        "mode": "proof",
        "active_calls": state.active_calls,
        "today_calls": len(state.detail_rows("calls", today_only=True)),
        "concurrent_call_cap": settings.concurrent_call_cap,
        "max_chars_per_call": settings.max_chars_per_call,
        "daily_tts_chars": dict(state.tts_chars),
        "daily_character_budget_cap": settings.daily_character_budget_cap,
        "blocked_callers": len(state.blocked_callers),
        "metrics": dict(state.metrics),
        "branding": dict(state.branding),
        "medical_workflow": {
            "appointment_requests": state.metrics["appointment_requests"],
            "transfers_requested": state.metrics["transfers_requested"],
            "guard_events": state.metrics["guard_events"],
        },
    }


@app.get("/api/v1/admin/details/{category}")
def admin_details(category: str, today: bool = False, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    if category not in {"calls", "appointments", "transfers", "guards"}:
        raise HTTPException(status_code=404, detail="detail category not found")
    return {"category": category, "today": today, "items": state.detail_rows(category, today_only=today)}


@app.get("/api/v1/admin/report")
def admin_report(start: date | None = None, end: date | None = None, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    start = start or date.today()
    end = end or start
    if end < start:
        raise HTTPException(status_code=400, detail="end date must be on or after start date")
    rows = [
        row for row in state.detail_rows("calls")
        if start.isoformat() <= str(row.get("started_at", ""))[:10] <= end.isoformat()
    ]
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "summary": {
            "calls": len(rows),
            "appointments": sum(1 for row in rows if row["appointment_request"]),
            "transfers": sum(1 for row in rows if row["transfer_requested"]),
            "guard_events": sum(len(row["guard_events"]) for row in rows),
        },
        "items": rows,
    }


@app.get("/api/v1/admin/branding")
def get_branding(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    return branding_metadata()


@app.patch("/api/v1/admin/branding")
def patch_branding(payload: BrandingPatch, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    state.branding.update(payload.model_dump())
    state.save_branding()
    state.security_audit.append({"action": "branding_update", "fields": sorted(payload.model_dump())})
    return dict(state.branding)


@app.post("/api/v1/admin/branding/{kind}")
async def upload_branding(kind: str, upload: UploadFile = File(...), x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    if kind not in {"logo", "favicon"} or not (upload.content_type or "").startswith("image/"):
        raise HTTPException(status_code=415, detail="upload must be an image logo or favicon")
    content = await upload.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="branding image must be 5 MB or smaller")
    destination = Path("runtime/branding") / ("logo.jpg" if kind == "logo" else "favicon.jpg")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    state.branding["logo_file" if kind == "logo" else "favicon_file"] = str(destination)
    state.branding["logo_name" if kind == "logo" else "favicon_name"] = upload.filename or destination.name
    state.save_branding()
    state.security_audit.append({"action": "branding_upload", "kind": kind, "bytes": len(content)})
    return {"status": "updated", "kind": kind, "bytes": len(content)}


@app.delete("/api/v1/admin/branding/{kind}")
def reset_branding(kind: str, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    if kind not in {"logo", "favicon"}:
        raise HTTPException(status_code=404, detail="branding asset not found")
    key = "logo_file" if kind == "logo" else "favicon_file"
    current = Path(state.branding[key])
    if str(current).replace("\\", "/").startswith("runtime/branding/") and current.exists():
        current.unlink()
    state.branding[key] = ""
    state.branding["logo_name" if kind == "logo" else "favicon_name"] = ""
    state.save_branding()
    state.security_audit.append({"action": "branding_reset", "kind": kind})
    return {"status": "reset", "kind": kind}


@app.get("/api/v1/admin/blacklist")
def list_blacklist(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    return {"items": list(state.blocked_callers.values())}


@app.post("/api/v1/admin/blacklist")
def add_blacklist(payload: BlacklistRequest, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    normalized = normalize_phone(payload.phone)
    key = phone_hash(normalized, settings.phone_hash_pepper.get_secret_value())
    record = {"phone_hash": key, "phone_masked": phone_masked(normalized), "reason": payload.reason}
    state.blocked_callers[key] = record
    state.security_audit.append({"action": "blacklist_add", "phone_hash": key})
    return {"status": "blocked", "item": record}


@app.delete("/api/v1/admin/blacklist/{phone_hash_value}")
def remove_blacklist(phone_hash_value: str, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    removed = state.blocked_callers.pop(phone_hash_value, None)
    if removed is None:
        raise HTTPException(status_code=404, detail="blocked caller not found")
    state.security_audit.append({"action": "blacklist_remove", "phone_hash": phone_hash_value})
    return {"status": "unblocked"}


@app.patch("/api/v1/admin/config")
def patch_runtime_config(payload: RuntimeConfigPatch, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    changed = payload.model_dump(exclude_none=True)
    for key, value in changed.items():
        setattr(settings, key, value)
    _save_runtime_limits()
    state.security_audit.append({"action": "runtime_config_update", "fields": sorted(changed)})
    return {"status": "updated", "changed": changed}
