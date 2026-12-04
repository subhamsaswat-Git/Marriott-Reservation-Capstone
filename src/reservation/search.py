from __future__ import annotations

from datetime import date, datetime

from reservation.availability import flight_seats_available, room_available


def search_rooms(store, location: str, check_in: date, check_out: date, guests: int, now: datetime) -> list[dict]:
    if check_out <= check_in:
        raise ValueError("check_out must be after check_in")
    results = []
    for room in store.where("rooms", location=location):
        if room["max_occupancy"] < guests:
            continue
        if room_available(store, room["room_id"], check_in, check_out, now):
            results.append(room)
    return sorted(results, key=lambda r: r["room_id"])


def search_flights(
    store, origin: str, destination: str, on: date, seats: int, now: datetime
) -> list[dict]:
    results = []
    for flight in store.all("flights"):
        if flight["origin"] != origin or flight["destination"] != destination:
            continue
        depart_date = date.fromisoformat(flight["depart_at"][:10])
        if depart_date != on:
            continue
        if flight_seats_available(store, flight["flight_id"], seats, now) < seats:
            continue
        results.append(flight)
    return sorted(results, key=lambda f: f["flight_id"])