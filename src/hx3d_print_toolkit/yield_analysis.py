"""Production yield, first-pass quality, rework, and scrap cost metrics."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ProductionYieldReport:
    units_started: int
    first_pass_good_units: int
    reworked_good_units: int
    scrapped_units: int
    unclassified_units: int
    final_good_units: int
    first_pass_yield_percent: float
    final_yield_percent: float
    scrap_rate_percent: float
    rework_rate_percent: float
    first_pass_reject_rate_percent: float
    rework_cost: float
    scrap_cost: float
    total_quality_loss_cost: float

    def to_dict(self) -> dict[str, int | float]:
        return {
            "units_started": self.units_started, "first_pass_good_units": self.first_pass_good_units,
            "reworked_good_units": self.reworked_good_units, "scrapped_units": self.scrapped_units,
            "unclassified_units": self.unclassified_units, "final_good_units": self.final_good_units,
            "first_pass_yield_percent": self.first_pass_yield_percent,
            "final_yield_percent": self.final_yield_percent,
            "scrap_rate_percent": self.scrap_rate_percent,
            "rework_rate_percent": self.rework_rate_percent,
            "first_pass_reject_rate_percent": self.first_pass_reject_rate_percent,
            "rework_cost": self.rework_cost, "scrap_cost": self.scrap_cost,
            "total_quality_loss_cost": self.total_quality_loss_cost,
        }


def _count(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer.")
    return value


def _money(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def analyze_production_yield(
    *, units_started: int, first_pass_good_units: int,
    reworked_good_units: int, scrapped_units: int,
    rework_cost_per_unit: float = 0.0, scrap_cost_per_unit: float = 0.0,
) -> ProductionYieldReport:
    """Calculate yield rates from mutually exclusive unit outcomes.

    Every started unit must be classified as first-pass good, reworked good,
    scrapped, or unclassified. Counts are for distinct units, not reprint
    attempts. Costs are caller-entered incremental rework and scrap losses.
    """
    started = _count("units_started", units_started)
    first = _count("first_pass_good_units", first_pass_good_units)
    reworked = _count("reworked_good_units", reworked_good_units)
    scrap = _count("scrapped_units", scrapped_units)
    if started <= 0:
        raise ValueError("units_started must be greater than zero.")
    classified = first + reworked + scrap
    if classified > started:
        raise ValueError("classified unit outcomes cannot exceed units_started.")
    unclassified = started - classified
    rework_rate_cost = _money("rework_cost_per_unit", rework_cost_per_unit)
    scrap_rate_cost = _money("scrap_cost_per_unit", scrap_cost_per_unit)
    final_good = first + reworked
    first_yield = first / started * 100
    final_yield = final_good / started * 100
    scrap_rate = scrap / started * 100
    rework_rate = reworked / started * 100
    first_reject = (started - first) / started * 100
    rework_cost = reworked * rework_rate_cost
    scrap_cost = scrap * scrap_rate_cost
    quality_loss = math.fsum((rework_cost, scrap_cost))
    if not all(math.isfinite(x) for x in (rework_cost, scrap_cost, quality_loss)):
        raise ValueError("quality loss cost exceeds the finite numeric range.")
    return ProductionYieldReport(
        started, first, reworked, scrap, unclassified, final_good,
        first_yield, final_yield, scrap_rate, rework_rate, first_reject,
        rework_cost, scrap_cost, quality_loss,
    )
