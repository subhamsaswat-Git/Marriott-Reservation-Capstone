from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass
class StayRequest:
    location: str
    check_in: date
    check_out: date
    guests: int
    guest_id: str


@dataclass
class BreakdownStep:
    step: str
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class Quote:
    total: float
    breakdown: list[BreakdownStep]
    currency: str = "USD"


@dataclass
class Booking:
    booking_id: str
    status: str
    expires_at: datetime | None
    total: float
    payment_ref: str | None = None
    refund_id: str | None = None