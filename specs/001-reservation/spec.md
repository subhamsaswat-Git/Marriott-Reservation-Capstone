# Feature Specification: Reservation & Booking Orchestration

**Feature Branch**: `001-reservation`

**Created**: 2026-12-04

**Status**: Approved

**Input**: Reservation & booking orchestration: guests search rooms and flights, get a dynamic price (season, occupancy surge, length-of-stay and tier discounts, in that order, per docs/PRICING.md), and book through hold (15 min) → pay → confirm → cancel with refund. Acceptance criteria AC-1..AC-6 per docs/ACCEPTANCE.md.

## Clarifications

### Session 2026-12-04

- Q: What counts as a valid `approved_by` for confirm and cancel? → A: Any non-empty string; no role allowlist (e.g. `duty.manager` in tests).
- Q: How are stay nights counted for availability and pricing? → A: Half-open interval `[check_in, check_out)`; checkout day is free.
- Q: What bookings block inventory and occupancy? → A: CONFIRMED stays and PENDING holds that have not expired; expired holds and CANCELLED stays do not block.
- Q: How is the stay total rounded? → A: Once at the end, half-up to two decimal places, per docs/PRICING.md.
- Q: Which tier applies when pricing a hold? → A: Loyalty tier looked up from `guest_id` in the seed catalog.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Search inventory (Priority: P1)

Guests and agents discover available rooms and flights for dates and party size.

**Independent Test**: AC-1 only.

**Acceptance Scenarios**: See **AC-1**.

---

### User Story 2 - Quote a stay (Priority: P1)

Guests receive stay totals from documented pricing rules.

**Independent Test**: AC-2 only.

**Acceptance Scenarios**: See **AC-2**.

---

### User Story 3 - Hold, authorize, confirm (Priority: P1)

Reserve with 15-minute hold, authorize payment, human approver confirms capture.

**Independent Test**: AC-3 and approval rules in Edge Cases.

**Acceptance Scenarios**: See **AC-3**.

---

### User Story 4 - No double-booking (Priority: P2)

**Independent Test**: AC-4.

**Acceptance Scenarios**: See **AC-4**.

---

### User Story 5 - Hold expiry (Priority: P2)

**Independent Test**: AC-5 with injectable clock.

**Acceptance Scenarios**: See **AC-5**.

---

### User Story 6 - Cancel with refund (Priority: P2)

**Independent Test**: AC-6.

**Acceptance Scenarios**: See **AC-6**.

---

### Acceptance Criteria (AC-1..AC-6)

#### AC-1 — Search

**Given** valid dates (check-out strictly after check-in) and guest count, **when** room search runs, **then** only rooms available for every night in `[check_in, check_out)` are returned, respecting max occupancy, CONFIRMED blocks, and non-expired PENDING holds; expired holds and cancelled stays do not block.

**Given** flight search parameters, **when** search runs, **then** only flights with sufficient seats are returned; sold-out routes return empty.

#### AC-2 — Pricing

**Given** catalog pricing rules, room, dates, tier, and current time, **when** `price_stay` runs, **then** breakdown steps are **season**, **occupancy_surge**, **los_discount**, **tier_discount** in that order, with values per **docs/PRICING.md** (including 712.40 USD worked example for R-MIA-104, 2026-12-21→24, Platinum).

#### AC-3 — Hold

**Given** an available item, **when** `hold` runs, **then** status is **PENDING** and **expires_at** is **now + 15 minutes**.

#### AC-4 — No double-booking

**Given** overlapping PENDING (unexpired) or CONFIRMED booking on an item, **when** a conflicting hold is attempted, **then** it is rejected; non-overlapping holds (checkout day free) may succeed.

#### AC-5 — Expiry

**Given** PENDING hold older than 15 minutes without payment, **when** expiry runs, **then** status is **CANCELLED**, inventory is released, and confirm on that booking is rejected.

#### AC-6 — Cancel / refund

**Given** CONFIRMED booking, **when** `cancel` runs with valid approver, **then** status is **CANCELLED**, inventory released, refund requested; repeat cancel is idempotent (one refund settlement).

### Edge Cases

- **confirm** / **cancel** with falsy `approved_by` MUST raise approval required.
- State paths only: `PENDING → CONFIRMED → CANCELLED` or `PENDING → CANCELLED`.
- Audit every transition: `booking_id`, `from`, `to`, `at`, `actor`.
- Orchestrator: search → price → hold → authorize; `awaiting_approval` until confirm with approver; `no_availability` when search empty.
- Payment: mock gateway only; idempotency keys from `booking_id` + operation.
- Flights: seat blocking analogous to rooms for search; room holds are primary in acceptance tests.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST implement room search per AC-1.
- **FR-002**: The system MUST implement flight search per AC-1.
- **FR-003**: The system MUST implement stay pricing per AC-2 and docs/PRICING.md.
- **FR-004**: The system MUST place holds per AC-3 with **total** priced using guest tier from catalog.
- **FR-005**: The system MUST reject double-booking per AC-4.
- **FR-006**: The system MUST expire holds per AC-5.
- **FR-007**: The system MUST confirm only valid PENDING bookings when `approved_by` is non-empty, capturing via mock payment.
- **FR-008**: The system MUST cancel CONFIRMED bookings per AC-6 with idempotent refund.
- **FR-009**: The system MUST write audit entries for all state transitions.
- **FR-010**: The system MUST expose orchestrated book-stay with statuses `no_availability`, `awaiting_approval`, `confirmed`.
- **FR-011**: The system MUST use `seed.get_store()` only; MUST NOT read guest PII paths.
- **FR-012**: Public APIs MUST match docs/INTERFACE.md; checks/ MUST NOT be edited.

### Key Entities

Room, Flight, Guest (`guest_id`, tier), Booking, Quote, Audit entry, Pricing rules.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: AC-1..AC-6 pass via `python -m pytest checks -q`.
- **SC-002**: R-MIA-104 Platinum example totals 712.40 USD.
- **SC-003**: No successful overlapping holds when inventory blocked.
- **SC-004**: Expired holds restore search availability.
- **SC-005**: At most one refund per confirmed booking.

## Out of scope

- Real payment networks and PCI production flows
- Loyalty points earn or burn
- Guest-facing UI
- Reading or logging guest PII (names, email, phone, payment refs)

## Assumptions

- Injectable UTC-aware clock; no `datetime.now()` in domain logic.
- USD; hold length 15 minutes from catalog `pricing_rules.hold_minutes`.
- Tier from catalog guest record, not points balance.