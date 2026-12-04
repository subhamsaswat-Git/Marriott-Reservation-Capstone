---
description: "Task list for reservation & booking orchestration"
---

# Tasks: Reservation & Booking Orchestration

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [docs/INTERFACE.md](../../docs/INTERFACE.md)

**Prerequisites**: Approved spec; Python env with `pip install -r requirements.txt`

**Tests**: Included (constitution / capstone TDD — red in `tests/`, gate in `checks/`)

**Organization**: By user story (US1–US6) mapped to AC-1..AC-6

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repo ready for domain implementation

- [ ] T001 Verify `pythonpath` includes `src` in `pytest.ini` at repository root
- [ ] T002 Confirm `seed.get_store(1)` and fixtures `store`, `clock` in `conftest.py`
- [ ] T003 [P] Read and pin public API to `docs/INTERFACE.md` (no signature drift)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared types and availability — **blocks all user stories**

**⚠️ CRITICAL**: Complete before US1–US6 implementation

- [ ] T004 [P] Add domain exceptions in `src/reservation/errors.py` (`NotAvailable`, `ApprovalRequired`, `InvalidTransition`, `NotFound`)
- [ ] T005 [P] Add `StayRequest`, `Quote`, `BreakdownStep`, `Booking` in `src/reservation/models.py`
- [ ] T006 Implement half-open overlap, active booking, occupancy helpers in `src/reservation/availability.py`

**Checkpoint**: Foundation ready — search, pricing, and booking can proceed

---

## Phase 3: User Story 1 — Search inventory (Priority: P1) — MVP

**Goal**: AC-1 room and flight search with correct blocking rules

**Independent Test**: `python -m pytest checks -k test_ac1 -q`

### Tests for User Story 1

- [ ] T007 [P] [US1] Add failing Miami/JFK/LHR scenarios in `tests/test_search.py`

### Implementation for User Story 1

- [ ] T008 [US1] Implement `search_rooms` and `search_flights` in `src/reservation/search.py` using `availability.py`
- [ ] T009 [US1] Validate AC-1: `python -m pytest tests/test_search.py checks/test_acceptance.py -k test_ac1 -q`

**Checkpoint**: Search-only MVP; no pricing or booking required

---

## Phase 4: User Story 2 — Quote a stay (Priority: P1)

**Goal**: AC-2 dynamic pricing per `docs/PRICING.md`

**Independent Test**: `python -m pytest checks -k test_ac2 -q`

**Agent**: pricing-agent

### Tests for User Story 2

- [ ] T010 [P] [US2] Add failing quote tests (712.40, surge, off-season) in `tests/test_pricing.py`

### Implementation for User Story 2

- [ ] T011 [US2] Implement `price_stay` in `src/reservation/pricing.py` (season → surge → LOS → tier, round once half-up)
- [ ] T012 [US2] Validate AC-2: `python -m pytest tests/test_pricing.py checks/test_acceptance.py -k test_ac2 -q`

**Checkpoint**: Pricing independent of hold/confirm

---

## Phase 5: User Story 3 — Hold, authorize, confirm (Priority: P1)

**Goal**: AC-3 PENDING hold 15 min; orchestrator authorize path

**Independent Test**: `python -m pytest checks -k test_ac3 -q`

**Agent**: booking-agent (hold); payment-agent (authorize keys)

### Tests for User Story 3

- [ ] T013 [P] [US3] Add failing hold expiry timestamp test in `tests/test_booking.py`

### Implementation for User Story 3

- [ ] T014 [US3] Implement `BookingService.hold` and audit on create in `src/reservation/booking.py` (tier from `guest_id`, total from `price_stay`)
- [ ] T015 [US3] Implement `Orchestrator.book_stay` authorize path in `src/reservation/orchestrator.py` (`awaiting_approval`)
- [ ] T016 [US3] Validate AC-3 + orchestrator authorize: `python -m pytest checks -k "test_ac3 or test_orchestrator_end_to_end" -q`

**Checkpoint**: Hold + authorize without capture

---

## Phase 6: User Story 4 — No double-booking (Priority: P2)

**Goal**: AC-4 reject overlapping holds/confirms

**Independent Test**: `python -m pytest checks -k test_ac4 -q`

**Agent**: booking-agent

### Tests for User Story 4

- [ ] T017 [P] [US4] Add failing overlap tests in `tests/test_booking.py`

### Implementation for User Story 4

- [ ] T018 [US4] Enforce `NotAvailable` in `BookingService.hold` via shared `availability.py` in `src/reservation/booking.py`
- [ ] T019 [US4] Validate AC-4: `python -m pytest checks/test_acceptance.py -k test_ac4 -q`

