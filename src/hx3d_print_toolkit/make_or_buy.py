"""Compare in-house printing with an external supplier quote."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MakeBuyComparison:
    quantity: int
    in_house_fixed_cost: float
    in_house_variable_cost_per_unit: float
    in_house_total_cost: float
    outsource_unit_price: float
    outsource_shipping_cost: float
    outsource_quality_check_cost: float
    outsource_total_cost: float
    in_house_cost_per_unit: float
    outsource_cost_per_unit: float
    lower_cost_option: str
    savings: float
    break_even_quantity: int | None

    def to_dict(self) -> dict[str, int | float | str | None]:
        return {
            "quantity": self.quantity, "in_house_fixed_cost": self.in_house_fixed_cost,
            "in_house_variable_cost_per_unit": self.in_house_variable_cost_per_unit,
            "in_house_total_cost": self.in_house_total_cost,
            "outsource_unit_price": self.outsource_unit_price,
            "outsource_shipping_cost": self.outsource_shipping_cost,
            "outsource_quality_check_cost": self.outsource_quality_check_cost,
            "outsource_total_cost": self.outsource_total_cost,
            "in_house_cost_per_unit": self.in_house_cost_per_unit,
            "outsource_cost_per_unit": self.outsource_cost_per_unit,
            "lower_cost_option": self.lower_cost_option, "savings": self.savings,
            "break_even_quantity": self.break_even_quantity,
        }


def _amount(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def compare_make_or_buy(
    *, quantity: int, in_house_fixed_cost: float,
    in_house_variable_cost_per_unit: float, outsource_unit_price: float,
    outsource_shipping_cost: float = 0.0,
    outsource_quality_check_cost: float = 0.0,
) -> MakeBuyComparison:
    """Compare total landed outsource quote with in-house fixed + variable costs.

    All monetary inputs must be in one currency. Capacity, quality equivalence,
    tooling ownership, taxes, delivery risk, and lead-time value are caller-
    assessed and are not automatically inferred by the comparison.
    """
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer.")
    fixed = _amount("in_house_fixed_cost", in_house_fixed_cost)
    variable = _amount("in_house_variable_cost_per_unit", in_house_variable_cost_per_unit)
    external = _amount("outsource_unit_price", outsource_unit_price)
    shipping = _amount("outsource_shipping_cost", outsource_shipping_cost)
    quality = _amount("outsource_quality_check_cost", outsource_quality_check_cost)
    in_house_total = math.fsum((fixed, quantity * variable))
    outsource_total = math.fsum((quantity * external, shipping, quality))
    if not math.isfinite(in_house_total) or not math.isfinite(outsource_total):
        raise ValueError("make-or-buy total exceeds the finite numeric range.")
    in_unit = in_house_total / quantity
    out_unit = outsource_total / quantity
    if in_house_total <= outsource_total:
        choice, savings = "in_house", outsource_total - in_house_total
    else:
        choice, savings = "outsource", in_house_total - outsource_total
    difference = external - variable
    if difference == 0:
        breakeven = None
    else:
        estimate = (fixed - shipping - quality) / difference
        breakeven = math.ceil(estimate) if math.isfinite(estimate) and estimate > 0 else None
        if breakeven > 10**12:
            raise ValueError("break-even quantity is too large.")
    return MakeBuyComparison(
        quantity, fixed, variable, in_house_total, external, shipping, quality,
        outsource_total, in_unit, out_unit, choice, savings, breakeven,
    )
