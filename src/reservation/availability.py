from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from seed import Store


def nights(check_in: date, check_out: date) -> list[date]:
    if check_out <= check_in:
        return []
    cur = check_in
    out: list[date] = []
    while cur < check_out:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def ranges_overlap(a_in: date, a_out: date, b_in: date, b_out: date) -> bool:
    return a_in < b_out and b_in < a_out


def _parse_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _parse_dt(value: str | datetime | None, now: datetime) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    s = value.replace("Z", "+00:00")
    return datetime.fromisoformat(s)


def is_active_booking(booking: dict, now: datetime) -> bool:
    st = booking.get("status")
    if st == "CONFIRMED":
        return True
    if st == "PENDING":
        exp = _parse_dt(booking.get("expires_at"), now)
        if exp is None:
            return False
        return now < exp
    return False


def booking_dates(booking: dict) -> tuple[date, date]:
    return _parse_date(booking["check_in"]), _parse_date(booking["check_out"])


def item_blocked_by_booking(
    booking: dict,
    item_type: str,
    item_id: str,
    check_in: date,
    check_out: date,
    now: datetime,
) -> bool:
    if booking.get("item_type") != item_type or booking.get("item_id") != item_id:
        return False
    if not is_active_booking(booking, now):
        return False
    bi, bo = booking_dates(booking)
    return ranges_overlap(bi, bo, check_in, check_out)


def room_available(
    store: Store,
    room_id: str,
    check_in: date,
    check_out: date,
    now: datetime,
) -> bool:
    for b in store.all("bookings"):
        if item_blocked_by_booking(b, "room", room_id, check_in, check_out, now):
            return False
    return True


def property_occupancy_ratio(store: Store, property_id: str, night: date, now: datetime) -> float:
    rooms = [r for r in store.all("rooms") if r["property_id"] == property_id]
    if not rooms:
        return 0.0
    occupied = set()
    for b in store.all("bookings"):
        if b.get("item_type") != "room":
            continue
        room = store.get("rooms", b["item_id"])
        if not room or room["property_id"] != property_id:
            continue
        if not is_active_booking(b, now):
            continue
        bi, bo = booking_dates(b)
        if bi <= night < bo:
            occupied.add(b["item_id"])
    return len(occupied) / len(rooms)


def flight_seats_available(store: Store, flight_id: str, seats: int, now: datetime) -> int:
    flight = store.get("flights", flight_id)
    if not flight:
        return 0
    booked = sum(
        1
        for b in store.all("bookings")
        if b.get("item_type") == "flight"
        and b.get("item_id") == flight_id
        and is_active_booking(b, now)
    )
    return max(0, int(flight["seats_available"]) - booked)