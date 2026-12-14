"""Explicit quantity-based discount tiers."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class QuantityDiscountTier:
    minimum_quantity: int
    discount_percent: float = 0.0
    fixed_discount: float = 0.0


@dataclass(frozen=True)
class QuantityDiscount:
    quantity: int
    matched_minimum_quantity: int | None
    discount_percent: float
    fixed_discount: float
    discount_amount: float
    discounted_subtotal: float

    def to_dict(self) -> dict[str, int | float | None]:
        return {
            "quantity": self.quantity, "matched_minimum_quantity": self.matched_minimum_quantity,
            "discount_percent": self.discount_percent, "fixed_discount": self.fixed_discount,
            "discount_amount": self.discount_amount, "discounted_subtotal": self.discounted_subtotal,
        }


def calculate_quantity_discount(
    *, quantity: int, subtotal: float, tiers: tuple[QuantityDiscountTier, ...] | list[QuantityDiscountTier],
) -> QuantityDiscount:
    """Apply the highest qualifying minimum-quantity tier to a merchandise subtotal."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer.")
    if isinstance(subtotal, bool) or not isinstance(subtotal, (int, float)) or subtotal < 0:
        raise ValueError("subtotal must be finite and non-negative.")
    try:
        subtotal_value = float(subtotal)
    except (OverflowError, ValueError):
        raise ValueError("subtotal must be finite and non-negative.") from None
    if not math.isfinite(subtotal_value):
        raise ValueError("subtotal must be finite and non-negative.")
    if isinstance(tiers, (str, bytes)):
        raise ValueError("tiers must be an iterable of QuantityDiscountTier.")
    try:
        values = tuple(tiers)
    except TypeError:
        raise ValueError("tiers must be an iterable of QuantityDiscountTier.") from None
    previous = 0
    for index, tier in enumerate(values):
        if not isinstance(tier, QuantityDiscountTier):
            raise ValueError(f"tiers[{index}] must be a QuantityDiscountTier.")
        if isinstance(tier.minimum_quantity, bool) or not isinstance(tier.minimum_quantity, int) or tier.minimum_quantity <= previous:
            raise ValueError("tier minimum quantities must be positive, unique, and strictly increasing.")
        previous = tier.minimum_quantity
        for name, value in (("discount_percent", tier.discount_percent), ("fixed_discount", tier.fixed_discount)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or value < 0:
                raise ValueError(f"tiers[{index}].{name} must be finite and non-negative.")
        if tier.discount_percent > 100:
            raise ValueError("discount_percent cannot exceed 100.")
    matched = next((tier for tier in reversed(values) if quantity >= tier.minimum_quantity), None)
    if matched is None:
        return QuantityDiscount(quantity, None, 0.0, 0.0, 0.0, subtotal_value)
    amount = subtotal_value * matched.discount_percent / 100 + matched.fixed_discount
    if not math.isfinite(amount):
        raise ValueError("tier discount is too large to calculate safely.")
    if amount > subtotal_value:
        raise ValueError("tier discount cannot exceed subtotal.")
    return QuantityDiscount(quantity, matched.minimum_quantity, float(matched.discount_percent),
                            float(matched.fixed_discount), amount, subtotal_value - amount)
