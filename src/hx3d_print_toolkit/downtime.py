"""Estimate production and contribution losses caused by printer downtime."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DowntimeImpact:
    planned_available_hours: float
    actual_downtime_hours: float
    extra_downtime_hours: float
    units_per_print_hour: float
    estimated_units_delayed_or_lost: float
    contribution_per_unit: float
    estimated_contribution_at_risk: float
    overtime_recovery_hours: float
    recoverable_units: float
    net_units_at_risk: float
    net_contribution_at_risk: float
    downtime_percent: float

    def to_dict(self) -> dict[str, float]:
        return {
            "planned_available_hours": self.planned_available_hours,
            "actual_downtime_hours": self.actual_downtime_hours,
            "extra_downtime_hours": self.extra_downtime_hours,
            "units_per_print_hour": self.units_per_print_hour,
            "estimated_units_delayed_or_lost": self.estimated_units_delayed_or_lost,
            "contribution_per_unit": self.contribution_per_unit,
            "estimated_contribution_at_risk": self.estimated_contribution_at_risk,
            "overtime_recovery_hours": self.overtime_recovery_hours,
            "recoverable_units": self.recoverable_units,
            "net_units_at_risk": self.net_units_at_risk,
            "net_contribution_at_risk": self.net_contribution_at_risk,
            "downtime_percent": self.downtime_percent,
        }


def _value(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def calculate_downtime_impact(
    *, planned_available_hours: float, actual_downtime_hours: float,
    units_per_print_hour: float, contribution_per_unit: float,
    overtime_recovery_hours: float = 0.0,
) -> DowntimeImpact:
    """Estimate at-risk output and contribution using caller-supplied throughput.

    Contribution per unit is revenue less variable costs, not gross revenue.
    Overtime recovery is capped at extra downtime and cannot recover beyond
    the supplied production rate. The function estimates schedule impact; it
    does not assert that every delayed unit becomes a lost sale.
    """
    planned = _value("planned_available_hours", planned_available_hours)
    downtime = _value("actual_downtime_hours", actual_downtime_hours)
    rate = _value("units_per_print_hour", units_per_print_hour)
    contribution = _value("contribution_per_unit", contribution_per_unit)
    overtime = _value("overtime_recovery_hours", overtime_recovery_hours)
    if planned <= 0:
        raise ValueError("planned_available_hours must be greater than zero.")
    if downtime > planned:
        raise ValueError("actual_downtime_hours cannot exceed planned_available_hours.")
    extra = max(0.0, downtime)
    affected = extra * rate
    recover_hours = min(overtime, extra)
    recovered = recover_hours * rate
    net_units = max(0.0, affected - recovered)
    at_risk = affected * contribution
    net_at_risk = net_units * contribution
    percent = downtime / planned * 100
    numbers = (affected, recovered, net_units, at_risk, net_at_risk, percent)
    if not all(math.isfinite(number) for number in numbers):
        raise ValueError("downtime impact exceeds the finite numeric range.")
    return DowntimeImpact(
        planned, downtime, extra, rate, affected, contribution, at_risk,
        recover_hours, recovered, net_units, net_at_risk, percent,
    )
