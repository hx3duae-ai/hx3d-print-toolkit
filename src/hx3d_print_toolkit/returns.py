"""Estimate the financial impact of product returns and disposition outcomes."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ReturnDisposition:
    returned_units: int
    refunded_units: int
    restockable_units: int
    rework_units: int
    scrapped_units: int
    refund_per_unit: float
    return_shipping_cost: float = 0.0
    inspection_cost_per_unit: float = 0.0
    restock_cost_per_unit: float = 0.0
    rework_cost_per_unit: float = 0.0
    salvage_value_per_scrapped_unit: float = 0.0


@dataclass(frozen=True)
class ReturnImpactReport:
    returned_units: int
    refund_total: float
    return_shipping_cost: float
    inspection_cost: float
    restocking_cost: float
    rework_cost: float
    salvage_credit: float
    total_return_impact: float
    cost_per_returned_unit: float
    disposition_units: int

    def to_dict(self) -> dict[str, int | float]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}


def _money(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try: result = float(value)
    except (ValueError, OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0: raise ValueError(f"{name} must be finite and non-negative.")
    return result


def calculate_return_impact(disposition: ReturnDisposition) -> ReturnImpactReport:
    """Estimate refunds, reverse logistics, inspection, recovery and scrap impact."""
    if not isinstance(disposition, ReturnDisposition):
        raise ValueError("disposition must be a ReturnDisposition.")
    counts = ("returned_units", "refunded_units", "restockable_units", "rework_units", "scrapped_units")
    values = {}
    for name in counts:
        value = getattr(disposition, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer.")
        values[name] = value
    if values["returned_units"] <= 0 or values["refunded_units"] > values["returned_units"]:
        raise ValueError("returned_units must be positive and refunded_units cannot exceed it.")
    if sum(values[n] for n in ("restockable_units", "rework_units", "scrapped_units")) != values["returned_units"]:
        raise ValueError("restockable, rework, and scrapped units must classify every return exactly once.")
    money = {name: _money(name, getattr(disposition, name)) for name in (
        "refund_per_unit", "return_shipping_cost", "inspection_cost_per_unit",
        "restock_cost_per_unit", "rework_cost_per_unit", "salvage_value_per_scrapped_unit")}
    refund = values["refunded_units"] * money["refund_per_unit"]
    inspection = values["returned_units"] * money["inspection_cost_per_unit"]
    restock = values["restockable_units"] * money["restock_cost_per_unit"]
    rework = values["rework_units"] * money["rework_cost_per_unit"]
    salvage = values["scrapped_units"] * money["salvage_value_per_scrapped_unit"]
    costs = (refund, inspection, restock, rework, salvage)
    if not all(math.isfinite(x) for x in costs): raise ValueError("return impact exceeds finite numeric range.")
    total = math.fsum((refund, money["return_shipping_cost"], inspection, restock, rework, -salvage))
    if not math.isfinite(total): raise ValueError("return impact exceeds finite numeric range.")
    return ReturnImpactReport(values["returned_units"], refund, money["return_shipping_cost"],
        inspection, restock, rework, salvage, total, total / values["returned_units"],
        values["restockable_units"] + values["rework_units"] + values["scrapped_units"])
