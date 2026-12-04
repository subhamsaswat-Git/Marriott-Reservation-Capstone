from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from reservation.availability import room_available
from reservation.errors import ApprovalRequired, InvalidTransition, NotAvailable, NotFound
from reservation.models import Booking
from reservation.pricing import price_stay


@dataclass
class AuditLog:
    entries: list[dict] = field(default_factory=list)

    def record(self, booking_id: str, from_status: str | None, to_status: str, at: datetime, actor: str) -> None:
        self.entries.append(
            {
                "booking_id": booking_id,
                "from": from_status,
                "to": to_status,
                "at": at,
                "actor": actor,
            }
        )


class BookingService:
    def __init__(self, store, clock, payment) -> None:
        self.store = store
        self.clock = clock
        self.payment = payment
        self.audit = AuditLog()

    def _now(self) -> datetime:
        n = self.clock.now()
        return n if n.tzinfo else n.replace(tzinfo=timezone.utc)

    def _guest_tier(self, guest_id: str) -> str:
        g = self.store.get("guests", guest_id)
        if g is None:
            raise ValueError(f"unknown guest {guest_id}")
        return g["tier"]

    def _to_booking(self, rec: dict) -> Booking:
        exp = rec.get("expires_at")
        expires_at = None
        if exp:
            expires_at = datetime.fromisoformat(exp.replace("Z", "+00:00"))
        return Booking(
            booking_id=rec["booking_id"],
            status=rec["status"],
            expires_at=expires_at,
            total=float(rec["total"]),
            payment_ref=rec.get("payment_ref"),
            refund_id=rec.get("refund_id"),
        )

    def hold(
        self,
        item_type: str,
        item_id: str,
        guest_id: str,
        check_in: date,
        check_out: date,
    ) -> Booking:
        now = self._now()
        if item_type == "room":
            if not room_available(self.store, item_id, check_in, check_out, now):
                raise NotAvailable(f"{item_id} not available")
            tier = self._guest_tier(guest_id)
            total = price_stay(self.store, item_id, check_in, check_out, tier, now).total
        else:
            from reservation.availability import flight_seats_available

            if flight_seats_available(self.store, item_id, 1, now) < 1:
                raise NotAvailable(f"{item_id} not available")
            flight = self.store.get("flights", item_id)
            total = float(flight["fare"])

        bid = self.store.next_id("bookings", "B-")
        expires = now + timedelta(minutes=self.store.pricing_rules["hold_minutes"])
        rec = {
            "booking_id": bid,
            "item_type": item_type,
            "item_id": item_id,
            "guest_id": guest_id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "status": "PENDING",
            "created_at": now.isoformat().replace("+00:00", "Z"),
            "expires_at": expires.isoformat().replace("+00:00", "Z"),
            "total": total,
            "payment_ref": None,
            "auth_ref": None,
            "refund_id": None,
        }
        self.store.insert("bookings", rec)
        self.audit.record(bid, None, "PENDING", now, guest_id)
        return self._to_booking(rec)

    def confirm(self, booking_id: str, approved_by: str | None) -> Booking:
        if not approved_by:
            raise ApprovalRequired("approved_by required")
        now = self._now()
        rec = self.store.get("bookings", booking_id)
        if rec is None:
            raise NotFound(booking_id)
        if rec["status"] != "PENDING":
            raise InvalidTransition(f"cannot confirm from {rec['status']}")
        exp = rec.get("expires_at")
        if exp:
            expires_at = datetime.fromisoformat(exp.replace("Z", "+00:00"))
            if now >= expires_at:
                raise InvalidTransition("hold expired")

        auth_key = f"{booking_id}:authorize"
        if not rec.get("auth_ref"):
            auth = self.payment.authorize(
                booking_id, float(rec["total"]), "USD", auth_key
            )
            self.store.update("bookings", booking_id, auth_ref=auth["auth_ref"])
            rec = self.store.get("bookings", booking_id)

        cap = self.payment.capture(rec["auth_ref"], f"{booking_id}:capture")
        self.store.update(
            "bookings",
            booking_id,
            status="CONFIRMED",
            expires_at=None,
            payment_ref=cap["payment_ref"],
        )
        self.audit.record(booking_id, "PENDING", "CONFIRMED", now, approved_by)
        return self._to_booking(self.store.get("bookings", booking_id))

    def expire_holds(self) -> list[str]:
        now = self._now()
        cancelled: list[str] = []
        for b in list(self.store.all("bookings")):
            if b.get("status") != "PENDING":
                continue
            exp = b.get("expires_at")
            if not exp:
                continue
            expires_at = datetime.fromisoformat(exp.replace("Z", "+00:00"))
            if now >= expires_at:
                bid = b["booking_id"]
                self.store.update("bookings", bid, status="CANCELLED", expires_at=None)
                self.audit.record(bid, "PENDING", "CANCELLED", now, "scheduler")
                cancelled.append(bid)
        return cancelled

    def cancel(self, booking_id: str, approved_by: str | None) -> Booking:
        if not approved_by:
            raise ApprovalRequired("approved_by required")
        now = self._now()
        rec = self.store.get("bookings", booking_id)
        if rec is None:
            raise NotFound(booking_id)
        if rec["status"] == "CANCELLED":
            return self._to_booking(rec)
        if rec["status"] != "CONFIRMED":
            raise InvalidTransition(f"cannot cancel from {rec['status']}")

        refund_key = f"{booking_id}:refund"
        if rec.get("refund_id"):
            return self._to_booking(rec)

        pay_ref = rec.get("payment_ref")
        if not pay_ref:
            raise InvalidTransition("missing payment_ref")
        refund = self.payment.refund(pay_ref, booking_id, float(rec["total"]), refund_key)
        self.store.update(
            "bookings",
            booking_id,
            status="CANCELLED",
            refund_id=refund["refund_id"],
        )
        self.audit.record(booking_id, "CONFIRMED", "CANCELLED", now, approved_by)
        return self._to_booking(self.store.get("bookings", booking_id))