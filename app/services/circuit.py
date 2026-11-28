from __future__ import annotations

import time


class CircuitBreaker:
    def __init__(self, threshold: int = 5, window: int = 30, open_for: int = 30):
        self.threshold, self.window, self.open_for = threshold, window, open_for
        self.failures: list[float] = []
        self.opened_at: float | None = None

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "CLOSED"
        if time.monotonic() - self.opened_at >= self.open_for:
            return "HALF_OPEN"
        return "OPEN"

    def failure(self) -> None:
        now = time.monotonic()
        self.failures = [item for item in self.failures if now - item <= self.window]
        self.failures.append(now)
        if len(self.failures) >= self.threshold:
            self.opened_at = now

    def success(self) -> None:
        self.failures.clear()
        self.opened_at = None


class ProviderRouter:
    def __init__(self, primary: str, secondary: str | None = None):
        self.primary, self.secondary = primary, secondary
        self.breakers = {primary: CircuitBreaker()}
        if secondary:
            self.breakers[secondary] = CircuitBreaker()

    def choose(self) -> str | None:
        for provider in (self.primary, self.secondary):
            if provider and self.breakers[provider].state != "OPEN":
                return provider
        return None
