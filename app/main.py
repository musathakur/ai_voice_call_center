from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.adapters.mock import MockIHMS
from app.core.config import Settings
from app.core.net import resolve_source_ip
from app.core.security import normalize_phone, phone_hash, phone_masked, verify_sip_token, verify_webhook
from app.modules.guards import FactualConsistencyGuard, MedicalAdviceGuard, sanitize_output
from app.services.state import LocalState

settings = Settings()
state = LocalState()
ihms = MockIHMS()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.draining = False
    yield


app = FastAPI(title="IHMS Voice Concierge", version="0.1.0", lifespan=lifespan)
app.mount("/admin", StaticFiles(directory="static/admin", html=True), name="admin")


class BlacklistRequest(BaseModel):
    phone: str
    reason: str = Field(default="admin action", max_length=200)


class RuntimeConfigPatch(BaseModel):
    concurrent_call_cap: int | None = Field(default=None, ge=1, le=500)
    daily_character_budget_cap: int | None = Field(default=None, ge=1000)
    max_chars_per_call: int | None = Field(default=None, ge=200, le=20000)


def require_admin(token: str | None) -> None:
    if token != settings.admin_jwt_secret.get_secret_value():
        raise HTTPException(status_code=401, detail="admin authentication required")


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


@app.post("/api/v1/internal/webhooks/ihms-sync")
async def ihms_sync(request: Request):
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
    sip_timestamp = websocket.headers.get("X-SIP-Timestamp", "")
    sip_token = websocket.headers.get("X-SIP-Token", "")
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
    try:
        await websocket.send_json({"event": "greeting", "text": "আসসালামু আলাইকুম, ডিজিটাল হেলথকেয়ার ভয়েস অ্যাসিস্ট্যান্টে স্বাগতম। আমি কীভাবে আপনাকে সাহায্য করতে পারি?"})
        while True:
            received = await websocket.receive()
            if received.get("bytes") is not None:
                audio_bytes += len(received["bytes"])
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
            state.charge_tts(len(medical.text), settings.daily_character_budget_cap)
            await websocket.send_json({"event": "response", "text": medical.text, "transfer_requested": checked.transfer_requested or medical.transfer_requested, "guard_events": checked.events + medical.events})
    except WebSocketDisconnect:
        pass
    finally:
        state.release()


@app.get("/api/v1/admin/metrics")
def metrics():
    return {"active_calls": state.active_calls, "tts_chars": dict(state.tts_chars), "metrics": dict(state.metrics)}


@app.get("/api/v1/admin/overview")
def admin_overview(x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    return {
        "service": "IHMS Voice Concierge",
        "mode": "proof",
        "active_calls": state.active_calls,
        "concurrent_call_cap": settings.concurrent_call_cap,
        "daily_tts_chars": dict(state.tts_chars),
        "daily_character_budget_cap": settings.daily_character_budget_cap,
        "blocked_callers": len(state.blocked_callers),
        "metrics": dict(state.metrics),
    }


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
    state.security_audit.append({"action": "runtime_config_update", "fields": sorted(changed)})
    return {"status": "updated", "changed": changed}
