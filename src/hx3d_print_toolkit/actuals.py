"""Planned-versus-actual production and profitability variance analysis."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MetricVariance:
    name: str
    planned: float
    actual: float
    variance: float
    variance_percent: float | None
    direction: str


@dataclass(frozen=True)
class ProductionVarianceReport:
    metrics: tuple[MetricVariance, ...]
    planned_profit: float
    actual_profit: float
    profit_variance: float
    planned_revenue: float
    actual_revenue: float
    revenue_variance: float

    def to_dict(self) -> dict[str, object]:
        return {
            "metrics": [
                {"name": m.name, "planned": m.planned, "actual": m.actual,
                 "variance": m.variance, "variance_percent": m.variance_percent,
                 "direction": m.direction} for m in self.metrics
            ],
            "planned_profit": self.planned_profit, "actual_profit": self.actual_profit,
            "profit_variance": self.profit_variance, "planned_revenue": self.planned_revenue,
            "actual_revenue": self.actual_revenue, "revenue_variance": self.revenue_variance,
        }


def compare_production_actuals(
    *, planned_costs: dict[str, float], actual_costs: dict[str, float],
    planned_revenue: float, actual_revenue: float,
) -> ProductionVarianceReport:
    """Compare caller-supplied planned and actual costs; positive cost variance is overspend."""
    if not isinstance(planned_costs, dict) or not isinstance(actual_costs, dict):
        raise ValueError("planned_costs and actual_costs must be dictionaries.")
    if set(planned_costs) != set(actual_costs):
        raise ValueError("planned_costs and actual_costs must contain identical metric names.")
    def number(name: str, value: float) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a finite non-negative number.")
        try:
            result = float(value)
        except (OverflowError, ValueError):
            raise ValueError(f"{name} must be a finite non-negative number.") from None
        if not math.isfinite(result) or result < 0:
            raise ValueError(f"{name} must be a finite non-negative number.")
        return result
    metrics = []
    planned_total = actual_total = 0.0
    for name in sorted(planned_costs):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("cost metric names must be non-empty strings.")
        planned = number(f"planned_costs[{name}]", planned_costs[name])
        actual = number(f"actual_costs[{name}]", actual_costs[name])
        variance = actual - planned
        percent = None if planned == 0 else variance / planned * 100
        metrics.append(MetricVariance(name, planned, actual, variance, percent,
                                      "over" if variance > 0 else "under" if variance < 0 else "on_plan"))
        planned_total = math.fsum((planned_total, planned))
        actual_total = math.fsum((actual_total, actual))
        if not math.isfinite(planned_total) or not math.isfinite(actual_total):
            raise ValueError("cost totals exceed the finite numeric range.")
    planned_rev = number("planned_revenue", planned_revenue)
    actual_rev = number("actual_revenue", actual_revenue)
    planned_profit = planned_rev - planned_total
    actual_profit = actual_rev - actual_total
    if not all(math.isfinite(value) for value in (planned_profit, actual_profit, actual_profit - planned_profit, actual_rev - planned_rev)):
        raise ValueError("profit or variance exceeds the finite numeric range.")
    return ProductionVarianceReport(tuple(metrics), planned_profit, actual_profit,
                                    actual_profit - planned_profit, planned_rev, actual_rev,
                                    actual_rev - planned_rev)
