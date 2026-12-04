"""TDD tests for AC-4, AC-5, AC-6 (booking-agent owns booking.py)."""
from datetime import date, timedelta

import pytest
from reservation.payment import MockPaymentGateway

D = date


@pytest.fixture
def svc(store, clock):
    from reservation.booking import BookingService

    return BookingService(store, clock, MockPaymentGateway())


# AC-4 -------------------------------------------------------------------------
def test_ac4_no_double_booking(svc):
    from reservation.errors import NotAvailable

    svc.hold("room", "R-LON-102", "G-003", D(2026, 12, 21), D(2026, 12, 24))
    with pytest.raises(NotAvailable):
        svc.hold("room", "R-LON-102", "G-005", D(2026, 12, 23), D(2026, 12, 26))
    assert svc.hold("room", "R-LON-102", "G-005", D(2026, 12, 24), D(2026, 12, 26)).status == "PENDING"


def test_ac4_confirmed_booking_blocks(svc):
    from reservation.errors import NotAvailable

    with pytest.raises(NotAvailable):
        svc.hold("room", "R-MIA-101", "G-001", D(2026, 12, 22), D(2026, 12, 23))


# AC-5 — hold expiry boundaries (14:59, 15:00, 15:01) --------------------------------
def test_ac5_not_expired_at_14_minutes_59_seconds(svc, clock):
    b = svc.hold("room", "R-NYC-103", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=14, seconds=59)
    assert b.booking_id not in svc.expire_holds()
    assert svc.store.get("bookings", b.booking_id)["status"] == "PENDING"


def test_ac5_expires_at_exactly_15_minutes(svc, clock):
    b = svc.hold("room", "R-NYC-103", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=15)
    assert b.booking_id in svc.expire_holds()
    assert svc.store.get("bookings", b.booking_id)["status"] == "CANCELLED"


def test_ac5_expires_at_15_minutes_1_second(svc, clock):
    b = svc.hold("room", "R-NYC-104", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=15, seconds=1)
    assert b.booking_id in svc.expire_holds()
    assert svc.store.get("bookings", b.booking_id)["status"] == "CANCELLED"


def test_ac5_expired_hold_released_in_search(store, svc, clock):
    from reservation.search import search_rooms

    b = svc.hold("room", "R-NYC-103", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=15, seconds=1)
    svc.expire_holds()
    ids = {r["room_id"] for r in search_rooms(store, "New York, NY", D(2027, 1, 5), D(2027, 1, 7), 1, clock.now())}
    assert "R-NYC-103" in ids


def test_ac5_cannot_confirm_expired_hold(svc, clock):
    from reservation.errors import InvalidTransition

    b = svc.hold("room", "R-NYC-104", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=15, seconds=1)
    with pytest.raises(InvalidTransition):
        svc.confirm(b.booking_id, approved_by="duty.manager")


# AC-6 -------------------------------------------------------------------------
def test_ac6_cancel_confirmed_refunds_once(store, svc):
    b = svc.hold("room", "R-LON-105", "G-006", D(2026, 12, 21), D(2026, 12, 24))
    svc.confirm(b.booking_id, approved_by="duty.manager")
    c1 = svc.cancel(b.booking_id, approved_by="duty.manager")
    c2 = svc.cancel(b.booking_id, approved_by="duty.manager")
    assert c1.status == c2.status == "CANCELLED"
    assert c1.refund_id and c1.refund_id == c2.refund_id
    assert [op for op, bid in svc.payment.calls if bid == b.booking_id].count("refund") == 1
    assert svc.hold("room", "R-LON-105", "G-001", D(2026, 12, 21), D(2026, 12, 24)).status == "PENDING"