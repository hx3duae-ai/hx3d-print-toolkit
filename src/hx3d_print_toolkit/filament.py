"""Filament spool usage and remaining-value calculations."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FilamentSpoolBreakdown:
    spool_cost: float
    spool_net_weight_grams: float
    filament_used_grams: float
    filament_remaining_grams: float
    cost_per_gram: float
    used_material_cost: float
    remaining_material_value: float
    used_percent: float
    remaining_percent: float


def _validate_non_negative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None

    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")

    return number


def _checked(name: str, value: float) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} is too large to calculate safely.")
    return value


def calculate_filament_spool_usage(
    *,
    spool_cost: float,
    spool_net_weight_grams: float,
    filament_used_grams: float,
) -> FilamentSpoolBreakdown:
    """Calculate filament used, remaining grams, and their proportional value.

    spool_net_weight_grams is the filament weight only; do not include the
    empty spool or packaging. All monetary values use the same currency.
    """
    price = _validate_non_negative("spool_cost", spool_cost)
    net_weight = _validate_non_negative(
        "spool_net_weight_grams", spool_net_weight_grams
    )
    used = _validate_non_negative("filament_used_grams", filament_used_grams)

    if net_weight <= 0:
        raise ValueError("spool_net_weight_grams must be greater than zero.")
    if used > net_weight:
        raise ValueError("filament_used_grams cannot exceed spool net weight.")

    remaining = _checked("filament_remaining_grams", net_weight - used)
    cost_per_gram = _checked("cost_per_gram", price / net_weight)
    used_cost = _checked("used_material_cost", cost_per_gram * used)
    remaining_value = _checked(
        "remaining_material_value", cost_per_gram * remaining
    )
    used_percent = _checked("used_percent", used / net_weight * 100)
    remaining_percent = _checked(
        "remaining_percent", remaining / net_weight * 100
    )

    return FilamentSpoolBreakdown(
        spool_cost=price,
        spool_net_weight_grams=net_weight,
        filament_used_grams=used,
        filament_remaining_grams=remaining,
        cost_per_gram=cost_per_gram,
        used_material_cost=used_cost,
        remaining_material_value=remaining_value,
        used_percent=used_percent,
        remaining_percent=remaining_percent,
    )
