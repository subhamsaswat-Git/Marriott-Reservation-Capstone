"""TDD tests for orchestrated book-stay."""
from datetime import date

from reservation.models import StayRequest
from reservation.payment import MockPaymentGateway


def test_book_stay_awaiting_then_confirmed(store, clock):
    from reservation.booking import BookingService
    from reservation.orchestrator import Orchestrator

    svc = BookingService(store, clock, MockPaymentGateway())
    req = StayRequest(
        location="London, UK",
        check_in=date(2027, 1, 10),
        check_out=date(2027, 1, 13),
        guests=2,
        guest_id="G-005",
    )
    r = Orchestrator(store, clock, svc).book_stay(req)
    assert r["status"] == "awaiting_approval"
    assert [op for op, bid in svc.payment.calls if bid == r["booking_id"]] == ["authorize"]
    r2 = Orchestrator(store, clock, svc).book_stay(req, approved_by="duty.manager")
    assert r2["status"] == "confirmed"