**Checkpoint**: Inventory protected under concurrency (single-threaded store)

---

## Phase 7: User Story 5 — Hold expiry (Priority: P2)

**Goal**: AC-5 `expire_holds` releases inventory; expired confirm rejected

**Independent Test**: `python -m pytest checks -k test_ac5 -q`

### Tests for User Story 5

- [ ] T020 [P] [US5] Add failing clock-advance expiry tests in `tests/test_booking.py`

### Implementation for User Story 5

- [ ] T021 [US5] Implement `expire_holds` and `InvalidTransition` on expired confirm in `src/reservation/booking.py`
- [ ] T022 [US5] Validate AC-5: `python -m pytest checks/test_acceptance.py -k test_ac5 -q`

**Checkpoint**: Abandoned holds return to search

---

## Phase 8: User Story 6 — Cancel with refund (Priority: P2)

**Goal**: AC-6 idempotent cancel/refund; governance approval + audit

**Independent Test**: `python -m pytest checks -k "test_ac6 or test_gov" -q`

**Agent**: booking-agent + payment-agent

### Tests for User Story 6

- [ ] T023 [P] [US6] Add failing refund-once and approval tests in `tests/test_booking.py`

### Implementation for User Story 6

- [ ] T024 [US6] Implement `confirm` / `cancel` with `approved_by`, capture/refund keys `f"{booking_id}:capture|refund"` in `src/reservation/booking.py`
- [ ] T025 [US6] Persist `refund_id` on booking store record to prevent duplicate gateway refund calls
- [ ] T026 [US6] Validate AC-6 and governance: `python -m pytest checks -k "test_ac6 or test_gov" -q`

**Checkpoint**: Full booking lifecycle with single refund settlement

---

## Phase 9: Orchestration & integration (Cross-story)

**Goal**: End-to-end `book_stay` with optional approver

**Independent Test**: `python -m pytest tests/test_orchestrator.py checks -k test_orchestrator_end_to_end -q`

- [ ] T027 [P] Complete `Orchestrator.book_stay` confirmed path in `src/reservation/orchestrator.py`
- [ ] T028 Add orchestrator tests in `tests/test_orchestrator.py`
- [ ] T029 [P] Run `python -m tools.mcp_smoke` (payment-agent MCP parity)

---

## Phase 10: Polish & Cross-Cutting Concerns

- [ ] T030 Run full gate: `python -m pytest tests checks -q` (SC-001)
- [ ] T031 [P] Optional demo walkthrough: `python demo/demo.py 4 5` from repository root
- [ ] T032 Review diffs against `.cursor/BUGBOT.md` (audit, approval, idempotency, no PII)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1–2**: Start immediately; Phase 2 blocks all stories
- **Phase 3 (US1)**: After Phase 2 — **MVP**
- **Phase 4 (US2)**: After Phase 2; parallel with US1 after T006
- **Phase 5–8**: After US2 (hold needs pricing); US4–6 extend `booking.py` sequentially or one booking-agent pass
- **Phase 9**: After US3–US6
- **Phase 10**: After Phase 9

### User Story Dependencies

| Story | Depends on |
|-------|------------|
| US1 | Foundation only |
| US2 | Foundation only |
| US3 | US2 (priced hold), US1 (optional search reuse) |
| US4–US6 | US3 (`booking.py`) |
| Orchestrator | US1 + US2 + US3 |

### Parallel Opportunities

- T004 + T005 in parallel
- US1 (`test_search` + `search.py`) and US2 (`test_pricing` + `pricing.py`) in parallel after T006
- T029 MCP smoke parallel to T030 pytest while fixing failures

### Parallel Example: After Foundation

```text
Developer A: T007–T009 (US1 search)
Developer B: T010–T012 (US2 pricing)
```

---

## Implementation Strategy

### MVP First

1. Phase 1–2 → Phase 3 (US1 only) → `pytest checks -k test_ac1`
2. Add US2 → AC-2 green
3. Add US3 → hold + orchestrator authorize

### Incremental Delivery

Each US phase ends with targeted `pytest checks -k …` for its AC ids.

### Risk focus (from plan)

- **Double-booking**: single `availability.py` for `search_rooms` and `hold()`
- **Double refund**: same `idempotency_key` + stored `refund_id` before calling `MockPaymentGateway.refund`

---

## Notes

- Do not edit `checks/test_acceptance.py`
- Use `guest_id` / `booking_id` only in logs and test names (no PII)
- Suggested next step after tasks: `/speckit.analyze` then `/speckit.implement` (or execute tasks manually / with subagents)