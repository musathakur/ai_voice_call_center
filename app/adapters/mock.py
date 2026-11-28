from __future__ import annotations

from datetime import date, timedelta


class MockIHMS:
    """Local proof adapter; replace this class with the hospital API adapter.

    Keep ``slots`` and ``book`` signatures stable, then map their arguments to
    the hospital's doctor-schedule and appointment-create endpoints.
    """

    def __init__(self):
        self.bookings: dict[str, dict] = {}

    def slots(self, doctor_id: str) -> list[dict]:
        return [{"doctor_id": doctor_id, "date": (date.today() + timedelta(days=1)).isoformat(), "time": "10:00", "serial": 1}]

    def book(self, key: str, args: dict) -> dict:
        if key not in self.bookings:
            self.bookings[key] = {"booking_ref": f"LOCAL-{len(self.bookings)+1:04d}", **args}
        return self.bookings[key]
