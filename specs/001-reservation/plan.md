# Implementation Plan: Reservation & Booking Orchestration

**Branch**: `001-reservation` | **Spec**: [spec.md](./spec.md)

## Summary

In-memory reservation domain under `src/reservation/`: search → price → hold → authorize → confirm → cancel/refund. Data via `seed.get_store()`; signatures per [docs/INTERFACE.md](../../docs/INTERFACE.md); pricing per [docs/PRICING.md](../../docs/PRICING.md).

## Technical Context

- **Language**: Python 3.11+
- **Libraries**: FastAPI, Pydantic v2, pytest (existing requirements.txt only)
- **Storage**: In-memory `Store` from seed
- **Testing**: `tests/` (TDD), `checks/` (final gate, do not edit)
- **Time**: Injectable clock (`conftest.FakeClock` / `reservation.clock`)

## Project Structure

```text
src/reservation/
  errors.py, models.py, availability.py
  search.py, pricing.py, booking.py, orchestrator.py
  clock.py, payment.py (provided)
tests/
  test_search.py, test_pricing.py, test_booking.py, test_orchestrator.py
```

## Agent ownership

- **pricing-agent**: `pricing.py`, `tests/test_pricing.py`
- **booking-agent**: `booking.py`, `availability.py`, `tests/test_booking.py`
- **payment-agent**: idempotency via `MockPaymentGateway` + MCP parity
- **Orchestrator**: `orchestrator.py`, `tests/test_orchestrator.py`

## Constitution

See [.cursor/rules/constitution.mdc](../../.cursor/rules/constitution.mdc): spec-first, TDD for AC-1..AC-6, no PII, audit + approval gates.