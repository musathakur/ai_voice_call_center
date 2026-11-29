from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.net import resolve_source_ip
from app.core.security import phone_hash, phone_masked, sign_sip_token, sign_webhook
from app.main import app, settings, state
from app.modules.banglish import normalize_banglish
from app.modules.guards import MEDICAL_REFUSAL, MedicalAdviceGuard, sanitize_output
from app.modules.tools import BookSlotArgs, ToolExecutor


def test_phone_is_hashed_and_masked_without_raw_value():
    phone = "+8801712345678"
    assert phone_masked(phone) == "+88017*****678"
    assert phone not in phone_hash(phone, "pepper")
    assert len(phone_hash(phone, "pepper")) == 64


def test_xff_only_trusted_proxy_is_used():
    assert resolve_source_ip("10.0.0.2", "10.0.0.3, 192.168.1.10", ["10.0.0.0/8"]) == ("192.168.1.10", "10.0.0.2")
    assert resolve_source_ip("203.0.113.5", "10.0.0.3", ["10.0.0.0/8"]) == ("203.0.113.5", "203.0.113.5")


def test_banglish_negation_and_protected_terms():
    assert normalize_banglish("parbo na doctor appointment") == "parbo না doctor appointment"
    assert normalize_banglish("N/A") == "N/A"


def test_guards_refuse_medical_advice_and_sanitize():
    assert MedicalAdviceGuard().apply("take this medicine").text == MEDICAL_REFUSAL
    assert sanitize_output("**hi** https://example.com 🙂", 100) == "hi"


def test_tool_bounds_and_budget():
    args = BookSlotArgs(doctor_id="D1", date=date.today() + timedelta(days=1), time="10:15", phone="01712345678")
    assert args.phone == "+8801712345678"
    with pytest.raises(ValueError):
        BookSlotArgs(doctor_id="D1", date=date.today() + timedelta(days=91), time="10:10", phone="01712345678")
    executor = ToolExecutor(1)
    executor.check_budget()
    with pytest.raises(RuntimeError):
        executor.check_budget()


def test_webhook_hmac_and_duplicate():
    client = TestClient(app)
    body = b'{"event_id":"evt-1"}'
    timestamp = str(int(__import__("time").time()))
    headers = {"X-IHMS-Timestamp": timestamp, "X-IHMS-Signature": sign_webhook(timestamp, body, settings.ihms_webhook_secret.get_secret_value())}
    first = client.post("/api/v1/internal/webhooks/ihms-sync", content=body, headers=headers)
    second = client.post("/api/v1/internal/webhooks/ihms-sync", content=body, headers=headers)
    assert first.json()["status"] == "processed"
    assert second.json()["status"] == "duplicate"


def test_health_and_security_headers():
    response = TestClient(app).get("/health/live")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"


def test_admin_help_manual_is_available():
    client = TestClient(app)
    dashboard = client.get("/admin/")
    manual = client.get("/admin/manual.html")
    assert dashboard.status_code == 200
    assert 'href="/admin/manual.html"' in dashboard.text
    assert manual.status_code == 200
    assert "বাংলা ব্যবহারকারী ম্যানুয়াল" in manual.text


