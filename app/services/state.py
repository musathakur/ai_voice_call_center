from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone
import json
from pathlib import Path


class LocalState:
    """Deterministic in-memory stand-in for Redis/Postgres in proof mode."""
    def __init__(self):
        self.active_calls = 0
        self.tts_chars = defaultdict(int)
        self.idempotency: dict[str, dict] = {}
        self.webhook_events: set[str] = set()
        self.blocked_callers: dict[str, dict] = {}
        self.security_audit: list[dict] = []
        self.metrics = defaultdict(int)
        self.call_records: list[dict] = []
        self.branding = {
            "company_name": "Digi Drive Technology",
            "product_name": "IHMS Voice AI Helpline",
            "tagline": "Automated Voice Call Assistance for Hospitals",
            "logo_file": "static/branding/ddt-horizontal.jpg",
            "favicon_file": "static/branding/ddt-icon.jpg",
            "logo_name": "ddt-horizontal.jpg",
            "favicon_name": "ddt-icon.jpg",
        }
        self._branding_file = Path("runtime/branding.json")
        self._load_branding()

    def _load_branding(self) -> None:
        try:
            if self._branding_file.exists():
                saved = json.loads(self._branding_file.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    self.branding.update({k: v for k, v in saved.items() if k in self.branding})
        except (OSError, ValueError, TypeError):
            return

    def save_branding(self) -> None:
        self._branding_file.parent.mkdir(parents=True, exist_ok=True)
        self._branding_file.write_text(json.dumps(self.branding, ensure_ascii=False, indent=2), encoding="utf-8")

    def admit(self, cap: int) -> bool:
        if self.active_calls >= cap:
            self.metrics["calls_blocked"] += 1
            return False
        self.active_calls += 1
        return True

    def start_call(self, call_sid: str, source: str) -> dict:
        record = {
            "call_sid": call_sid,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "ended_at": None,
            "status": "active",
            "source": source,
            "audio_bytes": 0,
            "turns": 0,
            "last_text": "",
            "appointment_request": False,
            "transfer_requested": False,
            "guard_events": [],
        }
        self.call_records.append(record)
        self.call_records = self.call_records[-200:]
        return record

    def finish_call(self, record: dict) -> None:
        record["status"] = "completed"
        record["ended_at"] = datetime.now(timezone.utc).isoformat()

    def detail_rows(self, category: str, today_only: bool = False) -> list[dict]:
        records = list(reversed(self.call_records))
        if today_only:
            today = datetime.now(timezone.utc).date().isoformat()
            records = [r for r in records if str(r.get("started_at", "")).startswith(today)]
        if category == "calls":
            return records
        if category == "appointments":
            return [r for r in records if r["appointment_request"]]
        if category == "transfers":
            return [r for r in records if r["transfer_requested"]]
        if category == "guards":
            return [
                {**r, "guard_events": list(r["guard_events"])}
                for r in records
                if r["guard_events"]
            ]
        return []

    def release(self) -> None:
        self.active_calls = max(0, self.active_calls - 1)

    def charge_tts(self, chars: int, cap: int, day: str | None = None) -> bool:
        key = day or date.today().isoformat()
        if self.tts_chars[key] + chars > cap:
            self.metrics["tts_budget_exhausted"] += 1
            return False
        self.tts_chars[key] += chars
        return True
