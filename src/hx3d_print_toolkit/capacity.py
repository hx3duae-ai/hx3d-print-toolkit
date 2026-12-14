"""Production deadline and capacity assessment helpers."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .batch import BatchPlan


def _positive_finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite positive number.") from None
    if not math.isfinite(result) or result <= 0:
        raise ValueError(f"{name} must be a finite positive number.")
    return result


@dataclass(frozen=True)
class ProductionCapacityReport:
    estimated_elapsed_hours: float
    target_working_days: float
    working_hours_per_day: float
    available_elapsed_hours: float
    utilization_percent: float
    remaining_capacity_hours: float
    shortfall_hours: float
    target_met: bool

    def to_dict(self) -> dict[str, float | bool]:
        return {
            "estimated_elapsed_hours": self.estimated_elapsed_hours,
            "target_working_days": self.target_working_days,
            "working_hours_per_day": self.working_hours_per_day,
            "available_elapsed_hours": self.available_elapsed_hours,
            "utilization_percent": self.utilization_percent,
            "remaining_capacity_hours": self.remaining_capacity_hours,
            "shortfall_hours": self.shortfall_hours,
            "target_met": self.target_met,
        }


def assess_production_capacity(
    plan: BatchPlan,
    *,
    target_working_days: float,
    working_hours_per_day: float,
) -> ProductionCapacityReport:
    """Check whether a batch plan fits a stated elapsed-time delivery window.

    The plan's parallel printer cycles are already reflected in its elapsed
    estimate. This compares elapsed operating hours with the supplied
    working window; it does not model shifts, staggered starts, maintenance,
    staffing, material changes, or printer-specific speed differences.
    """
    if not isinstance(plan, BatchPlan):
        raise ValueError("plan must be a BatchPlan.")
    days = _positive_finite("target_working_days", target_working_days)
    hours = _positive_finite("working_hours_per_day", working_hours_per_day)
    available = days * hours
    if not math.isfinite(available):
        raise ValueError("available capacity is too large to calculate safely.")
    estimated = plan.total_estimated_hours
    utilization = estimated / available * 100
    if not math.isfinite(utilization):
        raise ValueError("capacity utilization is too large to calculate safely.")
    remaining = max(0.0, available - estimated)
    shortfall = max(0.0, estimated - available)
    return ProductionCapacityReport(
        estimated_elapsed_hours=estimated,
        target_working_days=days,
        working_hours_per_day=hours,
        available_elapsed_hours=available,
        utilization_percent=utilization,
        remaining_capacity_hours=remaining,
        shortfall_hours=shortfall,
        target_met=shortfall == 0,
    )
