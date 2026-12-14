"""Filament replenishment planning from demand, stock, reservations, and safety stock."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MaterialReplenishmentRequest:
    material_name: str
    required_grams: float
    on_hand_grams: float
    reserved_grams: float = 0.0
    safety_stock_grams: float = 0.0
    spool_weight_grams: float = 1000.0
    minimum_order_spools: int = 1


@dataclass(frozen=True)
class MaterialReplenishmentItem:
    material_name: str
    required_grams: float
    on_hand_grams: float
    reserved_grams: float
    usable_stock_grams: float
    safety_stock_grams: float
    shortage_grams: float
    spools_to_buy: int
    purchase_grams: float
    projected_stock_after_demand_grams: float
    surplus_above_safety_stock_grams: float
    safety_stock_met: bool

    def to_dict(self) -> dict[str, str | int | float | bool]:
        return {
            "material_name": self.material_name, "required_grams": self.required_grams,
            "on_hand_grams": self.on_hand_grams, "reserved_grams": self.reserved_grams,
            "usable_stock_grams": self.usable_stock_grams,
            "safety_stock_grams": self.safety_stock_grams, "shortage_grams": self.shortage_grams,
            "spools_to_buy": self.spools_to_buy, "purchase_grams": self.purchase_grams,
            "projected_stock_after_demand_grams": self.projected_stock_after_demand_grams,
            "surplus_above_safety_stock_grams": self.surplus_above_safety_stock_grams,
            "safety_stock_met": self.safety_stock_met,
        }


@dataclass(frozen=True)
class FilamentReplenishmentPlan:
    items: tuple[MaterialReplenishmentItem, ...]
    total_spools_to_buy: int
    materials_requiring_purchase: int
    fully_covered_without_purchase: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "total_spools_to_buy": self.total_spools_to_buy,
            "materials_requiring_purchase": self.materials_requiring_purchase,
            "fully_covered_without_purchase": self.fully_covered_without_purchase,
            "items": [item.to_dict() for item in self.items],
        }


def _grams(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def plan_filament_replenishment(
    requests: tuple[MaterialReplenishmentRequest, ...] | list[MaterialReplenishmentRequest],
) -> FilamentReplenishmentPlan:
    """Calculate whole-spool purchases to satisfy demand and retain safety stock.

    on_hand_grams includes reserved stock; reserved grams are removed before
    checking available stock. Minimum order quantities apply only when a
    purchase is needed. The result is a plan, not a live inventory transaction.
    """
    if isinstance(requests, (str, bytes)):
        raise ValueError("requests must be an iterable of MaterialReplenishmentRequest.")
    try:
        entries = tuple(requests)
    except TypeError:
        raise ValueError("requests must be an iterable of MaterialReplenishmentRequest.") from None
    if not entries:
        raise ValueError("at least one replenishment request is required.")
    if len(entries) > 500:
        raise ValueError("no more than 500 material requests are supported.")

    names: set[str] = set()
    results: list[MaterialReplenishmentItem] = []
    total_spools = 0
    purchase_count = 0
    for index, request in enumerate(entries):
        if not isinstance(request, MaterialReplenishmentRequest):
            raise ValueError(f"requests[{index}] must be a MaterialReplenishmentRequest.")
        if not isinstance(request.material_name, str) or not request.material_name.strip():
            raise ValueError(f"requests[{index}].material_name must not be empty.")
        name = request.material_name.strip()
        key = name.casefold()
        if key in names:
            raise ValueError("material names must be unique within one replenishment plan.")
        names.add(key)

        required = _grams(f"requests[{index}].required_grams", request.required_grams)
        on_hand = _grams(f"requests[{index}].on_hand_grams", request.on_hand_grams)
        reserved = _grams(f"requests[{index}].reserved_grams", request.reserved_grams)
        safety = _grams(f"requests[{index}].safety_stock_grams", request.safety_stock_grams)
        spool = _grams(f"requests[{index}].spool_weight_grams", request.spool_weight_grams)
        if reserved > on_hand:
            raise ValueError("reserved_grams cannot exceed on_hand_grams.")
        if spool <= 0:
            raise ValueError("spool_weight_grams must be greater than zero.")
        minimum = request.minimum_order_spools
        if isinstance(minimum, bool) or not isinstance(minimum, int) or minimum <= 0:
            raise ValueError("minimum_order_spools must be a positive integer.")

        usable = on_hand - reserved
        try:
            target = math.fsum((required, safety))
        except OverflowError:
            raise ValueError("required stock target exceeds the finite numeric range.") from None
        if not math.isfinite(target):
            raise ValueError("required stock target exceeds the finite numeric range.")
        shortage = max(0.0, target - usable)
        ratio = shortage / spool if shortage > 0 else 0.0
        if not math.isfinite(ratio) or ratio > 10**9:
            raise ValueError("required spool count is too large.")
        count = 0 if shortage <= 0 else max(math.ceil(ratio), minimum)
        if count > 10**9:
            raise ValueError("required spool count is too large.")
        purchase = count * spool
        try:
            projected = math.fsum((on_hand, purchase, -reserved, -required))
        except OverflowError:
            raise ValueError("projected inventory exceeds the finite numeric range.") from None
        surplus = max(0.0, projected - safety)
        if not all(math.isfinite(x) for x in (usable, target, shortage, purchase, projected, surplus)):
            raise ValueError("replenishment plan exceeds the finite numeric range.")
        results.append(MaterialReplenishmentItem(
            name, required, on_hand, reserved, usable, safety, shortage,
            count, purchase, projected, surplus, projected >= safety,
        ))
        total_spools += count
        if count:
            purchase_count += 1
        if total_spools > 10**12:
            raise ValueError("total spool count is too large.")

    return FilamentReplenishmentPlan(
        tuple(results), total_spools, purchase_count, total_spools == 0
    )
