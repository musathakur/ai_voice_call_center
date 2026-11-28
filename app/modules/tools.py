from __future__ import annotations

from datetime import date, timedelta
from pydantic import BaseModel, field_validator


class BookSlotArgs(BaseModel):
    doctor_id: str
    date: date
    time: str
    phone: str

    @field_validator("date")
    @classmethod
    def date_bound(cls, value: date) -> date:
        today = date.today()
        if not today <= value <= today + timedelta(days=90):
            raise ValueError("date must be within the next 90 days")
        return value

    @field_validator("time")
    @classmethod
    def quarter_hour(cls, value: str) -> str:
        try:
            hour, minute = map(int, value.split(":"))
        except Exception as exc:
            raise ValueError("time must be HH:MM") from exc
        if not 0 <= hour <= 23 or minute not in (0, 15, 30, 45):
            raise ValueError("time must be on a 15-minute grid")
        return f"{hour:02d}:{minute:02d}"

    @field_validator("phone")
    @classmethod
    def e164(cls, value: str) -> str:
        from app.core.security import normalize_phone
        return normalize_phone(value)


class ToolExecutor:
    def __init__(self, max_calls: int = 8):
        self.max_calls = max_calls
        self.calls = 0

    def check_budget(self) -> None:
        self.calls += 1
        if self.calls > self.max_calls:
            raise RuntimeError("tool call budget exceeded; transfer requested")
