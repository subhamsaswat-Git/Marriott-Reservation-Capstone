from __future__ import annotations

from reservation.models import StayRequest
from reservation.pricing import price_stay
from reservation.search import search_rooms


class Orchestrator:
    def __init__(self, store, clock, service) -> None:
        self.store = store
        self.clock = clock
        self.service = service

    def _now(self):
        from datetime import timezone

        n = self.clock.now()
        return n if n.tzinfo else n.replace(tzinfo=timezone.utc)

    def book_stay(self, req: StayRequest, approved_by: str | None = None) -> dict:
        trace: list[str] = []
        rooms = search_rooms(
            self.store, req.location, req.check_in, req.check_out, req.guests, self._now()
        )
        if not rooms:
            return {"status": "no_availability", "trace": trace}

        room = rooms[0]
        trace.append(f"search:{room['room_id']}")
        guest = self.store.get("guests", req.guest_id)
        tier = guest["tier"] if guest else "Member"
        quote = price_stay(
            self.store, room["room_id"], req.check_in, req.check_out, tier, self._now()
        )
        trace.append(f"price:{quote.total}")

        booking = self.service.hold(
            "room", room["room_id"], req.guest_id, req.check_in, req.check_out
        )
        trace.append(f"hold:{booking.booking_id}")

        auth = self.service.payment.authorize(
            booking.booking_id,
            booking.total,
            quote.currency,
            f"{booking.booking_id}:authorize",
        )
        self.store.update("bookings", booking.booking_id, auth_ref=auth["auth_ref"])
        trace.append("authorize")

        if approved_by:
            booking = self.service.confirm(booking.booking_id, approved_by=approved_by)
            trace.append("confirm")
            status = "confirmed"
        else:
            status = "awaiting_approval"

        return {
            "status": status,
            "booking_id": booking.booking_id,
            "trace": trace,
            "quote": {"total": quote.total, "currency": quote.currency},
        }