def test_admin_blacklist_and_runtime_config_are_authenticated():
    client = TestClient(app)
    runtime_path = Path("runtime/runtime_limits.json")
    original_runtime = runtime_path.read_bytes() if runtime_path.exists() else None
    original_limits = (settings.concurrent_call_cap, settings.max_chars_per_call)
    assert client.get("/api/v1/admin/overview").status_code == 401
    headers = {"X-Admin-Token": settings.admin_jwt_secret.get_secret_value()}
    added = client.post("/api/v1/admin/blacklist", json={"phone": "01712345678", "reason": "test"}, headers=headers)
    assert added.status_code == 200
    assert added.json()["item"]["phone_masked"] == "+88017*****678"
    assert "+8801712345678" not in added.text
    updated = client.patch("/api/v1/admin/config", json={"concurrent_call_cap": 42, "max_chars_per_call": 1800}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["changed"]["concurrent_call_cap"] == 42
    assert updated.json()["changed"]["max_chars_per_call"] == 1800
    overview = client.get("/api/v1/admin/overview", headers=headers)
    assert overview.json()["max_chars_per_call"] == 1800
    assert "today_calls" in overview.json()
    if original_runtime is None:
        runtime_path.unlink(missing_ok=True)
    else:
        runtime_path.parent.mkdir(parents=True, exist_ok=True)
        runtime_path.write_bytes(original_runtime)
    settings.concurrent_call_cap, settings.max_chars_per_call = original_limits


def test_admin_branding_settings_and_image_upload():
    client = TestClient(app)
    headers = {"X-Admin-Token": settings.admin_jwt_secret.get_secret_value()}
    original = dict(state.branding)
    original_favicon_path = Path(original["favicon_file"]) if original["favicon_file"] else None
    original_favicon_bytes = original_favicon_path.read_bytes() if original_favicon_path and original_favicon_path.exists() else None
    try:
        updated = client.patch(
            "/api/v1/admin/branding",
            json={"company_name": "DDT Test Hospital", "product_name": "Voice Desk", "tagline": "Patient-first care"},
            headers=headers,
        )
        assert updated.status_code == 200
        assert updated.json()["company_name"] == "DDT Test Hospital"
        upload = client.post(
            "/api/v1/admin/branding/favicon",
            files={"upload": ("favicon.jpg", b"fake-jpeg", "image/jpeg")},
            headers=headers,
        )
        assert upload.status_code == 200
        assert client.get("/api/v1/public/branding/favicon").status_code == 200
        reset = client.delete("/api/v1/admin/branding/favicon", headers=headers)
        assert reset.status_code == 200
        assert state.branding["favicon_file"] == ""
        assert client.get("/api/v1/public/branding/favicon").status_code == 204
        assert client.get("/api/v1/public/branding").json()["company_name"] == "DDT Test Hospital"
    finally:
        state.branding.clear()
        state.branding.update(original)
        state.save_branding()
        if original_favicon_path and original_favicon_bytes is not None:
            original_favicon_path.parent.mkdir(parents=True, exist_ok=True)
            original_favicon_path.write_bytes(original_favicon_bytes)


def test_local_audio_websocket_requires_sip_token_and_accepts_binary_chunks():
    client = TestClient(app)
    call_sid = "test-call"
    timestamp = str(int(__import__("time").time()))
    token = sign_sip_token(call_sid, timestamp, settings.sip_hmac_secret.get_secret_value())
    with client.websocket_connect(f"/api/v1/ws/voice?call_sid={call_sid}", headers={"X-SIP-Timestamp": timestamp, "X-SIP-Token": token}) as socket:
        assert socket.receive_json()["event"] == "greeting"
        socket.send_bytes(b"\x00" * 3200)
        assert socket.receive_json()["bytes_received"] == 3200
        socket.send_json({"text": "take this medicine"})
        response = socket.receive_json()
        assert response["transfer_requested"] is True
        socket.send_json({"type": "end"})
        assert socket.receive_json()["event"] == "pipeline_complete"
    headers = {"X-Admin-Token": settings.admin_jwt_secret.get_secret_value()}
    details = client.get("/api/v1/admin/details/calls", headers=headers)
    assert details.status_code == 200
    assert details.json()["items"][0]["call_sid"] == call_sid
    assert details.json()["items"][0]["audio_bytes"] == 3200
    report = client.get("/api/v1/admin/report?start=2000-01-01&end=2100-01-01", headers=headers)
    assert report.status_code == 200
    assert report.json()["summary"]["calls"] >= 1


def test_explicit_human_request_sets_transfer_flag():
    client = TestClient(app)
    call_sid = "human-transfer-call"
    timestamp = str(int(__import__("time").time()))
    token = sign_sip_token(call_sid, timestamp, settings.sip_hmac_secret.get_secret_value())
    with client.websocket_connect(f"/api/v1/ws/voice?call_sid={call_sid}", headers={"X-SIP-Timestamp": timestamp, "X-SIP-Token": token}) as socket:
        assert socket.receive_json()["event"] == "greeting"
        socket.send_json({"text": "আমি একজন মানুষের সাথে কথা বলতে চাই"})
        response = socket.receive_json()
        assert response["transfer_requested"] is True
        assert "human_escalation_requested" in response["guard_events"]
        socket.send_json({"type": "end"})
        assert socket.receive_json()["event"] == "pipeline_complete"
