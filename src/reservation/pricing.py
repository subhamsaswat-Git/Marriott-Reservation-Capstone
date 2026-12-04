"""Dynamic stay pricing — implement for AC-2 (tests in tests/test_pricing.py)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from reservation.availability import nights, property_occupancy_ratio
from reservation.models import BreakdownStep, Quote


def _round_half_up(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _in_season_range(night: date, from_str: str, to_str: str) -> bool:
    fm, fd = map(int, from_str.split("-"))
    tm, td = map(int, to_str.split("-"))
    n = (night.month, night.day)
    start = (fm, fd)
    end = (tm, td)
    if start <= end:
        return start <= n <= end
    return n >= start or n <= end


def _season_multiplier(rules: dict, night: date) -> tuple[str, float]:
    for season in rules.get("seasons", []):
        if _in_season_range(night, season["from"], season["to"]):
            return season["name"], float(season["multiplier"])
    return "default", float(rules.get("default_season_multiplier", 1.0))


def _surge_multiplier(rules: dict, occupancy: float) -> float:
    bands = sorted(
        rules.get("occupancy_surge", []),
        key=lambda b: b["min_occupancy"],
        reverse=True,
    )
    for band in bands:
        if occupancy >= band["min_occupancy"]:
            return float(band["multiplier"])
    return 1.0


def _los_discount(rules: dict, num_nights: int) -> float:
    bands = sorted(
        rules.get("los_discounts", []),
        key=lambda b: b["min_nights"],
        reverse=True,
    )
    for band in bands:
        if num_nights >= band["min_nights"]:
            return float(band["discount"])
    return 0.0


def _tier_discount(rules: dict, tier: str) -> float:
    return float(rules.get("tier_discounts", {}).get(tier, 0.0))


def price_stay(store, room_id, check_in, check_out, tier, now):
    room = store.get("rooms", room_id)
    rules = store.pricing_rules
    base = float(room["base_rate"])
    property_id = room["property_id"]
    stay_nights = nights(check_in, check_out)

    season_nightly: list[dict] = []
    surge_nightly: list[dict] = []
    after_season = 0.0
    after_surge = 0.0

    for night in stay_nights:
        season_name, season_mult = _season_multiplier(rules, night)
        nightly_season = base * season_mult
        after_season += nightly_season

        occ = property_occupancy_ratio(store, property_id, night, now)
        surge_mult = _surge_multiplier(rules, occ)
        nightly = nightly_season * surge_mult
        after_surge += nightly

        season_nightly.append(
            {
                "night": night.isoformat(),
                "season": season_name,
                "multiplier": season_mult,
                "amount": nightly_season,
            }
        )
        surge_nightly.append(
            {
                "night": night.isoformat(),
                "occupancy_ratio": occ,
                "multiplier": surge_mult,
                "amount": nightly,
            }
        )

    num_nights = len(stay_nights)
    los = _los_discount(rules, num_nights)
    tier_disc = _tier_discount(rules, tier)

    after_los = after_surge * (1 - los)
    total_unrounded = after_los * (1 - tier_disc)
    total = _round_half_up(total_unrounded)

    currency = rules.get("currency", room.get("currency", "USD"))

    breakdown = [
        BreakdownStep(
            "season",
            {"nights": season_nightly, "subtotal": after_season},
        ),
        BreakdownStep(
            "occupancy_surge",
            {"nights": surge_nightly, "subtotal": after_surge},
        ),
        BreakdownStep(
            "los_discount",
            {
                "nights": num_nights,
                "discount_rate": los,
                "subtotal": after_los,
            },
        ),
        BreakdownStep(
            "tier_discount",
            {
                "tier": tier,
                "discount_rate": tier_disc,
                "subtotal_before_rounding": total_unrounded,
            },
        ),
    ]

    return Quote(total=total, breakdown=breakdown, currency=currency)