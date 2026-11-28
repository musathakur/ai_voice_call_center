from __future__ import annotations

from collections import defaultdict
from datetime import date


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

    def admit(self, cap: int) -> bool:
        if self.active_calls >= cap:
            self.metrics["calls_blocked"] += 1
            return False
        self.active_calls += 1
        return True

    def release(self) -> None:
        self.active_calls = max(0, self.active_calls - 1)

    def charge_tts(self, chars: int, cap: int, day: str | None = None) -> bool:
        key = day or date.today().isoformat()
        if self.tts_chars[key] + chars > cap:
            self.metrics["tts_budget_exhausted"] += 1
            return False
        self.tts_chars[key] += chars
        return True
